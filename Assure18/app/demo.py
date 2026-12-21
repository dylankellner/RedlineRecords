"""Invented demonstration data for the no-sign-in demo. Every name, finding and file here is made up.

The department demo also receives a request pack from an invented external auditor, so its "Auditor requests"
page has something in it. The auditor demo has requests at every stage of review.
"""
import json
import secrets
import tempfile
from datetime import date, timedelta
from pathlib import Path

import samples

DEPARTMENT = "Department of Example Services"
FIRM = "Example Assurance"
PEOPLE = {"Governance": "Priya Shah", "Risk": "Tom Nguyen", "Cyber security": "Jordan Lee", "ICT operations": "Morgan Hart",
          "Identity and access": "Chris Wong", "People and culture": "Dana Brooks", "Procurement": "Lee Martin",
          "Facilities": "Pat Kelly", "Information management": "Robin Ellis", "Projects and development": "Alex Reid"}
NAMES = {"department": "Jamie Taylor", "external": "Sam Rivers"}


def passphrase():
    """An engagement passphrase in the same form the app creates: 24 characters from an unambiguous alphabet."""
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    chars = "".join(secrets.choice(letters) for _ in range(24))
    return "-".join(chars[i:i + 4] for i in range(0, 24, 4))


def day(offset):
    return (date.today() + timedelta(days=offset)).isoformat()


LEADS = (("cio", "Morgan Hale", "Priya Shah"), ("ism", "Jamie Taylor", "Chris Okafor"), ("risk", "Dana Whitfield", "Lee Tran"),
         ("infra", "Alex Nguyen", "Sam Patel"), ("network", "Riley Brooks", "Alex Nguyen"), ("desktop", "Jordan Lee", "Kai Morgan"),
         ("iam", "Taylor Reid", "Jordan Lee"), ("secops", "Casey Moore", "Robin Ellis"), ("itsm", "Pat Gordon", "Ash Kumar"),
         ("dev", "Quinn Harper", "Drew Collins"), ("info", "Jesse Park", "Avery Stone"), ("hr", "Morgan Ellis", "Sky Bennett"),
         ("facilities", "Lou Fraser", "Max Carter"), ("bcm", "Rowan Hughes", "Dana Whitfield"), ("procurement", "Charlie Webb", "Frankie Doyle"),
         ("gov", "Harper Quinn", "Bailey Ross"), ("comms", "Emerson Clarke", "Remy Walsh"), ("audit", "Sidney Grant", "Logan Price"),
         ("finance", "Hayden Cole", "Reese Martin"))

def put(con, key, value):
    con.execute("INSERT OR REPLACE INTO record VALUES (?, ?)", (key, json.dumps(value)))


def example(item, docs):
    """The example submission for an evidence item: a realistic invented document where there is one, else a short PDF."""
    if item["id"] in docs:
        return docs[item["id"]]
    title = "".join(ch for ch in item["title"] if ch.isalnum() or ch in " -,()")[:80].strip()
    return f"{title}.pdf", samples.generic(item), "4"


def seed_department(con, store_file, library):
    put(con, "setting:role", {"value": "department"})
    put(con, "setting:welcomed", {"value": True})
    put(con, "setting:org", {"name": DEPARTMENT, "size": "Large >1000, <=5000", "classification": "OFFICIAL", "auditType": "external",
                             "auditDate": day(62), "auditor": "Sam Rivers", "auditorRole": f"Lead auditor, {FIRM}", "welcomed": True})
    put(con, "setting:e8target", {"value": "2"})
    # The audit period is last financial year; last year's results let the board report compare years.
    fy = date.today().year - (1 if date.today().month < 7 else 0)
    org = json.loads(con.execute("SELECT value FROM record WHERE key='setting:org'").fetchone()[0])
    put(con, "setting:org", {**org, "periodStart": f"{fy - 1}-07-01", "periodEnd": f"{fy}-06-30", "preparerRole": "Information Security Manager"})
    put(con, "setting:leads", {role: {"lead": lead, "email": f"{lead.lower().replace(' ', '.')}@example.org",
                                      "backup": backup, "backupEmail": f"{backup.lower().replace(' ', '.')}@example.org"}
                               for role, lead, backup in LEADS})
    put(con, "setting:lastyear", {"label": f"{fy - 2}-{str(fy - 1)[2:]}", "source": "saved at the end of the review", "savedOn": f"{fy - 1}-08-20",
                                  "evidencePct": 71, "openFindings": 9, "overdueFindings": 1, "atTarget": 3, "e8Total": 8, "e8Target": 2, "qgeaPct": 88,
                                  "raised": {"majNC": 2, "minNC": 5, "AOC": 2, "OFI": 3},
                                  "e8": {"Patch applications": 2, "Patch operating systems": 1, "Multi-factor authentication": 2,
                                         "Restrict administrative privileges": 1, "Application control": 0, "Restrict Microsoft Office macros": 2,
                                         "User application hardening": 1, "Regular backups": 2}})
    docs = samples.documents()
    for n, item in enumerate(library("evidence")["items"]):
        status = "Not requested" if n % 7 == 0 else "Requested" if n % 5 == 0 else "Received" if n % 3 == 0 else "Accepted"
        # Half the items name a contact; the rest fall back to the evidence leads in Settings.
        value = {"status": status, "contact": PEOPLE.get(item["area"], "") if n % 2 else "", "due": day(-3 if n % 4 == 0 else 14 + n % 20)}
        if status == "Accepted":
            value.update(acceptedBy=NAMES["department"], acceptedOn=day(-(n % 9)), checks={"final": True, "current": True, "operating": n % 2 == 0})
        put(con, "req:" + item["id"], value)
        if status in ("Accepted", "Received") or item["id"] in docs:
            name, content, kind = example(item, docs)
            store_file(con, item["id"], name, "OFFICIAL", content, evidence_type=kind, dated=day(-30 - n * 9 % 300), source="Demo")
            if status not in ("Accepted", "Received"):
                put(con, "req:" + item["id"], {**value, "status": "Received"})
    findings = [
        ("majNC", "previous", "A.8.8", "2025-01", "Critical patches for internet-facing services were not applied within the timeframe in the patching standard.", "In progress", 21, "Morgan Hart"),
        ("minNC", "previous", "9.3", "2025-02", "Management review minutes did not record decisions on opportunities for improvement.", "Ready to close", 10, "Priya Shah"),
        ("minNC", "previous", "A.5.18", "2025-03", "Access reviews for two business systems were not completed in the review period.", "Open", -12, "Chris Wong"),
        ("AOC", "previous", "A.6.3", "2025-04", "Security awareness completion was 81% against a 95% target.", "In progress", 30, "Dana Brooks"),
        ("OFI", "previous", "A.5.7", "2025-05", "Threat intelligence could be shared more consistently with system owners.", "Closed", -40, "Jordan Lee"),
        ("minNC", "current", "A.5.18", "2026-01", "Quarterly access reviews for the finance system were not evidenced for Q3.", "Open", 45, "Chris Wong"),
        ("OFI", "current", "6.1.2", "2026-02", "Risk criteria could include climate-related impacts, per ISO/IEC 27001 Amendment 1.", "Open", 60, "Tom Nguyen"),
    ]
    for rating, source, control, issue, description, status, due, officer in findings:
        worked = status != "Open"
        put(con, "finding:" + issue.replace("-", ""), {
            "rating": rating, "source": source, "control": control, "issue": issue, "description": description, "status": status,
            "due": day(due), "officer": officer,
            "rootCause": "Review tasks were not assigned to a named owner after the 2025 restructure." if worked else "",
            "action": "Assign each review to the system owner, schedule it quarterly and report completion to the ISMS committee." if worked else "",
            "closure": "Process updated and checked at the November committee meeting." if status in ("Closed", "Ready to close") else "",
            "verifiedBy": NAMES["department"] if status == "Closed" else "", "verifiedOn": day(-35) if status == "Closed" else ""})
    for c in library("essential-eight")["criteria"]:
        level = int(c["maturityLevel"].replace("Level ", ""))
        if level > 2:
            continue
        weak = c["strategy"] in ("Application control", "Restrict administrative privileges")
        outcome = "Ineffective" if weak and level == 2 and int(c["id"].split("-")[1]) % 3 == 0 else "Effective"
        put(con, "rate:" + c["id"], {"outcome": outcome, "quality": "Good evidence" if level == 1 else "Fair evidence", "officer": "Manager, ICT Operations"})
    for n, q in enumerate(library("qgea-frameworks")["criteria"]):
        if n % 4 != 3:
            put(con, "qgea:" + q["id"], {"answer": q["options"][min(len(q["options"]) - 1, 2 + n % 2)]["text"]})


AUDIT_PICKS = ["policy", "soa", "riskreg", "minutes", "accessreview", "patching", "mfa", "backup", "incidentplan", "training", "suppliers", "mgmtreview"]


def seed_auditor(con, store_file, library, engagement_id, with_files=True):
    put(con, "setting:role", {"value": "external"})
    put(con, "setting:welcomed", {"value": True})
    put(con, "aud:engagement", {"id": engagement_id, "client": DEPARTMENT, "auditType": "external", "auditor": NAMES["external"], "firm": FIRM,
                                "periodStart": f"{date.today().year if date.today().month >= 7 else date.today().year - 1}-07-01",
                                "periodEnd": f"{date.today().year + 1 if date.today().month >= 7 else date.today().year}-06-30",
                                "classification": "OFFICIAL", "contact": "audit@example.com"})
    items = {i["id"]: i for i in library("evidence")["items"]}
    docs = samples.documents() if with_files else {}
    for n, evidence_id in enumerate(AUDIT_PICKS):
        item, key = items[evidence_id], f"aud:req:r{n}"
        status = "Closed" if n < 3 else "Received" if n < 7 else "Returned" if n < 9 else "Sent"
        value = {"ref": f"RFI-{n + 1:03d}", "title": item["title"], "detail": f"What good looks like: {item['good']}", "evidenceId": evidence_id,
                 "area": item["area"], "clauses": [], "due": day(-4 + n if n < 9 else 9), "priority": "High" if n % 4 == 0 else "Normal",
                 "status": status, "round": 2 if n == 7 else 1}
        if status != "Sent":
            value["deptNote"] = ("Attached are the Q1 and Q2 access review records. The Q3 review is scheduled for next week."
                                 if n == 4 else "Current approved version attached.")
        if status == "Closed":
            value.update(verdict="Meets", reviewedOn=day(-2), feedbackSent=True)
        if status == "Returned":
            value.update(verdict="Does not meet", reason="Out of date", comment="The plan was last reviewed in 2023.",
                         needed="The current plan with its approval record.", feedbackSent=True)
        put(con, key, value)
        if with_files and status != "Sent":
            name, content, kind = example(item, docs)
            store_file(con, key, name, "OFFICIAL", content, evidence_type=kind,
                       dated=day(-60) if n == 4 else day(-400 + n * 40), source="Response pack")
    put(con, "aud:packphrase", {"phrase": passphrase()})
    put(con, "aud:finding:f1", {"rating": "minNC", "source": "current", "control": "A.5.18", "issue": f"{date.today().year}-01", "request": "RFI-005",
                                "status": "Open", "description": "Quarterly access reviews for the finance system were not evidenced for Q3, as required by the access control procedure.",
                                "action": "Complete the Q3 review and add completion reporting to the ISMS committee agenda."})
    put(con, "aud:finding:f2", {"rating": "OFI", "source": "current", "control": "6.1.2", "issue": f"{date.today().year}-02", "status": "Open",
                                "description": "Risk criteria do not yet consider climate-related impacts, which ISO/IEC 27001 Amendment 1 now asks about."})


def requests_for_department(workspace_class, exchange, library, engagement_id):
    """A request pack from the invented auditor, built in a scratch workspace that is deleted straight away."""
    with tempfile.TemporaryDirectory(prefix="assure18-demo-", ignore_cleanup_errors=True) as folder:
        scratch = workspace_class(Path(folder))
        con = scratch.db()
        try:
            seed_auditor(con, scratch.store_file, library, engagement_id, with_files=False)
            return exchange.build_requests(con)
        finally:
            con.close()
