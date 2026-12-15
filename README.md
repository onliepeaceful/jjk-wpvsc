# JJK-WPVSC data / HMI layer (SIMULATED DATA)

Run these from this folder. The simulation results live in `../results`.

1. `pip install -r requirements.txt`
2. `python ingest.py ../results`   builds jjk_hmi.db, prints the checks passed, writes tokens.txt (access keys, keep private)
3. `python report.py`              writes reports/*.md
4. `python test_roles.py`          25 role-based access checks on a temporary copy of the database; writes role_test_results.md and .csv
5. `python -m uvicorn app:app --port 8000` then open http://127.0.0.1:8000

Roles: Viewer (read-only), Operator (acknowledge alarms), Engineer (investigate, resolve, close with an outcome note;
configuration and audit views), Administrator (all of the above).

Re-running ingest.py rebuilds samples, events, alarms (acknowledgements reset), trips and test results. Users, keys and
the audit log are kept. Every number comes from a simplified simulation.
