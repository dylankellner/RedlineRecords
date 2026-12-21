# Installing Assure18 on your own infrastructure

Assure18 runs as one Python process with no third-party packages. You need a Linux server (or any machine with Docker), a DNS name, and a TLS certificate, which Caddy can get for you automatically.

Before real evidence goes in, get your organisation's approval for the host. It must be assessed for the highest classification you will store, and hosted in Australia for government information.

## 1. Check the download

Compare the package's SHA-256 with the one shown on the download page:

```bash
shasum -a 256 assure18-selfhosted-*.zip
```

After unzipping, you can check every file against the list inside:

```bash
cd assure18-*/ && shasum -a 256 -c SHA256SUMS
```

## 2. Add the official templates

Put the current IS18 templates in `reference/` (see `reference/README.md`). Assure18 works without them, but needs them to export the annual return and the audit report.

## 3. Choose how to run it

### Option A: Docker

```bash
cp assure18.env.example assure18.env    # then edit it
chmod 600 assure18.env
docker compose up -d --build
```

The container runs as an unprivileged user with a read-only file system and no extra capabilities. Data is kept in the `assure18-data` volume. It listens only on `127.0.0.1:8018`, for the reverse proxy.

### Option B: Linux with systemd

Needs Python 3.11 or later.

```bash
sudo useradd --system --home /srv/assure18 --shell /usr/sbin/nologin assure18
sudo mkdir -p /srv/assure18/app /srv/assure18/data /etc/assure18
sudo cp -r app library reference /srv/assure18/app/
sudo chown -R assure18:assure18 /srv/assure18/data && sudo chmod 700 /srv/assure18/data
sudo cp assure18.env.example /etc/assure18/assure18.env && sudo chmod 600 /etc/assure18/assure18.env   # then edit it
sudo cp deploy/assure18.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now assure18
```

### Option C: cPanel

Use cPanel's **Setup Python App**, with `assure18_wsgi.py` as the startup file. cPanel provides HTTPS through AutoSSL, so skip step 4. Follow [cpanel.md](cpanel.md); upload this package where it says `Assure18-deploy.zip`, and rename the extracted folder (such as `assure18-1.0.0`) to `assure18`.

### Option D: Windows Server installer

Run `Assure18-<version>-x64.msi` on Windows Server 2016 or later. It bundles Python and runs Assure18 as a Windows service behind IIS; follow [windows.md](windows.md) instead of steps 1 to 5.

## 4. Put HTTPS in front

Install Caddy, copy `deploy/Caddyfile` to `/etc/caddy/Caddyfile`, change the host name and reload Caddy. Any proxy that terminates TLS and forwards to `127.0.0.1:8018` works. Allow only ports 80 and 443 through the firewall.

## 5. Create the first account

Open your address and sign up. The first account creates the workspace and becomes its owner. With `ASSURE18_SIGNUP=closed`, everyone else joins by invitation from **Settings → People**.

## Settings

| Setting | What it does |
|---|---|
| `ASSURE18_PUBLIC_URL` | The address people use. Must start with `https://` when hosted. |
| `ASSURE18_SIGNUP` | `closed` (recommended): invitations only, after the first account. |
| `ASSURE18_LANDING` | `off` skips the marketing page and opens sign-in. |
| `ASSURE18_DEMO` | `off` turns off the no-sign-in demo workspace. Keep it off for an internal install. |
| `ASSURE18_TRUST_PROXY` | `1` behind a reverse proxy, so lockouts use each visitor's own address. |
| `ASSURE18_SMTP_*` | Your mail server, for password reset emails. Without it, owners reset sign-ins from **Settings → People**. |

Full details are in `docs/deploy.md`, and the security design is in `docs/security.md`.

## Check the installation

From the unzipped folder, this runs 56 security checks against a throwaway server with made-up accounts:

```bash
python3 tools/check_auth.py
```

## Updating

Replace the `app` and `library` folders (or rebuild the container) with the new version and restart. Your data folder is not touched. Back it up first.
