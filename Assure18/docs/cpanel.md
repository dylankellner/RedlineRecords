# Running Assure18 on cPanel

This guide uses cPanel's **Setup Python App** feature. Assure18 runs through `assure18_wsgi.py`, which hands each request to the same code the standalone server uses, so every page, check and security header is the same. It needs no extra packages.

## Before you start

- In cPanel, look under **Software** for **Setup Python App**. If it isn't there, your plan can't run Python web apps: ask your host, or use a small VPS with [deploy.md](deploy.md).
- The app needs **Python 3.11 or later**. Check that the version list in Setup Python App includes one.
- Ask your host how large an upload they allow. Evidence files can be up to 50 MB, and auditor response packs up to 500 MB. If the host's limit is lower, those uploads will fail.
- Shared hosting means other customers' sites run on the same server. Check that your organisation allows the classification of what you will store there. For PROTECTED information, or anything your policy keeps on approved infrastructure, use your own servers instead.

In the steps below, replace `USER` with your cPanel user name and `assure18.example.com.au` with your address.

## 1. Create the address and turn on HTTPS

1. Open **Domains** and create a subdomain such as `assure18.example.com.au`. Assure18 must be at the top of a domain or subdomain, not in a folder like `example.com.au/assure18`.
2. Open **SSL/TLS Status**, tick the new subdomain and choose **Run AutoSSL**. Wait until it shows a valid certificate.

## 2. Upload the files

1. Open **File Manager** and go to your home folder, `/home/USER`. Don't use `public_html`, or the folder cPanel made for the domain (shown as its **Document Root** on the **Domains** page, often named after the domain, such as `/home/USER/assure18.example.com.au`). The web server hands out anything in those folders directly, past every check in Assure18. The app refuses to run from them.
2. Upload `Assure18-deploy.zip`, then right-click it and choose **Extract**, into a new folder `/home/USER/assure18`.
3. Check that `/home/USER/assure18/assure18_wsgi.py` exists. Then delete the uploaded zip.

Using the self-hosted package instead? It extracts to a folder named `assure18-` and the version number: rename it to `assure18`. Then add the official templates as described in its `reference/README.md`.

## 3. Add your settings

1. In `/home/USER/assure18`, copy `assure18.env.example` to `assure18.env` and edit it:

   ```
   ASSURE18_PUBLIC_URL=https://assure18.example.com.au
   ASSURE18_DATA=/home/USER/assure18-data
   ASSURE18_TRUST_PROXY=0
   ```

   `ASSURE18_TRUST_PROXY` must be `0` on cPanel: the visitor's real address already reaches the app, and `1` would let people fake their address to get around lockouts.

2. Choose how the site behaves:

   | You want | Settings |
   |---|---|
   | A public site with the marketing pages, the demo and open sign-up | `ASSURE18_SIGNUP=open`, `ASSURE18_LANDING=on`, `ASSURE18_DEMO=on` |
   | One organisation only | `ASSURE18_SIGNUP=closed`, `ASSURE18_LANDING=off`, `ASSURE18_DEMO=off` |

3. Set up email for "forgot password" (optional, but recommended):
   1. In **Email Accounts**, create an address such as `no-reply@example.com.au`.
   2. Choose **Connect Devices** next to it to see the mail server name. Then fill in:

      ```
      ASSURE18_SMTP_HOST=mail.example.com.au
      ASSURE18_SMTP_PORT=465
      ASSURE18_SMTP_SECURITY=ssl
      ASSURE18_SMTP_USER=no-reply@example.com.au
      ASSURE18_SMTP_PASSWORD=the mailbox password
      ASSURE18_SMTP_FROM=Assure18 <no-reply@example.com.au>
      ```

   Leave `ASSURE18_SMTP_HOST` empty to turn email off. Workspace owners can still reset a person's sign-in from **Settings → People**.
4. Right-click `assure18.env`, choose **Change Permissions** and set it to `600`, so only your account can read it.

You can enter any of these settings as environment variables in Setup Python App instead. Those take priority over the file.

## 4. Create the app

1. Open **Setup Python App** and choose **Create Application**.
2. Fill in:

   | Field | Value |
   |---|---|
   | Python version | 3.11 or later (the newest offered is best) |
   | Application root | `assure18` |
   | Application URL | `assure18.example.com.au`, with the path left empty |
   | Application startup file | `assure18_wsgi.py` (not `passenger_wsgi.py`) |
   | Application entry point | `application` |

3. Choose **Create**. There are no packages to install, so skip the pip section.
4. cPanel writes its own `passenger_wsgi.py` that loads `assure18_wsgi.py`. Leave it as it is. Don't set the startup file to `passenger_wsgi.py`: cPanel's loader would then load itself over and over, and every page shows a bare "Internal Server Error" (`stderr.log` says "maximum recursion depth exceeded").

## 5. Check it and create the first account

1. Visit `https://assure18.example.com.au`. You should see the home page, or the sign-in page for one organisation.
2. Choose **Create your workspace**. The first account becomes the owner of the first workspace. With `ASSURE18_SIGNUP=closed`, everyone else joins by invitation.
3. Visit `https://assure18.example.com.au/robots.txt`. It should list `Disallow: /app`.

If you see a plain message instead of the site, it tells you what to fix:

| Message | Fix |
|---|---|
| "isn't set up yet" | `ASSURE18_PUBLIC_URL` is missing. Check `assure18.env` is in the application root, then **Restart**. |
| "must be at the top of a domain or subdomain" | Change the Application URL so the path is empty. |
| "won't run from inside the website's public folder" | Move the app folder or the data folder out of `public_html`. |
| "won't run from the domain's document root folder" | The application root or data folder is the domain's own folder. Move them to separate folders in your home folder. |
| "unknown host" | `ASSURE18_PUBLIC_URL` doesn't match the address you visited. |

If you see only a bare "Internal Server Error", the app didn't load at all: check the startup file is `assure18_wsgi.py`. Other errors are written to the app's log. Look for `stderr.log` in `/home/USER/assure18`, or **Errors** under **Metrics**.

## Updating

1. Upload the new `Assure18-deploy.zip` and extract it over `/home/USER/assure18`. Your `assure18.env` and the data folder aren't in the zip, so they stay as they are.
2. In **Setup Python App**, choose **Restart** next to the app.

## Backups

Everything is in `/home/USER/assure18-data`. cPanel's **Backup** includes your home folder. Workspace owners can also download their own workspace from **Settings → Your data**. Backups hold every evidence file, so store them at the highest classification of anything inside.

## How cPanel differs from a dedicated server

- cPanel may run several copies of the app at once and stop them when the site is quiet. Accounts, lockouts and sessions are stored safely in the database. The limit on attempts per address is kept in each copy's memory, so it is less strict.
- Old demo workspaces are deleted as people use the site (at most every 5 minutes), and whenever someone starts a demo. The app starts no background tasks, because cPanel copies its processes in a way that can freeze them.
- Your host controls the web server, so its headers and upload limits apply alongside Assure18's own.

## Trying the cPanel route on your own computer

`tools/serve_wsgi.py` runs the app through `passenger_wsgi.py` and `assure18_wsgi.py`, as cPanel does, with its own test data folder. Use a port your normal server isn't using:

```bash
PORT=8020 python3 tools/serve_wsgi.py
```

To run the checks through it:

```bash
ASSURE18_TEST_WSGI=1 python3 tools/check_auth.py
```
