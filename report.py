"""Minimum reports (markdown) built from the SQLite store. SIMULATED data only."""
import os, json
import numpy as np, pandas as pd
from common import *

NOTE = "> **SIMULATED DATA** - generated from Simulink test runs of a simplified plant model. Not physical measurements, not certified performance."

def _samples(c, tc): return pd.read_sql("SELECT * FROM samples WHERE tc=? ORDER BY t", c, params=(tc,))
def _tcs(c): return [r[0] for r in c.execute("SELECT DISTINCT tc FROM samples ORDER BY tc")]
def _md(df): 
    if df.empty: return "_none_\n"
    cols = list(df.columns); out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False): out.append("| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) or v is None else str(v) for v in r) + " |")
    return "\n".join(out) + "\n"

def operating():
    c = conn(); rows = []
    for tc in _tcs(c):
        d = _samples(c, tc); dt = 0.1
        run = d.state.isin([2, 3, 4, 5]); r = d[d.state.isin([3, 4])]
        rows.append({"test": TC_TITLES.get(tc, tc), "duration_s": round(d.t.max(), 0), "runtime_s": round(run.sum() * dt, 1),
                     "starts": int(((d.state == 2) & (d.state.shift() != 2)).sum()),
                     "auto_s": round((d.state == 4).sum() * dt, 1), "manual_s": round((d.state == 3).sum() * dt, 1),
                     "f_mean_Hz": round(r.f_fb.mean(), 1) if len(r) else "", "f_min_Hz": round(r.f_fb.min(), 1) if len(r) else "", "f_max_Hz": round(r.f_fb.max(), 1) if len(r) else "",
                     "availability_%": round(100 * (1 - (d.state == 6).mean()), 1)})
    return f"# Pump Operating Report\n\n{NOTE}\n\nRuntime counts STARTING, RUN and STOPPING. Availability = share of time not in FAULT.\n\n" + _md(pd.DataFrame(rows))

def drive_alarm():
    c = conn()
    a = pd.read_sql("SELECT id, tc, code, description, severity, t_on, t_clear, status, ack_by, outcome FROM alarms ORDER BY tc, t_on", c)
    t = pd.read_sql("SELECT tc, t_trip, cause, response, t_reset FROM trips ORDER BY tc", c)
    return f"# Drive and Alarm Report\n\n{NOTE}\n\n## Alarms\n\n" + _md(a) + "\n## Trips / protective stops\n\n" + _md(t) + \
           "\nReset policy: latched alarms clear only after the cause has cleared and an authorised reset; reset returns to STOPPED, never to RUN.\n"

def control_performance():
    c = conn(); out = [f"# Control Performance Report\n\n{NOTE}\n\nControl: PI, Kp = 10 Hz/bar, Ti = 3 s, scan 0.1 s, output 30-50 Hz, drive ramp 5 Hz/s. Tolerance band +/-0.05 bar (2 % of 2.5 bar).\n"]
    for tc in (3, 4):
        d = _samples(c, tc); a = d[d.state == 4]
        iae = float(((a.setpoint - a.p_meas).abs() * 0.1).sum())
        out.append(f"## {TC_TITLES[tc]}\n\nIAE while in Auto: {iae:.2f} bar.s. Valve demand and setpoint profile are defined in jjk_scenario.m.\n")
        rows = pd.read_sql("SELECT check_name AS check_item, expected, actual, passed FROM test_results WHERE tc=?", c, params=(tc,))
        out.append(_md(rows))
    return "\n".join(out)

def energy():
    c = conn(); rows = []
    for tc in _tcs(c):
        d = _samples(c, tc); r = d[d.f_fb > 1]
        H = r.p_true / 0.0981
        p_el = (2.725 * r.flow * H / 0.6) / 0.867
        rows.append({"test": TC_TITLES.get(tc, tc), "running_s": round(len(r) * 0.1, 1), "mean_P_el_W": round(p_el.mean(), 0) if len(r) else "", "energy_Wh_estimate": round(p_el.sum() * 0.1 / 3600, 2)})
    return (f"# Energy / Performance Report (ESTIMATE)\n\n{NOTE}\n\n**Method:** hydraulic power = rho g Q H from simulated flow and head; shaft power = hydraulic / 0.60 (assumed pump efficiency); electrical = shaft / 0.867 (assumed motor efficiency). Integrated over samples with output frequency above 1 Hz.\n\n"
            "**Limitations:** efficiencies are assumed constants; motor magnetising current, drive losses and low-speed efficiency changes are not modelled, so energy is under-estimated. No measured power exists. **No energy saving is claimed**: a saving can only be shown by comparing measured or modelled operating points at equivalent hydraulic duty.\n\n") + _md(pd.DataFrame(rows))

REPORTS = {"operating": operating, "drive_alarm": drive_alarm, "control_performance": control_performance, "energy": energy}

if __name__ == "__main__":
    os.makedirs("reports", exist_ok=True)
    for k, f in REPORTS.items():
        open(f"reports/{k}.md", "w").write(f()); print("wrote", f"reports/{k}.md")
