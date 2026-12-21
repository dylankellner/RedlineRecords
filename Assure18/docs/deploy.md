# Hosting Assure18

Assure18 is a single Python process with no third-party packages. To host it, run it on a server you control, behind a reverse proxy that provides HTTPS. This guide uses Caddy (automatic certificates) and systemd on Linux. On cPanel shared hosting, follow [cpanel.md](cpanel.md) instead. Any proxy that terminates TLS and forwards to `127.0.0.1` works the same way.

Before real evidence goes in, get your organisation's approval for the host. It must be assessed for the highest classification you will store. For PROTECTED material that means systems approved for PROTECTED, hosted in Australia.

## 1. Requirements

- Python 3.11 or later.
- A DNS name for the site, for example `assure18.example.com.au`.
- An encrypted disk for the data folder. Assure18 does not encrypt its own files (see `docs/security.md`).

## 2. Install

```bash
sudo useradd --system --home /srv/assure18 --shell /usr/sbin/nologin assure18
sudo mkdir -p /srv/assure18/app /srv/assure18/data
sudo cp -r app library reference /srv/assure18/app/
sudo chown -R root:root /srv/assure18/app
sudo chown -R assure18:assure18 /srv/assure18/data
sudo chmod 700 /srv/assure18/data
```

The program files are owned by root and only readable by the service. Only the data folder is writable by it.

## 3. Settings

All settings are environment variables.

| Variable | Default | What it does |
|---|---|---|
| `ASSURE18_PUBLIC_URL` | `http://localhost:PORT` | The address people use, such as `https://assure18.example.com.au`. When it starts with `https://`, cookies are marked Secure with the `__Host-` prefix and HSTS is sent. Invitation links use this address. Requests for any other host name are refused. |
| `ASSURE18_DATA` | `~/Assure18-data` | Where workspaces, files and accounts are stored. |
| `PORT` | `8018` | The port to listen on. |
| `ASSURE18_BIND` | `127.0.0.1` | The address to listen on. Keep it on `127.0.0.1` so only the proxy can reach it. |
| `ASSURE18_SIGNUP` | `open` | `open` lets anyone create a workspace. `closed` allows only the first account, then invitations only. Use `closed` for a single organisation. |
| `ASSURE18_SMTP_HOST`, `_PORT`, `_SECURITY`, `_USER`, `_PASSWORD`, `_FROM` | not set | Your email server, for "forgot password" emails. `_SECURITY` is `starttls` (default, port 587), `ssl` (port 465) or `none`. Certificates are checked. Without `_HOST` and `_FROM`, emailed resets are off. |
| `ASSURE18_LANDING` | `on` | `off` sends visitors from the marketing pages straight to sign-in. Use it for an internal install. |
| `ASSURE18_DEMO` | `on` | `off` turns off the no-sign-in demo. |
| `ASSURE18_QUOTA_MB` | `5120` with open sign-up, otherwise `0` | The most each workspace can store, in MB. `0` means no limit. With open sign-up, this stops one account filling the server's disk. Demo workspaces are always limited to 25 MB. |
| `ASSURE18_LARGE_UPLOADS` | `3` | How many uploads over 8 MB the server takes at once. Others wait up to a minute, so a burst of large uploads can't use up the server's memory. |
| `ASSURE18_TRUST_PROXY` | off | Set to `1` behind a proxy, so lockouts and rate limits use the visitor's address from `X-Forwarded-For` instead of the proxy's. Only set it when a proxy is in front, or anyone could pretend to be any address. |

## 4. Run it as a service

`/etc/systemd/system/assure18.service`:

```ini
[Unit]
Description=Assure18
After=network.target

[Service]
User=assure18
Group=assure18
WorkingDirectory=/srv/assure18/app
ExecStart=/usr/bin/python3 /srv/assure18/app/app/server.py
Environment=ASSURE18_PUBLIC_URL=https://assure18.example.com.au
Environment=ASSURE18_DATA=/srv/assure18/data
Environment=ASSURE18_SIGNUP=closed
Environment=ASSURE18_TRUST_PROXY=1
Environment=PORT=8018
Restart=on-failure
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/srv/assure18/data
UMask=0077

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now assure18
```

## 5. HTTPS with Caddy

`/etc/caddy/Caddyfile`:

```
assure18.example.com.au {
    reverse_proxy 127.0.0.1:8018
    request_body {
        max_size 510MB
    }
}
```

Caddy gets and renews the certificate itself and redirects HTTP to HTTPS. Assure18 sets its own security headers, so the proxy needs no header rules. Allow only ports 80 and 443 through the firewall.

## 6. First sign-in

1. Open the site and choose **Get started**.
2. The first account creates the first workspace and becomes its owner. With `ASSURE18_SIGNUP=closed`, nobody else can sign up after this.
3. Set up the authenticator app and store the recovery codes.
4. Invite colleagues from **Settings → People**. Each invitation is a single-use link, valid for 7 days. Send it through a channel your organisation approves.

If the data folder already holds a single-user Assure18 database from the earlier, local-only version, the first workspace created on the server takes it over, with its files.

## 7. Backups

Back up the whole data folder. It holds `system.db` (accounts and sessions) and one folder per workspace. SQLite files are safe to copy with its backup command while the service runs:

```bash
sudo -u assure18 sqlite3 /srv/assure18/data/system.db ".backup /srv/backup/system.db"
```

Or stop the service for a moment and copy the folder. Store backups at the highest classification of what is inside, and test a restore.

Workspace owners can also download a backup of their own workspace from **Settings → Your data**.

## 8. Keeping it healthy

- Patch the operating system and Python. Assure18 has no other dependencies.
- Watch the service log (`journalctl -u assure18`) for errors.
- The activity history in each workspace records sign-ins, invitations, exports and changes. Owners can export it as CSV.

## Things to know

- **Email is optional.** Without the `ASSURE18_SMTP_*` settings there is no "forgot password" email: the page tells people to ask their workspace owner, who resets their sign-in from **Settings → People**.
- **The demo.** `/demo` lets anyone try a workspace of invented data without signing in. Each one is deleted after 2 hours. If you are hosting for a single organisation, set `ASSURE18_DEMO=off`.
- **Ready-made files.** `deploy/assure18.service` and `deploy/Caddyfile` are hardened versions of the examples above. There is also a `Dockerfile` and `compose.yaml` (not yet tested on this project).
- **One process.** Lockouts are stored in the database, but the per-address rate limit is held in memory and resets on restart. Run one instance per data folder.
- **Upload size.** Each file is limited to 50 MB, and a response pack to 500 MB. The proxy limit above allows for the largest pack.
