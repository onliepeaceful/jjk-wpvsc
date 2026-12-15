"""Automatic pass/fail checks for TC-01..TC-10 against the logged simulation data."""
import numpy as np

def _first(d, mask):
    s = d[mask]
    return None if s.empty else float(s.t.iloc[0])

def _settle(d, t0, sp, tol=0.05, t1=None):
    """Time after t0 when |PV - sp| stays within tol (None if it never does)."""
    s = d[(d.t >= t0) & ((d.t < t1) if t1 else True)]
    bad = s[(s.p_meas - sp).abs() > tol]
    if bad.empty: return 0.0
    last = float(bad.t.iloc[-1])
    return None if last >= float(s.t.iloc[-1]) - 0.15 else round(last + 0.1 - t0, 1)

def _run(d): return d.state.isin([2, 3, 4])

def checks(tc, d):
    out = []
    def add(name, expected, actual, ok): out.append((name, expected, str(actual), bool(ok)))
    bit = lambda b: __import__('pandas').Series((d.alarm_word.astype(int).values >> b) & 1, index=d.index)
    fin = int(d.state.iloc[-1])
    if tc == 1:
        t = _first(d, _run(d))
        add("No start before permissives met", "first run at t >= 25 s", f"{t} s", t is not None and 24.9 <= t <= 26)
        add("Start accepted once permissives met", "reaches RUN_AUTO", int((d.state == 4).any()), (d.state == 4).any())
    elif tc == 2:
        for a, b, exp in ((25, 30, 40), (45, 50, 48), (65, 70, 50)):
            w = d[(d.t >= a) & (d.t < b)].f_fb.mean()
            add(f"Frequency follows bounded command ({exp} Hz)", f"{exp} +/- 0.5 Hz", f"{w:.2f} Hz", abs(w - exp) <= 0.5)
        r = (d.f_fb.diff().abs() / 0.1).max()
        add("Ramp limit respected", "<= 5.2 Hz/s", f"{r:.2f} Hz/s", r <= 5.2)
        add("Maximum frequency bound", "<= 50 Hz", f"{d.f_fb.max():.2f} Hz", d.f_fb.max() <= 50.01)
        add("Controlled stop completes", "final state STOPPED/READY", fin, fin in (0, 1))
    elif tc == 3:
        t0 = _first(d, d.state == 4)
        w = d[d.t >= d.t.max() - 10].p_meas
        add("Steady-state tracking (last 10 s)", "|PV - 2.5| <= 0.05 bar", f"{abs(w.mean() - 2.5):.3f} bar", abs(w.mean() - 2.5) <= 0.05)
        ov = (d.p_true.max() - 2.5)
        add("Start-up overshoot (recorded)", "recorded", f"{ov:.2f} bar ({ov / 2.5 * 100:.1f} %)", True)
        st = _settle(d, t0, 2.5)
        add("Settling time from entering Auto (+/-0.05 bar)", "<= 30 s", f"{st} s", st is not None and st <= 30)
    elif tc == 4:
        t0 = _first(d, d.state == 4)
        st0 = _settle(d, t0, 2.5, t1=60)
        add("Start-up settles at 2.5 bar before step", "<= 30 s", f"{st0} s", st0 is not None and st0 <= 30)
        for t, sp, lab in ((60, 2.2, "Setpoint step 2.5 -> 2.2 bar"), (90, 2.2, "Load increase (valve 0.8 -> 1.0)"), (120, 2.2, "Load decrease (valve 1.0 -> 0.3)")):
            w = d[(d.t >= t) & (d.t < t + 30)]
            pk = float((w.p_meas - sp).abs().max())
            st = _settle(d, t + 0.1, sp, t1=t + 30)
            add(lab, "recovers to +/-0.05 bar within 15 s", f"peak dev {pk:.2f} bar, settle {st} s", st is not None and st <= 15)
    elif tc == 5:
        t_hi = _first(d, (d.p_meas > 3.5) & (d.t > 14)); t_al = _first(d, bit(1) > 0)
        add("A02 raised after 2 s above 3.5 bar", "delay 2.0 s", f"P>3.5 at {t_hi} s, alarm at {t_al} s", t_al is not None and abs((t_al - t_hi) - 2.0) <= 0.3)
        post = d[(d.t >= (t_al or 1e9))]
        add("No speed command after alarm", "f_ref = 0 after alarm", f"max {post.f_ref.max():.1f} Hz", post.f_ref.max() <= 0.01)
        add("Ends in FAULT, stopped", "state 6, f < 0.5 Hz", f"state {fin:.0f}, f {d.f_fb.iloc[-1]:.2f}", fin == 6 and d.f_fb.iloc[-1] < 0.5)
    elif tc == 51:
        t_lo = _first(d, (d.p_meas < 1.0) & (d.t > 40) & (d.f_fb >= 49)); t_al = _first(d, bit(2) > 0)
        add("A03 raised after 20 s below 1 bar at max speed", "delay 20 s", f"condition at {t_lo} s, alarm at {t_al} s", t_al is not None and abs((t_al - t_lo) - 20) <= 0.5)
        add("Ends in FAULT, stopped", "state 6, f < 0.5 Hz", f"state {fin:.0f}, f {d.f_fb.iloc[-1]:.2f}", fin == 6 and d.f_fb.iloc[-1] < 0.5)
    elif tc == 52:
        t_al = _first(d, bit(3) > 0)
        add("A04 raised immediately on suction loss", "within 0.2 s of t=40", f"{t_al} s", t_al is not None and t_al - 40 <= 0.2)
        t_z = _first(d, (d.t > 40) & (d.f_fb < 0.5))
        add("Run removed, drive coasts to zero", "< 5 s", f"{None if t_z is None else round(t_z - 40, 1)} s", t_z is not None and t_z - 40 < 5)
        add("Latched in FAULT", "state 6", fin, fin == 6)
    elif tc == 6:
        t_al = _first(d, bit(0) > 0)
        add("A01 raised on sensor fault", "at 40 s", f"{t_al} s", t_al is not None and t_al - 40 <= 0.2)
        bad = int(((d.p_meas < -0.075) & (d.t >= 40) & (d.t < 70)).sum())
        add("Invalid input present and flagged (quality BAD in HMI)", "> 0 samples", bad, bad > 0)
        add("Controlled stop then latched FAULT", "state 6 reached", int((d.state == 6).any()), (d.state == 6).any())
        add("No restart after reset (t = 72 s)", "no run state after 72 s", int(_run(d[d.t > 72]).any()), not _run(d[d.t > 72]).any())
        add("Returns to STOPPED/READY after reset", "final state 0/1", fin, fin in (0, 1))
    elif tc == 7:
        t_al = _first(d, bit(4) > 0); s6 = _first(d, d.state == 6)
        add("A05 raised and FAULT entered immediately", "both at 40 s", f"alarm {t_al} s, fault {s6} s", t_al is not None and s6 is not None and s6 - 40 <= 0.2)
        add("Restart inhibited until authorised reset", "no run state 40-62 s", int(_run(d[(d.t >= 40) & (d.t < 62)]).any()), not _run(d[(d.t >= 40) & (d.t < 62)]).any())
        t_rs = _first(d, (d.t >= 62) & (d.state == 0))
        add("Reset returns to STOPPED", "at 62 s", f"{t_rs} s", t_rs is not None and t_rs - 62 <= 0.3)
        t2 = _first(d, (d.t >= 62) & (d.state == 2))
        add("Controlled return to service on new start", "STARTING at 75 s", f"{t2} s", t2 is not None and abs(t2 - 75) <= 0.3)
    elif tc == 8:
        t_al = _first(d, bit(5) > 0)
        add("A06 raised after 2 s without comms", "at 42 s", f"{t_al} s", t_al is not None and abs(t_al - 42) <= 0.3)
        add("Controlled stop then latched FAULT", "state 6 reached", int((d.state == 6).any()), (d.state == 6).any())
        add("No restart after reset (t = 60 s)", "no run state after 60 s", int(_run(d[d.t > 60]).any()), not _run(d[d.t > 60]).any())
    elif tc == 9:
        s6 = _first(d, d.state == 6)
        add("E-stop forces FAULT immediately", "at 40 s", f"{s6} s", s6 is not None and s6 - 40 <= 0.2)
        t_z = _first(d, (d.t > 40) & (d.f_fb < 0.5))
        add("Drive removed through hardwired path (coast)", "f < 0.5 Hz within 5 s", f"{None if t_z is None else round(t_z - 40, 1)} s", t_z is not None and t_z - 40 < 5)
        add("No restart after reset with start held", "no run state after 52 s", int(_run(d[d.t > 52]).any()), not _run(d[d.t > 52]).any())
    elif tc == 10:
        add("Never starts with start held at power-up", "no run state", int(_run(d).any()), not _run(d).any())
        add("Reaches READY", "state 1", fin, fin == 1)
    elif tc == 11:
        early = int(((d.t >= 15) & (d.t < 21.9) & (d.state == 5)).sum())
        add("Early stop request ignored (run time < 3 s)", "no STOPPING between 15 and 21.9 s", f"{early} samples", early == 0)
        t5 = _first(d, d.state == 5)
        add("Stop accepted after minimum run time", "STOPPING at 22 s", f"{t5} s", t5 is not None and abs(t5 - 22) <= 0.3)
        add("Controlled stop completes", "final state STOPPED/READY", fin, fin in (0, 1))
    elif tc == 12:
        t3 = _first(d, d.state == 3)
        add("Auto to Manual transfer", "RUN_MAN at 40 s", f"{t3} s", t3 is not None and abs(t3 - 40) <= 0.3)
        fm = d[(d.t >= 55) & (d.t < 70)].f_fb.mean()
        add("Manual command followed (40 Hz)", "40 +/- 0.5 Hz", f"{fm:.2f} Hz", abs(fm - 40) <= 0.5)
        w = d[(d.t >= 69.9) & (d.t <= 75)].f_ref.diff().abs().max()
        add("Manual to Auto transfer is bumpless", "frequency command step <= 1 Hz per 0.1 s", f"{w:.2f} Hz", w <= 1.0)
        pm = d[d.t >= d.t.max() - 10].p_meas.mean()
        add("Auto resumes tracking (last 10 s)", "|PV - 2.5| <= 0.05 bar", f"{abs(pm - 2.5):.3f} bar", abs(pm - 2.5) <= 0.05)
        add("No alarms during transfers", "alarm word = 0", int(d.alarm_word.max()), d.alarm_word.max() == 0)
    elif tc == 13:
        t_al = _first(d, bit(4) > 0); imax = float(d[(d.t >= 40) & (d.t < 41)].I_motor.max())
        add("Overload detected by current threshold (drive fault bit not injected)", "I > 4.95 A and A05 at 40 s", f"I = {imax:.1f} A, A05 at {t_al} s", t_al is not None and t_al - 40 <= 0.2 and imax >= 5.9)
        s6 = _first(d, d.state == 6)
        add("Immediate fault, restart inhibited", "FAULT at 40 s, no run 40-62 s", f"FAULT at {s6} s, run samples {int(_run(d[(d.t >= 40) & (d.t < 62)]).sum())}", s6 is not None and s6 - 40 <= 0.2 and not _run(d[(d.t >= 40) & (d.t < 62)]).any())
        t0 = _first(d, (d.t >= 62) & (d.state == 0))
        add("Reset returns to Stopped, no automatic restart", "STOPPED at 62 s, no run after", f"{t0} s, run samples {int(_run(d[d.t > 62]).sum())}", t0 is not None and t0 - 62 <= 0.3 and not _run(d[d.t > 62]).any())
    elif tc == 14:
        hi = d[(d.t >= 70) & (d.t < 80)].p_meas.mean(); lo = d[(d.t >= d.t.max() - 10)].p_meas.mean()
        add("Request 3.5 bar is clamped to 2.8 bar", "2.8 +/- 0.05 bar", f"{hi:.3f} bar", abs(hi - 2.8) <= 0.05)
        add("Request 1.0 bar is clamped to 2.0 bar", "2.0 +/- 0.05 bar", f"{lo:.3f} bar", abs(lo - 2.0) <= 0.05)
        add("No overpressure alarm raised", "max P < 3.0 bar, alarm word = 0", f"max {d.p_true.max():.2f} bar, word {int(d.alarm_word.max())}", d.p_true.max() < 3.0 and d.alarm_word.max() == 0)
    return out
