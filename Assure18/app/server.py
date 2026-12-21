"""Assure18: IS18 audit preparation and review, as a web app using only the Python standard library.

    python3 app/server.py            then open http://localhost:8018

For hosting, run it behind a TLS reverse proxy and set ASSURE18_PUBLIC_URL (see docs/deploy.md).

Settings (environment variables)
    ASSURE18_DATA         data folder (default ~/Assure18-data)
    PORT                  port to listen on (default 8018; ASSURE18_PORT also works, for settings files)
    ASSURE18_BIND         address to listen on (default 127.0.0.1, so only the proxy can reach it)
    ASSURE18_PUBLIC_URL   the address people use, e.g. https://assure18.example.com.au
    ASSURE18_SIGNUP       "open" (anyone can create a workspace) or "closed" (invitations only, after the first account)
    ASSURE18_TRUST_PROXY  "1" to take the client address from X-Forwarded-For set by your proxy
    ASSURE18_SMTP_*       mail server for password reset emails (see mail.py)
    ASSURE18_LANDING      "off" sends visitors from the marketing page straight to sign-in (for internal installs)
    ASSURE18_DEMO         "off" turns off the no-sign-in demo (on by default; deleted after 2 hours)
"""
import csv
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
import zipfile
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import auth
import board
import exchange
import exports
import demo
import mail

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("ASSURE18_DATA", Path.home() / "Assure18-data"))
PORT = int(os.environ.get("ASSURE18_PORT") or os.environ.get("PORT", "8018"))
BIND = os.environ.get("ASSURE18_BIND", "127.0.0.1")
PUBLIC_URL = os.environ.get("ASSURE18_PUBLIC_URL", f"http://localhost:{PORT}").rstrip("/")
SIGNUP = os.environ.get("ASSURE18_SIGNUP", "open")
LANDING = os.environ.get("ASSURE18_LANDING", "on") != "off"
DEMO = os.environ.get("ASSURE18_DEMO", "on") != "off"
DEMO_UPLOAD = 2 * 1024 * 1024  # demo visitors can try uploading, but the demo is not file storage
VERSION = "1.1.1"
RELEASE = ROOT / "releases" / "assure18-selfhosted.zip"  # made by tools/build_release.py, offered at /download
TRUST_PROXY = os.environ.get("ASSURE18_TRUST_PROXY") == "1"
SECURE = PUBLIC_URL.startswith("https://")
COOKIE = "__Host-assure18" if SECURE else "assure18"
HOSTS = {urlparse(PUBLIC_URL).netloc, f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ORIGINS = {PUBLIC_URL, f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}

MAX_UPLOAD = 50 * 1024 * 1024
MAX_PACK = 500 * 1024 * 1024
MAX_FORM = 64 * 1024
MAX_RECORD = 1024 * 1024          # one saved record (a finding, a request, a setting)
# Storage per workspace, so an open sign-up can't be used to fill the disk. 0 means no limit.
QUOTA = int(os.environ.get("ASSURE18_QUOTA_MB", "5120" if SIGNUP == "open" else "0")) * 1024 * 1024
DEMO_QUOTA = 25 * 1024 * 1024
LARGE = 8 * 1024 * 1024           # bodies bigger than this wait their turn, so a burst can't exhaust memory
LARGE_AT_ONCE = threading.BoundedSemaphore(int(os.environ.get("ASSURE18_LARGE_UPLOADS", "3")))
CLASSIFICATIONS = ("OFFICIAL", "SENSITIVE", "PROTECTED")
EVIDENCE_TYPES = ("1", "2", "3", "4", "5", "6")
RECORD_TYPES = ("req:", "rate:", "setting:", "finding:", "scope:", "qgea:", "areq:", "aud:")
FILE_OWNERS = ("finding:", "areq:", "aud:req:", "aud:finding:")
DELETABLE = ("finding:", "aud:req:", "aud:finding:")
KEPT_ON_DELETE = ("setting:role", "setting:org", "setting:logo", "setting:leads", "setting:lastyear", "setting:framework",
                  "setting:e8target", "setting:welcomed")  # the organisation, not the review
MAX_LOGO = 512 * 1024
LIBRARIES = ("evidence", "is18", "iso27001-clauses", "iso27001-annex-a",
             "essential-eight", "asd-essentials", "qgea-frameworks")
STATIC = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".webp": "image/webp",
          ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
SITE_PAGES = {"/": "index.html", "/signin": "signin.html", "/signup": "signup.html", "/join": "join.html",
              "/forgot": "forgot.html", "/reset": "reset.html", "/security": "security.html", "/privacy": "privacy.html",
              "/self-hosted": "self-hosted.html", "/features": "features.html", "/auditors": "auditors.html", "/faq": "faq.html",
              "/demo": "demo.html"}
PUBLIC_PAGES = ("/", "/features", "/auditors", "/demo", "/self-hosted", "/security", "/faq", "/privacy")  # listed in the sitemap; the sign-in pages are marked noindex

# Everything Assure18 writes is readable only by the account it runs as, even on shared hosting.
os.umask(0o077)
try:
    DATA.mkdir(parents=True, exist_ok=True)
    DATA.chmod(0o700)
except OSError:
    pass
STORE = auth.Store(DATA)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def library(name):
    return json.loads((ROOT / "library" / f"{name}.json").read_text(encoding="utf-8"))


def evidence_ids():
    return {i["id"] for i in library("evidence")["items"]}


def template(folder, suffix):
    """The official template in reference/<folder>, if present."""
    found = sorted((ROOT / "reference" / folder).glob("*" + suffix))
    return found[0] if found else None


def safe_cell(value):
    """Stops spreadsheet programs running a typed value as a formula."""
    text = str(value or "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def csv_bytes(header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return ("﻿" + out.getvalue()).encode()


# ------------------------------------------------------------------ one workspace's data

FINDING_COLUMNS = (("Rating", "rating"), ("From", "source"), ("Clause or Annex A control", "control"), ("Issue ID", "issue"),
                   ("Description", "description"), ("Root cause", "rootCause"), ("Corrective action", "action"),
                   ("Action officer", "officer"), ("Due date", "due"), ("Status", "status"), ("Closure note", "closure"),
                   ("Verified by", "verifiedBy"), ("Verified on", "verifiedOn"))
EVIDENCE_TYPE_NAMES = {"1": "1. Technical evidence", "2": "2. Operational records", "3": "3. Physical evidence",
                       "4": "4. Documentary evidence", "5": "5. Observational evidence", "6": "6. Interview or testimonial"}


class Workspace:
    """Records, files and history for one workspace, kept in its own folder."""

    def __init__(self, folder, name="", quota=0):
        self.folder, self.name, self.quota = folder, name, quota
        self.files = folder / "files"
        self.added = []  # files written during this request, removed again if it fails

    def db(self):
        self.files.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.folder / "assure18.db", timeout=10)
        con.row_factory = sqlite3.Row
        con.executescript("""
            CREATE TABLE IF NOT EXISTS record (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS file (id TEXT PRIMARY KEY, evidence_id TEXT, name TEXT,
                classification TEXT, covers TEXT, sha256 TEXT, size INTEGER, uploaded TEXT);
            CREATE TABLE IF NOT EXISTS log (at TEXT, action TEXT, detail TEXT);
        """)
        for table, column in (("file", "evidence_type"), ("file", "dated"), ("file", "source"), ("log", "actor")):
            if column not in {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        return con

    def everything(self):
        con = self.db()
        records = {r["key"]: json.loads(r["value"]) for r in con.execute("SELECT * FROM record")}
        files = [dict(r) for r in con.execute("SELECT * FROM file")]
        con.close()
        return {n: library(n) for n in LIBRARIES}, records, [v for k, v in records.items() if k.startswith("finding:")], files

    def download_name(self, stem, suffix):
        records = self.everything()[1]
        org = records.get("setting:org", {}).get("name", "") or records.get("aud:engagement", {}).get("client", "") or self.name
        tag = "".join(ch if ch.isalnum() else "-" for ch in org).strip("-")[:40]
        return f"{stem}{'-' + tag if tag else ''}-{datetime.now():%Y-%m-%d}{suffix}"

    def store_file(self, con, owner, name, classification, content, covers="", evidence_type="", dated="", source="Upload"):
        if self.quota:
            used = con.execute("SELECT COALESCE(SUM(size), 0) FROM file").fetchone()[0]
            if used + len(content) > self.quota:
                raise ValueError(f"This workspace has reached its storage limit of {self.quota // (1024 * 1024)} MB. "
                                 "Delete files you no longer need, or ask the people who run this server for more.")
        file_id = uuid.uuid4().hex
        self.files.mkdir(parents=True, exist_ok=True)
        (self.files / file_id).write_bytes(content)
        self.added.append(file_id)
        con.execute("INSERT INTO file (id, evidence_id, name, classification, covers, sha256, size, uploaded, evidence_type, dated, source) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (file_id, owner, Path(name).name, classification, covers, hashlib.sha256(content).hexdigest(),
                     len(content), now(), evidence_type if evidence_type in EVIDENCE_TYPES else "", dated, source))
        return file_id

    def discard_added(self):
        for file_id in self.added:
            (self.files / file_id).unlink(missing_ok=True)
        self.added.clear()

    def log(self, con, action, detail, actor):
        con.execute("INSERT INTO log (at, action, detail, actor) VALUES (?, ?, ?, ?)", (now(), action, detail, actor))

    def log_rows(self, limit=None):
        con = self.db()
        rows = [dict(r) for r in con.execute("SELECT at, action, detail, actor FROM log ORDER BY at DESC" +
                                             (f" LIMIT {int(limit)}" if limit else ""))]
        con.close()
        return rows

    def findings_csv(self, prefix="finding:"):
        records = self.everything()[1]
        rows = [v for k, v in records.items() if k.startswith(prefix)]
        source = (lambda f: "This year's audit") if prefix == "aud:finding:" else \
            (lambda f: "This year's audit" if f.get("source") == "current" else "Previous audit")
        return csv_bytes([t for t, _ in FINDING_COLUMNS], (
            [source(f) if field == "source" else f.get(field) for _, field in FINDING_COLUMNS]
            for f in sorted(rows, key=lambda f: f.get("issue", ""))))

    def request_csv(self, area):
        _, records, _, files = self.everything()
        counts = {}
        for f in files:
            counts[f["evidence_id"]] = counts.get(f["evidence_id"], 0) + 1
        rows = []
        for item in library("evidence")["items"]:
            if area and item["area"] != area:
                continue
            r = records.get(f"req:{item['id']}", {})
            rows.append((item["area"], item["title"], item["owner"], item["where"], r.get("contact"), r.get("due"),
                         r.get("status", "Not requested"), counts.get(item["id"], 0), r.get("notes")))
        return csv_bytes(["Business area", "Evidence requested", "Usually held by", "Where to look", "Contact", "Due date",
                          "Status", "Files held", "Notes"], rows)

    @staticmethod
    def owner_label(owner, records, items):
        if owner in items:
            return items[owner]["area"], items[owner]["title"]
        r = records.get(owner, {})
        if owner.startswith("finding:"):
            return "Findings", f"Closure evidence for {r.get('issue') or 'a finding'}"
        if owner.startswith("areq:"):
            return "Auditor requests", f"{r.get('ref', '')} {r.get('title', '')}".strip()
        if owner.startswith("aud:req:"):
            return r.get("area") or "Requests", f"{r.get('ref', '')} {r.get('title', '')}".strip()
        return "", owner

    def evidence_register_csv(self):
        _, records, _, files = self.everything()
        items = {i["id"]: i for i in library("evidence")["items"]}
        rows = []
        for f in sorted(files, key=lambda f: (self.owner_label(f["evidence_id"], records, items), f["uploaded"])):
            area, title = self.owner_label(f["evidence_id"], records, items)
            r = records.get(f"req:{f['evidence_id']}", {}) if f["evidence_id"] in items else records.get(f["evidence_id"], {})
            rows.append((area, title, r.get("status", ""), r.get("acceptedBy", ""), r.get("acceptedOn", ""), f["name"],
                         f["classification"], EVIDENCE_TYPE_NAMES.get(f["evidence_type"] or "", ""), f["dated"] or "",
                         f["covers"] or "", f["uploaded"], f["source"] or "Upload", f["size"], f["sha256"]))
        return csv_bytes(["Area", "Evidence item", "Status", "Accepted by", "Accepted on", "File", "Classification",
                          "Evidence type", "Document date", "Period covered", "Added (UTC)", "How it arrived",
                          "Size (bytes)", "SHA-256 fingerprint"], rows)

    def audit_requests_csv(self):
        records = self.everything()[1]
        rows = sorted((v for k, v in records.items() if k.startswith("aud:req:")), key=lambda r: r.get("ref", ""))
        return csv_bytes(["Reference", "Request", "Area", "Clauses", "Priority", "Due", "Status", "Round", "Verdict",
                          "Reason", "Comment", "What would meet the requirement", "Reviewed on"],
                         ((r.get("ref"), r.get("title"), r.get("area"), ", ".join(r.get("clauses") or []), r.get("priority"),
                           r.get("due"), r.get("status"), r.get("round", 1), r.get("verdict"), r.get("reason"),
                           r.get("comment"), r.get("needed"), r.get("reviewedOn")) for r in rows))

    def review_zip(self, actor):
        """Everything in the review in a form people can read: evidence filed by area and item under its original
        names, the registers as CSV, every record as JSON and the activity history."""
        libraries, records, findings, files = self.everything()
        items = {i["id"]: i for i in library("evidence")["items"]}
        safe = lambda text: re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "-", str(text or "")).strip(" .")[:90] or "untitled"
        used = set()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            for f in sorted(files, key=lambda f: f["uploaded"] or ""):
                if not (self.files / f["id"]).exists():
                    continue
                area, title = self.owner_label(f["evidence_id"], records, items)
                folder = f"Evidence/{safe(area or 'Other')}/{safe(title)}"
                stem, dot, ext = safe(f["name"]).rpartition(".")
                stem, ext = (stem, dot + ext) if stem else (ext, "")
                path, n = f"{folder}/{stem}{ext}", 1
                while path.lower() in used:
                    n += 1
                    path = f"{folder}/{stem} ({n}){ext}"
                used.add(path.lower())
                archive.write(self.files / f["id"], path)
            archive.writestr("Registers/evidence-register.csv", self.evidence_register_csv())
            archive.writestr("Registers/evidence-requests.csv", self.request_csv(""))
            archive.writestr("Registers/findings.csv", self.findings_csv())
            if any(k.startswith("aud:") for k in records):
                archive.writestr("Registers/audit-requests.csv", self.audit_requests_csv())
                archive.writestr("Registers/audit-findings.csv", self.findings_csv("aud:finding:"))
            archive.writestr("Registers/activity-history.csv", csv_bytes(["When (UTC)", "Action", "Item", "By"],
                                                                         ((r["at"], r["action"], r["detail"], r["actor"]) for r in self.log_rows())))
            kept = {k: v for k, v in sorted(records.items()) if k not in ("setting:packphrase", "aud:packphrase", "setting:logo")}
            archive.writestr("Data/records.json", json.dumps(kept, indent=2, ensure_ascii=False))
            archive.writestr("README.txt", (
                "Assure18 review export\n\n"
                f"Exported {datetime.now():%d %B %Y %H:%M} by {actor}.\n\n"
                "Evidence/    every file, filed by business area and evidence item, under its original name\n"
                "Registers/   the evidence register (with SHA-256 fingerprints), requests, findings and activity history\n"
                "Data/        every record in the workspace as JSON\n\n"
                "Store this file at the highest classification of anything in it.\n"))
        return out.getvalue()

    def backup_zip(self):
        con = self.db()
        snapshot = con.serialize()
        files = [r["id"] for r in con.execute("SELECT id FROM file")]
        con.close()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("assure18.db", snapshot)
            for file_id in files:
                if (self.files / file_id).exists():
                    archive.write(self.files / file_id, f"files/{file_id}")
            archive.writestr("README.txt", "Assure18 workspace backup: the database and every file in the workspace.\n"
                                           "Store it at the highest classification of anything in it.\n")
        return out.getvalue()


def plural_text(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def check_logo(value):
    """A logo is a small PNG or JPEG, kept as a data URL. Checked here so every report can use it."""
    import pdfkit
    data = value.get("data") if isinstance(value, dict) else None
    if not isinstance(data, str) or not data.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
        raise ValueError("The logo must be a PNG or JPEG image.")
    raw = pdfkit.data_url_bytes(data)
    if not raw or len(raw) > MAX_LOGO:
        raise ValueError("The logo must be a PNG or JPEG image under 500 KB.")
    if not pdfkit.Document().add_image(raw):
        raise ValueError("That image can't be used. Save it as a standard PNG or JPEG and try again.")
    if not isinstance(value.get("name", ""), str) or len(value.get("name", "")) > 200:
        raise ValueError("Unexpected request")


def setup_workspace(workspace_id, kind, name):
    """Records the workspace type, and the organisation name for a department, unless migrated data has them."""
    ws = Workspace(STORE.workspace_folder(workspace_id), name)
    con = ws.db()
    if not con.execute("SELECT 1 FROM record WHERE key='setting:role'").fetchone():
        con.execute("INSERT INTO record VALUES ('setting:role', ?)", (json.dumps({"value": kind}),))
    if kind == "department" and not con.execute("SELECT 1 FROM record WHERE key='setting:org'").fetchone():
        con.execute("INSERT INTO record VALUES ('setting:org', ?)", (json.dumps({"name": name}),))
    con.commit()
    con.close()


def remove_old_demos():
    """Every 5 minutes: deletes demo workspaces once they are 2 hours old, and expired sessions, links and codes."""
    while True:
        try:
            con = STORE.db()
            STORE.remove_expired_demos(con)
            STORE.housekeeping(con)
            con.commit()
            con.close()
        except sqlite3.Error as error:
            print(f"Assure18: clean-up failed ({error})", flush=True)
        time.sleep(300)


_release = {}


def release_info():
    """Size and SHA-256 of the self-hosted package, so people can check what they downloaded."""
    if not RELEASE.is_file():
        return {"size": "not built yet", "sha256": "run tools/build_release.py", "msi": ""}
    stat = RELEASE.stat()
    if _release.get("mtime") != stat.st_mtime:
        msi = {"msi": "", "msi_member": "", "msi_size": "", "msi_sha256": ""}
        with zipfile.ZipFile(RELEASE) as package:
            member = next((n for n in package.namelist() if n.lower().endswith(".msi")), "")
            if member:  # the Windows installer can also be downloaded on its own, straight out of the package
                digest = hashlib.sha256()
                with package.open(member) as f:
                    while chunk := f.read(1024 * 1024):
                        digest.update(chunk)
                msi = {"msi": Path(member).name, "msi_member": member, "msi_sha256": digest.hexdigest(),
                       "msi_size": f"{package.getinfo(member).file_size / 1024 / 1024:.1f} MB"}
        _release.update(mtime=stat.st_mtime, size=f"{stat.st_size / 1024 / 1024:.1f} MB",
                        sha256=hashlib.sha256(RELEASE.read_bytes()).hexdigest(), **msi)
    return _release


def only_if(html, marker, keep):
    """Keeps or removes each <!--marker-->...<!--/marker--> part of a page."""
    return re.sub(rf"<!--{marker}-->(.*?)<!--/{marker}-->", (lambda m: m.group(1)) if keep else "", html, flags=re.S)


# ------------------------------------------------------------------ HTTP

def without_port(address):
    """Some proxies, including IIS by default, add the visitor's port to X-Forwarded-For (203.0.113.7:51234 or
    [2001:db8::1]:51234). The port changes with every connection, so lockouts and rate limits would never match."""
    if address.startswith("[") and "]" in address:
        return address[1:address.index("]")]
    if address.count(":") == 1:
        return address.split(":", 1)[0]
    return address


class Server(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR lets another program bind the same port and receive some of the connections.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    server_version = "Assure18"
    sys_version = ""
    timeout = 60  # a connection that sends nothing for a minute is closed, so idle connections can't pile up

    def version_string(self):
        return self.server_version

    def log_message(self, *args):
        pass

    # -------------------------------------------------------------- plumbing

    def send(self, status, body, content_type="application/json", headers=None, nonce=None, cache=False):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        script = f"'nonce-{nonce}'" if nonce else "'none'"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=3600" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
        self.send_header("Content-Security-Policy",
                         f"default-src 'self'; script-src {script}; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data: blob:; frame-src blob:; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'self'")
        if SECURE:
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        for key, value in (headers or {}).items():
            if isinstance(value, list):
                for v in value:
                    self.send_header(key, v)
            else:
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def page(self, path):
        nonce = secrets.token_urlsafe(16)
        # %ORIGIN% becomes the public address, so canonical links, social cards and structured data use absolute URLs.
        html = path.read_text(encoding="utf-8").replace("%ORIGIN%", PUBLIC_URL).replace("%VERSION%", VERSION)
        if "%DOWNLOAD_" in html or "<!--msi-->" in html:
            info = release_info()
            html = html.replace("%DOWNLOAD_SIZE%", info["size"]).replace("%DOWNLOAD_SHA256%", info["sha256"])
            # The Windows installer is described only when the package really holds one.
            html = only_if(only_if(html, "msi", bool(info.get("msi"))), "nomsi", not info.get("msi")).replace("%MSI_NAME%", info.get("msi", "")) \
                .replace("%MSI_SIZE%", info.get("msi_size", "")).replace("%MSI_SHA256%", info.get("msi_sha256", ""))
        html = html.replace("<script", f'<script nonce="{nonce}"')
        return self.send(200, html.encode(), "text/html; charset=utf-8", nonce=nonce)

    def redirect(self, to):
        self.send_response(303)
        self.send_header("Location", to)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def ip(self):
        if TRUST_PROXY and self.headers.get("X-Forwarded-For"):
            return without_port(self.headers["X-Forwarded-For"].split(",")[-1].strip())[:64]
        return self.client_address[0]

    def agent(self):
        return self.headers.get("User-Agent", "")

    def token(self):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        return cookie[COOKIE].value if COOKIE in cookie else ""

    def cookie(self, token):
        flags = "; Path=/; HttpOnly; SameSite=Strict" + ("; Secure" if SECURE else "")
        return f"{COOKIE}={token}{flags}; Max-Age={43200 if token else 0}"

    def host_ok(self):
        return self.headers.get("Host", "") in HOSTS

    def write_ok(self):
        # A custom header that other sites cannot send without permission, plus a matching Origin.
        origin = self.headers.get("Origin")
        return self.headers.get("X-Assure18") == "1" and (origin is None or origin in ORIGINS)

    def length(self):
        """The declared body length. Anything other than a whole number of bytes is refused."""
        value = (self.headers.get("Content-Length") or "0").strip()
        if not value.isdigit():
            raise ValueError("Unexpected request")
        return int(value)

    def body(self, limit=MAX_FORM):
        length = self.length()
        if length > limit:
            self.discard(length)
            raise ValueError(f"Larger than the {max(1, limit // (1024 * 1024))} MB limit")
        return self.rfile.read(length)

    def discard(self, length):
        """Reads (and drops) a moderate amount of a refused body, so the browser receives the refusal rather than a
        dropped connection, then closes the connection so nothing left over is read as a new request."""
        remaining = min(length, 8 * 1024 * 1024)
        while remaining > 0 and (chunk := self.rfile.read(min(remaining, 65536))):
            remaining -= len(chunk)
        self.close_connection = True

    def form(self):
        try:
            data = json.loads(self.body() or b"{}")
        except ValueError:
            raise auth.AuthError("Unexpected request")
        if not isinstance(data, dict):
            raise auth.AuthError("Unexpected request")
        return {k: str(v) if v is not None else "" for k, v in data.items()}

    def current(self, stages=("full",)):
        """The signed-in session, or None."""
        con = STORE.db()
        try:
            row = STORE.session(con, self.token(), stages)
            con.commit()
            return row
        finally:
            con.close()

    def workspace(self, user):
        con = STORE.db()
        row = con.execute("SELECT name, demo_until FROM workspace WHERE id=?", (user["workspace_id"],)).fetchone()
        con.close()
        return Workspace(STORE.workspace_folder(user["workspace_id"]), row["name"], DEMO_QUOTA if row["demo_until"] else QUOTA)

    def attach(self, body, name, kind):
        return self.send(200, body, kind, {"Content-Disposition": f'attachment; filename="{name}"'})

    # -------------------------------------------------------------- routing

    def do_HEAD(self):
        return self.do_GET()

    def do_GET(self):
        if not self.host_ok():
            return self.send(400, {"error": "unknown host"})
        url = urlparse(self.path)
        if url.path in ("/", "/self-hosted", "/features", "/auditors", "/faq") and not LANDING:
            return self.redirect("/app" if self.current() else "/signin")
        if url.path == "/demo" and not DEMO:
            return self.redirect("/signup" if LANDING else "/signin")
        if url.path == "/download":
            if not RELEASE.is_file():
                return self.send(404, b"The self-hosted package is not available on this server.", "text/plain; charset=utf-8")
            return self.send(200, RELEASE.read_bytes(), "application/zip",
                             {"Content-Disposition": f'attachment; filename="assure18-selfhosted-{VERSION}.zip"'})
        if url.path == "/download/windows":
            info = release_info()
            if not info.get("msi"):
                return self.send(404, b"The Windows installer is not available on this server.", "text/plain; charset=utf-8")
            with zipfile.ZipFile(RELEASE) as package:
                body = package.read(info["msi_member"])
            return self.send(200, body, "application/x-msi", {"Content-Disposition": f'attachment; filename="{info["msi"]}"'})
        if url.path in SITE_PAGES:
            signed_in = self.current() if url.path in ("/signin", "/signup", "/forgot", "/demo") else None
            if signed_in and not signed_in["demo"]:  # a demo visitor may sign in, sign up or start another demo
                return self.redirect("/app")
            return self.page(ROOT / "app" / "site" / SITE_PAGES[url.path])
        for prefix, folder in (("/site/", ROOT / "app" / "site"), ("/static/", ROOT / "app" / "static")):
            if url.path.startswith(prefix):
                rel = url.path[len(prefix):]
                path = folder / rel
                if not re.fullmatch(r"(img/)?[a-z0-9-]+\.(js|css|webp|png|jpg|svg|ico)", rel) or not path.is_file():
                    return self.send(404, {"error": "not found"})
                return self.send(200, path.read_bytes(), STATIC[path.suffix], cache=prefix == "/site/" and rel.startswith("img/"))
        if url.path == "/favicon.ico":
            return self.send(200, (ROOT / "app" / "site" / "img" / "favicon.svg").read_bytes(), STATIC[".svg"], cache=True)
        if url.path == "/robots.txt":
            return self.send(200, f"User-agent: *\nDisallow: /app\nDisallow: /api/\nDisallow: /auth/\n\nSitemap: {PUBLIC_URL}/sitemap.xml\n".encode(),
                             "text/plain; charset=utf-8")
        if url.path == "/sitemap.xml":
            entries = "".join(
                f"<url><loc>{PUBLIC_URL}{page if page != '/' else '/'}</loc>"
                f"<lastmod>{datetime.fromtimestamp((ROOT / 'app' / 'site' / SITE_PAGES[page]).stat().st_mtime, timezone.utc):%Y-%m-%d}</lastmod>"
                f"<priority>{'1.0' if page == '/' else '0.8' if page in ('/features', '/auditors', '/demo') else '0.6'}</priority></url>"
                for page in PUBLIC_PAGES if (DEMO or page != "/demo") and (LANDING or page in ("/security", "/privacy")))
            return self.send(200, f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>\n'.encode(),
                             "application/xml; charset=utf-8")
        if url.path == "/app":
            if not self.current():
                return self.redirect("/signin")
            return self.page(ROOT / "app" / "index.html")
        if url.path == "/auth/enrol":
            return self.json_route(self.enrol_info, write=False)
        if url.path == "/auth/forgot":
            return self.json_route(lambda con, headers: {"email": mail.configured()}, write=False)
        if url.path.startswith("/api/"):
            return self.api_get(url)
        return self.send(404, b"Not found", "text/plain")

    def do_POST(self):
        path = urlparse(self.path).path
        routes = {"/auth/signup": self.signup, "/auth/signin": self.signin, "/auth/verify": self.verify,
                  "/auth/enrol": self.enrol, "/auth/join-info": self.join_info, "/auth/join": self.join,
                  "/auth/signout": self.signout, "/auth/forgot": self.forgot, "/auth/reset-info": self.reset_info,
                  "/auth/reset": self.reset, "/auth/demo": self.start_demo}
        if path in routes:
            return self.json_route(routes[path])
        if path.startswith("/api/"):
            return self.api_write("POST")
        return self.send(404, {"error": "not found"})

    def do_PUT(self):
        return self.api_write("PUT")

    def do_DELETE(self):
        return self.api_write("DELETE")

    # -------------------------------------------------------------- sign-in and enrolment

    def json_route(self, handler, write=True):
        if not self.host_ok() or (write and not self.write_ok()):
            return self.send(403, {"error": "Refused"})
        con = STORE.db()
        headers = {}
        try:
            result = handler(con, headers)
            self.leave_demo(con, headers)
            con.commit()
        except auth.AuthError as error:
            con.commit()  # keeps failure counts and locks
            return self.send(error.status, {"error": str(error)})
        except ValueError as error:
            con.rollback()
            return self.send(400, {"error": str(error)})
        finally:
            con.close()
        return self.send(200, result, headers=headers)

    def leave_demo(self, con, headers):
        """When this browser starts another session (signing in, signing up or a different demo) while in a demo,
        the old demo is deleted rather than left behind until it expires."""
        cookie = headers.get("Set-Cookie", "")
        if not cookie or cookie.startswith(f"{COOKIE}=;"):
            return
        old = STORE.session(con, self.token(), ("full",))
        if old and old["demo"]:
            STORE.delete_workspace(con, old["workspace_id"])

    def signup(self, con, headers):
        STORE.throttle(self.ip())
        STORE.throttle("signup:" + self.ip(), 5, 3600, "Several workspaces were created from this address in the last hour. Try again later.")
        f = self.form()
        first = not con.execute("SELECT 1 FROM user").fetchone()
        if SIGNUP != "open" and not first:
            raise auth.AuthError("New workspaces are by invitation only on this server. Ask your workspace owner for an invite.", 403)
        kind = f.get("kind") if f.get("kind") in auth.KINDS else ""
        name = re.sub(r"[\x00-\x1f\x7f]", "", f.get("workspace", "")).strip()[:120]
        if not kind:
            raise auth.AuthError("Choose how you'll use Assure18.")
        if not name:
            raise auth.AuthError("Enter your organisation or team name.")
        auth.Store.validate_identity(f.get("email", ""), f.get("name", ""))
        auth.Store.validate_password(f.get("password", ""), f.get("email", ""), f.get("name", ""))
        if STORE.user_by_email(con, f.get("email", "")):
            raise auth.AuthError("That email address can't be used. If it's yours, sign in instead.")
        workspace_id = STORE.create_workspace(con, name, kind, legacy=DATA if first else None)
        user = STORE.create_user(con, f.get("email", ""), f.get("name", ""), f.get("password", ""), workspace_id, "owner")
        con.commit()
        setup_workspace(workspace_id, kind, name)
        STORE.event(con, "signup", user, self.ip(), name)
        headers["Set-Cookie"] = self.cookie(STORE.start_session(con, user, "enrol", self.ip(), self.agent()))
        return {"next": "enrol"}

    def signin(self, con, headers):
        STORE.throttle(self.ip())
        f = self.form()
        user = STORE.user_by_email(con, f.get("email", ""))
        ok = STORE.check_password(f.get("password", ""), user["password"] if user else None)
        if not ok or STORE.locked(user):
            if ok is False:
                STORE.fail(con, user, self.ip(), "sign-in failed (password)")
            raise auth.AuthError("Those details weren't recognised. After 5 failed attempts an account is locked for 15 minutes.", 401)
        stage = "mfa" if user["totp"] else "enrol"
        STORE.event(con, "password accepted", user, self.ip())
        headers["Set-Cookie"] = self.cookie(STORE.start_session(con, user, stage, self.ip(), self.agent()))
        return {"next": stage}

    def verify(self, con, headers):
        STORE.throttle(self.ip())
        session = STORE.session(con, self.token(), ("mfa",))
        if not session:
            raise auth.AuthError("Your sign-in timed out. Start again.", 401)
        user = STORE.user(con, session["user_id"])
        if STORE.locked(user):
            raise auth.AuthError("This account is locked for 15 minutes after too many attempts.", 429)
        code = self.form().get("code", "")
        used_recovery = False
        if not STORE.check_totp(con, user, code):
            used_recovery = STORE.use_recovery(con, user, code)
            if not used_recovery:
                STORE.fail(con, user, self.ip(), "sign-in failed (code)")
                raise auth.AuthError("That code didn't work. Codes change every 30 seconds and can only be used once.", 401)
        headers["Set-Cookie"] = self.cookie(STORE.promote(con, self.token(), user, self.ip(), self.agent()))
        self.workspace_event(user, "sign in", "with a recovery code" if used_recovery else "with authenticator app")
        left = con.execute("SELECT COUNT(*) FROM recovery WHERE user_id=? AND used IS NULL", (user["id"],)).fetchone()[0]
        return {"next": "/app", "recoveryLeft": left if used_recovery else None}

    def enrol_info(self, con, headers):
        session = STORE.session(con, self.token(), ("enrol",))
        if not session:
            raise auth.AuthError("Your sign-in timed out. Start again.", 401)
        return STORE.enrolment(con, STORE.user(con, session["user_id"]))

    def enrol(self, con, headers):
        STORE.throttle(self.ip())
        session = STORE.session(con, self.token(), ("enrol",))
        if not session:
            raise auth.AuthError("Your sign-in timed out. Start again.", 401)
        user = STORE.user(con, session["user_id"])
        if not user["totp_pending"] or not STORE.check_totp(con, user, self.form().get("code", ""), secret=user["totp_pending"]):
            raise auth.AuthError("That code didn't match. Check the time on your phone is set automatically, then try the newest code.")
        con.execute("UPDATE user SET totp=totp_pending, totp_pending=NULL WHERE id=?", (user["id"],))
        codes = STORE.new_recovery_codes(con, user["id"])
        STORE.event(con, "two-factor enrolled", user, self.ip())
        headers["Set-Cookie"] = self.cookie(STORE.promote(con, self.token(), user, self.ip(), self.agent()))
        self.workspace_event(user, "two-factor set up", "")
        return {"recovery": codes}

    def join_info(self, con, headers):
        STORE.throttle(self.ip())
        invite = STORE.open_invite(con, self.form().get("token"))
        return {"workspace": invite["workspace_name"], "kind": auth.kind_label(invite["kind"]), "email": invite["email"],
                "reset": bool(invite["user_id"])}

    def join(self, con, headers):
        STORE.throttle(self.ip())
        f = self.form()
        invite = STORE.open_invite(con, f.get("token"))
        if invite["user_id"]:
            user = STORE.user(con, invite["user_id"])
            auth.Store.validate_password(f.get("password", ""), user["email"], user["name"])
            con.execute("UPDATE user SET password=?, totp=NULL, totp_pending=NULL, failed=0, locked_until=NULL WHERE id=?",
                        (auth.Store.hash_password(f.get("password", "")), user["id"]))
            con.execute("DELETE FROM session WHERE user_id=?", (user["id"],))
            con.execute("DELETE FROM recovery WHERE user_id=?", (user["id"],))
            con.execute("UPDATE reset SET used=? WHERE user_id=? AND used IS NULL", (auth.stamp(), user["id"]))
            STORE.event(con, "account reset", user, self.ip())
        else:
            user = STORE.create_user(con, invite["email"], f.get("name", ""), f.get("password", ""), invite["workspace_id"], invite["role"])
            STORE.event(con, "joined", user, self.ip())
        con.execute("UPDATE invite SET used=? WHERE hash=?", (auth.stamp(), invite["hash"]))
        headers["Set-Cookie"] = self.cookie(STORE.start_session(con, STORE.user(con, user["id"]), "enrol", self.ip(), self.agent()))
        return {"next": "enrol"}

    # -------------------------------------------------------------- forgotten passwords

    def forgot(self, con, headers):
        """Emails a reset link. The reply is the same whether or not the address has an account."""
        STORE.throttle(self.ip())
        if not mail.configured():
            raise auth.AuthError("Password reset by email isn't set up on this server. Ask your workspace owner to reset your sign-in.", 503)
        email = self.form().get("email", "").strip()
        if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}", email):
            raise auth.AuthError("Enter the email address you sign in with.")
        user = STORE.user_by_email(con, email)
        # Only accounts with two-factor set up can reset by email, because the reset also needs their authenticator.
        if user and user["totp"]:
            token = STORE.start_reset(con, user)
            if token:
                con.commit()
                mail.send(user["email"], "Reset your Assure18 password", (
                    f"Hello {user['name']},\n\n"
                    f"Someone asked to reset the password for your Assure18 account ({user['email']}).\n\n"
                    f"If it was you, open this link within 30 minutes:\n{PUBLIC_URL}/reset#{token}\n\n"
                    "You'll also need the code from your authenticator app, or one of your recovery codes.\n\n"
                    "If you didn't ask for this, you can ignore this email. Your password has not changed, and nobody can\n"
                    "use the link without your authenticator app.\n\nAssure18\n"))
                STORE.event(con, "password reset requested", user, self.ip())
        return {"sent": True}

    def reset_info(self, con, headers):
        STORE.throttle(self.ip())
        user = STORE.open_reset(con, self.form().get("token"))
        return {"email": user["email"]}

    def reset(self, con, headers):
        STORE.throttle(self.ip())
        f = self.form()
        user = STORE.open_reset(con, f.get("token"))
        if not user["totp"]:
            raise auth.AuthError("This account needs its two-factor authentication set up again. Ask your workspace owner to reset your sign-in.", 403)
        if STORE.locked(user):
            raise auth.AuthError("This account is locked for 15 minutes after too many attempts.", 429)
        password = f.get("password", "")
        # Checked before the code, so a rejected password doesn't use up the code.
        auth.Store.validate_password(password, user["email"], user["name"])
        used_recovery = False
        if not STORE.check_totp(con, user, f.get("code", "")):
            used_recovery = STORE.use_recovery(con, user, f.get("code", ""))
            if not used_recovery:
                STORE.fail(con, user, self.ip(), "password reset failed (code)")
                raise auth.AuthError("That code didn't work. Use the current code from your authenticator app, or one of your recovery codes.", 401)
        STORE.finish_reset(con, user, password)
        STORE.event(con, "password reset", user, self.ip(), "with a recovery code" if used_recovery else "with authenticator app")
        headers["Set-Cookie"] = self.cookie(STORE.promote(con, self.token(), user, self.ip(), self.agent()))
        self.workspace_event(user, "password reset", "by email link")
        mail.send(user["email"], "Your Assure18 password was changed", (
            f"Hello {user['name']},\n\nThe password for your Assure18 account ({user['email']}) was just changed, "
            "and every other session was signed out.\n\n"
            "If this wasn't you, contact your workspace owner straight away so they can reset your sign-in.\n\nAssure18\n"))
        left = con.execute("SELECT COUNT(*) FROM recovery WHERE user_id=? AND used IS NULL", (user["id"],)).fetchone()[0]
        return {"next": "/app", "recoveryLeft": left if used_recovery else None}

    # -------------------------------------------------------------- demo

    def start_demo(self, con, headers):
        """A throwaway workspace full of invented data, signed in straight away. Deleted after 2 hours."""
        if not DEMO:
            raise auth.AuthError("The demo is turned off on this server.", 404)
        STORE.throttle("demo:" + self.ip(), 10, 3600, "You've started several demos in the last hour. Try again later.")
        kind = "external" if self.form().get("kind") == "auditor" else "department"
        name = f"{demo.FIRM} (demo)" if kind == "external" else f"{demo.DEPARTMENT} (demo)"
        user = STORE.create_demo(con, kind, name, demo.NAMES[kind])
        con.commit()
        ws = Workspace(STORE.workspace_folder(user["workspace_id"]), name)
        wcon = ws.db()
        try:
            engagement = exchange.new_engagement_id()
            if kind == "external":
                demo.seed_auditor(wcon, ws.store_file, library, engagement)
            else:
                demo.seed_department(wcon, ws.store_file, library)
                pack = demo.requests_for_department(Workspace, exchange, library, engagement)
                exchange.import_requests(wcon, pack, evidence_ids())
                demo.put(wcon, "setting:packphrase", {"phrase": demo.passphrase(), "engagementId": engagement})
                for n, (key, value) in enumerate(sorted(exchange.records(wcon, "areq:").items(), key=lambda kv: kv[1].get("ref", ""))[:4]):
                    demo.put(wcon, key, {**value, "status": "Ready to send" if n < 2 else "In progress", "deptNote": "Current approved version attached."})
            ws.log(wcon, "demo started", "invented data, deleted after 2 hours", user["name"])
            wcon.commit()
        finally:
            wcon.close()
        STORE.event(con, "demo started", user, self.ip(), kind)
        headers["Set-Cookie"] = self.cookie(STORE.start_session(con, user, "full", self.ip(), self.agent()))
        return {"next": "/app"}

    def signout(self, con, headers):
        session = STORE.session(con, self.token(), ("full", "mfa", "enrol"))
        if session and session["demo"]:
            STORE.delete_workspace(con, session["workspace_id"])  # nothing to keep: the demo ends now
        elif session and session["stage"] == "full":
            self.workspace_event(STORE.user(con, session["user_id"]), "sign out", "")
        STORE.end_session(con, self.token())
        headers["Set-Cookie"] = self.cookie("")
        return {"next": "/"}

    def workspace_event(self, user, action, detail):
        ws = Workspace(STORE.workspace_folder(user["workspace_id"]))
        con = ws.db()
        ws.log(con, action, f"{detail} from {self.ip()}".strip(), user["name"])
        con.commit()
        con.close()

    # -------------------------------------------------------------- workspace API

    def limited_state(self, ws, session):
        con = ws.db()
        try:
            result = {"workspace": ws.name, "me": auth.describe_user(session), "records": {}, "files": [], "tasks": []}
            requests = {row["key"][4:]: json.loads(row["value"]) for row in
                        con.execute("SELECT key,value FROM record WHERE key LIKE 'req:%'")}
            items = library("evidence")["items"]
            if session["role"] == "executive":
                statuses = [requests.get(item["id"], {}).get("status") for item in items]
                findings = [json.loads(row[0]) for row in con.execute("SELECT value FROM record WHERE key LIKE 'finding:%'")]
                active = [f for f in findings if f.get("status") != "Closed"]
                result["metrics"] = {"Evidence items": len(items), "Collected": sum(s in ("Received", "Accepted") for s in statuses),
                                     "Accepted": statuses.count("Accepted"), "Open findings": len(active),
                                     "Open major findings": sum(f.get("rating") == "majNC" for f in active)}
            else:
                for item in items:
                    r = requests.get(item["id"], {})
                    if r.get("contributorId") == session["user_id"]:
                        result["tasks"].append({**item, "due": r.get("due"), "status": r.get("status")})
            return result
        finally:
            con.close()

    def api_get(self, url):
        session = self.current()
        if not session:
            return self.send(401, {"error": "Signed out. Sign in again."})
        ws, query = self.workspace(session), parse_qs(url.query)
        if session["role"] in ("executive", "contributor"):
            if url.path != "/api/state":
                return self.send(403, {"error": "This role has limited access."})
            return self.send(200, self.limited_state(ws, session))
        if url.path == "/api/state":
            con = ws.db()
            state = {
                "libraries": {n: library(n) for n in LIBRARIES},
                "records": {r["key"]: json.loads(r["value"]) for r in con.execute("SELECT * FROM record")},
                "files": [dict(r) for r in con.execute("SELECT * FROM file ORDER BY uploaded")],
                "templates": {"return": True, "report": True, "sample": True} if session["demo"] else
                             {"return": bool(template("data-submission-template", ".xlsx")),
                              "report": bool(template("audit-report-template", ".docx"))},
                "me": auth.describe_user(session), "workspace": ws.name, "hosted": SECURE,
            }
            con.close()
            system = STORE.db()
            state["contributors"] = [dict(r) for r in system.execute(
                "SELECT id,name,email FROM user WHERE workspace_id=? AND role='contributor' ORDER BY name", (session["workspace_id"],))]
            link = STORE.link_for(system, session["workspace_id"])
            state["link"] = link and {k: v for k, v in link.items() if k != "partner_id"}
            state["linkCode"] = STORE.pending_link_code(system, session["workspace_id"])
            system.close()
            return self.send(200, state)
        if url.path == "/api/people":
            con = STORE.db()
            data = STORE.people(con, session["workspace_id"])
            con.close()
            return self.send(200, data)
        csvs = {"/api/requests.csv": lambda: (ws.request_csv(query.get("area", [""])[0]), "evidence-requests"),
                "/api/findings.csv": lambda: (ws.findings_csv(), "findings"),
                "/api/evidence-register.csv": lambda: (ws.evidence_register_csv(), "evidence-register"),
                "/api/audit-requests.csv": lambda: (ws.audit_requests_csv(), "audit-request-register"),
                "/api/audit-findings.csv": lambda: (ws.findings_csv("aud:finding:"), "audit-findings"),
                "/api/log.csv": lambda: (csv_bytes(["When (UTC)", "Action", "Item", "By"],
                                                   ((r["at"], r["action"], r["detail"], r["actor"]) for r in ws.log_rows())),
                                         "activity-history")}
        if url.path in csvs:
            body, stem = csvs[url.path]()
            return self.attach(body, ws.download_name(stem, ".csv"), "text/csv; charset=utf-8")
        if url.path == "/api/log":
            return self.send(200, ws.log_rows(300))
        if url.path == "/api/export/plan":
            libraries, records, findings, files = ws.everything()
            plan = exports.plan_return(libraries, records, findings, files)
            return self.send(200, {"summary": plan["summary"], "attention": plan["attention"]})
        if url.path in ("/api/export/return.xlsx", "/api/export/report.docx", "/api/backup.zip", "/api/export/review.zip"):
            libraries, records, findings, files = ws.everything()
            try:
                if session["demo"] and url.path.endswith((".xlsx", ".docx")):
                    # The official templates are for government use, so demo visitors get a sample laid out from scratch
                    # with the same answers, not a copy of the template.
                    if url.path.endswith(".xlsx"):
                        body = exports.sample_return(libraries, exports.plan_return(libraries, records, findings, files))
                        name, kind = ws.download_name("SAMPLE-IS18-annual-return", ".xlsx"), \
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    else:
                        if query.get("for") == ["auditor"]:
                            engagement = records.get("aud:engagement", {})
                            findings = [v for k, v in records.items() if k.startswith("aud:finding:")]
                            records = {"setting:org": {"name": engagement.get("client", ""), "classification": engagement.get("classification", "")}}
                        body = exports.sample_report(records, findings)
                        name, kind = ws.download_name("SAMPLE-ISMS-audit-report-draft", ".docx"), \
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                elif url.path.endswith("review.zip"):
                    if session["role"] != "owner":
                        return self.send(403, {"error": "Only workspace owners can export the whole review."})
                    body, name, kind = ws.review_zip(session["name"]), ws.download_name("IS18-review-export", ".zip"), "application/zip"
                elif url.path.endswith(".xlsx"):
                    path = template("data-submission-template", ".xlsx")
                    if not path:
                        raise exports.ExportError("The annual return template is not in reference/data-submission-template")
                    body = exports.build_return(path, exports.plan_return(libraries, records, findings, files))
                    name, kind = ws.download_name("IS18-annual-return", ".xlsx"), \
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                elif url.path.endswith(".docx"):
                    path = template("audit-report-template", ".docx")
                    if not path:
                        raise exports.ExportError("The audit report template is not in reference/audit-report-template")
                    if query.get("for") == ["auditor"]:
                        # The auditor's own findings, on the auditor's engagement details.
                        engagement = records.get("aud:engagement", {})
                        findings = [v for k, v in records.items() if k.startswith("aud:finding:")]
                        records = {"setting:org": {"name": engagement.get("client", ""), "classification": engagement.get("classification", "")}}
                    body = exports.build_report(path, records, findings)
                    name, kind = ws.download_name("ISMS-audit-report-draft", ".docx"), \
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                else:
                    if session["role"] != "owner":
                        return self.send(403, {"error": "Only workspace owners can download a backup."})
                    body, name, kind = ws.backup_zip(), ws.download_name("Assure18-backup", ".zip"), "application/zip"
            except exports.ExportError as error:
                return self.send(409, {"error": str(error)})
            con = ws.db()
            ws.log(con, "export", name, session["name"])
            con.commit()
            con.close()
            return self.attach(body, name, kind)
        if url.path.startswith("/api/file/"):
            con = ws.db()
            row = con.execute("SELECT * FROM file WHERE id=?", (url.path.rsplit("/", 1)[1],)).fetchone()
            con.close()
            if not row:
                return self.send(404, {"error": "no such file"})
            return self.send(200, (ws.files / row["id"]).read_bytes(), "application/octet-stream",
                             {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(row['name'])}"})
        return self.send(404, {"error": "not found"})

    def api_write(self, method):
        if not self.host_ok() or not self.write_ok():
            return self.send(403, {"error": "Refused"})
        session = self.current()
        if not session:
            return self.send(401, {"error": "Signed out. Sign in again."})
        url = urlparse(self.path)
        try:
            length = self.length()
        except ValueError:
            return self.send(400, {"error": "Unexpected request"})
        if session["role"] in ("executive", "contributor"):
            own_account = method == "POST" and url.path in ("/api/account/password", "/api/account/recovery", "/api/account/signout-all")
            assigned_upload = session["role"] == "contributor" and method == "POST" and url.path == "/api/upload"
            if not (own_account or assigned_upload):
                self.discard(length)
                return self.send(403, {"error": "This role has limited access."})
        if session["demo"] and (length > DEMO_UPLOAD or url.path == "/api/upload"):
            # Read (and discard) a moderate amount, so the browser receives this message rather than a dropped connection.
            self.discard(length)
            if url.path == "/api/upload":
                return self.send(403, {"error": "Uploading files is turned off in the demo. The sample documents show how evidence "
                                                "looks once it arrives. Create your own workspace to add real files."})
            return self.send(413, {"error": "The demo accepts files up to 2 MB. Create your own workspace for real files."})
        if url.path == "/api/review/delete" and method == "POST":
            return self.delete_review(session)
        if url.path.startswith(("/api/account/", "/api/people")):
            return self.account(method, url, session)
        if url.path.startswith("/api/link"):
            return self.link_route(method, url.path, session)
        if length > LARGE and not LARGE_AT_ONCE.acquire(timeout=60):
            self.close_connection = True
            return self.send(503, {"error": "The server is busy with other large uploads. Try again in a minute."})
        try:
            return self.workspace_write(method, url, session)
        finally:
            if length > LARGE:
                LARGE_AT_ONCE.release()

    def workspace_write(self, method, url, session):
        ws = self.workspace(session)
        actor = session["name"]
        raw = False
        con = ws.db()
        try:
            if method == "PUT":
                result = self.save(con, ws, url, actor)
            elif method == "DELETE":
                result = self.remove(con, ws, url, actor)
            else:
                result, raw = self.post(con, ws, url, actor, session)
            con.commit()
            ws.added.clear()
        except (ValueError, KeyError, zipfile.BadZipFile) as error:
            con.rollback()
            ws.discard_added()
            return self.send(400, {"error": str(error)})
        except Exception:
            con.rollback()
            ws.discard_added()
            raise
        finally:
            con.close()
        return self.attach(*result) if raw else self.send(200, result)

    def delete_review(self, session):
        """Permanently deletes this year's review: every record except the organisation's settings, every file and the
        history. Needs the owner, a typed confirmation and (outside the demo) a current authenticator code."""
        con = STORE.db()
        try:
            user = STORE.user(con, session["user_id"])
            try:
                if session["role"] != "owner":
                    raise auth.AuthError("Only the workspace owner can delete the review.", 403)
                f = self.form()
                if f.get("confirm", "").strip().upper() != "DELETE":
                    raise auth.AuthError("Type DELETE to confirm.")
                if not user["demo"]:
                    if STORE.locked(user):
                        raise auth.AuthError("This account is locked for 15 minutes after too many attempts.", 429)
                    STORE.throttle(self.ip())
                    code = f.get("code", "")
                    ok = STORE.check_totp(con, user, code) if user["totp"] else STORE.check_password(code, user["password"])
                    if not ok:
                        STORE.fail(con, user, self.ip(), "review delete failed (code)")
                        raise auth.AuthError("That code didn't work. Enter the current code from your authenticator app."
                                             if user["totp"] else "That password wasn't right.", 401)
            except auth.AuthError as error:
                con.commit()
                return self.send(error.status, {"error": str(error)})
            ws = self.workspace(session)
            wcon = ws.db()
            try:
                wcon.execute("PRAGMA secure_delete=ON")  # deleted rows are overwritten, not just marked free
                count = wcon.execute("SELECT COUNT(*) FROM file").fetchone()[0]
                marks = ",".join("?" * len(KEPT_ON_DELETE))
                removed = wcon.execute(f"DELETE FROM record WHERE key NOT IN ({marks})", KEPT_ON_DELETE).rowcount
                wcon.execute("DELETE FROM file")
                wcon.execute("DELETE FROM log")
                detail = f"{plural_text(removed, 'record')} and {plural_text(count, 'file')} permanently deleted"
                ws.log(wcon, "review deleted", detail, session["name"])
                wcon.commit()
                for path in ws.files.iterdir():
                    if path.is_file():
                        path.unlink(missing_ok=True)
                wcon.execute("VACUUM")
            finally:
                wcon.close()
            STORE.event(con, "review deleted", user, self.ip(), detail)
            con.commit()
        finally:
            con.close()
        return self.send(200, {"ok": True, "detail": detail})

    def save(self, con, ws, url, actor):
        if url.path != "/api/record":
            raise ValueError("unknown address")
        try:
            data = json.loads(self.body(MAX_RECORD))
        except RecursionError:
            raise ValueError("Unexpected request")
        if not isinstance(data, dict) or not isinstance(data.get("key"), str):
            raise ValueError("Unexpected request")
        key, value = data.get("key"), data.get("value")
        if not key.startswith(RECORD_TYPES) or len(key) > 120 or re.search(r"[\x00-\x1f\x7f]", key):
            raise ValueError("unknown record type")
        if key == "setting:logo" and value:
            check_logo(value)
        old = con.execute("SELECT value FROM record WHERE key=?", (key,)).fetchone()
        old = json.loads(old["value"]) if old else {}
        con.execute("INSERT OR REPLACE INTO record VALUES (?, ?)", (key, json.dumps(value)))
        changed = sorted(k for k in set(old) | set(value) if old.get(k) != value.get(k)) if isinstance(value, dict) else []
        status = f" → {value['status']}" if isinstance(value, dict) and "status" in changed else ""
        ws.log(con, "save", f"{key}{status}" + (f" ({', '.join(changed[:6])})" if changed and not status else ""), actor)
        return {"ok": True}

    def remove(self, con, ws, url, actor):
        query = parse_qs(url.query)

        def drop_file(file_id):
            (ws.files / file_id).unlink(missing_ok=True)
            con.execute("DELETE FROM file WHERE id=?", (file_id,))

        if url.path.startswith("/api/file/"):
            file_id = url.path.rsplit("/", 1)[1]
            row = con.execute("SELECT evidence_id, name FROM file WHERE id=?", (file_id,)).fetchone()
            if not row:
                raise ValueError("nothing to delete")
            drop_file(file_id)
            ws.log(con, "delete file", f"{row['evidence_id']}: {row['name']}", actor)
        elif url.path == "/api/record" and query.get("key", [""])[0].startswith(DELETABLE):
            key = query["key"][0]
            if not con.execute("SELECT 1 FROM record WHERE key=?", (key,)).fetchone():
                raise ValueError("nothing to delete")
            for row in con.execute("SELECT id FROM file WHERE evidence_id=?", (key,)).fetchall():
                drop_file(row["id"])
            con.execute("DELETE FROM record WHERE key=?", (key,))
            ws.log(con, "delete", key, actor)
        else:
            raise ValueError("nothing to delete")
        return {"ok": True}

    def post(self, con, ws, url, actor, session):
        path = url.path
        if path == "/api/upload":
            query = parse_qs(url.query)
            owner = query["evidence"][0]
            if session["role"] == "contributor":
                con.execute("BEGIN IMMEDIATE")
                row = con.execute("SELECT value FROM record WHERE key=?", ("req:" + owner,)).fetchone()
                task = json.loads(row[0]) if row else {}
                if owner not in evidence_ids() or task.get("contributorId") != session["user_id"] or task.get("status") == "Accepted":
                    self.discard(self.length())
                    raise ValueError("Choose an open request assigned to you.")
            is_record = owner.startswith(FILE_OWNERS) and con.execute("SELECT 1 FROM record WHERE key=?", (owner,)).fetchone()
            if not is_record and owner not in evidence_ids():
                raise ValueError("unknown evidence request")
            classification = query["classification"][0]
            if classification not in CLASSIFICATIONS:
                raise ValueError("choose a classification")
            dated = query.get("dated", [""])[0]
            file_id = ws.store_file(con, owner, re.sub(r"[\x00-\x1f\x7f]", "", query["name"][0])[-200:] or "file", classification, self.body(MAX_UPLOAD),
                                    covers=query.get("covers", [""])[0][:100], evidence_type=query.get("type", [""])[0],
                                    dated=dated if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dated) else "")
            if session["role"] == "contributor":
                task["status"] = "Received"
                con.execute("UPDATE record SET value=? WHERE key=?", (json.dumps(task), "req:" + owner))
            ws.log(con, "upload", f"{owner}: {Path(query['name'][0]).name}", actor)
            return {"id": file_id}, False
        if path == "/api/export/board.pdf":
            try:
                model = json.loads(self.body(MAX_RECORD))
            except RecursionError:
                raise ValueError("Unexpected request")
            row = con.execute("SELECT value FROM record WHERE key='setting:logo'").fetchone()
            logo = json.loads(row["value"]) if row else None
            body = board.build(model if isinstance(model, dict) else {}, logo.get("data") if isinstance(logo, dict) else None)
            name = ws.download_name("IS18-board-report", ".pdf")
            ws.log(con, "export", name, actor)
            return (body, name, "application/pdf"), True
        if path == "/api/engagement":
            return {"id": exchange.new_engagement_id()}, False
        packs = {"/api/exchange/requests": (exchange.build_requests, "IS18-audit-requests", ".json", "application/json", "send requests"),
                 "/api/exchange/feedback": (exchange.build_feedback, "IS18-audit-feedback", ".json", "application/json", "send feedback"),
                 "/api/exchange/response": (lambda c: self.response_pack(c, ws, actor), "IS18-audit-response", ".zip", "application/zip", "send response")}
        if path in packs:
            build, stem, suffix, kind, action = packs[path]
            body = build(con)
            ws.log(con, action, stem, actor)
            return (body, ws.download_name(stem, suffix), kind), True
        imports = {"/api/exchange/import-requests": (lambda c, b: exchange.import_requests(c, b, evidence_ids()), "receive requests", MAX_UPLOAD),
                   "/api/exchange/import-feedback": (exchange.import_feedback, "receive feedback", MAX_UPLOAD),
                   "/api/exchange/import-response": (lambda c, b: exchange.import_response(c, b, ws.store_file), "receive response", MAX_PACK)}
        if path in imports:
            apply, action, limit = imports[path]
            result = apply(con, self.body(limit))
            ws.log(con, action, json.dumps({k: v for k, v in result.items() if k != "problems"}), actor)
            return result, False
        raise ValueError("unknown address")

    def response_pack(self, con, ws, actor):
        row = con.execute("SELECT value FROM record WHERE key='setting:org'").fetchone()
        org = json.loads(row["value"]) if row else {}

        def files_for(owners):
            marks = ",".join("?" * len(owners))
            return [dict(r) for r in con.execute(f"SELECT * FROM file WHERE evidence_id IN ({marks}) ORDER BY uploaded", owners)]
        body, _ = exchange.build_response(con, files_for, lambda i: (ws.files / i).read_bytes(), org.get("name", "") or ws.name, actor)
        return body

    # -------------------------------------------------------------- linked workspaces

    def link_route(self, method, path, session):
        try:
            if path.startswith("/api/link/send/") and method == "POST":
                return self.send(200, self.link_send(session, path.rsplit("/", 1)[1]))
            con = STORE.db()
            try:
                result, note = self.link_action(con, method, path, session)
                con.commit()
            finally:
                con.close()
        except auth.AuthError as error:
            return self.send(error.status, {"error": str(error)})
        except (ValueError, KeyError) as error:
            return self.send(400, {"error": str(error)})
        for workspace_id, action, detail in note:  # record it in each workspace's own activity history
            ws = Workspace(STORE.workspace_folder(workspace_id))
            wcon = ws.db()
            ws.log(wcon, action, detail, session["name"])
            wcon.commit()
            wcon.close()
        return self.send(200, result)

    def link_action(self, con, method, path, session):
        user = STORE.user(con, session["user_id"])
        if user["role"] != "owner":
            raise auth.AuthError("Only the workspace owner can link or unlink workspaces. Ask them to do it.", 403)
        mine = user["workspace_id"]
        if path == "/api/link/code" and method == "POST":
            if STORE.workspace_row(con, mine)["kind"] not in ("internal", "external"):
                raise auth.AuthError("Only an auditor's workspace creates link codes. Enter the code your auditor gives you.", 403)
            wcon = self.workspace(session).db()
            engagement = exchange.records(wcon, "aud:engagement").get("aud:engagement", {})
            wcon.close()
            if not engagement.get("id"):
                raise ValueError("Create the engagement first, under Engagement.")
            code, expires = STORE.create_link_code(con, user)
            return {"code": code, "expires": expires}, [(mine, "link code created", "valid for 7 days")]
        if path == "/api/link/code" and method == "DELETE":
            STORE.cancel_link_code(con, user)
            return {"ok": True}, [(mine, "link code cancelled", "")]
        if path == "/api/link/accept" and method == "POST":
            link = STORE.accept_link_code(con, self.form().get("code", ""), user, self.ip())
            them = link.pop("partner_id")
            return link, [(mine, "linked", f"to {link['partner']}"), (them, "linked", f"to {STORE.workspace_row(con, mine)['name']}")]
        if path == "/api/link" and method == "DELETE":
            link = STORE.unlink(con, user, self.ip())
            return {"ok": True}, [(mine, "unlinked", f"from {link['partner']}"),
                                  (link["partner_id"], "unlinked", f"by {STORE.workspace_row(con, mine)['name']}")]
        raise ValueError("unknown address")

    def link_send(self, session, what):
        """Build a pack in this workspace and import it straight into the linked one, through the usual checks."""
        con = STORE.db()
        try:
            link = STORE.link_for(con, session["workspace_id"])
            kind = STORE.workspace_row(con, session["workspace_id"])["kind"]
        finally:
            con.close()
        if not link:
            raise auth.AuthError("This workspace isn't linked any more. Send a pack file instead, or link again.", 409)
        allowed = {"requests", "feedback"} if kind in ("internal", "external") else {"response"}
        if what not in allowed:
            raise ValueError("unknown address")
        con = STORE.db()
        partner_demo = bool(STORE.workspace_row(con, link["partner_id"])["demo_until"])
        con.close()
        mine = self.workspace(session)
        theirs = Workspace(STORE.workspace_folder(link["partner_id"]), link["partner"], DEMO_QUOTA if partner_demo else QUOTA)
        actor = session["name"]
        a, b = mine.db(), theirs.db()
        try:
            if what == "requests":
                result = exchange.import_requests(b, exchange.build_requests(a), evidence_ids())
                summary = f"{result['added']} new, {result['updated']} updated"
            elif what == "feedback":
                result = exchange.import_feedback(b, exchange.build_feedback(a))
                summary = f"{result['accepted']} accepted, {result['returned']} returned"
            else:
                ours = exchange.records(a, "setting:engagement").get("setting:engagement", {}).get("id")
                theirs_id = exchange.records(b, "aud:engagement").get("aud:engagement", {}).get("id")
                if ours != theirs_id:
                    raise ValueError(f"These requests are from a different engagement than the one {link['partner']} is working on now. "
                                     "Ask them to send their requests through the link, then respond to those.")
                result = exchange.import_response(b, self.response_pack(a, mine, actor), theirs.store_file)
                summary = f"{result['updated']} responses, {result['files']} files"
            mine.log(a, f"send {what} (linked)", f"to {link['partner']}: {summary}", actor)
            theirs.log(b, f"receive {what} (linked)", f"from {mine.name}: {summary}", actor)
            b.commit()
            a.commit()
        except Exception:
            a.rollback()
            b.rollback()
            theirs.discard_added()
            raise
        finally:
            a.close()
            b.close()
        return {**result, "partner": link["partner"]}

    # -------------------------------------------------------------- account and people

    def account(self, method, url, session):
        con = STORE.db()
        headers = {}
        try:
            result = self.account_action(con, method, url.path, session, headers)
            con.commit()
        except auth.AuthError as error:
            con.commit()
            return self.send(error.status, {"error": str(error)})
        finally:
            con.close()
        return self.send(200, result, headers=headers)

    def account_action(self, con, method, path, session, headers):
        user = STORE.user(con, session["user_id"])
        if user["demo"]:
            raise auth.AuthError("That isn't available in the demo. Create your own workspace to manage accounts and people.", 403)
        if path in ("/api/account/password", "/api/account/recovery") and STORE.locked(user):
            # Only the actions that check a password or code; a lock shouldn't stop a signed-in owner managing people.
            raise auth.AuthError("This account is locked for 15 minutes after too many attempts.", 429)
        if path == "/api/account/password" and method == "POST":
            STORE.throttle(self.ip())
            f = self.form()
            if not STORE.check_password(f.get("current", ""), user["password"]):
                STORE.fail(con, user, self.ip(), "password change failed")
                raise auth.AuthError("Your current password wasn't right.")
            auth.Store.validate_password(f.get("password", ""), user["email"], user["name"])
            con.execute("UPDATE user SET password=? WHERE id=?", (auth.Store.hash_password(f["password"]), user["id"]))
            con.execute("DELETE FROM session WHERE user_id=?", (user["id"],))
            STORE.event(con, "password changed", user, self.ip())
            self.workspace_event(user, "password changed", "")
            headers["Set-Cookie"] = self.cookie(STORE.start_session(con, user, "full", self.ip(), self.agent()))
            return {"ok": True}
        if path == "/api/account/recovery" and method == "POST":
            STORE.throttle(self.ip())
            if not STORE.check_totp(con, user, self.form().get("code", "")):
                STORE.fail(con, user, self.ip(), "recovery code refresh failed")
                raise auth.AuthError("That code didn't work. Use the newest code from your authenticator app.")
            STORE.event(con, "recovery codes replaced", user, self.ip())
            return {"recovery": STORE.new_recovery_codes(con, user["id"])}
        if path == "/api/account/signout-all" and method == "POST":
            con.execute("DELETE FROM session WHERE user_id=?", (user["id"],))
            STORE.event(con, "signed out everywhere", user, self.ip())
            headers["Set-Cookie"] = self.cookie("")
            return {"next": "/signin"}
        if session["role"] != "owner":
            raise auth.AuthError("Only workspace owners can manage people.", 403)
        if path == "/api/people/invite" and method == "POST":
            f = self.form()
            role = f.get("role", "member")
            if role not in ("owner", "member", "executive", "contributor"):
                raise auth.AuthError("Choose a valid role.")
            if role in ("executive", "contributor") and STORE.workspace_row(con, user["workspace_id"])["kind"] != "department":
                raise auth.AuthError("This role requires a department workspace.")
            email = f.get("email", "").strip()
            if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}", email):
                raise auth.AuthError("Enter a valid email address.")
            token = STORE.invite(con, user["workspace_id"], email, role, user["id"])
            self.workspace_event(user, "invited", f"{email} as {role}")
            return {"link": f"{PUBLIC_URL}/join#{token}", "expires": "7 days"}
        target_id = path.rsplit("/", 1)[1] if path.startswith("/api/people/") else ""
        target = STORE.user(con, target_id) if re.fullmatch(r"[0-9a-f]{32}", target_id) else None
        if not target or target["workspace_id"] != user["workspace_id"]:
            raise auth.AuthError("No such person in this workspace.", 404)
        if target["id"] == user["id"]:
            raise auth.AuthError("You can't do that to your own account here.")
        if method == "POST" and path.startswith("/api/people/reset/"):
            con.execute("DELETE FROM session WHERE user_id=?", (target["id"],))
            token = STORE.invite(con, user["workspace_id"], target["email"], target["role"], user["id"], user_id=target["id"])
            self.workspace_event(user, "reset sign-in", target["email"])
            return {"link": f"{PUBLIC_URL}/join#{token}", "expires": "7 days"}
        if method == "DELETE" and path.startswith("/api/people/"):
            con.execute("DELETE FROM session WHERE user_id=?", (target["id"],))
            con.execute("DELETE FROM recovery WHERE user_id=?", (target["id"],))
            con.execute("DELETE FROM reset WHERE user_id=?", (target["id"],))
            con.execute("DELETE FROM invite WHERE user_id=?", (target["id"],))
            con.execute("DELETE FROM user WHERE id=?", (target["id"],))
            STORE.event(con, "removed", user, self.ip(), target["email"])
            self.workspace_event(user, "removed", target["email"])
            return {"ok": True}
        raise auth.AuthError("Unknown request", 404)


def serve():
    """Starts the clean-up task and serves until stopped. Used by this file and by the Windows service."""
    threading.Thread(target=remove_old_demos, daemon=True).start()
    Server((BIND, PORT), Handler).serve_forever()


if __name__ == "__main__":
    if not SECURE:
        print("Note: running without HTTPS. Set ASSURE18_PUBLIC_URL to an https:// address when hosting (see docs/deploy.md).")
    if not mail.configured():
        print("Note: email is off, so people can't reset a forgotten password themselves. Set ASSURE18_SMTP_HOST and ASSURE18_SMTP_FROM (see docs/deploy.md).")
    print(f"Assure18 running at http://{'localhost' if BIND == '127.0.0.1' else BIND}:{PORT}  (data in {DATA})")
    serve()
