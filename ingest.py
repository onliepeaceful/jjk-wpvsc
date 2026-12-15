"""Load Simulink results/TC*.csv into SQLite, derive events/alarms/trips, run checks, create users."""
import glob, os, re, secrets, json, sys
import numpy as np, pandas as pd
from common import *
from verify import checks

SCHEMA = """
DROP TABLE IF EXISTS samples; DROP TABLE IF EXISTS events; DROP TABLE IF EXISTS alarms;
DROP TABLE IF EXISTS trips; DROP TABLE IF EXISTS test_results; DROP TABLE IF EXISTS config;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, role TEXT, token_hash TEXT);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP, actor TEXT, action TEXT, entity TEXT, detail TEXT);
CREATE TABLE samples(tc INT, t REAL, setpoint REAL, p_true REAL, p_meas REAL, quality TEXT, f_ref REAL, f_fb REAL,
  current REAL, flow REAL, state INT, alarm_word INT, mode_auto INT, run_req INT, valve REAL);
CREATE INDEX ix_samples ON samples(tc,t);
CREATE TABLE events(id INTEGER PRIMARY KEY, tc INT, t REAL, kind TEXT, code TEXT, detail TEXT);
CREATE TABLE alarms(id INTEGER PRIMARY KEY, tc INT, code TEXT, description TEXT, severity TEXT, t_on REAL, t_clear REAL,
  status TEXT DEFAULT 'Active', ack_by TEXT, ack_ts TEXT, outcome TEXT);
CREATE TABLE trips(id INTEGER PRIMARY KEY, tc INT, t_trip REAL, cause TEXT, response TEXT, t_reset REAL, restart_inhibited INT);
CREATE TABLE test_results(id INTEGER PRIMARY KEY, tc INT, title TEXT, check_name TEXT, expected TEXT, actual TEXT, passed INT);
CREATE TABLE config(key TEXT PRIMARY KEY, value TEXT);
"""
CONFIG = {
 "pump_asset": {"id": "PMP-001", "duty": "12 m3/h at 30 m", "status": "SIMULATED"},
 "motor": {"type": "3-phase induction, 4-pole", "kW": 2.2, "V": 400, "Hz": 50, "I_rated_A": 4.5,
           "note": "provisional - sized from duty; efficiency/pf assumed"},
 "drive": {"model": "averaged V/f drive model (simulated)", "fmin": 30, "fmax": 50, "ramp_Hz_per_s": 5, "param_set_rev": "0.1"},
 "sensor_PT101": {"range_bar": "0-6", "signal": "4-20 mA", "valid_mA": "3.8-20.5"},
 "control_config": {"mode": "PI", "Kp_Hz_per_bar": 10, "Ti_s": 3, "scan_s": 0.1, "sp_min": 2.0, "sp_max": 2.8, "version": "1.0"},
}

def tc_id(path): return int(re.search(r"TC(\d+)", os.path.basename(path)).group(1))

def derive(tc, d, c):
    """events, alarms and trips from the logged signals"""
    ev = []
    for i in np.flatnonzero(d.state.diff().fillna(0).values != 0):
        r = d.iloc[i]; prev = STATES[int(d.state.iloc[i - 1])]
        ev.append((tc, r.t, "STATE", STATES[int(r.state)], f"{prev} -> {STATES[int(r.state)]}"))
    for col, kind in (("sp", "SETPOINT"), ("mode_auto", "MODE"), ("run_req", "RUN_REQUEST")):
        for i in np.flatnonzero(d[col].diff().fillna(0).values != 0):
            ev.append((tc, d.t.iloc[i], kind, "", f"{d[col].iloc[i-1]:g} -> {d[col].iloc[i]:g}"))
    aw = d.alarm_word.astype(int).values
    for b, (code, desc, sev) in ALARMS.items():
        bits = (aw >> b) & 1; ch = np.flatnonzero(np.diff(bits, prepend=0) != 0)
        on = None
        for i in ch:
            if bits[i] == 1: on = d.t.iloc[i]; ev.append((tc, on, "ALARM_ON", code, desc))
            else:
                c.execute("INSERT INTO alarms(tc,code,description,severity,t_on,t_clear) VALUES(?,?,?,?,?,?)", (tc, code, desc, sev, float(on), float(d.t.iloc[i])))
                ev.append((tc, d.t.iloc[i], "ALARM_OFF", code, desc)); on = None
        if on is not None:
            c.execute("INSERT INTO alarms(tc,code,description,severity,t_on,t_clear) VALUES(?,?,?,?,?,NULL)", (tc, code, desc, sev, float(on)))
    for i in np.flatnonzero((d.state.diff().fillna(0) != 0).values & (d.state.values == 6)):
        t = float(d.t.iloc[i]); active = [ALARMS[b][0] for b in ALARMS if (aw[i] >> b) & 1]
        ctrl = bool(((d.state.iloc[:i] == 5) & (d.t.iloc[:i] > t - 30)).any() and d.state.iloc[i - 1] == 5)
        after = d[(d.t > t) & (d.state != 6)]
        c.execute("INSERT INTO trips(tc,t_trip,cause,response,t_reset,restart_inhibited) VALUES(?,?,?,?,?,1)",
                  (tc, t, ",".join(active), "controlled ramp stop, then latched" if ctrl else "immediate run removal (coast)", None if after.empty else float(after.t.iloc[0])))
    c.executemany("INSERT INTO events(tc,t,kind,code,detail) VALUES(?,?,?,?,?)", ev)

def main(folder="results"):
    c = conn(); c.executescript(SCHEMA)
    files = sorted(glob.glob(os.path.join(folder, "TC*.csv")), key=tc_id)
    if not files: sys.exit(f"No TC*.csv in {folder}/")
    for f in files:
        tc = tc_id(f); d = pd.read_csv(f)
        q = np.where((d.p_meas < -0.075) | (d.p_meas > 6.19), "BAD", "GOOD")
        c.executemany("INSERT INTO samples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(tc, r.t, r.sp, r.p_true, r.p_meas, qq, r.f_ref, r.f_fb, r.I_motor, r.Q, int(r.state), int(r.alarm_word), int(r.mode_auto), int(r.run_req), r.u_valve) for r, qq in zip(d.itertuples(), q)])
        derive(tc, d, c)
        for name, exp, act, ok in checks(tc, d):
            c.execute("INSERT INTO test_results(tc,title,check_name,expected,actual,passed) VALUES(?,?,?,?,?,?)", (tc, TC_TITLES.get(tc, f"TC-{tc}"), name, exp, act, int(ok)))
        print(f"ingested TC{tc:02d}: {len(d)} samples")
    for k, v in CONFIG.items(): c.execute("INSERT INTO config VALUES(?,?)", (k, json.dumps(v)))
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        lines = []
        for role in ROLES:
            tok = secrets.token_urlsafe(16)
            c.execute("INSERT INTO users(name,role,token_hash) VALUES(?,?,?)", (role.lower(), role, hash_token(tok)))
            lines.append(f"{role}: {tok}")
        open("tokens.txt", "w").write("\n".join(lines) + "\n")
        print("Created users - access keys written to tokens.txt (keep private)")
    c.execute("INSERT INTO audit_log(actor,action,entity,detail) VALUES('system','ingest','results',?)", (f"{len(files)} test cases",))
    c.commit()
    p, n = c.execute("SELECT SUM(passed), COUNT(*) FROM test_results").fetchone()
    print(f"Checks passed: {p}/{n}")
    for r in c.execute("SELECT title, check_name, expected, actual FROM test_results WHERE passed=0"): print("FAIL:", tuple(r))

if __name__ == "__main__": main(*sys.argv[1:])
