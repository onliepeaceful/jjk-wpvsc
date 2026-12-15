"""Shared constants and helpers for the JJK-WPVSC data/HMI layer (SIMULATED data)."""
import sqlite3, hashlib

DB = "jjk_hmi.db"
STATES = ["STOPPED", "READY", "STARTING", "RUN_MAN", "RUN_AUTO", "STOPPING", "FAULT"]
ALARMS = {  # bit: (code, description, severity)
    0: ("A01", "Pressure sensor fault / implausible", "High"),
    1: ("A02", "High discharge pressure", "Critical"),
    2: ("A03", "Low pressure at maximum speed", "High"),
    3: ("A04", "Dry-run / low suction", "Critical"),
    4: ("A05", "Drive trip / overload", "Critical"),
    5: ("A06", "Communications loss", "High"),
    6: ("A07", "Emergency stop", "Critical"),
}
ROLES = ["Viewer", "Operator", "Engineer", "Administrator"]   # ascending authority
TC_TITLES = {
    1: "TC-01 Pre-start permissives", 2: "TC-02 Manual speed command",
    3: "TC-03 Auto setpoint tracking", 4: "TC-04 Setpoint step / load disturbance",
    5: "TC-05a High process limit", 51: "TC-05b Low process limit (burst)",
    52: "TC-05c Dry-run / low suction", 6: "TC-06 Sensor fault",
    7: "TC-07 Drive trip", 8: "TC-08 Communications loss",
    9: "TC-09 Emergency stop", 10: "TC-10 Controller restart",
    11: "TC-11 Minimum run time", 12: "TC-12 Auto/Manual transfer",
    13: "TC-13 Motor overload (current)", 14: "TC-14 Setpoint limits"}

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def hash_token(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()
