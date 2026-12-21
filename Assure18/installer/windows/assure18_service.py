"""Runs Assure18 as a Windows service, using only the Python standard library.

The installer puts this file in C:\\Program Files\\Assure18\\service and registers the Windows service "Assure18",
which runs the bundled Python like this:

    "C:\\Program Files\\Assure18\\python\\python.exe" -I -B -X utf8 "C:\\Program Files\\Assure18\\service\\assure18_service.py" service

-I ignores PYTHON* environment variables and the user's site folder, -B stops Python writing __pycache__ folders into
Program Files, and -X utf8 makes every file and console read and write UTF-8 instead of the Windows code page.

Commands (run them as an administrator, with the bundled python.exe as above):
    service          what the Windows service runs. Started by Windows, not by hand.
    run              runs Assure18 in this window instead, for troubleshooting. Stop the service first. Ctrl+C stops it.
    status           shows the settings in use (passwords hidden), the folders and the state of the service
    backup FOLDER    copies the settings and the data folder to FOLDER, with a consistent copy of every database
    configure        used by the installer: creates the folders, writes the default settings file on first install
                     only, restricts the folder permissions and sets the service's start and recovery options
    settings         opens the settings file in Notepad as an administrator (Start menu, "Assure18 settings")
    restart          restarts the service, asking for administrator rights (Start menu, "Restart Assure18")
    open             opens Assure18 in the browser (Start menu, "Open Assure18")

Settings come only from C:\\ProgramData\\Assure18\\assure18.env (KEY=value lines, read the same way as
assure18_wsgi.py: only ASSURE18_ keys count and the last duplicate wins). ASSURE18_PORT sets the port.
Environment variables inherited from Windows are ignored, so the file is the one place to look.
"""
import argparse
import hashlib
import logging
import logging.handlers
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

SERVICE_NAME = "Assure18"
INSTALL_DIR = Path(__file__).resolve().parent.parent
APP_DIR = INSTALL_DIR / "app"
WINDOWS = os.name == "nt"
SYSTEM32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
SETTINGS_FILE = "assure18.env"
DEFAULT_PORT = 8018
REGISTRY_KEY = r"SOFTWARE\Assure18"
# What the Windows service uses when a line is missing from the settings file: one organisation, privately.
# (app/server.py on its own defaults to open sign-up, the marketing pages and the demo.)
SAFE_DEFAULTS = {"ASSURE18_BIND": "127.0.0.1", "ASSURE18_SIGNUP": "closed", "ASSURE18_LANDING": "off", "ASSURE18_DEMO": "off"}
# Only SYSTEM (S-1-5-18) and the Administrators group (S-1-5-32-544), inherited by everything inside.
# SIDs rather than names, so it works on Windows in any language.
FOLDER_GRANTS = ["*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"]
PUBLIC_URL_PATTERN = re.compile(r"https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?/?")
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW, so no console window flashes up from a Start menu shortcut

log = logging.getLogger("assure18")


class SettingsProblem(Exception):
    """Something in the settings that the administrator needs to fix."""


def default_home():
    return Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "Assure18"


# ------------------------------------------------------------------ settings

def read_settings(path):
    """Reads KEY=value lines the way assure18_wsgi.load_settings does. Returns (settings, keys that appear twice)."""
    found, repeated = {}, set()
    if not path.is_file():
        return found, []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key.startswith("ASSURE18_"):
                if key in found and found[key] != value:
                    repeated.add(key)
                found[key] = value
    return found, sorted(repeated)


def check_port(value):
    value = str(value or "").strip() or str(DEFAULT_PORT)
    if not value.isdigit() or not 0 < int(value) < 65536:
        raise SettingsProblem(f"The port must be a number from 1 to 65535, not {value!r}.")
    return value


def effective_settings(home, found):
    """The environment Assure18 runs with: the safe defaults, then the settings file."""
    env = dict(SAFE_DEFAULTS)
    env["ASSURE18_DATA"] = str(home / "data")
    # An empty value counts as missing, so "ASSURE18_DATA=" can't point the data folder at this folder.
    env.update({key: value for key, value in found.items() if key != "ASSURE18_PORT" and value != ""})
    env["PORT"] = check_port(found.get("ASSURE18_PORT"))
    if not env.get("ASSURE18_PUBLIC_URL"):
        env["ASSURE18_PUBLIC_URL"] = f"http://localhost:{env['PORT']}"
    data = Path(env["ASSURE18_DATA"])
    if not data.is_absolute():
        env["ASSURE18_DATA"] = str(home / data)
    return env


def apply_environment(env):
    """Replaces any ASSURE18_ and PORT variables inherited from Windows with the effective settings."""
    for key in list(os.environ):
        if key.upper().startswith("ASSURE18_") or key.upper() == "PORT":
            del os.environ[key]
    os.environ.update(env)


def shown(key, value):
    return "(set, hidden)" if value and ("PASSWORD" in key or "SECRET" in key) else value


def default_settings_text(port, public_url, data):
    return f"""# Assure18 settings for the Windows service.
#
# The installer wrote this file once. Upgrades never change it, and uninstalling leaves it here.
# Edit it as an administrator (Start menu: "Assure18 settings"), save it as UTF-8, then restart the
# service (Start menu: "Restart Assure18"). Each line is KEY=value. Only ASSURE18_ settings are read,
# and if one appears twice the last one wins. A missing line falls back to the safe value shown here.
# The full guide is C:\\Program Files\\Assure18\\docs\\windows.md.

# The address people use. Assure18 refuses requests for any other host name, and invitation links use it.
# Assure18 itself only speaks plain HTTP on this server. HTTPS must come from IIS (URL Rewrite and
# Application Request Routing), another reverse proxy or a load balancer in front of it. When that is set
# up, put the https:// address here, for example https://assure18.example.gov.au
ASSURE18_PUBLIC_URL={public_url}

# Where Assure18 listens. Keep 127.0.0.1 so only the proxy on this server can reach it.
ASSURE18_BIND=127.0.0.1
ASSURE18_PORT={port}

# Where workspaces, evidence files and accounts are kept. Only SYSTEM and Administrators can open it.
ASSURE18_DATA={data}

# One organisation running Assure18 privately.
# "closed": only the first account can sign up (it becomes the owner); everyone else joins by invitation.
ASSURE18_SIGNUP=closed
# "off": no marketing pages; visitors go straight to sign-in.
ASSURE18_LANDING=off
# "off": no public demo workspace.
ASSURE18_DEMO=off

# "1" when IIS or another reverse proxy forwards the requests, so lockouts and rate limits use each
# visitor's own address from X-Forwarded-For instead of the proxy's. In IIS, also turn off "include TCP
# port in X-Forwarded-For" (see docs\\windows.md). Set "0" if people ever connect to Assure18 directly,
# or anyone could pretend to be any address.
ASSURE18_TRUST_PROXY=1

# Password reset emails, through your organisation's mail server. Leave ASSURE18_SMTP_HOST unset to
# turn email off; workspace owners can still reset a person's sign-in from Settings, People.
# ASSURE18_SMTP_SECURITY is starttls (port 587), ssl (port 465) or none (only for a relay on this server).
#ASSURE18_SMTP_HOST=smtp.example.gov.au
#ASSURE18_SMTP_PORT=587
#ASSURE18_SMTP_SECURITY=starttls
#ASSURE18_SMTP_USER=
#ASSURE18_SMTP_PASSWORD=
#ASSURE18_SMTP_FROM=Assure18 <no-reply@example.gov.au>
"""


def write_default_settings(home, port, public_url):
    """Writes the settings file only if there is none. Returns True if it wrote one."""
    path = home / SETTINGS_FILE
    if path.exists():
        return False
    port = check_port(port)
    public_url = (public_url or "").strip()
    if public_url:
        if not PUBLIC_URL_PATTERN.fullmatch(public_url):
            raise SettingsProblem(f"PUBLICURL must be an address such as https://assure18.example.gov.au "
                                  f"(no folder, spaces or quotes), not {public_url!r}.")
        public_url = public_url.rstrip("/")
    else:
        public_url = f"http://localhost:{port}"
    try:
        # "x" never replaces a file, even one that appeared a moment ago. CRLF line endings suit Notepad.
        with open(path, "x", encoding="utf-8", newline="\r\n") as file:
            file.write(default_settings_text(port, public_url, home / "data"))
    except FileExistsError:
        return False
    return True


# ------------------------------------------------------------------ logging

class LogStream:
    """Sends print() output and tracebacks from app/server.py to the log, a line at a time per thread."""
    encoding = "utf-8"

    def __init__(self, level):
        self.level = level
        self.local = threading.local()

    def write(self, text):
        buffered = getattr(self.local, "buffer", "") + text
        *lines, self.local.buffer = buffered.split("\n")
        for line in lines:
            if line.strip():
                log.log(self.level, line.rstrip())
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


def setup_logging(home, console=False, name="assure18.log"):
    folder = home / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    log.handlers.clear()
    handler = logging.handlers.RotatingFileHandler(folder / name, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    if console and sys.__stderr__:
        out = logging.StreamHandler(sys.__stderr__)
        out.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(out)
    log.propagate = False
    logging.raiseExceptions = False  # a full disk must not turn every log line into another error
    sys.stdout, sys.stderr = LogStream(logging.INFO), LogStream(logging.ERROR)


# ------------------------------------------------------------------ Windows helpers

def run_quietly(args):
    """Runs a Windows tool, returning (exit code, output)."""
    try:
        done = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              creationflags=NO_WINDOW if WINDOWS else 0, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)
    return done.returncode, " ".join((done.stdout + done.stderr).split())


def secure_folder(home, recursive):
    """Restricts the folder to SYSTEM and Administrators. Returns True if the top folder was done.

    recursive=True also makes everything inside inherit from it again (used by the installer, and after a restore)."""
    if not WINDOWS:
        return True
    icacls = SYSTEM32 / "icacls.exe"
    code, output = run_quietly([icacls, home, "/inheritance:r", "/grant:r", *FOLDER_GRANTS, "/Q"])
    if code != 0:
        log.error("Could not restrict the permissions on %s: %s", home, output)
        return False
    if recursive and any(home.iterdir()):
        code, output = run_quietly([icacls, home / "*", "/reset", "/T", "/C", "/Q"])
        if code != 0:
            log.warning("Some items in %s kept their own permissions: %s", home, output)
    return True


def set_service_options():
    """Starts the service a little after boot, and restarts it whenever it stops unexpectedly."""
    sc = SYSTEM32 / "sc.exe"
    for args in (["config", SERVICE_NAME, "start=", "delayed-auto"],
                 ["failure", SERVICE_NAME, "reset=", "86400", "actions=", "restart/5000/restart/30000/restart/60000"],
                 ["failureflag", SERVICE_NAME, "1"]):
        code, output = run_quietly([sc, *args])
        if code != 0:
            log.warning("sc.exe %s: %s", " ".join(args), output)


def publish_site_url(url):
    """Puts the site address where the Start menu shortcut can read it without administrator rights."""
    if not WINDOWS:
        return
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, REGISTRY_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, "SiteUrl", 0, winreg.REG_SZ, url)
    except OSError as error:
        log.warning("Could not record the site address for the Start menu: %s", error)


def site_url():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REGISTRY_KEY, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            url = str(winreg.QueryValueEx(key, "SiteUrl")[0])
            if url.startswith(("http://", "https://")):
                return url
    except OSError:
        pass
    return f"http://localhost:{DEFAULT_PORT}"


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def shell_open(target, parameters="", verb="open"):
    """ShellExecute: "runas" shows the administrator prompt. Returns True if it started."""
    import ctypes
    shell = ctypes.windll.shell32
    shell.ShellExecuteW.restype = ctypes.c_void_p
    return (shell.ShellExecuteW(None, verb, str(target), parameters, None, 1) or 0) > 32


def message(text, error=False):
    if WINDOWS:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, "Assure18", 0x10 if error else 0x40)
            return
        except (AttributeError, OSError):
            pass
    print(text)


# ------------------------------------------------------------------ the web server

def server_class(base, bind):
    class Server(base):
        # Python's HTTPServer sets SO_REUSEADDR. On Windows that means something else than on Linux: it lets
        # another program (or a second copy of Assure18) bind the same port and receive some of the connections.
        # Without it, Windows refuses a second bind, and refuses other accounts outright.
        allow_reuse_address = not WINDOWS
        allow_reuse_port = False
        daemon_threads = True
        address_family = socket.AF_INET6 if ":" in bind else socket.AF_INET
    return Server


def without_port(address):
    """IIS ARR adds the visitor's port to X-Forwarded-For by default (203.0.113.7:51234, [2001:db8::1]:51234).
    The port changes with every connection, so lockouts and rate limits would never catch anyone."""
    if address.startswith("[") and "]" in address:
        return address[1:address.index("]")]
    if address.count(":") == 1:
        return address.split(":", 1)[0]
    return address


def handler_class(app):
    class Handler(app.Handler):
        def ip(self):
            return without_port(super().ip())
    return Handler if callable(getattr(app.Handler, "ip", None)) else app.Handler


def use_reference_folder(app, folder):
    """Looks for the official IS18 templates in C:\\ProgramData\\Assure18\\reference first (only administrators can
    read it), then in the program's own reference folder as app/server.py does."""
    original = getattr(app, "template", None)
    if not callable(original):
        return

    def template(name, suffix):
        found = sorted((folder / name).glob("*" + suffix)) if (folder / name).is_dir() else []
        return found[0] if found else original(name, suffix)
    app.template = template


def start_app(home):
    """Loads the settings and app/server.py and starts serving. Returns (server, thread)."""
    from http.server import ThreadingHTTPServer
    if sys.version_info < (3, 11) or not hasattr(hashlib, "scrypt"):
        raise SettingsProblem("Assure18 needs Python 3.11 or later with hashlib.scrypt.")
    path = home / SETTINGS_FILE
    found, repeated = read_settings(path)
    if not path.is_file():
        log.warning("There is no settings file at %s, so the defaults are used.", path)
    for key in repeated:
        log.warning("%s appears more than once in %s; using the last one.", key, path)
    env = effective_settings(home, found)
    apply_environment(env)
    if WINDOWS:
        secure_folder(home, recursive=False)
        data = Path(env["ASSURE18_DATA"])
        if not data.resolve().is_relative_to(home.resolve()):
            log.warning("The data folder %s is outside %s, so its permissions are up to you (see docs\\windows.md).", data, home)
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))
    import server as app  # reads the settings above
    use_reference_folder(app, home / "reference")
    httpd = server_class(ThreadingHTTPServer, app.BIND)((app.BIND, app.PORT), handler_class(app))
    log.info("Assure18 %s listening on %s:%s for %s (data in %s)", getattr(app, "VERSION", "?"), app.BIND, app.PORT, app.PUBLIC_URL, app.DATA)
    if not app.SECURE:
        log.info("Note: ASSURE18_PUBLIC_URL is not an https:// address. Put HTTPS in front before people use it (see docs\\windows.md).")
    if not app.mail.configured():
        log.info("Note: email is off, so forgotten passwords are reset by a workspace owner (Settings, People).")
    # As app/server.py's own start-up does: every 5 minutes, removes old demos and expired sessions and links.
    if callable(getattr(app, "remove_old_demos", None)):
        threading.Thread(target=app.remove_old_demos, name="clean-up", daemon=True).start()
    publish_site_url(app.PUBLIC_URL)
    thread = threading.Thread(target=httpd.serve_forever, name="http", daemon=True)
    thread.start()
    return httpd, thread


def run_console(home):
    setup_logging(home, console=True)
    try:
        httpd, thread = start_app(home)
    except Exception:
        log.exception("Assure18 could not start")
        return 1
    log.info("Running. Press Ctrl+C to stop.")
    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        log.info("Stopping.")
    httpd.shutdown()
    httpd.server_close()
    return 0


# ------------------------------------------------------------------ the Windows service

def run_service(home):
    """Hosts Assure18 as a Windows service through the Service Control Manager, with ctypes."""
    import ctypes
    from ctypes import wintypes

    SERVICE_WIN32_OWN_PROCESS = 0x10
    STOPPED, START_PENDING, STOP_PENDING, RUNNING = 1, 2, 3, 4
    ACCEPT_STOP, ACCEPT_SHUTDOWN = 0x1, 0x4
    CONTROL_STOP, CONTROL_INTERROGATE, CONTROL_SHUTDOWN = 1, 4, 5
    NO_ERROR, ERROR_CALL_NOT_IMPLEMENTED, ERROR_SERVICE_SPECIFIC_ERROR = 0, 120, 1066
    ERROR_FAILED_SERVICE_CONTROLLER_CONNECT = 1063

    class SERVICE_STATUS(ctypes.Structure):
        _fields_ = [("dwServiceType", wintypes.DWORD), ("dwCurrentState", wintypes.DWORD),
                    ("dwControlsAccepted", wintypes.DWORD), ("dwWin32ExitCode", wintypes.DWORD),
                    ("dwServiceSpecificExitCode", wintypes.DWORD), ("dwCheckPoint", wintypes.DWORD),
                    ("dwWaitHint", wintypes.DWORD)]

    HANDLER_EX = ctypes.WINFUNCTYPE(wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID)
    SERVICE_MAIN = ctypes.WINFUNCTYPE(None, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR))

    class SERVICE_TABLE_ENTRYW(ctypes.Structure):
        _fields_ = [("lpServiceName", wintypes.LPWSTR), ("lpServiceProc", SERVICE_MAIN)]

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.RegisterServiceCtrlHandlerExW.argtypes = [wintypes.LPCWSTR, HANDLER_EX, wintypes.LPVOID]
    advapi32.RegisterServiceCtrlHandlerExW.restype = wintypes.HANDLE
    advapi32.SetServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
    advapi32.SetServiceStatus.restype = wintypes.BOOL
    advapi32.StartServiceCtrlDispatcherW.argtypes = [ctypes.POINTER(SERVICE_TABLE_ENTRYW)]
    advapi32.StartServiceCtrlDispatcherW.restype = wintypes.BOOL

    stop = threading.Event()
    status_lock = threading.Lock()
    state = {"handle": None, "checkpoint": 0}

    def report(current, win32_exit=NO_ERROR, specific_exit=0, wait_hint=0):
        with status_lock:
            status = SERVICE_STATUS()
            status.dwServiceType = SERVICE_WIN32_OWN_PROCESS
            status.dwCurrentState = current
            status.dwControlsAccepted = 0 if current in (START_PENDING, STOPPED) else ACCEPT_STOP | ACCEPT_SHUTDOWN
            status.dwWin32ExitCode = win32_exit
            status.dwServiceSpecificExitCode = specific_exit
            if current in (RUNNING, STOPPED):
                state["checkpoint"] = 0
            else:
                state["checkpoint"] += 1
            status.dwCheckPoint = state["checkpoint"]
            status.dwWaitHint = wait_hint
            if not advapi32.SetServiceStatus(state["handle"], ctypes.byref(status)):
                log.warning("SetServiceStatus failed (error %s)", ctypes.get_last_error())

    def handler(control, event_type, event_data, context):
        if control in (CONTROL_STOP, CONTROL_SHUTDOWN):
            report(STOP_PENDING, wait_hint=20000)
            stop.set()
            return NO_ERROR
        if control == CONTROL_INTERROGATE:
            return NO_ERROR
        return ERROR_CALL_NOT_IMPLEMENTED

    def service_main(argc, argv):
        state["handle"] = advapi32.RegisterServiceCtrlHandlerExW(SERVICE_NAME, callbacks["handler"], None)
        if not state["handle"]:
            log.error("RegisterServiceCtrlHandlerExW failed (error %s)", ctypes.get_last_error())
            return
        try:
            serve()
        except BaseException:  # never leave Windows waiting on a service that has gone
            log.exception("Unexpected problem in the service")
            report(STOPPED, ERROR_SERVICE_SPECIFIC_ERROR, 3)

    def serve():
        report(START_PENDING, wait_hint=60000)
        try:
            httpd, thread = start_app(home)
        except Exception:
            log.exception("Assure18 could not start. Fix the problem above, then start the service again.")
            report(STOPPED, ERROR_SERVICE_SPECIFIC_ERROR, 1)  # with the recovery options, Windows tries again
            return
        report(RUNNING)
        failed = False
        while not stop.wait(2):
            if not thread.is_alive():
                log.error("The web server stopped unexpectedly. Windows will restart the service.")
                failed = True
                break
        report(STOP_PENDING, wait_hint=20000)
        try:
            if not failed:
                httpd.shutdown()
            httpd.server_close()
        except Exception:
            log.exception("Problem while stopping")
        log.info("Assure18 stopped.")
        report(STOPPED, ERROR_SERVICE_SPECIFIC_ERROR if failed else NO_ERROR, 2 if failed else 0)

    # The callbacks must stay referenced for as long as Windows can call them.
    callbacks = {"handler": HANDLER_EX(handler), "main": SERVICE_MAIN(service_main)}
    table = (SERVICE_TABLE_ENTRYW * 2)()
    table[0].lpServiceName = SERVICE_NAME
    table[0].lpServiceProc = callbacks["main"]
    if not advapi32.StartServiceCtrlDispatcherW(table):  # returns when the service has stopped
        error = ctypes.get_last_error()
        if error == ERROR_FAILED_SERVICE_CONTROLLER_CONNECT:
            print("This command is run by Windows as the Assure18 service. To run Assure18 in this window instead, "
                  "stop the service and use the command: run", file=sys.__stderr__)
        else:
            log.error("StartServiceCtrlDispatcherW failed (error %s)", error)
        return 1
    return 0


# ------------------------------------------------------------------ installer step

def configure(home, port, public_url):
    """Run by the installer as SYSTEM after the service is registered. Exit code 0 means success."""
    home.mkdir(parents=True, exist_ok=True)
    protected = secure_folder(home, recursive=False)  # before anything is written inside it
    for folder in (home / "data", home / "logs", home / "reference"):
        folder.mkdir(parents=True, exist_ok=True)
    setup_logging(home, console=True, name="install.log")
    log.info("Configuring Assure18 in %s (program in %s)", home, INSTALL_DIR)
    if not protected:
        log.error("Could not restrict the permissions on %s to SYSTEM and Administrators.", home)
        return 3
    try:
        wrote = write_default_settings(home, port, public_url)
    except SettingsProblem as problem:
        log.error("%s Nothing was installed. Run the installer again with a corrected value.", problem)
        return 2
    if wrote:
        log.info("Wrote the default settings to %s", home / SETTINGS_FILE)
    else:
        log.info("Kept the existing settings file %s", home / SETTINGS_FILE)
        if (public_url or "").strip() or str(port or "").strip() not in ("", str(DEFAULT_PORT)):
            log.info("PUBLICURL and PORT only apply to a first install. Edit the settings file to change them.")
    if not secure_folder(home, recursive=True):
        return 3
    if WINDOWS:
        set_service_options()
    log.info("Done.")
    return 0


# ------------------------------------------------------------------ administrator tools

def status(home):
    path = home / SETTINGS_FILE
    print(f"Program folder:  {INSTALL_DIR}")
    print(f"Log files:       {home / 'logs'}")
    try:
        print(f"Settings file:   {path}{'' if path.is_file() else '  (missing: defaults are used)'}")
        found, repeated = read_settings(path)
        env = effective_settings(home, found)
    except PermissionError:
        print("Can't read the settings file. Run this as an administrator.")
        return 1
    except SettingsProblem as problem:
        print(f"Problem in the settings: {problem}")
        return 1
    print("Settings in use:")
    for key in sorted(env):
        print(f"  {key}={shown(key, env[key])}")
    for key in repeated:
        print(f"  Note: {key} appears more than once; the last one is used.")
    if WINDOWS:
        code, output = run_quietly([SYSTEM32 / "sc.exe", "query", SERVICE_NAME])
        print(f"Service:         {output}")
    return 0


def backup(home, destination):
    """Copies the settings file, reference templates and data folder. Databases are copied with SQLite's backup
    API, so each copy is consistent even while the service is running."""
    found, _ = read_settings(home / SETTINGS_FILE)
    data = Path(effective_settings(home, found)["ASSURE18_DATA"]).resolve()
    destination = Path(destination).resolve()
    for inside in (home.resolve(), data):
        if destination == inside or destination.is_relative_to(inside):
            print(f"Choose a backup folder outside {inside}.")
            return 2
    if destination.exists() and any(destination.iterdir()):
        print(f"{destination} is not empty. Choose a new folder.")
        return 2
    if not data.is_dir():
        print(f"There is no data folder at {data}.")
        return 1
    destination.mkdir(parents=True, exist_ok=True)
    secure_folder(destination, recursive=False)  # the copy holds everything, so only administrators may open it
    count = databases = 0
    if (home / SETTINGS_FILE).is_file():
        shutil.copy2(home / SETTINGS_FILE, destination / SETTINGS_FILE)
        count += 1
    if (home / "reference").is_dir():
        shutil.copytree(home / "reference", destination / "reference", dirs_exist_ok=True)
    for path in sorted(data.rglob("*")):
        target = destination / "data" / path.relative_to(data)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.name.endswith(("-journal", "-wal", "-shm")):
            continue
        elif path.suffix == ".db":
            target.parent.mkdir(parents=True, exist_ok=True)
            source, copy = sqlite3.connect(path, timeout=30), sqlite3.connect(target)
            try:
                source.backup(copy)
                databases += 1
            except sqlite3.DatabaseError as error:
                print(f"{path} is not a database Assure18 can read ({error}); copied it as a file.")
                copy.close()
                shutil.copy2(path, target)
            finally:
                copy.close()
                source.close()
            count += 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    when = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (destination / "BACKUP-INFO.txt").write_text(
        f"Assure18 backup taken {when} from {data}\n{count} files, {databases} databases.\n"
        "It holds every workspace, evidence file and account, and the settings file (with any email password).\n"
        "Store it at the highest classification of anything in it. To restore, see docs\\windows.md.\n", encoding="utf-8")
    print(f"Backed up {count} files ({databases} databases) to {destination}")
    return 0


def open_settings(home):
    if not WINDOWS:
        print(home / SETTINGS_FILE)
        return 0
    if not shell_open(SYSTEM32 / "notepad.exe", f'"{home / SETTINGS_FILE}"', verb="runas"):
        message("Couldn't open the settings file. It needs administrator rights.", error=True)
        return 1
    return 0


def restart(home):
    if not WINDOWS:
        print("The restart command is for Windows.")
        return 1
    if not is_admin():
        here = Path(__file__).resolve()
        return 0 if shell_open(sys.executable, f'-I -B -X utf8 "{here}" restart', verb="runas") else 1
    net = SYSTEM32 / "net.exe"
    run_quietly([net, "stop", SERVICE_NAME])
    code, output = run_quietly([net, "start", SERVICE_NAME])
    if code == 0:
        message("Assure18 has restarted.")
        return 0
    message(f"Assure18 didn't start. Check the log in {home / 'logs'}.\n\n{output}", error=True)
    return 1


def open_site():
    url = site_url()
    if WINDOWS:
        os.startfile(url)  # noqa: S606  (an http address from HKLM, which only administrators can change)
    else:
        print(url)
    return 0


# ------------------------------------------------------------------ command line

def main(argv=None):
    parser = argparse.ArgumentParser(prog="assure18_service.py", description="Runs Assure18 as a Windows service.")
    parser.add_argument("--home", type=Path, default=None, help=argparse.SUPPRESS)  # for testing elsewhere
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("service", help="what the Windows service runs")
    commands.add_parser("run", help="run in this window, for troubleshooting")
    commands.add_parser("status", help="show the settings in use and the service state")
    backup_command = commands.add_parser("backup", help="copy the settings and data to a new folder")
    backup_command.add_argument("folder")
    configure_command = commands.add_parser("configure", help="used by the installer")
    configure_command.add_argument("--port", default="")
    configure_command.add_argument("--public-url", default="")
    commands.add_parser("settings", help="open the settings file in Notepad as an administrator")
    commands.add_parser("restart", help="restart the service")
    commands.add_parser("open", help="open Assure18 in the browser")
    args = parser.parse_args(argv)
    home = (args.home or default_home()).resolve()
    os.chdir(INSTALL_DIR)
    if args.command == "service":
        setup_logging(home)
        return run_service(home) if WINDOWS else run_console(home)
    if args.command == "run":
        return run_console(home)
    if args.command == "configure":
        return configure(home, args.port, args.public_url)
    if args.command == "status":
        return status(home)
    if args.command == "backup":
        return backup(home, args.folder)
    if args.command == "settings":
        return open_settings(home)
    if args.command == "restart":
        return restart(home)
    return open_site()


if __name__ == "__main__":
    sys.exit(main())
