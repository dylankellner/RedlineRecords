"""Accounts, workspaces, sessions and two-factor authentication for hosted Assure18.

Security model
  * Every account belongs to one workspace. Each workspace's records and files live in their own folder and
    database, so a request can only ever reach the workspace of the signed-in user.
  * Passwords are hashed with scrypt (N=2^15, r=8, p=1) and a random salt.
  * Two-factor authentication (TOTP, RFC 6238) is required for every account. Codes cannot be reused.
    Ten single-use recovery codes are issued at enrolment; only their hashes are kept.
  * Sessions are random 256-bit tokens. Only a hash is stored. They expire after 30 minutes idle or
    12 hours in total, and a new token is issued when a sign-in completes.
  * Five failed attempts lock an account for 15 minutes. Each address is limited to 30 attempts in
    15 minutes. Error messages do not reveal whether an email address has an account.
  * Forgotten passwords are reset with an emailed single-use link (30 minutes, stored as a hash) plus the
    person's authenticator code or a recovery code, so access to an inbox alone is not enough.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import shutil
import sqlite3
import struct
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import qr

IDLE = timedelta(minutes=30)
ABSOLUTE = timedelta(hours=12)
PENDING = timedelta(minutes=10)
LOCK_AFTER, LOCK_FOR = 5, timedelta(minutes=15)
IP_LIMIT, IP_WINDOW = 30, 15 * 60
INVITE_FOR = timedelta(days=7)
RESET_FOR = timedelta(minutes=30)
RESET_GAP = timedelta(minutes=2)
DEMO_FOR = timedelta(hours=2)
LINK_FOR = timedelta(days=7)          # how long a link code can be used
DEMO_MAX = 200
KINDS = ("department", "internal", "external")
ISSUER = "Assure18"
COMMON = {"password", "password1", "password123", "qwerty", "letmein", "welcome", "admin", "iloveyou", "monkey",
          "dragon", "sunshine", "football", "123456", "12345678", "123456789", "1234567890", "abc123", "changeme",
          "queensland", "brisbane", "assure18", "is18", "cybersecurity", "security"}


class AuthError(ValueError):
    """A message that is safe to show to the person signing in."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc)


def stamp(moment=None):
    return (moment or now()).isoformat(timespec="seconds")


def parse(text):
    return datetime.fromisoformat(text)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------ storage

class Store:
    def __init__(self, folder):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "workspaces").mkdir(exist_ok=True)
        self.path = folder / "system.db"
        with self.db() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS workspace (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, created TEXT);
                CREATE TABLE IF NOT EXISTS user (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    name TEXT NOT NULL, password TEXT, totp TEXT, totp_pending TEXT, totp_last INTEGER DEFAULT 0,
                    workspace_id TEXT NOT NULL, role TEXT NOT NULL, created TEXT, failed INTEGER DEFAULT 0,
                    locked_until TEXT, last_signin TEXT);
                CREATE TABLE IF NOT EXISTS recovery (user_id TEXT, hash TEXT, used TEXT);
                CREATE TABLE IF NOT EXISTS session (hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, stage TEXT NOT NULL,
                    created TEXT, seen TEXT, ip TEXT, agent TEXT);
                CREATE TABLE IF NOT EXISTS invite (hash TEXT PRIMARY KEY, workspace_id TEXT, email TEXT, role TEXT,
                    user_id TEXT, created_by TEXT, expires TEXT, used TEXT);
                CREATE TABLE IF NOT EXISTS reset (hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created TEXT, expires TEXT, used TEXT);
                CREATE TABLE IF NOT EXISTS event (at TEXT, user_id TEXT, workspace_id TEXT, ip TEXT, action TEXT, detail TEXT);
                CREATE TABLE IF NOT EXISTS link (auditor_ws TEXT PRIMARY KEY, department_ws TEXT NOT NULL UNIQUE,
                    created TEXT, auditor_by TEXT, department_by TEXT);
                CREATE TABLE IF NOT EXISTS link_code (hash TEXT PRIMARY KEY, auditor_ws TEXT NOT NULL, created_by TEXT,
                    expires TEXT, used TEXT);
            """)
            # Columns added after the first release.
            if "demo" not in {r[1] for r in con.execute("PRAGMA table_info(user)")}:
                con.execute("ALTER TABLE user ADD COLUMN demo INTEGER DEFAULT 0")
            if "demo_until" not in {r[1] for r in con.execute("PRAGMA table_info(workspace)")}:
                con.execute("ALTER TABLE workspace ADD COLUMN demo_until TEXT")
        self._attempts = {}
        self._lock = threading.Lock()

    def db(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def workspace_folder(self, workspace_id):
        if not re.fullmatch(r"[0-9a-f]{32}", workspace_id or ""):
            raise AuthError("Unknown workspace", 403)
        return self.folder / "workspaces" / workspace_id

    def event(self, con, action, user=None, ip="", detail="", workspace_id=None):
        con.execute("INSERT INTO event VALUES (?, ?, ?, ?, ?, ?)",
                    (stamp(), user["id"] if user else None, workspace_id or (user["workspace_id"] if user else None), ip, action, detail))

    # -------------------------------------------------------------- throttling

    def throttle(self, ip, limit=IP_LIMIT, window=IP_WINDOW, message="Too many attempts. Wait 15 minutes and try again."):
        """Limits attempts per address, in memory."""
        with self._lock:
            t = time.monotonic()
            recent = [s for s in self._attempts.get(ip, []) if t - s < window]
            if len(recent) >= limit:
                raise AuthError(message, 429)
            recent.append(t)
            self._attempts[ip] = recent
            if len(self._attempts) > 50_000:  # a flood of different addresses: forget the oldest
                for key in sorted(self._attempts, key=lambda k: self._attempts[k][-1])[:10_000]:
                    del self._attempts[key]

    # -------------------------------------------------------------- passwords

    @staticmethod
    def hash_password(password):
        salt = secrets.token_bytes(16)
        key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, maxmem=2 ** 26, dklen=32)
        return f"scrypt$32768$8$1${salt.hex()}${key.hex()}"

    @staticmethod
    def check_password(password, stored):
        try:
            _, n, r, p, salt, key = (stored or "").split("$")
        except ValueError:
            # Still do the work, so a missing account takes as long as a wrong password.
            hashlib.scrypt(password.encode(), salt=b"0" * 16, n=2 ** 15, r=8, p=1, maxmem=2 ** 26, dklen=32)
            return False
        test = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), maxmem=2 ** 26, dklen=32)
        return hmac.compare_digest(test.hex(), key)

    @staticmethod
    def validate_identity(email, name):
        email, name = (email or "").strip(), re.sub(r"[\x00-\x1f\x7f]", "", name or "").strip()[:80]
        if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}", email):
            raise AuthError("Enter a valid email address.")
        if not name:
            raise AuthError("Enter your name.")
        return email, name

    @staticmethod
    def validate_password(password, email="", name=""):
        if len(password) < 12:
            raise AuthError("Use at least 12 characters. A short phrase of three or four words works well.")
        if len(password) > 256:
            raise AuthError("Use 256 characters or fewer.")
        lowered = password.lower()
        if lowered in COMMON or len(set(lowered)) < 5:
            raise AuthError("That password is too easy to guess. Try a short phrase of unrelated words.")
        local = email.split("@")[0].lower()
        if (len(local) >= 4 and local in lowered) or (name and len(name) >= 4 and name.lower() in lowered):
            raise AuthError("Don't include your name or email address in your password.")

    # -------------------------------------------------------------- TOTP

    @staticmethod
    def totp(secret, step):
        key = base64.b32decode(secret)
        mac = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
        offset = mac[-1] & 15
        return f"{(struct.unpack('>I', mac[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"

    def check_totp(self, con, user, code, secret=None):
        code = re.sub(r"\s", "", code or "")
        if not re.fullmatch(r"\d{6}", code):
            return False
        secret = secret or user["totp"]
        step = int(time.time()) // 30
        for candidate in (step - 1, step, step + 1):
            if candidate > (user["totp_last"] or 0) and hmac.compare_digest(self.totp(secret, candidate), code):
                con.execute("UPDATE user SET totp_last=? WHERE id=?", (candidate, user["id"]))
                return True
        return False

    def use_recovery(self, con, user, code):
        code = re.sub(r"[^a-z0-9]", "", (code or "").lower())
        if len(code) != 10:
            return False
        for row in con.execute("SELECT rowid, hash FROM recovery WHERE user_id=? AND used IS NULL", (user["id"],)).fetchall():
            if hmac.compare_digest(row["hash"], digest(code)):
                con.execute("UPDATE recovery SET used=? WHERE rowid=?", (stamp(), row["rowid"]))
                return True
        return False

    def new_recovery_codes(self, con, user_id):
        alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
        codes = ["".join(secrets.choice(alphabet) for _ in range(10)) for _ in range(10)]
        con.execute("DELETE FROM recovery WHERE user_id=?", (user_id,))
        con.executemany("INSERT INTO recovery VALUES (?, ?, NULL)", [(user_id, digest(c)) for c in codes])
        return [f"{c[:5]}-{c[5:]}" for c in codes]

    def enrolment(self, con, user):
        """A new authenticator secret, held as pending until a code from it is confirmed."""
        secret = user["totp_pending"]
        if not secret:
            secret = base64.b32encode(secrets.token_bytes(20)).decode()
            con.execute("UPDATE user SET totp_pending=? WHERE id=?", (secret, user["id"]))
        uri = f"otpauth://totp/{quote(ISSUER)}:{quote(user['email'])}?secret={secret}&issuer={quote(ISSUER)}"
        image = "data:image/svg+xml;base64," + base64.b64encode(qr.svg(uri).encode()).decode()
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "qr": image, "account": user["email"]}

    # -------------------------------------------------------------- sessions

    def start_session(self, con, user, stage, ip, agent):
        token = secrets.token_urlsafe(32)
        con.execute("INSERT INTO session VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (digest(token), user["id"], stage, stamp(), stamp(), ip, (agent or "")[:200]))
        return token

    def session(self, con, token, stages=("full",)):
        """The session and user for a token, or None. Expired sessions are removed."""
        if not token:
            return None
        row = con.execute("SELECT s.*, s.created AS s_created, u.* FROM session s JOIN user u ON u.id = s.user_id WHERE s.hash=?",
                          (digest(token),)).fetchone()
        if not row:
            return None
        t = now()
        limit = PENDING if row["stage"] != "full" else IDLE
        if t - parse(row["seen"]) > limit or t - parse(row["s_created"]) > ABSOLUTE:
            con.execute("DELETE FROM session WHERE hash=?", (digest(token),))
            return None
        if row["stage"] not in stages:
            return None
        if row["stage"] == "full" and t - parse(row["seen"]) > timedelta(seconds=60):
            con.execute("UPDATE session SET seen=? WHERE hash=?", (stamp(t), digest(token)))
        return row

    def end_session(self, con, token):
        con.execute("DELETE FROM session WHERE hash=?", (digest(token or ""),))

    def promote(self, con, token, user, ip, agent):
        """Completes a sign-in: the pending token is replaced, so a token seen before sign-in is useless after."""
        self.end_session(con, token)
        con.execute("UPDATE user SET failed=0, locked_until=NULL, last_signin=? WHERE id=?", (stamp(), user["id"]))
        return self.start_session(con, user, "full", ip, agent)

    # -------------------------------------------------------------- accounts

    def user_by_email(self, con, email):
        return con.execute("SELECT * FROM user WHERE email=?", (email.strip(),)).fetchone()

    def user(self, con, user_id):
        return con.execute("SELECT * FROM user WHERE id=?", (user_id,)).fetchone()

    def locked(self, user):
        return user and user["locked_until"] and parse(user["locked_until"]) > now()

    def fail(self, con, user, ip, action):
        if not user:
            return
        failed = (user["failed"] or 0) + 1
        locked = stamp(now() + LOCK_FOR) if failed >= LOCK_AFTER else None
        con.execute("UPDATE user SET failed=?, locked_until=COALESCE(?, locked_until) WHERE id=?",
                    (0 if locked else failed, locked, user["id"]))
        self.event(con, action, user, ip, "account locked for 15 minutes" if locked else f"attempt {failed}")

    def create_workspace(self, con, name, kind, legacy=None, demo_until=None):
        workspace_id = secrets.token_hex(16)
        con.execute("INSERT INTO workspace (id, name, kind, created, demo_until) VALUES (?, ?, ?, ?, ?)",
                    (workspace_id, name, kind, stamp(), demo_until))
        folder = self.workspace_folder(workspace_id)
        if legacy and (legacy / "assure18.db").exists() and not con.execute("SELECT 1 FROM workspace WHERE id != ?", (workspace_id,)).fetchone():
            # The first workspace on a server that ran the single-user version takes over its data.
            folder.mkdir(parents=True)
            shutil.move(str(legacy / "assure18.db"), folder / "assure18.db")
            if (legacy / "files").exists():
                shutil.move(str(legacy / "files"), folder / "files")
        return workspace_id

    def create_user(self, con, email, name, password, workspace_id, role):
        email, name = self.validate_identity(email, name)
        self.validate_password(password, email, name)
        if self.user_by_email(con, email):
            raise AuthError("That email address can't be used. If it's yours, sign in instead.")
        user_id = secrets.token_hex(16)
        con.execute("INSERT INTO user (id, email, name, password, workspace_id, role, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, email, name, self.hash_password(password), workspace_id, role, stamp()))
        return self.user(con, user_id)

    def people(self, con, workspace_id):
        rows = con.execute("SELECT id, email, name, role, created, last_signin, totp IS NOT NULL AS enrolled FROM user "
                           "WHERE workspace_id=? ORDER BY name", (workspace_id,)).fetchall()
        invites = con.execute("SELECT email, role, expires FROM invite WHERE workspace_id=? AND used IS NULL AND user_id IS NULL "
                              "AND expires > ? ORDER BY expires", (workspace_id, stamp())).fetchall()
        return {"people": [dict(r) for r in rows], "invites": [dict(r) for r in invites]}

    def invite(self, con, workspace_id, email, role, created_by, user_id=None):
        token = secrets.token_urlsafe(32)
        con.execute("INSERT INTO invite VALUES (?, ?, ?, ?, ?, ?, ?, NULL)",
                    (digest(token), workspace_id, email.strip(), role, user_id, created_by, stamp(now() + INVITE_FOR)))
        return token

    def open_invite(self, con, token):
        row = con.execute("SELECT i.*, w.name AS workspace_name, w.kind FROM invite i JOIN workspace w ON w.id=i.workspace_id "
                          "WHERE i.hash=? AND i.used IS NULL AND i.expires > ?", (digest(token or ""), stamp())).fetchone()
        if not row:
            raise AuthError("This link has expired or has already been used. Ask for a new one.", 404)
        return row

    # -------------------------------------------------------------- forgotten passwords

    def start_reset(self, con, user):
        """A new reset link token, or None if one was sent in the last 2 minutes (so nobody can flood an inbox).
        Any earlier link for the same person stops working."""
        recent = con.execute("SELECT 1 FROM reset WHERE user_id=? AND created > ?", (user["id"], stamp(now() - RESET_GAP))).fetchone()
        if recent:
            return None
        con.execute("UPDATE reset SET used=? WHERE user_id=? AND used IS NULL", (stamp(), user["id"]))
        token = secrets.token_urlsafe(32)
        con.execute("INSERT INTO reset VALUES (?, ?, ?, ?, NULL)", (digest(token), user["id"], stamp(), stamp(now() + RESET_FOR)))
        return token

    def open_reset(self, con, token):
        row = con.execute("SELECT r.hash, u.* FROM reset r JOIN user u ON u.id = r.user_id WHERE r.hash=? AND r.used IS NULL AND r.expires > ?",
                          (digest(token or ""), stamp())).fetchone()
        if not row:
            raise AuthError("This link has expired or has already been used. Ask for a new one.", 404)
        return row

    def finish_reset(self, con, user, password):
        """Sets the new password, ends every session and uses up every reset link for the person."""
        con.execute("UPDATE user SET password=?, failed=0, locked_until=NULL WHERE id=?", (self.hash_password(password), user["id"]))
        con.execute("DELETE FROM session WHERE user_id=?", (user["id"],))
        con.execute("UPDATE reset SET used=? WHERE user_id=? AND used IS NULL", (stamp(), user["id"]))

    # -------------------------------------------------------------- demo workspaces

    def create_demo(self, con, kind, workspace_name, person):
        """A throwaway workspace and account with no password, deleted after DEMO_FOR. Never takes over legacy data."""
        self.remove_expired_demos(con)
        active = con.execute("SELECT COUNT(*) FROM workspace WHERE demo_until IS NOT NULL").fetchone()[0]
        if active >= DEMO_MAX:
            raise AuthError("The demo is busy right now. Try again in a few minutes.", 503)
        workspace_id = self.create_workspace(con, workspace_name, kind, demo_until=stamp(now() + DEMO_FOR))
        user_id = secrets.token_hex(16)
        con.execute("INSERT INTO user (id, email, name, workspace_id, role, created, demo) VALUES (?, ?, ?, ?, 'owner', ?, 1)",
                    (user_id, f"demo-{user_id[:12]}@demo.invalid", person, workspace_id, stamp()))
        return self.user(con, user_id)

    def delete_workspace(self, con, workspace_id):
        users = [r["id"] for r in con.execute("SELECT id FROM user WHERE workspace_id=?", (workspace_id,))]
        for table in ("session", "recovery", "reset"):
            con.executemany(f"DELETE FROM {table} WHERE user_id=?", [(u,) for u in users])
        con.execute("DELETE FROM invite WHERE workspace_id=?", (workspace_id,))
        con.execute("DELETE FROM link WHERE auditor_ws=? OR department_ws=?", (workspace_id, workspace_id))
        con.execute("DELETE FROM link_code WHERE auditor_ws=?", (workspace_id,))
        con.execute("DELETE FROM user WHERE workspace_id=?", (workspace_id,))
        con.execute("DELETE FROM workspace WHERE id=?", (workspace_id,))
        shutil.rmtree(self.workspace_folder(workspace_id), ignore_errors=True)

    # -------------------------------------------------------------- linked workspaces
    # An auditor's workspace and a department's workspace on the same server can be linked, so packs go straight from
    # one to the other instead of as files. A link lets each side send what it chooses to send, through the same checks
    # as an imported pack. It never lets either side read the other's workspace.

    def workspace_row(self, con, workspace_id):
        return con.execute("SELECT * FROM workspace WHERE id=?", (workspace_id,)).fetchone()

    def link_for(self, con, workspace_id):
        """The link this workspace is part of, described from its side, or None."""
        row = con.execute("SELECT * FROM link WHERE auditor_ws=? OR department_ws=?", (workspace_id, workspace_id)).fetchone()
        if not row:
            return None
        auditor = row["auditor_ws"] == workspace_id
        partner = self.workspace_row(con, row["department_ws"] if auditor else row["auditor_ws"])
        if not partner:
            return None
        return {"partner_id": partner["id"], "partner": partner["name"], "partnerKind": kind_label(partner["kind"]),
                "since": row["created"], "by": row["auditor_by"] if auditor else row["department_by"],
                "partnerBy": row["department_by"] if auditor else row["auditor_by"]}

    def pending_link_code(self, con, workspace_id):
        row = con.execute("SELECT expires FROM link_code WHERE auditor_ws=? AND used IS NULL AND expires > ? ORDER BY expires DESC",
                          (workspace_id, stamp())).fetchone()
        return row["expires"] if row else None

    def create_link_code(self, con, user):
        ws = self.workspace_row(con, user["workspace_id"])
        if ws["kind"] not in ("internal", "external"):
            raise AuthError("Only an auditor's workspace creates link codes. Enter the code your auditor gives you.", 403)
        if self.link_for(con, ws["id"]):
            raise AuthError("This workspace is already linked. Unlink it first.", 409)
        letters = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        chars = "".join(secrets.choice(letters) for _ in range(20))
        code = "-".join(chars[i:i + 5] for i in range(0, 20, 5))
        con.execute("DELETE FROM link_code WHERE auditor_ws=?", (ws["id"],))
        expires = stamp(now() + LINK_FOR)
        con.execute("INSERT INTO link_code VALUES (?, ?, ?, ?, NULL)", (digest(normal_code(code)), ws["id"], user["name"], expires))
        self.event(con, "link code created", user)
        return code, expires

    def cancel_link_code(self, con, user):
        con.execute("DELETE FROM link_code WHERE auditor_ws=? AND used IS NULL", (user["workspace_id"],))

    def accept_link_code(self, con, code, user, ip=""):
        ws = self.workspace_row(con, user["workspace_id"])
        if ws["kind"] != "department":
            raise AuthError("Link codes are entered in the department's workspace.", 403)
        self.throttle("link:" + ip, 10, 3600, "Too many link codes tried. Wait an hour and try again.")
        if self.link_for(con, ws["id"]):
            raise AuthError("This workspace is already linked to an auditor. Unlink it first.", 409)
        row = con.execute("SELECT * FROM link_code WHERE hash=?", (digest(normal_code(code)),)).fetchone()
        if not row or row["used"] or row["expires"] < stamp():
            self.event(con, "link code refused", user, ip)
            raise AuthError("That code didn't work. It may have been typed wrongly, used already, or expired. Ask your auditor for a new one.")
        auditor = self.workspace_row(con, row["auditor_ws"])
        if not auditor or self.link_for(con, auditor["id"]):
            raise AuthError("That auditor's workspace is already linked to another department.", 409)
        if bool(auditor["demo_until"]) != bool(ws["demo_until"]):
            raise AuthError("A demo workspace can only be linked to another demo workspace.", 403)
        con.execute("UPDATE link_code SET used=? WHERE hash=?", (stamp(), row["hash"]))
        con.execute("INSERT INTO link VALUES (?, ?, ?, ?, ?)", (auditor["id"], ws["id"], stamp(), row["created_by"], user["name"]))
        self.event(con, "linked", user, ip, auditor["name"])
        self.event(con, "linked", None, ip, ws["name"], workspace_id=auditor["id"])
        return self.link_for(con, ws["id"])

    def unlink(self, con, user, ip=""):
        link = self.link_for(con, user["workspace_id"])
        if not link:
            raise AuthError("This workspace isn't linked.", 404)
        con.execute("DELETE FROM link WHERE auditor_ws=? OR department_ws=?", (user["workspace_id"], user["workspace_id"]))
        self.event(con, "unlinked", user, ip, link["partner"])
        self.event(con, "unlinked", None, ip, f"by {user['name']}", workspace_id=link["partner_id"])
        return link

    def remove_expired_demos(self, con):
        for row in con.execute("SELECT id FROM workspace WHERE demo_until IS NOT NULL AND demo_until < ?", (stamp(),)).fetchall():
            self.delete_workspace(con, row["id"])

    def housekeeping(self, con):
        """Removes sessions, links and codes that can no longer be used, so the database only holds live secrets,
        and forgets old attempt counts so the throttle's memory can't grow without limit."""
        t = now()
        con.execute("DELETE FROM session WHERE created < ? OR (stage = 'full' AND seen < ?) OR (stage != 'full' AND seen < ?)",
                    (stamp(t - ABSOLUTE), stamp(t - IDLE), stamp(t - PENDING)))
        for table in ("invite", "reset", "link_code"):
            con.execute(f"DELETE FROM {table} WHERE expires < ?", (stamp(t - timedelta(days=1)),))
        with self._lock:
            m = time.monotonic()
            for key in [k for k, v in self._attempts.items() if not v or m - v[-1] > 3600]:
                del self._attempts[key]


def normal_code(code):
    return "".join(ch for ch in str(code).upper() if ch.isalnum())


def kind_label(kind):
    return {"department": "Department team", "internal": "Internal audit", "external": "External audit"}.get(kind, kind)


def describe_user(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"], "demo": bool(row["demo"])}


def to_json(value):
    return json.dumps(value).encode()
