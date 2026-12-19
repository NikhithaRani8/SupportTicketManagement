"""Fills scenario_verification.csv from the real screenshots and the real log."""
import csv
import glob
import os

BASE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.join(BASE, "..")
LOG = [l.rstrip("\n") for l in open(os.path.join(SUB, "Logs", "application.log"), encoding="utf-8")]

RULES = {
    "P01": "New user registered: user_id=3", 
    "P02": "User logged in successfully",
    "P03": "User dashboard viewed", "P04": "Ticket created successfully",
    "P05": "Tickets retrieved: user_id", "P06": "Tickets retrieved: ticket_id",
    "P07": "Ticket updated successfully", "P08": "Ticket updated successfully",
    "P09": "Ticket deleted", "P10": "User logged out",
    "P11": "role=admin", "P12": "Administrator viewed dashboard",
    "P13": "Administrator viewed all users", "P14": "Administrator viewed all tickets",
    "P15": "Administrator updated ticket", "P16": "Administrator updated ticket",
    "P17": "Ticket deleted",
    "N01": "Invalid request data: POST /register", "N02": "Email already registered",
    "N03": "Invalid request data: POST /register", "N04": "Invalid login credentials",
    "N05": "Invalid login credentials", "N06": "User attempted restricted access: GET /dashboard",
    "N07": "Normal user attempted administrator operation: GET /admin/dashboard",
    "N08": "Forbidden access attempt: GET /tickets/",
    "N09": "Invalid request data: POST /tickets", "N10": "Invalid request data: POST /tickets",
    "N11": "Invalid request data: POST /tickets", "N12": "Ticket not found: GET /tickets/",
    "N13": "Ticket not found: PUT /tickets/", "N14": "Ticket not found: DELETE /tickets/",
    "N15": "Invalid request data: POST /tickets",
    "N16": "User attempted restricted access: GET /tickets",
    "N17": "Normal user attempted administrator operation: PATCH /admin/tickets",
    "N18": "New user registered: user_id=2",
    "E01": "Database operation failed: POST /tickets", "E02": "Database operation failed: GET /tickets",
    "E03": "Unexpected application exception: PATCH /tickets",
    "E04": "Unexpected application exception: DELETE /tickets",
    "E06": "Database operation failed: POST /register",
}

path = os.path.join(SUB, "scenario_verification.csv")
rows = list(csv.reader(open(path, newline="")))
out = [rows[0]]
for sid, _, shot, _, _ in rows[1:]:
    found = glob.glob(os.path.join(SUB, "Swagger_Screenshots", "*", sid + "_*"))
    executed = "Yes" if found else "No"
    shot = os.path.basename(found[0]) if found else shot
    if sid == "E05":
        out.append([sid, executed, shot, "Yes (Pytest caplog assertion)", "see Pytest_Results"])
        continue
    line = next((l for l in LOG if RULES[sid] in l), None)
    out.append([sid, executed, shot, "Yes" if line else "No", line[:19] if line else ""])
    if executed == "No" or not line:
        print("CHECK", sid, "screenshot:", executed, "| log entry:", "found" if line else "MISSING")
csv.writer(open(path, "w", newline="")).writerows(out)
print("Sheet updated:", path)