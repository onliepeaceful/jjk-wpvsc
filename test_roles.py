"""Role-based access checks (REQ-20). Records evidence to role_test_results.csv and .md.
Runs against a TEMPORARY COPY of jjk_hmi.db with its own test users, so your real
alarms, users and audit log are not touched.   Usage:  python test_roles.py"""
import csv, datetime, os, platform, secrets, shutil, sqlite3, sys, tempfile
import common

SRC = common.DB
if not os.path.exists(SRC): sys.exit("jjk_hmi.db not found - run ingest.py first")
tmp = os.path.join(tempfile.mkdtemp(), "roles_test.db"); shutil.copy(SRC, tmp)
common.DB = tmp                                   # app.py opens the database through common.conn()

c = sqlite3.connect(tmp); keys = {}
c.execute("DELETE FROM users"); c.execute("DELETE FROM audit_log")
for role in common.ROLES:
    keys[role] = secrets.token_urlsafe(16)
    c.execute("INSERT INTO users(name,role,token_hash) VALUES(?,?,?)", (role.lower(), role, common.hash_token(keys[role])))
c.commit()
alarms = [r[0] for r in c.execute("SELECT id FROM alarms WHERE tc=9 ORDER BY t_on")]
if not alarms: sys.exit("no alarms found for TC-09 - run ingest.py with all results first")
aid = alarms[0]; c.close()

import fastapi, app
from fastapi.testclient import TestClient
cl = TestClient(app.app)
H = lambda r: {"X-API-Key": keys[r]} if r else {}
rows = []
def t(role, desc, method, url, expected, **kw):
    r = cl.request(method, url, headers=H(role) if role != "bad key" else {"X-API-Key": "wrong"}, **kw)
    rows.append((len(rows) + 1, role or "no key", desc, f"{method} {url}", expected, r.status_code, expected == r.status_code))
    return r
step = lambda to, note="": {"json": {"to": to, "note": note}}
A = f"/api/alarms/{aid}/transition"

t(None, "Access without a key is refused", "GET", "/api/tests", 401)
t("bad key", "Access with a wrong key is refused", "GET", "/api/tests", 401)
t("Viewer", "Viewer can read tests", "GET", "/api/tests", 200)
t("Viewer", "Viewer can read samples", "GET", "/api/tc/3/samples", 200)
t("Viewer", "Viewer can read reports", "GET", "/api/reports/operating", 200)
t("Viewer", "Viewer cannot read configuration", "GET", "/api/config", 403)
t("Viewer", "Viewer cannot read audit log", "GET", "/api/audit", 403)
t("Viewer", "Viewer cannot acknowledge an alarm", "POST", A, 403, **step("Acknowledged"))
t("Operator", "Operator cannot read configuration", "GET", "/api/config", 403)
t("Operator", "Operator cannot read audit log", "GET", "/api/audit", 403)
t("Operator", "Operator can acknowledge an alarm", "POST", A, 200, **step("Acknowledged"))
t("Operator", "Operator cannot start an investigation", "POST", A, 403, **step("Under Investigation"))
t("Engineer", "Engineer cannot skip a workflow step", "POST", A, 409, **step("Resolved", "x"))
t("Engineer", "Engineer can start an investigation", "POST", A, 200, **step("Under Investigation"))
t("Engineer", "Resolve without an outcome note is refused", "POST", A, 422, **step("Resolved"))
t("Engineer", "Engineer can resolve with an outcome note", "POST", A, 200, **step("Resolved", "E-stop released and inspected"))
t("Engineer", "Engineer can close the alarm", "POST", A, 200, **step("Closed", "No further action"))
t("Engineer", "Engineer can read configuration", "GET", "/api/config", 200)
t("Engineer", "Engineer can read audit log", "GET", "/api/audit", 200)
t("Administrator", "Administrator can read configuration", "GET", "/api/config", 200)
t("Administrator", "Administrator can read audit log", "GET", "/api/audit", 200)
t("Viewer", "Unknown alarm returns not found", "POST", "/api/alarms/999999/transition", 404, **step("Acknowledged"))
t("Viewer", "Unknown report returns not found", "GET", "/api/reports/nonexistent", 404)
t("Viewer", "Unknown test case returns not found", "GET", "/api/tc/999/samples", 404)

n_audit = len(cl.get("/api/audit", headers=H("Engineer")).json())
rows.append((len(rows) + 1, "Engineer", "Audit log recorded the four workflow steps", "GET /api/audit", ">= 4 entries", n_audit, n_audit >= 4))

stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
with open("role_test_results.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["no", "role", "check", "request", "expected", "actual", "result"])
    for r in rows: w.writerow(list(r[:6]) + ["PASS" if r[6] else "FAIL"])
passed = sum(r[6] for r in rows)
with open("role_test_results.md", "w") as f:
    f.write(f"# Role-based access test (REQ-20)\n\nRun {stamp}. Python {platform.python_version()}, FastAPI {fastapi.__version__}. "
            f"Temporary copy of the database with test users. Result: **{passed} of {len(rows)} checks passed**.\n\n"
            "| No | Role | Check | Request | Expected | Actual | Result |\n|---|---|---|---|---|---|---|\n")
    for r in rows: f.write(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {'PASS' if r[6] else 'FAIL'} |\n")
print(f"{passed}/{len(rows)} role checks passed - evidence written to role_test_results.csv and role_test_results.md")
for r in rows:
    if not r[6]: print("FAIL:", r[2], "expected", r[4], "got", r[5])
sys.exit(0 if passed == len(rows) else 1)
