# Assure18 container image. The application uses only the Python standard library, so nothing is installed with pip.
FROM python:3.12-slim

RUN useradd --system --uid 10001 --no-create-home assure18 \
 && mkdir -p /data && chown assure18:assure18 /data && chmod 700 /data

WORKDIR /opt/assure18
COPY app ./app
COPY library ./library
COPY reference ./reference

ENV ASSURE18_DATA=/data \
    ASSURE18_BIND=0.0.0.0 \
    PORT=8018 \
    ASSURE18_SIGNUP=closed \
    ASSURE18_LANDING=off \
    ASSURE18_DEMO=off \
    PYTHONDONTWRITEBYTECODE=1

USER assure18
EXPOSE 8018
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/robots.txt')"
CMD ["python3", "app/server.py"]
