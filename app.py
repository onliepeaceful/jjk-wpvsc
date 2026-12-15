"""JJK-WPVSC HMI / records API (SIMULATED data). Run:  uvicorn app:app --port 8000"""
import json
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from common import *
import report

app = FastAPI(title="JJK-WPVSC HMI (SIMULATED DATA)")

def user(x_api_key: str = Header(default="")):
    c = conn(); r = c.execute("SELECT name, role FROM users WHERE token_hash=?", (hash_token(x_api_key),)).fetchone(); c.close()
    if not r: raise HTTPException(401, "invalid or missing access key")
    return dict(r)

def need(role):
    def dep(u=Depends(user)):
        if ROLES.index(u["role"]) < ROLES.index(role): raise HTTPException(403, f"{role} role required")
        return u
    return dep

def audit(c, actor, action, entity, detail=""):
    c.execute("INSERT INTO audit_log(actor,action,entity,detail) VALUES(?,?,?,?)", (actor, action, entity, detail))

@app.get("/")
def index(): return FileResponse("static/index.html")

@app.get("/api/me")
def me(u=Depends(user)): return u

@app.get("/api/tests")
def tests(u=Depends(user)):
    c = conn()
    rows = c.execute("SELECT tc, title, SUM(passed) p, COUNT(*) n FROM test_results GROUP BY tc ORDER BY tc").fetchall()
    return {"source": "SIMULATION", "tests": [dict(r) for r in rows]}

@app.get("/api/tc/{tc}/samples")
def samples(tc: int, u=Depends(user)):
    c = conn(); rows = c.execute("SELECT * FROM samples WHERE tc=? ORDER BY t", (tc,)).fetchall()
    if not rows: raise HTTPException(404, "unknown test case")
    out = {k: [r[k] for r in rows] for k in rows[0].keys()}
    out["source"] = "SIMULATION"; return out

@app.get("/api/tc/{tc}/events")
def events(tc: int, u=Depends(user)):
    return [dict(r) for r in conn().execute("SELECT t, kind, code, detail FROM events WHERE tc=? ORDER BY t, id", (tc,))]

@app.get("/api/tc/{tc}/alarms")
def alarms(tc: int, u=Depends(user)):
    return [dict(r) for r in conn().execute("SELECT * FROM alarms WHERE tc=? ORDER BY t_on", (tc,))]

@app.get("/api/tc/{tc}/checks")
def checks(tc: int, u=Depends(user)):
    return [dict(r) for r in conn().execute("SELECT check_name, expected, actual, passed FROM test_results WHERE tc=?", (tc,))]

FLOW = ["Active", "Acknowledged", "Under Investigation", "Resolved", "Closed"]
class Transition(BaseModel):
    to: str
    note: str = ""

@app.post("/api/alarms/{aid}/transition")
def transition(aid: int, body: Transition, u=Depends(user)):
    c = conn(); a = c.execute("SELECT * FROM alarms WHERE id=?", (aid,)).fetchone()
    if not a: raise HTTPException(404, "unknown alarm")
    if body.to not in FLOW or FLOW.index(body.to) != FLOW.index(a["status"]) + 1:
        raise HTTPException(409, f"allowed next status: {FLOW[min(FLOW.index(a['status']) + 1, 4)]}")
    min_role = "Operator" if body.to == "Acknowledged" else "Engineer"
    if ROLES.index(u["role"]) < ROLES.index(min_role): raise HTTPException(403, f"{min_role} role required")
    if body.to in ("Resolved", "Closed") and not body.note.strip(): raise HTTPException(422, "outcome note required")
    if body.to == "Acknowledged":
        c.execute("UPDATE alarms SET status=?, ack_by=?, ack_ts=CURRENT_TIMESTAMP WHERE id=?", (body.to, u["name"], aid))
    else:
        c.execute("UPDATE alarms SET status=?, outcome=COALESCE(NULLIF(?, ''), outcome) WHERE id=?", (body.to, body.note, aid))
    audit(c, u["name"], "alarm_transition", f"alarm:{aid}", f"{a['status']} -> {body.to}; {body.note}")
    c.commit(); return {"id": aid, "status": body.to}

@app.get("/api/config")
def config(u=Depends(need("Engineer"))):
    return {r["key"]: json.loads(r["value"]) for r in conn().execute("SELECT key, value FROM config")}

@app.get("/api/audit")
def audit_log(u=Depends(need("Engineer"))):
    return [dict(r) for r in conn().execute("SELECT ts, actor, action, entity, detail FROM audit_log ORDER BY id DESC LIMIT 100")]

@app.get("/api/reports/{name}")
def reports(name: str, u=Depends(user)):
    if name not in report.REPORTS: raise HTTPException(404, "unknown report")
    return {"name": name, "markdown": report.REPORTS[name]()}
