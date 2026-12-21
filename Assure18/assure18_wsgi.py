"""Runs Assure18 under cPanel's "Setup Python App" (Phusion Passenger or LiteSpeed), or any other WSGI server.

In cPanel, set the Application startup file to assure18_wsgi.py and the entry point to application. cPanel writes
its own passenger_wsgi.py that loads this file. (If this file were called passenger_wsgi.py, cPanel's loader would
load itself over and over.) Each request goes to the same handler the standalone server uses, so every page, check
and security header behaves the same.

Settings come from cPanel's environment variables, or from an `assure18.env` file next to this one (KEY=value per
line, see assure18.env.example). Values set in cPanel win. Keep the application root outside public_html and
outside the domain's document root. See docs/cpanel.md.
"""
import io
import os
import sys
import time
import traceback
from http.client import HTTPMessage
from pathlib import Path
from urllib.parse import quote, urlparse

HERE = Path(__file__).resolve().parent


def load_settings(path):
    """Reads KEY=value lines. If a setting appears more than once, the last one wins. cPanel's own variables win over the file."""
    if not path.is_file():
        return
    found = {}
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key.startswith("ASSURE18_"):
                if key in found and found[key] != value:
                    print(f"Assure18: {key} appears more than once in {path.name}; using the last one.", file=sys.stderr, flush=True)
                found[key] = value
    for key, value in found.items():
        os.environ.setdefault(key, value)


class StartupProblem(Exception):
    pass


# Anything that stops the app loading is shown on the page (and written to the log), instead of the web
# server's bare "Internal Server Error", so it can be fixed without hunting for logs.
STARTUP_ERROR, server = None, None
try:
    if sys.version_info < (3, 11):
        raise StartupProblem("Assure18 needs Python 3.11 or later, but this app is set to Python {}.{}. In Setup Python App, "
                             "choose a newer Python version.".format(*sys.version_info[:2]))
    import hashlib
    if not hasattr(hashlib, "scrypt"):
        raise StartupProblem("This Python can't hash passwords securely (it has no scrypt). In Setup Python App, choose "
                             "another Python version.")
    load_settings(HERE / "assure18.env")
    sys.path.insert(0, str(HERE / "app"))
    import server  # noqa: E402  (needs the settings above first)
except Exception as error:
    traceback.print_exc(file=sys.stderr)
    if isinstance(error, StartupProblem):
        STARTUP_ERROR = str(error)
    else:
        STARTUP_ERROR = f"Assure18 couldn't start. {type(error).__name__}: {error}"
        if isinstance(error, OSError):
            STARTUP_ERROR += ("\n\nCheck that ASSURE18_DATA in assure18.env is a folder in your home folder that your "
                              "account can write to, such as /home/yourname/assure18-data.")
    STARTUP_ERROR += "\n\nAfter fixing it, choose Restart in Setup Python App. See docs/cpanel.md."

CONFIGURED = "ASSURE18_PUBLIC_URL" in os.environ
WEB_FOLDERS = {"public_html", "www", "htdocs", "httpdocs"}
# Anything under the web root can be downloaded directly, past every check in Assure18: the settings file
# (with the email password), the accounts database and every evidence file.
EXPOSED = [str(path) for path in (HERE, server.DATA) if WEB_FOLDERS & set(Path(path).resolve().parts)] if server else []
HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
              "transfer-encoding", "upgrade", "date", "server"}
METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE"}

if STARTUP_ERROR:
    pass
elif EXPOSED:
    print(f"Assure18: refusing to run from inside a public web folder: {', '.join(EXPOSED)}", file=sys.stderr, flush=True)
elif CONFIGURED:
    if not server.SECURE:
        print("Assure18: ASSURE18_PUBLIC_URL should be an https:// address.", file=sys.stderr, flush=True)
    if not server.mail.configured():
        print("Assure18: email is off, so forgotten passwords can only be reset by a workspace owner.", file=sys.stderr, flush=True)


if server:
    class Request(server.Handler):
        """The standalone handler, fed from a WSGI request instead of a socket."""

        def __init__(self, environ):  # deliberately skips BaseHTTPRequestHandler's socket handling
            self.command = environ["REQUEST_METHOD"].upper()
            self.request_version = "HTTP/1.1"
            self.requestline = f"{self.command} {environ.get('PATH_INFO', '')}"
            self.client_address = (environ.get("REMOTE_ADDR", ""), 0)
            self.close_connection = True
            self.path = quote(environ.get("PATH_INFO", "").encode("latin-1"), safe="/:@!$&'()*+,;=-._~%")
            if environ.get("QUERY_STRING"):
                self.path += "?" + environ["QUERY_STRING"]
            self.headers = HTTPMessage()
            for key, value in environ.items():
                if key.startswith("HTTP_"):
                    self.headers[key[5:].replace("_", "-").title()] = value
            for key, name in (("CONTENT_TYPE", "Content-Type"), ("CONTENT_LENGTH", "Content-Length")):
                if environ.get(key):
                    self.headers[name] = environ[key]
            self.rfile = environ["wsgi.input"]
            self.wfile = io.BytesIO()


def problem(start_response, status, message):
    body = message.encode()
    start_response(status, [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")])
    return [body]


def inside(folder, root):
    try:
        return Path(folder).resolve().is_relative_to(Path(root).resolve())
    except OSError:
        return False


# No background threads here. LiteSpeed and Passenger load this file once and then copy the process to make
# workers; a thread holding a lock at that moment leaves the copy's lock held forever, so its requests hang.
# Old demos are removed during ordinary requests instead, at most every 5 minutes per worker.
_last_clean = [0.0]


def remove_old_demos_now_and_then():
    if time.monotonic() - _last_clean[0] < 300:
        return
    _last_clean[0] = time.monotonic()
    try:
        con = server.STORE.db()
        try:
            server.STORE.remove_expired_demos(con)
            server.STORE.housekeeping(con)
            con.commit()
        finally:
            con.close()
    except Exception:
        traceback.print_exc(file=sys.stderr)


def application(environ, start_response):
    if STARTUP_ERROR:
        return problem(start_response, "500 Internal Server Error", STARTUP_ERROR)
    # The domain's document root is served by the web server itself, whatever the folder is called.
    root = environ.get("DOCUMENT_ROOT") or environ.get("CONTEXT_DOCUMENT_ROOT")
    if root and any(inside(folder, root) for folder in (HERE, server.DATA)):
        return problem(start_response, "500 Internal Server Error",
                       "Assure18 won't run from the domain's document root folder, because its files could be downloaded "
                       "directly. Put the application root and the data folder in other folders (see docs/cpanel.md).")
    if EXPOSED:
        return problem(start_response, "500 Internal Server Error",
                       "Assure18 won't run from inside the website's public folder, because its files could be downloaded "
                       "directly. Move it, and its data folder, outside public_html (see docs/cpanel.md).")
    if not CONFIGURED:
        return problem(start_response, "503 Service Unavailable",
                       "Assure18 isn't set up yet. Set ASSURE18_PUBLIC_URL (see docs/cpanel.md), then restart the app.")
    if environ.get("SCRIPT_NAME", "").strip("/"):
        return problem(start_response, "500 Internal Server Error",
                       "Assure18 must be at the top of a domain or subdomain, such as https://assure18.example.com.au/, "
                       "not in a folder. Change the Application URL in cPanel (see docs/cpanel.md).")
    if environ.get("REQUEST_METHOD", "").upper() not in METHODS:
        return problem(start_response, "405 Method Not Allowed", "Method not allowed")
    # Some hosts pass the address with its default port, such as assure18.com:443.
    host = environ.get("HTTP_HOST", "")
    if host.endswith((":443", ":80")):
        host = environ["HTTP_HOST"] = host.rsplit(":", 1)[0]
    public = urlparse(server.PUBLIC_URL)
    if not public.scheme.startswith("http") or not public.netloc:
        return problem(start_response, "500 Internal Server Error",
                       "ASSURE18_PUBLIC_URL must be a full address starting with https://, such as https://assure18.com. "
                       "Fix it in assure18.env, then choose Restart in Setup Python App.")
    if host not in server.HOSTS:
        if host == "www." + public.netloc:  # send www to the address the site is set up for
            target = server.PUBLIC_URL + quote(environ.get("PATH_INFO", "").encode("latin-1"), safe="/:@!$&'()*+,;=-._~%")
            if environ.get("QUERY_STRING"):
                target += "?" + environ["QUERY_STRING"]
            start_response("301 Moved Permanently", [("Location", target), ("Content-Length", "0"), ("Cache-Control", "no-store")])
            return [b""]
        shown = host[:100] or "(no address)"
        return problem(start_response, "400 Bad Request",
                       f"This site is set up for {public.netloc}, but was opened as {shown}. If {shown} is the right address, "
                       f"set ASSURE18_PUBLIC_URL=https://{shown} in assure18.env, then choose Restart in Setup Python App.")
    remove_old_demos_now_and_then()
    request = Request(environ)
    try:
        getattr(request, "do_" + request.command)()
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return problem(start_response, "500 Internal Server Error", "Something went wrong. The details are in the app's log.")
    head, _, body = request.wfile.getvalue().partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    status = lines[0].split(" ", 1)[1]
    headers = [tuple(part.strip() for part in line.split(":", 1)) for line in lines[1:] if ":" in line]
    start_response(status, [(k, v) for k, v in headers if k.lower() not in HOP_BY_HOP])
    return [body]
