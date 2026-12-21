"""Throwaway Assure18 servers for the automated checks. Made-up data only; folders are deleted afterwards."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from http.cookies import SimpleCookie
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import auth  # noqa: E402

PASSWORD = "correct horse battery staple 42"


def code(secret, offset=0):
    """The authenticator code for a secret, offset by whole 30-second steps."""
    return auth.Store.totp(secret.replace(" ", ""), int(time.time()) // 30 + offset)


class Client:
    """One browser: keeps its own session cookie."""

    def __init__(self, server):
        self.server, self.cookie = server, ""

    def call(self, method, path, body=None, raw=False, headers=None, expect=200):
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        h = {"X-Assure18": "1", "Content-Type": "application/json", **(headers or {})}
        if self.cookie:
            h["Cookie"] = self.cookie
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.port}{path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(request) as response:
                status, content, set_cookie = response.status, response.read(), response.headers.get("Set-Cookie")
        except urllib.error.HTTPError as error:
            status, content, set_cookie = error.code, error.read(), error.headers.get("Set-Cookie")
        if set_cookie:
            jar = SimpleCookie(set_cookie)
            self.cookie = "; ".join(f"{k}={m.value}" for k, m in jar.items() if m.value)
        if expect is not None and status != expect:
            raise AssertionError(f"{method} {path}: expected {expect}, got {status}: {content[:200]!r}")
        if raw:
            return content
        try:
            return json.loads(content)
        except ValueError:
            return content

    def put(self, key, value):
        return self.call("PUT", "/api/record", {"key": key, "value": value})

    def records(self):
        return self.call("GET", "/api/state")["records"]

    def signup(self, email, name, workspace, kind="department"):
        self.call("POST", "/auth/signup", {"name": name, "email": email, "workspace": workspace, "kind": kind, "password": PASSWORD})
        secret = self.call("GET", "/auth/enrol")["secret"]
        recovery = self.call("POST", "/auth/enrol", {"code": code(secret)})["recovery"]
        return secret, recovery

    def signin(self, email, secret, offset=1, password=PASSWORD):
        self.call("POST", "/auth/signin", {"email": email, "password": password})
        return self.call("POST", "/auth/verify", {"code": code(secret, offset)})


class MailSink:
    """A minimal mail server on this machine that keeps every message it receives, for testing reset emails."""

    def __init__(self, port):
        import socketserver
        import threading
        self.port, self.messages = port, []
        sink = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                say = lambda line: self.wfile.write(line.encode() + b"\r\n")
                say("220 test mail sink")
                while line := self.rfile.readline():
                    verb = line.decode(errors="replace").strip().upper()
                    if verb.startswith(("EHLO", "HELO")):
                        say("250 ok")
                    elif verb == "DATA":
                        say("354 go ahead")
                        lines = []
                        while (part := self.rfile.readline()) not in (b".\r\n", b".\n", b""):
                            lines.append(part.decode(errors="replace"))
                        sink.messages.append("".join(lines))
                        say("250 stored")
                    elif verb == "QUIT":
                        say("221 bye")
                        return
                    else:
                        say("250 ok")

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def env(self):
        return {"ASSURE18_SMTP_HOST": "127.0.0.1", "ASSURE18_SMTP_PORT": str(self.port), "ASSURE18_SMTP_SECURITY": "none",
                "ASSURE18_SMTP_FROM": "Assure18 <no-reply@example.com>"}

    def wait(self, count, seconds=5):
        for _ in range(seconds * 20):
            if len(self.messages) >= count:
                return self.messages
            time.sleep(0.05)
        raise AssertionError(f"expected {count} emails, got {len(self.messages)}")

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


def PASS_THROUGH():
    """Locale and encoding settings, so the checks can copy a host whose default text encoding isn't UTF-8."""
    names = ("LANG", "LC_ALL", "LC_CTYPE", "PYTHONUTF8", "PYTHONCOERCECLOCALE", "PYTHONWARNDEFAULTENCODING")
    return {k: os.environ[k] for k in names if k in os.environ}


class Server:
    def __init__(self, port, **env):
        self.port, self.folder = port, tempfile.mkdtemp(prefix="assure18-test-")
        # ASSURE18_TEST_WSGI=1 runs the same checks through the cPanel adapter (tools/serve_wsgi.py).
        script = ROOT / "tools" / "serve_wsgi.py" if os.environ.get("ASSURE18_TEST_WSGI") == "1" else ROOT / "app" / "server.py"
        self.process = subprocess.Popen([sys.executable, str(script)],
                                        env={"PORT": str(port), "ASSURE18_DATA": self.folder, "PATH": "/usr/bin:/bin", **PASS_THROUGH(), **env},
                                        stdout=subprocess.DEVNULL)
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/robots.txt")
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("server did not start")

    def client(self):
        return Client(self)

    def stop(self):
        self.process.terminate()
        self.process.wait()
        shutil.rmtree(self.folder, ignore_errors=True)
