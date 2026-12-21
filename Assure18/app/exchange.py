"""Packs that carry requests, responses and feedback between an auditor and a department.

Each side runs Assure18 on its own computer, so nothing is sent over a network. Packs are files the
people involved pass on through a channel their organisations approve:

  1. Request pack (auditor -> department, JSON): what the auditor wants and by when.
  2. Response pack (department -> auditor, ZIP): a manifest plus the files provided.
  3. Feedback pack (auditor -> department, JSON): a verdict on each item, with reasons.

Every pack names the engagement it belongs to, so a pack from another audit is refused. Files in a response
pack are checked against the SHA-256 fingerprint recorded in its manifest.
"""
import hashlib
import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone

VERSION = 1
VERDICTS = ("Meets", "Partly meets", "Does not meet")
PRIORITIES = ("High", "Normal", "Low")
CLASSIFICATIONS = ("OFFICIAL", "SENSITIVE", "PROTECTED")
MAX_FILE = 100 * 1024 * 1024
MAX_TOTAL = 500 * 1024 * 1024
ID = re.compile(r"^[a-z0-9-]{1,40}$")


class PackError(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def text(value, limit=2000):
    """Plain text only: drops control characters other than line breaks and tabs, and caps the length."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value or ""))[:limit].strip()


def date(value):
    value = str(value or "")
    return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else ""


def ident(value):
    value = str(value or "")
    if not ID.match(value):
        raise PackError("The pack contains an invalid identifier")
    return value


def read_capped(archive, info, limit):
    """A member's contents, refusing to unpack more than limit bytes whatever size its header claims,
    so a crafted zip can't expand into gigabytes of memory."""
    out = bytearray()
    try:
        with archive.open(info) as member:
            while chunk := member.read(1024 * 1024):
                out += chunk
                if len(out) > limit:
                    raise PackError("A file in the pack is larger than it says it is, so the pack was refused")
    except (zipfile.BadZipFile, EOFError, OSError, ValueError) as error:
        if isinstance(error, PackError):
            raise
        raise PackError("A file in the pack is damaged or has been altered, so the pack was refused")
    return bytes(out)


def records(con, prefix):
    return {r["key"]: json.loads(r["value"]) for r in
            con.execute("SELECT key, value FROM record WHERE key LIKE ?", (prefix + "%",))}


def put(con, key, value):
    con.execute("INSERT OR REPLACE INTO record VALUES (?, ?)", (key, json.dumps(value)))


def read_json(body, expected):
    try:
        pack = json.loads(body)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise PackError("This file is not an Assure18 pack")
    if not isinstance(pack, dict) or pack.get("format") != expected:
        names = {"assure18-requests": "request pack", "assure18-feedback": "feedback pack"}
        raise PackError(f"This file is not a {names.get(expected, 'pack')}")
    if pack.get("version") != VERSION:
        raise PackError("This pack was made by a different version of Assure18")
    # The shape is checked here, so a hand-made pack gets a clear refusal rather than an error part-way through.
    for field, kind in (("engagement", dict), ("requests", list), ("items", list)):
        if field in pack and not isinstance(pack[field], kind):
            raise PackError("This pack is not laid out as expected")
    if not all(isinstance(i, dict) for i in pack.get("requests", []) + pack.get("items", [])):
        raise PackError("This pack is not laid out as expected")
    return pack


# ------------------------------------------------------------------ auditor side

def build_requests(con):
    engagement = records(con, "aud:engagement").get("aud:engagement")
    if not engagement or not engagement.get("id"):
        raise PackError("Set up the engagement first")
    chosen = [(k, v) for k, v in records(con, "aud:req:").items() if v.get("status") != "Withdrawn"]
    if not chosen:
        raise PackError("There are no requests to send")
    pack = {"format": "assure18-requests", "version": VERSION, "sentOn": now(),
            "engagement": {k: engagement.get(k, "") for k in
                           ("id", "client", "auditType", "auditor", "firm", "periodStart", "periodEnd", "contact")},
            "requests": []}
    for key, r in sorted(chosen, key=lambda kv: kv[1].get("ref", "")):
        pack["requests"].append({k: r.get(k) for k in
                                 ("ref", "title", "detail", "evidenceId", "area", "clauses", "due", "priority")}
                                | {"id": key.split(":", 2)[2]})
        if r.get("status") in (None, "", "Draft"):
            put(con, key, {**r, "status": "Sent", "sentOn": now()})
    return json.dumps(pack, indent=1).encode()


def import_response(con, body, store_file):
    engagement = records(con, "aud:engagement").get("aud:engagement") or {}
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
        manifest = json.loads(read_capped(archive, archive.getinfo("manifest.json"), 16 * 1024 * 1024))
    except (zipfile.BadZipFile, KeyError, ValueError, RecursionError):
        raise PackError("This file is not a response pack")
    if not isinstance(manifest, dict) or not isinstance(manifest.get("responses", []), list):
        raise PackError("This file is not a response pack")
    if manifest.get("format") != "assure18-response" or manifest.get("version") != VERSION:
        raise PackError("This file is not a response pack from this version of Assure18")
    if manifest.get("engagementId") != engagement.get("id"):
        raise PackError("This response pack belongs to a different engagement")
    total = sum(i.file_size for i in archive.infolist())
    if total > MAX_TOTAL:
        raise PackError("The response pack is larger than 500 MB once unpacked")
    known = records(con, "aud:req:")
    updated, added, problems = 0, 0, []
    for response in manifest.get("responses", []):
        if not isinstance(response, dict) or not isinstance(response.get("files", []), list):
            raise PackError("This response pack is not laid out as expected")
        key = "aud:req:" + ident(response.get("requestId"))
        if key not in known:
            problems.append(f"A response for an unknown request was skipped ({response.get('ref') or 'no reference'}).")
            continue
        r = known[key]
        held = {row["sha256"] for row in con.execute("SELECT sha256 FROM file WHERE evidence_id=?", (key,))}
        for f in response.get("files", []):
            if not isinstance(f, dict):
                raise PackError("This response pack is not laid out as expected")
            name = text(f.get("name"), 200) or "file"
            path = f"files/{f.get('sha256', '')}"
            try:
                info = archive.getinfo(path)
            except KeyError:
                problems.append(f"{r.get('ref')}: {name} is listed but missing from the pack.")
                continue
            if info.file_size > MAX_FILE:
                problems.append(f"{r.get('ref')}: {name} is larger than 100 MB and was skipped.")
                continue
            content = read_capped(archive, info, min(info.file_size, MAX_FILE))
            digest = hashlib.sha256(content).hexdigest()
            if digest != f.get("sha256"):
                problems.append(f"{r.get('ref')}: {name} does not match its fingerprint, so it may have been altered. Skipped.")
                continue
            if digest in held:
                continue
            store_file(con, key, name, f.get("classification") if f.get("classification") in CLASSIFICATIONS else "OFFICIAL",
                       content, covers=text(f.get("covers"), 100), evidence_type=text(f.get("evidenceType"), 2),
                       dated=date(f.get("dated")), source="Response pack")
            held.add(digest)
            added += 1
        round_no = r.get("round", 1) + (1 if r.get("verdict") else 0)
        put(con, key, {**r, "status": "Received", "receivedOn": now(), "deptNote": text(response.get("note"), 4000),
                       "round": round_no, "verdict": "", "feedbackSent": False,
                       "history": r.get("history", []) + ([{k: r.get(k) for k in ("verdict", "reason", "comment", "needed", "reviewedOn")}]
                                                          if r.get("verdict") else [])})
        updated += 1
    return {"updated": updated, "files": added, "problems": problems,
            "organisation": text(manifest.get("organisation"), 200)}


def build_feedback(con):
    engagement = records(con, "aud:engagement").get("aud:engagement") or {}
    reviewed = [(k, v) for k, v in records(con, "aud:req:").items() if v.get("verdict") in VERDICTS and not v.get("feedbackSent")]
    if not reviewed:
        raise PackError("There is no new feedback to send. Review some items first")
    pack = {"format": "assure18-feedback", "version": VERSION, "engagementId": engagement.get("id"),
            "auditor": engagement.get("auditor", ""), "sentOn": now(), "items": []}
    for key, r in reviewed:
        pack["items"].append({"requestId": key.split(":", 2)[2], "ref": r.get("ref"), "verdict": r["verdict"],
                              "reason": r.get("reason", ""), "comment": r.get("comment", ""),
                              "needed": r.get("needed", ""), "reviewedOn": r.get("reviewedOn", "")})
        put(con, key, {**r, "feedbackSent": True, "status": "Closed" if r["verdict"] == "Meets" else "Returned"})
    return json.dumps(pack, indent=1).encode()


# ------------------------------------------------------------------ department side

def import_requests(con, body, evidence_ids):
    pack = read_json(body, "assure18-requests")
    e = pack.get("engagement") or {}
    engagement = {k: text(e.get(k), 200) for k in ("client", "auditType", "auditor", "firm", "contact")}
    engagement.update(id=ident(e.get("id")), periodStart=date(e.get("periodStart")), periodEnd=date(e.get("periodEnd")),
                      receivedOn=now())
    existing = records(con, "areq:")
    added = updated = 0
    for item in pack.get("requests", [])[:1000]:
        key = "areq:" + ident(item.get("id"))
        evidence_id = item.get("evidenceId") if item.get("evidenceId") in evidence_ids else None
        incoming = {"engagementId": engagement["id"], "ref": text(item.get("ref"), 20), "title": text(item.get("title"), 300),
                    "detail": text(item.get("detail"), 4000), "evidenceId": evidence_id, "area": text(item.get("area"), 100),
                    "clauses": [text(c, 20) for c in (item.get("clauses") if isinstance(item.get("clauses"), list) else [])][:20], "due": date(item.get("due")),
                    "priority": item.get("priority") if item.get("priority") in PRIORITIES else "Normal"}
        if not incoming["title"]:
            continue
        if key in existing:
            put(con, key, {**existing[key], **incoming})
            updated += 1
        else:
            put(con, key, {**incoming, "status": "New", "receivedOn": now()})
            added += 1
        if evidence_id:
            row = con.execute("SELECT value FROM record WHERE key=?", (f"req:{evidence_id}",)).fetchone()
            req = json.loads(row["value"]) if row else {}
            if req.get("status", "Not requested") == "Not requested":
                put(con, f"req:{evidence_id}", {**req, "status": "Requested", "due": req.get("due") or incoming["due"]})
    put(con, "setting:engagement", engagement)
    return {"added": added, "updated": updated, "auditor": engagement["auditor"] or engagement["firm"]}


def build_response(con, files_for, read_file, organisation, prepared_by):
    engagement = records(con, "setting:engagement").get("setting:engagement") or {}
    ready = [(k, v) for k, v in records(con, "areq:").items()
             if v.get("status") == "Ready to send" and v.get("engagementId") == engagement.get("id")]
    if not ready:
        raise PackError("No requests are marked ready to send")
    out = io.BytesIO()
    manifest = {"format": "assure18-response", "version": VERSION, "engagementId": engagement.get("id"),
                "organisation": organisation, "preparedBy": prepared_by, "sentOn": now(), "responses": []}
    written = set()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for key, r in ready:
            owners = [key] + ([r["evidenceId"]] if r.get("evidenceId") else [])
            files = []
            for row in files_for(owners):
                if row["sha256"] not in written:
                    archive.writestr(f"files/{row['sha256']}", read_file(row["id"]))
                    written.add(row["sha256"])
                files.append({"name": row["name"], "sha256": row["sha256"], "size": row["size"],
                              "classification": row["classification"], "evidenceType": row["evidence_type"] or "",
                              "dated": row["dated"] or "", "covers": row["covers"] or ""})
            manifest["responses"].append({"requestId": key.split(":", 1)[1], "ref": r.get("ref"),
                                          "note": r.get("response", ""), "files": files})
            put(con, key, {**r, "status": "Sent", "sentOn": now()})
        archive.writestr("manifest.json", json.dumps(manifest, indent=1))
        archive.writestr("README.txt", "Assure18 response pack. Import it in Assure18 (Auditor mode > Send and receive).\n"
                                       "It contains information the sender classified; handle it accordingly.\n")
    return out.getvalue(), len(ready)


def import_feedback(con, body):
    pack = read_json(body, "assure18-feedback")
    engagement = records(con, "setting:engagement").get("setting:engagement") or {}
    if pack.get("engagementId") != engagement.get("id"):
        raise PackError("This feedback pack belongs to a different engagement")
    existing = records(con, "areq:")
    accepted = returned = 0
    for item in pack.get("items", []):
        key = "areq:" + ident(item.get("requestId"))
        if key not in existing or item.get("verdict") not in VERDICTS:
            continue
        r = existing[key]
        feedback = {k: text(item.get(k), 4000) for k in ("verdict", "reason", "comment", "needed")}
        feedback["reviewedOn"] = date(str(item.get("reviewedOn", ""))[:10])
        status = "Accepted by auditor" if feedback["verdict"] == "Meets" else "Returned"
        accepted += status == "Accepted by auditor"
        returned += status == "Returned"
        put(con, key, {**r, "status": status, "feedback": r.get("feedback", []) + [feedback]})
    return {"accepted": accepted, "returned": returned}


def new_engagement_id():
    return uuid.uuid4().hex[:16]
