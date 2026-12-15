# JJK Water Pump Variable Speed Controller (JJK-WPVSC)

Variable-speed pump controller MVP for the JJKhozatech / JJK-TEF new-recruit practical assessment
(document ID JJK-TEF-PE-MVP-WPVSC-001). Author: Peace.

> **Simulation only.** Everything here runs on a simplified Simulink model of a drive, motor, pump and
> pressure vessel. No hardware was built or tested, all ratings and settings are provisional demonstration
> values, nothing is certified, and no FAT or SAT approvals exist. Simulated results are not proof of
> physical performance.

## What it does

A PI controller holds discharge pressure at an operator setpoint (2.0 to 2.8 bar) by adjusting the drive
frequency (30 to 50 Hz) while downstream demand changes. A state machine provides Stopped, Ready, Starting,
Running (Manual or Auto), Stopping and Fault states, with seven latched alarms and interlocks. A Python layer
stores the test evidence, checks it automatically and serves an operator dashboard with role-based access.

## Results at a glance

| Item | Result |
|---|---|
| Simulation test cases | 16 runs (TC-01 to TC-14, with TC-05 in three variants) |
| Automatic checks | 54 of 54 passed |
| Role-based access checks | 25 of 25 passed |
| Auto tracking at 2.5 bar | steady-state error 0.000 bar |
| Start-up overshoot | 0.31 bar (12.3 %), settles within +/-0.05 bar in 16 s |
| Recovery after setpoint step / load increase / load decrease | 3.2 s / 5.6 s / 9.6 s |

Start with `docs/JJK-WPVSC_Project_Summary.docx`. Details and evidence are in the dossier (`docs/`).

## Repository layout

```
simulink/   MATLAB and Simulink: controller, simulated plant, test scenarios, model builder, test runner, panel launcher
hmi/        Python layer: ingest, automatic checks, FastAPI server, dashboard, reports, role-access test
results/    Simulation output (CSV and PNG per test case), copied from MATLAB Online
docs/       Engineering dossier Parts A to C (Word) and evidence screenshots
scripts/    init_repo.ps1 and init_repo.sh: create the Git history in logical commits
```

## Requirements

- MATLAB and Simulink R2026b with Stateflow (used to load code into MATLAB Function blocks). Developed on MATLAB Online.
- Python 3.10 or newer. Packages: fastapi, uvicorn, pandas, numpy (`hmi/requirements.txt`).

## Quick start

### 1. Simulink model and tests (MATLAB Online)

1. Upload the six files in `simulink/` to one MATLAB Online folder.
2. Run `jjk_build_model`. It builds `jjk_wpvsc.slx`, including the operator panel, and lists any dashboard control that needs binding by hand.
3. Run `jjk_run_tests`. It runs all 16 cases and writes a `results` folder (CSV and PNG per case).
4. Optional operator panel: run `jjk_open_panel` (real-time, interactive). Wait about 6 s, press START, change the setpoint, valve and fault switches. Run `jjk_run_tests` afterwards to switch real-time pacing off again.
5. Zip the `results` folder, download it, and copy its files into this repository's `results/` folder.

### 2. Python layer (your computer)

```
cd hmi
pip install -r requirements.txt
python ingest.py ../results     # builds jjk_hmi.db, runs 54 checks, writes tokens.txt (access keys, keep private)
python report.py                # writes reports/*.md
python test_roles.py            # 25 role-based access checks, writes role_test_results.md and .csv
python -m uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000 and sign in with a key from `tokens.txt` (the Engineer key sees everything).
The dashboard loads Chart.js from a CDN, so it needs internet access.

## Test cases

| Test | Purpose |
|---|---|
| TC-01 | Pre-start permissives |
| TC-02 | Manual speed command, bounds and ramp |
| TC-03 | Auto setpoint tracking |
| TC-04 | Setpoint step and load disturbances |
| TC-05a / 05b / 05c | High pressure, low pressure at maximum speed, dry-run |
| TC-06 | Sensor fault |
| TC-07 | Drive trip, reset, return to service |
| TC-08 | Communications loss |
| TC-09 | Emergency stop, no restart on reset |
| TC-10 | Controller restart with start held |
| TC-11 | Minimum run time |
| TC-12 | Auto and Manual transfer |
| TC-13 | Motor overload by current |
| TC-14 | Setpoint limits |

## Design summary (provisional)

- Duty 12 m3/h at 30 m, 400 V 3-phase 50 Hz, 2.2 kW 4-pole induction motor, 4.5 A.
- Sensor: 4-20 mA, 0-6 bar. Valid window 3.8 to 20.5 mA.
- PI: Kp 10 Hz/bar, Ti 3 s, scan 0.1 s. Output clamped to 30-50 Hz. Drive ramp 5 Hz/s.
- Alarms: A01 sensor, A02 high pressure, A03 low pressure at maximum speed, A04 dry-run, A05 drive trip or overload, A06 communications loss, A07 emergency stop. Faults latch until the cause clears and an authorised reset is given. Reset never restarts the pump.

## Known limitations

- The plant is simplified: slip neglected, no cavitation, assumed efficiencies, motor current is an empirical estimate.
- The Modbus register map is generic and specified only. In the simulation, drive commands are passed as signals.
- The hardwired E-stop path is modelled, not built.
- Anti-cycling times are scaled down for simulation (6 s restart delay, 3 s minimum run).
- Auto to Manual transfer steps the frequency command by 4 Hz (the drive ramp limits the motor response).
- Thermal derating, protection coordination and cable sizing are not calculated.
- The HMI uses static access keys over localhost HTTP. Do not expose it to a network.

See the dossier, Part A section 6 and Part C section 3, for the full list and defect register.

## Documentation

| File | Content |
|---|---|
| `docs/JJK-WPVSC_Project_Summary.docx` | Start here: objective, decisions, results, limitations, demo steps and a map of every deliverable |
| `docs/JJK-WPVSC_Dossier_Part_A_...docx` | Requirements, design basis, risk assessment, traceability matrix |
| `docs/JJK-WPVSC_Dossier_Part_B_...docx` | Functional design, I/O list, control design, interfaces, motor and drive schedule, power electronics, drawings |
| `docs/JJK-WPVSC_Dossier_Part_C_...docx` | Verification plan, FAT record, defects, inspection and site templates, O&M, cybersecurity, role-access test |
| `docs/evidence/` | Screenshots and role-access test output |

## Safety

This is a laboratory and simulation demonstrator. Before any physical use, a competent person must review and
sign the risk assessment. Never bypass drive overload, earth-fault, thermal or emergency-stop protections.
Follow isolation and lockout, verify dead, and wait the manufacturer's DC-link discharge time.

## Licence

Not yet chosen. Add a LICENSE file before publishing.
