"""For WSGI hosts that look for passenger_wsgi.py. The app itself is in assure18_wsgi.py.

On cPanel, set the Application startup file to assure18_wsgi.py instead. cPanel may replace this file with its own
loader for that file, which is fine.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assure18_wsgi import application  # noqa: E402,F401
