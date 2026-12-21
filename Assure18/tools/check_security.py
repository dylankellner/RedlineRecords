"""Checks the fixes from the December 2026 security review (docs/security-review-2026-12.md).

    python3 tools/check_security.py

Uses made-up data in a temporary folder, which is deleted afterwards.
"""
import http.client
import io
import json
import os
import stat
import struct
import sys
import zipfile
from pathlib import Path

from testkit import ROOT, Server

sys.path.insert(0, str(ROOT / "app"))
import exchange  # noqa: E402

failures = []


def check(name, ok):
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def raw(server, method, path, headers, body=b""):
    """A request sent by hand, so headers the normal client would fix up can be sent as they are."""
    con = http.client.HTTPConnection("127.0.0.1", server.port, timeout=20)
    con.putrequest(method, path, skip_accept_encoding=True)
    for k, v in headers.items():
        con.putheader(k, v)
    con.endheaders()
    if body:
        con.send(body)
    response = con.getresponse()
    status = response.status
    response.read()
    con.close()
    return status


def lying_zip():
    """A response pack whose evidence file is 5 MB of zeros, but whose zip headers say it is 10 bytes."""
    content = b"\0" * (5 * 1024 * 1024)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("files/x", content)
    data = bytearray(out.getvalue())
    for signature, offset in ((b"PK\x01\x02", 24), (b"PK\x03\x04", 22)):
        at = data.find(signature)
        data[at + offset:at + offset + 4] = struct.pack("<I", 10)
    return bytes(data)


def main():
    # Unpacking is capped, whatever the zip headers claim.
    archive = zipfile.ZipFile(io.BytesIO(lying_zip()))
    info = archive.getinfo("files/x")
    try:
        exchange.read_capped(archive, info, min(info.file_size, exchange.MAX_FILE))
        check("a zip member bigger than its header says is refused", False)
    except exchange.PackError:
        check("a zip member bigger than its header says is refused", True)

    server = Server(8048, ASSURE18_QUOTA_MB="1")
    try:
        alex = server.client()
        alex.signup("alex@example.gov.au", "Alex Example", "Department of Example Services")
        cookie = {"Cookie": alex.cookie, "X-Assure18": "1", "Host": f"127.0.0.1:{server.port}"}

        # Storage limit, and no stray files left behind when it is reached
        upload = "/api/upload?evidence=policy&name=a.pdf&classification=OFFICIAL"
        alex.call("POST", upload, b"x" * 600_000)
        refused = alex.call("POST", upload, b"y" * 600_000, expect=400)
        check("uploads stop at the workspace storage limit", "storage limit" in refused.get("error", ""))
        folders = list((Path(server.folder) / "workspaces").iterdir())
        held = sum(len(list((f / "files").iterdir())) for f in folders if (f / "files").exists())
        check("a refused upload leaves no file behind", held == 1)

        # Uploaded names can't carry control characters
        file_id = alex.call("POST", "/api/upload?evidence=policy&name=a%0d%0ab.txt&classification=OFFICIAL", b"ok")["id"]
        names = [f["name"] for f in alex.call("GET", "/api/state")["files"] if f["id"] == file_id]
        check("control characters are removed from file names", names == ["ab.txt"])

        # Malformed requests get a refusal, not a crash
        check("a non-numeric Content-Length is refused",
              raw(server, "PUT", "/api/record", {**cookie, "Content-Length": "abc"}) == 400)
        check("a negative Content-Length is refused",
              raw(server, "PUT", "/api/record", {**cookie, "Content-Length": "-1"}) == 400)
        check("a record that isn't an object is refused", alex.call("PUT", "/api/record", [1, 2], expect=400) is not None)
        check("a record over 1 MB is refused",
              alex.call("PUT", "/api/record", {"key": "setting:x", "value": "z" * (1024 * 1024 + 10)}, expect=400) is not None)
        check("a record key with control characters is refused",
              alex.call("PUT", "/api/record", {"key": "setting:a\nb", "value": {}}, expect=400) is not None)
        deep = ("[" * 100_000 + "]" * 100_000).encode()
        check("deeply nested JSON is refused", alex.call("PUT", "/api/record", deep, expect=400) is not None)
        for label, pack in (("requests that aren't a list", {"requests": "x"}),
                            ("requests that aren't objects", {"requests": ["x"], "engagement": {"id": "e1"}}),
                            ("an engagement that isn't an object", {"engagement": "x"})):
            body = json.dumps({"format": "assure18-requests", "version": 1, **pack}).encode()
            check(f"a request pack with {label} is refused",
                  alex.call("POST", "/api/exchange/import-requests", body, expect=400) is not None)
        bad_form = raw(server, "POST", "/auth/signin", {"X-Assure18": "1", "Host": f"127.0.0.1:{server.port}",
                                                         "Content-Length": "x"})
        check("a sign-in with a bad Content-Length is refused", bad_form == 400)

        # Sign-ups are limited per address
        statuses = []
        for n in range(6):
            other = server.client()
            statuses.append(other.call("POST", "/auth/signup", {"name": f"Person {n}", "email": f"p{n}@example.gov.au",
                                                                "workspace": f"Team {n}", "kind": "department",
                                                                "password": "correct horse battery staple"}, expect=None)
                            and other.call("GET", "/auth/enrol", expect=None) and 200)
        last = server.client().call("POST", "/auth/signup", {"name": "Late", "email": "late@example.gov.au", "workspace": "Late",
                                                             "kind": "department", "password": "correct horse battery staple"},
                                    expect=None)
        check("sign-ups from one address are limited", "last hour" in str(last))

        # Files are readable only by the account Assure18 runs as
        if os.name == "posix":
            data_mode = stat.S_IMODE(os.stat(server.folder).st_mode)
            db_mode = stat.S_IMODE(os.stat(Path(server.folder) / "system.db").st_mode)
            check("the data folder is private to the app", data_mode & 0o077 == 0)
            check("the system database is private to the app", db_mode & 0o077 == 0)
    finally:
        server.stop()

    # Behind a proxy that adds the visitor's port (as IIS does), every port still counts as the same address
    server = Server(8049, ASSURE18_TRUST_PROXY="1")
    try:
        statuses = [server.client().call("POST", "/auth/signin", {"email": "nobody@example.gov.au", "password": "wrong"},
                                         headers={"X-Forwarded-For": f"203.0.113.7:{50000 + n}"}, expect=None) and 0
                    for n in range(30)]
        blocked = server.client().call("POST", "/auth/signin", {"email": "nobody@example.gov.au", "password": "wrong"},
                                       headers={"X-Forwarded-For": "[2001:db8::7]:1"}, expect=None)
        again = server.client().call("POST", "/auth/signin", {"email": "nobody@example.gov.au", "password": "wrong"},
                                     headers={"X-Forwarded-For": "203.0.113.7:65000"}, expect=None)
        check("a forwarded address with a port is limited as one address", "Too many attempts" in str(again))
        check("a different address isn't caught by that limit", "Too many attempts" not in str(blocked))
    finally:
        server.stop()

    print(f"\n{'All security checks passed' if not failures else f'{len(failures)} failed'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
