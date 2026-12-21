"""Sends account emails (password resets) through your organisation's mail server, using only the standard library.

Settings (environment variables)
    ASSURE18_SMTP_HOST      mail server name. Email is off when this is not set.
    ASSURE18_SMTP_PORT      default 587 (STARTTLS), or 465 with ASSURE18_SMTP_SECURITY=ssl
    ASSURE18_SMTP_SECURITY  "starttls" (default), "ssl", or "none" (only for a relay on the same machine)
    ASSURE18_SMTP_USER      user name, if the server needs one
    ASSURE18_SMTP_PASSWORD  password for that user
    ASSURE18_SMTP_FROM      the sender address, e.g. Assure18 <no-reply@example.com.au>

Messages are sent in the background, so how long a request takes does not reveal whether an account exists.
Certificates are verified. Failures are written to the service log without the message content.
"""
import os
import smtplib
import ssl
import sys
import threading
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

HOST = os.environ.get("ASSURE18_SMTP_HOST", "").strip()
SECURITY = os.environ.get("ASSURE18_SMTP_SECURITY", "starttls").strip().lower()
PORT = int(os.environ.get("ASSURE18_SMTP_PORT", "465" if SECURITY == "ssl" else "587"))
USER = os.environ.get("ASSURE18_SMTP_USER", "")
PASSWORD = os.environ.get("ASSURE18_SMTP_PASSWORD", "")
SENDER = os.environ.get("ASSURE18_SMTP_FROM", "").strip()


def configured():
    return bool(HOST and SENDER)


def _deliver(message):
    try:
        context = ssl.create_default_context()
        if SECURITY == "ssl":
            server = smtplib.SMTP_SSL(HOST, PORT, timeout=20, context=context)
        else:
            server = smtplib.SMTP(HOST, PORT, timeout=20)
            if SECURITY != "none":
                server.starttls(context=context)
        with server:
            if USER:
                server.login(USER, PASSWORD)
            server.send_message(message)
    except Exception as error:  # noqa: BLE001  a failed email must never break a request
        print(f"Assure18: could not send email ({type(error).__name__}: {error})", file=sys.stderr, flush=True)


def send(to, subject, body):
    """Queues a plain-text email. Returns False when email is not set up."""
    if not configured():
        return False
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = SENDER, to, subject
    message["Date"], message["Message-ID"] = formatdate(localtime=True), make_msgid(domain=SENDER.rsplit("@", 1)[-1].strip("> "))
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(body)
    threading.Thread(target=_deliver, args=(message,), daemon=True).start()
    return True
