# Installing Assure18 on Windows Server

The Assure18 installer (`Assure18-<version>-x64.msi`) sets up Assure18 on a Windows server in one step. It brings its own copy of Python, so nothing else needs to be installed first, and runs Assure18 as a Windows service that starts with the server and restarts if it stops.

Assure18 itself only speaks plain HTTP, and only to programs on the same server. People reach it through IIS (or another reverse proxy or load balancer), which provides HTTPS. This guide sets that up with IIS.

Before real evidence goes in, get your organisation's approval for the server. It must be assessed for the highest classification you will store, and hosted in Australia for government information.

## What the installer does

| Where | What |
|---|---|
| `C:\Program Files\Assure18` | The program: `app`, `library`, `docs`, the bundled Python (`python\`) and the service host (`service\assure18_service.py`). Replaced on every upgrade. |
| `C:\ProgramData\Assure18\assure18.env` | The settings file. Written once, on the first install. Upgrades never change it. |
| `C:\ProgramData\Assure18\data` | Workspaces, evidence files and accounts. |
| `C:\ProgramData\Assure18\logs` | `assure18.log` (the service) and `install.log` (the installer's configure step). |
| `C:\ProgramData\Assure18\reference` | Where you put the official IS18 templates. |
| Windows service **Assure18** | Runs `python.exe ... assure18_service.py service` as LocalSystem. Starts automatically (delayed) at boot. Restarts after 5 seconds, then 30 seconds, then every minute if it stops unexpectedly. |
| Start menu, **Assure18** | **Open Assure18**, **Assure18 settings**, **Restart Assure18** and **Assure18 Windows guide** (this page). |

Everything in `C:\ProgramData\Assure18` can only be opened by SYSTEM and members of the Administrators group. The installer sets this, and the service checks it every time it starts. Uninstalling leaves the whole folder in place.

The installer does not include the official IS18 templates. The audit report template is for internal Queensland Government use, so each organisation adds the templates itself (see [Official templates](#official-templates)).

## Requirements

- 64-bit Windows Server 2016 or later (Windows Server 2022 or 2025 recommended). Windows 10 or 11 also works, for testing.
- An administrator account on the server.
- IIS with **URL Rewrite** and **Application Request Routing (ARR)** for HTTPS (see [HTTPS with IIS](#https-with-iis)), or another reverse proxy or load balancer that terminates TLS.
- A DNS name for the site, such as `assure18.example.gov.au`, and a TLS certificate for it.
- An encrypted disk (BitLocker or similar). Assure18 does not encrypt its own files.
- The server's clock set by Windows Time. Two-factor codes are checked against it.
- Microsoft Edge, Chrome or Firefox to use Assure18. Internet Explorer does not work.

## Install

### With the Windows interface

1. Check the installer's SHA-256 against the one you were given: `Get-FileHash .\Assure18-1.0.0-x64.msi`
2. Double-click the MSI and accept the administrator prompt. There are no questions: it installs, starts the service and finishes.
3. Open **Start**, **Assure18**, **Assure18 settings**, set `ASSURE18_PUBLIC_URL` to your https:// address (see [Settings](#settings)), save, then choose **Restart Assure18**.

### Silently, or with your settings

From an administrator PowerShell or command prompt:

```powershell
msiexec /i Assure18-1.0.0-x64.msi PUBLICURL=https://assure18.example.gov.au /qn /l*v C:\Windows\Temp\assure18-install.log
```

| Property | Default | What it sets |
|---|---|---|
| `PUBLICURL` | `http://localhost:8018` | `ASSURE18_PUBLIC_URL`: the address people use, with no folder after it. |
| `PORT` | `8018` | `ASSURE18_PORT`: the port Assure18 listens on at 127.0.0.1. |

These only apply when the settings file is written, on the first install. On later installs and upgrades the existing file is kept and the properties are ignored (the configure step notes this in `install.log`). To change them afterwards, edit the settings file.

If the installer fails, the MSI log (`/l*v`) and `C:\ProgramData\Assure18\logs\install.log` say why. A failed install rolls back and leaves the server as it was, apart from `C:\ProgramData\Assure18`.

### Check it is running

```powershell
Get-Service Assure18
Invoke-WebRequest http://127.0.0.1:8018/signin -UseBasicParsing | Select-Object StatusCode
```

`Running` and `200` mean Assure18 is working. Use the port you chose if it isn't 8018.

## First sign-in: the owner account

With the default settings (`ASSURE18_SIGNUP=closed`), only the very first account can sign up. It creates the workspace and becomes its owner. After that, sign-up is closed and everyone else joins by invitation. So create the owner account straight away, before you tell anyone the address.

You can do it on the server itself, before HTTPS is set up. Only programs on the server can reach Assure18, so nobody else can take the first account first.

1. On the server, open Microsoft Edge at `http://localhost:8018/signup` (Internet Explorer can't run Assure18. On Windows Server 2016 or 2019, install Edge, or do this from an administrator's computer once HTTPS works.)
2. Enter your name, your work email address, your organisation's name and a password of at least 12 characters, and choose how you'll use Assure18 (**Department team** for most organisations).
3. Set up two-factor authentication: scan the QR code with an authenticator app and enter the code. It is required for every account.
4. Save the ten recovery codes somewhere safe. Each can be used once if the authenticator is lost.
5. Invite colleagues from **Settings**, **People**. Each invitation is a single-use link, valid for 7 days. Send it through a channel your organisation approves. An owner can also reset a person's sign-in there.

If someone else reaches the sign-up page later, they see that new workspaces are by invitation only.

## HTTPS with IIS

IIS receives the HTTPS requests and passes them to Assure18 at `http://127.0.0.1:8018`. You need IIS with two Microsoft add-ons: **URL Rewrite** and **Application Request Routing (ARR) 3.0**, both from iis.net.

### 1. Install IIS and the add-ons

```powershell
Install-WindowsFeature Web-Server, Web-Mgmt-Console, Web-Request-Monitor
```

Then install URL Rewrite 2.1 and ARR 3.0 (download them from iis.net on a machine with internet access, check the publisher is Microsoft, and copy them over).

### 2. Turn on ARR's proxy

ARR's settings apply to the whole server, so they can't go in `web.config`. In an administrator prompt:

```bat
%windir%\system32\inetsrv\appcmd.exe set config -section:system.webServer/proxy /enabled:"True" /preserveHostHeader:"True" /includePortInXForwardedFor:"False" /reverseRewriteHostInResponseHeaders:"False" /timeout:"00:10:00" /commit:apphost
```

- `preserveHostHeader` passes the address people used, so it matches `ASSURE18_PUBLIC_URL`.
- `includePortInXForwardedFor:"False"` stops ARR adding the visitor's port to the address it passes on (`203.0.113.7:51234`). The port changes with every connection, so lockouts and rate limits, which Assure18 applies per address, would stop working. (The Windows service also removes a port if one arrives, but other tools reading IIS's logs and headers will expect it off.)
- `timeout` allows 10 minutes for large uploads and response packs. The default is 2 minutes.

### 3. Create the site

1. Make an empty folder for the site, such as `C:\inetpub\assure18`. It only holds `web.config`; Assure18's own files stay where they are.
2. In IIS Manager, add a website with that folder, an **https** binding for `assure18.example.gov.au` with your certificate (tick **Require Server Name Indication** if the server hosts other sites), and an **http** binding on port 80 for the redirect.
3. Put this `web.config` in the folder. Change `8018` if you chose another port.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <!-- Send anyone who arrives on http:// to https:// -->
        <rule name="HTTPS only" stopProcessing="true">
          <match url=".*" />
          <conditions>
            <add input="{HTTPS}" pattern="off" />
          </conditions>
          <action type="Redirect" url="https://{HTTP_HOST}{REQUEST_URI}" redirectType="Permanent" />
        </rule>
        <!-- Everything else goes to Assure18, with the address exactly as the browser sent it -->
        <rule name="Assure18" stopProcessing="true">
          <match url=".*" />
          <action type="Rewrite" url="http://127.0.0.1:8018{UNENCODED_URL}" appendQueryString="false" />
        </rule>
      </rules>
    </rewrite>
    <security>
      <requestFiltering>
        <!-- 512 MB: evidence files can be 50 MB and a response pack 500 MB. The IIS default is about 28 MB. -->
        <requestLimits maxAllowedContentLength="536870912" />
      </requestFiltering>
    </security>
    <!-- Show Assure18's own messages (such as "Those details weren't recognised") instead of IIS error pages -->
    <httpErrors existingResponse="PassThrough" />
    <httpProtocol>
      <customHeaders>
        <remove name="X-Powered-By" />
      </customHeaders>
    </httpProtocol>
  </system.webServer>
</configuration>
```

Assure18 sets its own security headers (HSTS, Content Security Policy and the rest), so IIS needs no header rules. On Windows Server 2019 or later you can also add `removeServerHeader="true"` to `requestFiltering` so IIS doesn't name itself.

### 4. Tell Assure18 its address

In **Assure18 settings**, set:

```
ASSURE18_PUBLIC_URL=https://assure18.example.gov.au
ASSURE18_TRUST_PROXY=1
```

Save, choose **Restart Assure18**, and open `https://assure18.example.gov.au`. You should see the sign-in page with a valid certificate.

The address must match what people type exactly: Assure18 refuses requests for other host names, and accepts changes only from pages at this address. With an `https://` address, Assure18 also marks its cookies Secure and sends HSTS.

### Another proxy or a load balancer

Anything that terminates TLS and forwards to `http://127.0.0.1:8018` on this server works the same way. If the proxy runs on another machine, set `ASSURE18_BIND` to this server's own address (never `0.0.0.0` on a server with other networks), allow only the proxy to reach the port in Windows Defender Firewall, and make sure the proxy sets `X-Forwarded-For` to the visitor's address without a port. Allow request bodies of at least 512 MB.

## Firewall

Assure18 listens only on 127.0.0.1, so it needs no firewall rule, and port 8018 should never be opened. Open only HTTPS (and HTTP, for the redirect) for IIS. IIS usually adds these rules itself; if not:

```powershell
New-NetFirewallRule -DisplayName "IIS HTTPS (Assure18)" -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow
New-NetFirewallRule -DisplayName "IIS HTTP redirect (Assure18)" -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow
```

Limit the remote addresses (`-RemoteAddress`) to your organisation's networks if Assure18 doesn't need to be reached from the internet.

## Settings

All settings are in `C:\ProgramData\Assure18\assure18.env`, one `KEY=value` per line. Use **Start**, **Assure18**, **Assure18 settings** to open it in Notepad as an administrator, save it as UTF-8, then choose **Restart Assure18**. Only lines starting with `ASSURE18_` are read, `#` starts a comment, and if a setting appears twice the last one wins. Environment variables set in Windows are ignored, so this file is the only place to look.

| Setting | Default on Windows | What it does |
|---|---|---|
| `ASSURE18_PUBLIC_URL` | `http://localhost:8018` | The address people use. Must be your `https://` address once IIS is set up. |
| `ASSURE18_BIND` | `127.0.0.1` | The address Assure18 listens on. Keep `127.0.0.1` when IIS is on the same server. |
| `ASSURE18_PORT` | `8018` | The port it listens on. Change `web.config` to match. |
| `ASSURE18_DATA` | `C:\ProgramData\Assure18\data` | The data folder. If you move it, restrict its permissions yourself (see below). |
| `ASSURE18_SIGNUP` | `closed` | `closed`: only the first account can sign up, then invitations only. |
| `ASSURE18_LANDING` | `off` | `off`: no marketing pages; visitors go straight to sign-in. |
| `ASSURE18_DEMO` | `off` | `off`: no public demo workspace. Keep it off for an internal install. |
| `ASSURE18_TRUST_PROXY` | `1` | `1` when IIS or another proxy forwards requests, so lockouts and rate limits use each visitor's address from `X-Forwarded-For`. Set `0` if people connect to Assure18 directly, or anyone could pretend to be any address. |
| `ASSURE18_SMTP_HOST`, `_PORT`, `_SECURITY`, `_USER`, `_PASSWORD`, `_FROM` | not set | Your mail server, for password reset emails. `_SECURITY` is `starttls` (port 587), `ssl` (port 465) or `none` (only for a relay on this server). Without `_HOST` and `_FROM`, owners reset sign-ins from **Settings**, **People**. |

Other `ASSURE18_` settings described in `docs\deploy.md` work here too. If a line is missing, the Windows service uses the value in the second column. (Assure18 started by hand with `python app\server.py` has different defaults: open sign-up, the marketing pages and the demo.)

To see the settings in use, with passwords hidden, run in an administrator prompt:

```bat
"C:\Program Files\Assure18\python\python.exe" -I -B -X utf8 "C:\Program Files\Assure18\service\assure18_service.py" status
```

If you move the data folder, restrict it to SYSTEM and Administrators:

```bat
icacls D:\Assure18-data /inheritance:r /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F
```

## Official templates

Assure18 fills in the official IS18 templates but does not include them. Download the current versions from the [Information security annual return page](https://www.forgov.qld.gov.au/information-technology/queensland-government-enterprise-architecture-qgea/qgea-directions-and-guidance/qgea-policies-standards-and-guidelines/information-security-annual-return) on the For government website, or ask your Cyber Security Unit contact, and put them here:

```
C:\ProgramData\Assure18\reference\data-submission-template\   the annual return data submission template (.xlsx)
C:\ProgramData\Assure18\reference\audit-report-template\      the ISMS assurance audit report template (.docx)
```

Only administrators can read this folder, upgrades leave it alone and the backup command copies it. Everything else works without the templates; the Reports page says when one is missing. When a new template is published, replace the old file and check the exported document before you submit it.

## Logs

| Log | Where |
|---|---|
| The service | `C:\ProgramData\Assure18\logs\assure18.log` (5 files of up to 5 MB each, oldest removed) |
| The installer's configure step | `C:\ProgramData\Assure18\logs\install.log` |
| The MSI itself | wherever `/l*v` put it |
| Service starts, stops and crashes | Event Viewer, **Windows Logs**, **System**, source **Service Control Manager** |
| Sign-ins, invitations, exports and changes | In Assure18: each workspace's activity history (owners can export it as CSV) |

Assure18 does not log each web request; IIS does (`C:\inetpub\logs\LogFiles`).

## Updating

Run the new MSI the same way as the first install (double-click, or `msiexec /i Assure18-<new version>-x64.msi /qn`). It stops the service, removes the old program files, installs the new ones and starts the service again. The settings file, data, templates and logs in `C:\ProgramData\Assure18` are kept. Back up first.

An older MSI won't install over a newer version. To go back, uninstall, install the older MSI, and restore the backup taken before the update if the newer version changed the data.

Python is part of the installer (Python 3.14, which receives security fixes until October 2030), so Python security fixes arrive in Assure18 updates. Patch Windows as usual.

## Backups

Back up `C:\ProgramData\Assure18`: it holds `data\system.db` (accounts and sessions), one folder per workspace with its database and evidence files, the settings file and the templates. The backup command makes a consistent copy of every database while the service keeps running:

```bat
"C:\Program Files\Assure18\python\python.exe" -I -B -X utf8 "C:\Program Files\Assure18\service\assure18_service.py" backup D:\Backups\Assure18\2026-12-15
```

The folder must be new or empty. Only SYSTEM and Administrators can open the copy, because it holds everything, including any email password in the settings file. Store backups at the highest classification of what is inside, keep them off the server, and test a restore.

To take one every night, create a scheduled task that runs as SYSTEM:

```powershell
$command = "& 'C:\Program Files\Assure18\python\python.exe' -I -B -X utf8 'C:\Program Files\Assure18\service\assure18_service.py' backup ('D:\Backups\Assure18\' + (Get-Date -Format yyyy-MM-dd))"
$action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -Command `"$command`""
Register-ScheduledTask -TaskName "Assure18 backup" -Action $action -Trigger (New-ScheduledTaskTrigger -Daily -At 2am) -User SYSTEM -RunLevel Highest
```

Remove old backups according to your records policy. Workspace owners can also download a backup of their own workspace from **Settings**, **Your data**.

### Restore

1. Stop the service: `Stop-Service Assure18`
2. Rename `C:\ProgramData\Assure18\data` to `data-old`.
3. Copy the backup's `data` folder to `C:\ProgramData\Assure18\data` (and `assure18.env` and `reference` if you need them).
4. Reset the permissions so everything inherits the folder's: `"C:\Program Files\Assure18\python\python.exe" -I -B -X utf8 "C:\Program Files\Assure18\service\assure18_service.py" configure`
5. Start the service: `Start-Service Assure18`, sign in and check. Then delete `data-old`.

## Uninstall

Use **Settings**, **Apps** (or **Programs and Features**), choose **Assure18** and **Uninstall**. Or, in an administrator prompt, `msiexec /x Assure18-1.0.0-x64.msi /qn` with the MSI you installed.

This stops and removes the service and removes `C:\Program Files\Assure18` and the Start menu shortcuts. It keeps `C:\ProgramData\Assure18` (settings, data, templates and logs), so a later install picks up where you left off.

To remove everything, take a final backup if you need one, then delete `C:\ProgramData\Assure18` as an administrator. That can't be undone. Remove the IIS site, `web.config` folder and firewall rules too if nothing else uses them.

## Troubleshooting

Start with `C:\ProgramData\Assure18\logs\assure18.log` and the `status` command above.

| Problem | What to check |
|---|---|
| The service won't start, or stops straight away | The log says why. Common causes: the port is already used by another program (`netstat -ano \| findstr :8018`; choose another `ASSURE18_PORT`), or a mistyped setting such as a port that isn't a number. |
| The install fails with error 1920 ("service failed to start") | The same causes. The install is rolled back; the reason is in `assure18.log`. Run it again with another `PORT=`, or fix the settings file and run it again. |
| The install fails in the configure step | `install.log` says why, usually a `PUBLICURL` with a folder, spaces or quotes in it. Use just the address, such as `https://assure18.example.gov.au`. |
| You want to watch it run | Stop the service, then run the same command with `run` instead of `status`. It runs in the window and logs there; Ctrl+C stops it. Start the service again afterwards. |
| `{"error": "unknown host"}` | The address in the browser isn't `ASSURE18_PUBLIC_URL`. Fix the setting (scheme, name and any port must match), or turn on `preserveHostHeader` in ARR. |
| Sign-in or saving says "Refused" | Same cause: the page's address must match `ASSURE18_PUBLIC_URL` exactly. |
| Sign-in seems to work but you are sent back to sign-in | You opened an `http://` address other than localhost while `ASSURE18_PUBLIC_URL` is `https://`. Secure cookies need HTTPS. |
| 502.3 Bad Gateway from IIS | Assure18 isn't running, or a long upload or export took longer than ARR's timeout. |
| Uploads over about 28 MB fail (404.13 or 413) | `maxAllowedContentLength` is missing from `web.config`. |
| IIS error pages instead of Assure18's messages | `httpErrors existingResponse="PassThrough"` is missing from `web.config`. |
| One person's failed sign-ins lock out others, or lockouts never happen | `ASSURE18_TRUST_PROXY` must be `1` behind IIS (with `0`, every visitor looks like IIS itself), and ARR's `includePortInXForwardedFor` should be off. |
| Every two-factor code is rejected | The server's clock is wrong. Check with `w32tm /query /status`. |
| The Reports page says a template is missing | Put it in `C:\ProgramData\Assure18\reference\...` (see [Official templates](#official-templates)). |
| "Assure18 settings" or "Restart Assure18" does nothing | They need administrator rights; accept the prompt. |
| Antivirus slows Assure18 or locks its files | Ask your security team about scanning exclusions for `C:\ProgramData\Assure18\data`. |

## Why a Windows service

Assure18 runs as a real Windows service, hosted by a small script that uses only Python's standard library (`ctypes` talks to the Windows Service Control Manager). No third-party service wrapper is installed. This was chosen over a Task Scheduler task because:

- Windows Installer manages services itself. The MSI registers the service, stops it before replacing files (so upgrades never hit files in use or need a restart), starts it when done, and removes it on uninstall, without custom scripts for any of that.
- Windows restarts a service that stops unexpectedly (the recovery options), and records it in the event log. Task Scheduler only retries a task that fails to launch, not one that stops later, and stops tasks after 3 days and runs them at low priority unless told otherwise.
- Administrators already know how to manage services: `services.msc`, `Get-Service`, `Restart-Service`, monitoring tools and Group Policy all work as usual.

The service runs as LocalSystem, because only SYSTEM and Administrators can open the data folder. It runs Python with `-I` (ignore Python environment variables and user folders), `-B` (write nothing into Program Files) and `-X utf8` (read and write UTF-8 rather than the Windows code page). It turns off the address sharing that Python's web server asks for by default (which on Windows would let another program bind the same port), so nothing else can listen on 127.0.0.1:8018 alongside it.

## Building the installer

For developers. On Windows, with the WiX Toolset v5 command line (`dotnet tool install --global wix --version 5.0.2`):

```powershell
.\installer\windows\build.ps1
```

It downloads the Python embeddable package pinned in `installer\windows\pins.json`, refuses it unless its SHA-256 matches, then runs `tools\build_msi.py`. That chooses the files exactly as `tools/build_release.py` does (so the official templates are never included), checks the staged files, generates the WiX component list and builds `releases\Assure18-<version>-x64.msi`. On Linux or macOS, `python3 tools/build_msi.py --python-zip <zip> --toolset wixl` builds it with msitools. `python3 tools/build_msi.py --dry-run` stages and checks everything without building. Run `tools/build_release.py` after building the MSI, and the self-hosted package includes it; the Self-hosted page on the website then describes the Windows installer. Sign the MSI with your organisation's code-signing certificate before you distribute it (`build.ps1 -SignThumbprint <thumbprint> -TimestampUrl <url>`).

When a new Python 3.14 release comes out, update `installer\windows\pins.json` from its release page on python.org (the version, the embeddable package's address and its SHA-256), then build again. Each Assure18 release should bundle the newest 3.14 release available when it is built.
