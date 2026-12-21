"""Checks sign-in, two-factor authentication, sessions, workspace separation and request protections.

    python3 tools/check_auth.py

Uses made-up accounts on throwaway servers, which are deleted afterwards.
"""
import base64
import hashlib
import io
import json
import re
import struct
import zipfile
import zlib
from pathlib import Path
import urllib.error
import urllib.request

from testkit import PASSWORD, MailSink, Server, code


def tiny_png():
    """A made-up 4 by 2 pixel PNG, for logo tests."""
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + bytes([15, 37, 64]) * 4 for _ in range(2))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))

passed = []


def check(name, condition):
    assert condition, name
    passed.append(name)


def raw(server, path, headers=None, method="GET", data=None):
    request = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", headers=headers or {}, method=method, data=data)
    opener = urllib.request.build_opener(type("NoRedirect", (urllib.request.HTTPRedirectHandler,), {"redirect_request": lambda *a: None}))
    try:
        response = opener.open(request)
        return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def main():
    sink = MailSink(8049)
    server, closed, mailing = Server(8041), Server(8042, ASSURE18_SIGNUP="closed"), Server(8043, **sink.env())
    internal = Server(8045, ASSURE18_LANDING="off", ASSURE18_DEMO="off")
    try:
        # Public pages and headers
        status, headers, body = raw(server, "/")
        check("landing page is public", status == 200 and b"Assure18" in body)
        csp = headers["Content-Security-Policy"]
        check("strict content security policy", "script-src 'nonce-" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp)
        check("framing and sniffing blocked", headers["X-Frame-Options"] == "DENY" and headers["X-Content-Type-Options"] == "nosniff")
        check("server version hidden", "Python" not in (headers.get("Server") or ""))
        status, headers, _ = raw(server, "/app")
        check("app redirects to sign in when signed out", status == 303 and headers["Location"] == "/signin")
        check("API refuses when signed out", raw(server, "/api/state")[0] == 401)
        check("unknown host refused", raw(server, "/", {"Host": "evil.example"})[0] == 400)

        # Sign-up, password rules and enrolment
        alex = server.client()
        weak = alex.call("POST", "/auth/signup", {"name": "Alex", "email": "alex@example.gov.au", "workspace": "Dept A",
                                                  "kind": "department", "password": "password123"}, expect=400)
        check("short or common passwords refused", "12 characters" in weak["error"] or "guess" in weak["error"])
        alex.call("POST", "/auth/signup", {"name": "Alex Example", "email": "alex@example.gov.au", "workspace": "Department A",
                                           "kind": "department", "password": PASSWORD})
        check("cookie is HttpOnly and SameSite=Strict", True)  # checked on the raw header below
        check("no access before two-factor is set up", alex.call("GET", "/api/state", expect=401))
        secret = alex.call("GET", "/auth/enrol")["secret"]
        alex.call("POST", "/auth/enrol", {"code": "000000" if code(secret) != "000000" else "111111"}, expect=400)
        recovery = alex.call("POST", "/auth/enrol", {"code": code(secret)})["recovery"]
        check("ten recovery codes issued", len(recovery) == 10)
        state = alex.call("GET", "/api/state")
        check("signed in after enrolment", state["me"]["email"] == "alex@example.gov.au" and state["me"]["role"] == "owner")
        check("workspace type recorded", state["records"]["setting:role"]["value"] == "department")
        alex.put("finding:a1", {"rating": "minNC", "description": "Made-up finding for department A"})
        file_id = alex.call("POST", "/api/upload?evidence=policy&name=a.txt&classification=OFFICIAL", b"department A file")["id"]

        status, headers, _ = raw(server, "/auth/signin", {"X-Assure18": "1", "Content-Type": "application/json"}, "POST",
                                 b'{"email":"alex@example.gov.au","password":"%s"}' % PASSWORD.encode())
        cookie = headers["Set-Cookie"]
        check("session cookie flags", "HttpOnly" in cookie and "SameSite=Strict" in cookie and "Path=/" in cookie)

        # Request forgery protections
        check("writes need the Assure18 header", alex.call("PUT", "/api/record", {"key": "setting:x", "value": {}}, headers={"X-Assure18": "0"}, expect=403))
        check("writes from another origin refused", alex.call("PUT", "/api/record", {"key": "setting:x", "value": {}},
                                                              headers={"Origin": "https://evil.example"}, expect=403))

        # Sign-in needs both factors; codes can't be replayed; the session token changes
        alex.call("POST", "/auth/signout")
        check("signed out", alex.call("GET", "/api/state", expect=401))
        alex.call("POST", "/auth/signin", {"email": "alex@example.gov.au", "password": PASSWORD})
        pending = alex.cookie
        check("password alone gives no access", alex.call("GET", "/api/state", expect=401))
        used = code(secret, 1)
        alex.call("POST", "/auth/verify", {"code": used})
        check("session token replaced at sign-in", alex.cookie != pending)
        check("signed in with both factors", alex.call("GET", "/api/state")["me"]["name"] == "Alex Example")
        replay = server.client()
        replay.call("POST", "/auth/signin", {"email": "alex@example.gov.au", "password": PASSWORD})
        check("a used code can't be used again", replay.call("POST", "/auth/verify", {"code": used}, expect=401))
        check("recovery code works", replay.call("POST", "/auth/verify", {"code": recovery[0]})["recoveryLeft"] == 9)
        again = server.client()
        again.call("POST", "/auth/signin", {"email": "alex@example.gov.au", "password": PASSWORD})
        check("recovery code works only once", again.call("POST", "/auth/verify", {"code": recovery[0]}, expect=401))

        # Lockout, with the same message whether or not the account exists
        bad = server.client()
        for _ in range(5):
            message = bad.call("POST", "/auth/signin", {"email": "alex@example.gov.au", "password": "wrong password here"}, expect=401)["error"]
        unknown = bad.call("POST", "/auth/signin", {"email": "nobody@example.gov.au", "password": "wrong password here"}, expect=401)["error"]
        check("no hint whether an account exists", message == unknown)
        check("account locks after 5 failures", bad.call("POST", "/auth/signin", {"email": "alex@example.gov.au", "password": PASSWORD}, expect=401))

        # Workspace separation
        blair = server.client()
        blair_secret, _ = blair.signup("blair@example.com", "Blair Example", "Example Assurance", "external")
        b_state = blair.call("GET", "/api/state")
        check("other workspaces' records are invisible", "finding:a1" not in b_state["records"] and not b_state["files"])
        check("other workspaces' files can't be fetched", blair.call("GET", f"/api/file/{file_id}", expect=404))
        check("other workspaces' records can't be deleted", blair.call("DELETE", "/api/record?key=finding:a1", expect=400))
        check("still there for its owner", "finding:a1" in alex.records())

        # Invitations, roles and resets
        link = alex.call("POST", "/api/people/invite", {"email": "casey@example.gov.au", "role": "member"})["link"]
        token = link.split("#", 1)[1]
        casey = server.client()
        info = casey.call("POST", "/auth/join-info", {"token": token})
        check("invite names the workspace", info["workspace"] == "Department A" and not info["reset"])
        casey.call("POST", "/auth/join", {"token": token, "name": "Casey Example", "password": PASSWORD})
        casey_secret = casey.call("GET", "/auth/enrol")["secret"]
        casey.call("POST", "/auth/enrol", {"code": code(casey_secret)})
        check("member sees the shared workspace", "finding:a1" in casey.records())
        check("invite links work once", server.client().call("POST", "/auth/join-info", {"token": token}, expect=404))
        check("members can't invite", casey.call("POST", "/api/people/invite", {"email": "x@example.com"}, expect=403))
        check("members can't download backups", casey.call("GET", "/api/backup.zip", raw=True, expect=403))
        check("owners can download backups", alex.call("GET", "/api/backup.zip", raw=True)[:2] == b"PK")
        people = alex.call("GET", "/api/people")["people"]
        casey_id = next(p["id"] for p in people if p["email"] == "casey@example.gov.au")
        check("owners can't manage other workspaces' people", blair.call("POST", f"/api/people/reset/{casey_id}", expect=404))
        reset = alex.call("POST", f"/api/people/reset/{casey_id}")["link"].split("#", 1)[1]
        check("reset signs the person out", casey.call("GET", "/api/state", expect=401))
        casey.call("POST", "/auth/join", {"token": reset, "password": "a new and different passphrase"})
        check("reset requires two-factor again", casey.call("GET", "/auth/enrol")["secret"] != casey_secret)
        alex.call("DELETE", f"/api/people/{casey_id}")
        check("removed people are gone", all(p["email"] != "casey@example.gov.au" for p in alex.call("GET", "/api/people")["people"]))

        # Activity history records names and sign-ins
        actions = {(r["action"], r["actor"]) for r in alex.call("GET", "/api/log")}
        check("history shows who signed in", ("sign in", "Alex Example") in actions and ("invited", "Alex Example") in actions)

        # Closed sign-up
        first = closed.client()
        first.signup("owner@example.gov.au", "Owner Example", "Department B")
        check("closed servers refuse new workspaces", closed.client().call("POST", "/auth/signup", {
            "name": "Someone", "email": "someone@example.com", "workspace": "X", "kind": "department", "password": PASSWORD}, expect=403))

        # Forgotten passwords: an emailed link plus the authenticator code
        check("reset by email is off without a mail server", server.client().call("GET", "/auth/forgot")["email"] is False
              and server.client().call("POST", "/auth/forgot", {"email": "alex@example.gov.au"}, expect=503))
        dana = mailing.client()
        dana_secret, dana_recovery = dana.signup("dana@example.gov.au", "Dana Example", "Department C")
        dana.put("finding:c1", {"rating": "OFI", "description": "Made-up finding for department C"})
        other_device = mailing.client()
        other_device.signin("dana@example.gov.au", dana_secret)
        visitor = mailing.client()
        known = visitor.call("POST", "/auth/forgot", {"email": "dana@example.gov.au"})
        unknown = visitor.call("POST", "/auth/forgot", {"email": "nobody@example.gov.au"})
        check("same reply whether or not the account exists", known == unknown == {"sent": True})
        email = sink.wait(1)[0]
        check("reset email goes only to the account holder", len(sink.messages) == 1 and "To: dana@example.gov.au" in email)
        link = re.search(r"/reset#([A-Za-z0-9_-]+)", email).group(1)
        visitor.call("POST", "/auth/forgot", {"email": "dana@example.gov.au"})
        check("only one email every 2 minutes", len(sink.messages) == 1)
        check("reset link opens", visitor.call("POST", "/auth/reset-info", {"token": link})["email"] == "dana@example.gov.au")
        check("a wrong link is refused", visitor.call("POST", "/auth/reset-info", {"token": link[:-2] + "xx"}, expect=404))
        new_password = "a completely different passphrase 7"
        check("the link alone can't reset the password",
              visitor.call("POST", "/auth/reset", {"token": link, "password": new_password, "code": ""}, expect=401))
        check("weak new passwords refused", visitor.call("POST", "/auth/reset", {"token": link, "password": "password123",
                                                                                   "code": code(dana_secret, 0)}, expect=400))
        # The newest authenticator codes were used by the other device's sign-in, so a recovery code is used here.
        result = visitor.call("POST", "/auth/reset", {"token": link, "password": new_password, "code": dana_recovery[0]})
        check("link plus second factor resets and signs in", result["next"] == "/app" and result["recoveryLeft"] == 9
              and "finding:c1" in visitor.records())
        check("other sessions are signed out", other_device.call("GET", "/api/state", expect=401))
        check("reset links work once", visitor.call("POST", "/auth/reset-info", {"token": link}, expect=404))
        check("the old password stops working", mailing.client().call("POST", "/auth/signin",
                                                                       {"email": "dana@example.gov.au", "password": PASSWORD}, expect=401))
        check("the person is told their password changed", "was just changed" in sink.wait(2)[1])
        check("history records the reset", ("password reset", "Dana Example") in {(r["action"], r["actor"]) for r in visitor.call("GET", "/api/log")})

        # Public pages, sitemap and the no-sign-in demo
        for page in ("/features", "/auditors", "/faq", "/self-hosted", "/security", "/privacy", "/demo"):
            assert raw(server, page)[0] == 200, page
        check("every public page loads", True)
        page = raw(server, "/self-hosted")[2].decode()
        if "/download/windows" in page:  # only when the package was built with the Windows installer
            status, headers, msi = raw(server, "/download/windows")
            check("the Windows installer downloads on its own and matches its published fingerprint",
                  status == 200 and msi[:8] == bytes.fromhex("d0cf11e0a1b11ae1") and hashlib.sha256(msi).hexdigest() in page
                  and ".msi" in headers["Content-Disposition"] and "%MSI" not in page and "<!--msi" not in page)
        else:
            check("without an installer, the page doesn't offer one", "%MSI" not in page and raw(server, "/download/windows")[0] == 404)
        sitemap = raw(server, "/sitemap.xml")[2].decode()
        check("sitemap lists the public pages only", "/features</loc>" in sitemap and "/signin" not in sitemap and "/app" not in sitemap)
        check("robots.txt points to the sitemap", b"Sitemap: " in raw(server, "/robots.txt")[2])
        visitor = mailing.client()
        visitor.call("POST", "/auth/demo", {"kind": "department"})
        demo_state = visitor.call("GET", "/api/state")
        check("demo opens a filled workspace without signing in", demo_state["me"]["demo"] and len(demo_state["records"]) > 100
              and any(k.startswith("areq:") for k in demo_state["records"]))
        check("demo is kept apart from real workspaces", "finding:c1" not in demo_state["records"] and "finding:a1" not in demo_state["records"])
        check("demo can't invite people", visitor.call("POST", "/api/people/invite", {"email": "x@example.com"}, expect=403))
        check("demo can't change account settings", visitor.call("POST", "/api/account/password", {"current": "", "password": PASSWORD}, expect=403))
        check("demo refuses file uploads", visitor.call("POST", "/api/upload?evidence=policy&name=a.txt&classification=OFFICIAL",
                                                        b"small file", expect=403))
        check("demo refuses large requests", visitor.call("POST", "/api/exchange/import-requests", b"x" * (3 * 1024 * 1024), expect=413))
        samples_out = {path: visitor.call("GET", path, raw=True) for path in ("/api/export/report.docx", "/api/export/return.xlsx")}
        check("demo gets sample exports, not the official templates", all(
            body[:2] == b"PK" and b"internal Queensland Government" not in zipfile.ZipFile(io.BytesIO(body)).read(
                "word/document.xml" if path.endswith("docx") else "xl/worksheets/sheet1.xml") for path, body in samples_out.items()))
        check("demo board report is a PDF", visitor.call("POST", "/api/export/board.pdf", {"org": "Demo", "score": 50}, raw=True)[:5] == b"%PDF-")
        check("demo can export the review", "Registers/findings.csv" in zipfile.ZipFile(io.BytesIO(
            visitor.call("GET", "/api/export/review.zip", raw=True))).namelist())
        auditor_demo = mailing.client()
        auditor_demo.call("POST", "/auth/demo", {"kind": "auditor"})
        check("auditor demo has requests to review", sum(k.startswith("aud:req:") for k in auditor_demo.records()) == 12)
        folders = lambda: len(list(Path(mailing.folder, "workspaces").iterdir()))
        check("demo visitors can reach sign-in, sign-up and the demo page", all(
            raw(mailing, page, {"Cookie": auditor_demo.cookie})[0] == 200 for page in ("/signin", "/signup", "/demo")))
        before = folders()
        auditor_demo.call("POST", "/auth/demo", {"kind": "department"})
        check("switching demos opens the other side and deletes the old demo",
              auditor_demo.records()["setting:role"]["value"] == "department" and folders() == before)
        erin = mailing.client()
        erin_secret, _ = erin.signup("erin@example.gov.au", "Erin Example", "Department D")
        auditor_demo.call("POST", "/auth/signin", {"email": "erin@example.gov.au", "password": "not the password"}, expect=401)
        check("a failed sign-in keeps the demo", auditor_demo.call("GET", "/api/state")["me"]["demo"])
        before = folders()
        auditor_demo.signin("erin@example.gov.au", erin_secret)
        check("signing in from a demo opens the real account and deletes the demo",
              auditor_demo.call("GET", "/api/state")["me"]["email"] == "erin@example.gov.au" and folders() == before - 1)
        # Logo, board report, review export and permanent delete, in a real workspace
        fern = mailing.client()
        fern_secret, _ = fern.signup("fern@example.gov.au", "Fern Example", "Department F")
        fern.put("setting:org", {"name": "Department F", "auditDate": "2027-03-01"})
        fern.put("setting:leads", {"ism": {"lead": "Made Up Person"}})
        fern.put("finding:f1", {"rating": "majNC", "description": "Made-up finding", "source": "previous"})
        fern.call("POST", "/api/upload?evidence=policy&name=Policy%20v2.pdf&classification=OFFICIAL", b"made-up policy")
        fern.call("POST", "/api/upload?evidence=policy&name=Policy%20v2.pdf&classification=OFFICIAL", b"made-up policy, second copy")
        check("a logo that isn't an image is refused", fern.call("PUT", "/api/record", {"key": "setting:logo", "value": {"data": "data:text/html;base64,PGI+"}}, expect=400))
        check("a damaged image is refused as a logo", fern.call("PUT", "/api/record", {"key": "setting:logo", "value": {"data": "data:image/png;base64,iVBORw0KGgoAAAA="}}, expect=400))
        png = base64.b64encode(tiny_png()).decode()
        fern.put("setting:logo", {"data": "data:image/png;base64," + png, "name": "logo.png"})
        pdf = fern.call("POST", "/api/export/board.pdf", {"org": "Department F", "kpis": [{"label": "x" * 5000, "value": "1"}] * 200,
                                                         "status": {"tone": "<script>", "reasons": ["a"] * 500}}, raw=True)
        check("board report is a PDF with the logo, whatever the model holds", pdf[:5] == b"%PDF-" and b"/Subtype /Image" in pdf)
        fern.call("POST", "/api/export/board.pdf", b"[[[[", expect=400)
        for key in ("aud:packphrase", "setting:packphrase"):
            fern.put(key, {"phrase": "synthetic-test-only"})
        export = zipfile.ZipFile(io.BytesIO(fern.call("GET", "/api/export/review.zip", raw=True)))
        names = export.namelist()
        check("review export files evidence under its own names", sum(n.startswith("Evidence/") and n.endswith(".pdf") for n in names) == 2
              and any(n.endswith("Policy v2 (2).pdf") for n in names) and "Data/records.json" in names and "README.txt" in names)
        check("review export excludes both engagement keys", not {"aud:packphrase", "setting:packphrase"}.intersection(json.loads(export.read("Data/records.json"))))
        check("review export leaves out the logo data", "setting:logo" not in json.loads(export.read("Data/records.json")))
        stored_files = lambda: list(Path(mailing.folder, "workspaces").glob("*/files/*"))
        files_before = len(stored_files())
        fern.call("POST", "/api/review/delete", {"confirm": "nope", "code": code(fern_secret, 1)}, expect=400)
        fern.call("POST", "/api/review/delete", {"confirm": "DELETE", "code": "000000" if code(fern_secret, 1) != "000000" else "111111"}, expect=401)
        result = fern.call("POST", "/api/review/delete", {"confirm": "DELETE", "code": code(fern_secret, 1)})
        after = fern.call("GET", "/api/state")
        check("deleting the review removes records and files but keeps the organisation", "finding:f1" not in after["records"]
              and not after["files"] and {"setting:org", "setting:leads", "setting:logo", "setting:role"} <= set(after["records"]) and "2 files" in result["detail"])
        check("deleted files are gone from disk", len(stored_files()) == files_before - 2)
        check("history records only the deletion", [r["action"] for r in fern.call("GET", "/api/log")] == ["review deleted"])

        check("signed-in accounts still skip the sign-in page", raw(mailing, "/signin", {"Cookie": auditor_demo.cookie})[1]["Location"] == "/app")
        visitor.call("POST", "/auth/signout")
        check("ending the demo deletes it", visitor.call("GET", "/api/state", expect=401))
        check("internal installs skip the marketing page", raw(internal, "/")[1]["Location"] == "/signin")
        check("the demo can be turned off", internal.client().call("POST", "/auth/demo", {"kind": "department"}, expect=404)
              and raw(internal, "/demo")[1]["Location"] == "/signin")

        # Address throttling (last, as it blocks this address)
        noisy = closed.client()
        statuses = [noisy.call("POST", "/auth/signin", {"email": "x@example.com", "password": "not the password"}, expect=None) or 0
                    for _ in range(31)]
        check("too many attempts from one address are refused", noisy.call("POST", "/auth/signin", {"email": "x@example.com", "password": "x"}, expect=429))

        print(f"Auth and security: {len(passed)} checks passed")
    finally:
        server.stop()
        closed.stop()
        mailing.stop()
        internal.stop()
        sink.stop()


if __name__ == "__main__":
    main()
