"""Serves Assure18 through passenger_wsgi.py and assure18_wsgi.py on a local WSGI server, to test the cPanel route.

    PORT=8020 python3 tools/serve_wsgi.py    # http://localhost:8020, with its own data folder
    ASSURE18_TEST_WSGI=1 python3 tools/check_auth.py   # run the checks through the adapter
"""
import os
import sys
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref import simple_server
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

simple_server.ServerHandler.server_software = "Assure18"  # don't announce the Python version

PORT = int(os.environ.get("PORT", "8018"))
os.environ.setdefault("ASSURE18_PUBLIC_URL", f"http://localhost:{PORT}")
os.environ.setdefault("ASSURE18_DATA", str(Path.home() / "Assure18-wsgi-test"))  # never the data of your normal server
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # Passenger and LiteSpeed start apps in the application root, and cPanel's loader relies on it
sys.path.insert(0, str(ROOT))
from passenger_wsgi import application  # noqa: E402


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


class Threaded(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    try:
        httpd = make_server(os.environ.get("ASSURE18_BIND", "127.0.0.1"), PORT, application, Threaded, Quiet)
    except OSError:
        sys.exit(f"Port {PORT} is already in use, probably by another Assure18 server. Choose another port, for example:\n"
                 f"    PORT=8020 python3 tools/serve_wsgi.py")
    print(f"Assure18 (through the cPanel adapter) at http://localhost:{PORT}", flush=True)
    httpd.serve_forever()
