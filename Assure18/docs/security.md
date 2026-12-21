# Assure18 security design

This describes how the hosted version protects accounts and workspace data, what it leaves to the hosting environment, and its known limits. Each control listed here is exercised by `tools/check_auth.py` unless marked otherwise.

## Accounts and sign-in

| Control | Detail |
|---|---|
| Password storage | scrypt (N=2^15, r=8, p=1) with a 16-byte random salt per password. Compared in constant time. |
| Password policy | 12 to 256 characters. Common passwords, passwords with fewer than 5 different characters, and passwords containing the person's name or email are refused. |
| Two-factor authentication | Required on every account. Time-based codes (RFC 6238: SHA-1, 30 seconds, 6 digits, one step of clock drift allowed). A code that has already been used is refused. The QR code is generated on the server, so the secret never goes to a third-party service. |
| No access before two-factor | A correct password gives a limited session that can only finish two-factor. Setting up two-factor must be completed within 10 minutes. |
| Recovery codes | Ten single-use codes, shown once and stored only as SHA-256 hashes. New ones need a current authenticator code. |
| Lockout | Five failed attempts (password or code) lock the account for 15 minutes. |
| Rate limiting | 30 attempts per address per 15 minutes on sign-in endpoints, then HTTP 429. |
| No account discovery | The same message and similar timing whether or not an account exists. Unknown accounts still go through a password hash. |
| Forgotten password | Only when an email server is configured. The emailed link is random, single-use, stored only as a hash and valid for 30 minutes; asking again cancels earlier links, and at most one email is sent per account every 2 minutes. The reply is the same whether or not an account exists. Setting the new password also needs an authenticator or recovery code, so a stolen mailbox alone can't take over an account. Every session ends and a "password changed" email is sent. |
| Lost phone | A workspace owner issues a single-use link (7 days) that clears the password, two-factor and recovery codes and ends every session for that person. |

## Sessions

- 256-bit random token in a cookie. Only its SHA-256 hash is stored on the server.
- Cookie flags: `HttpOnly`, `SameSite=Strict`, `Path=/`, and `Secure` with the `__Host-` prefix when served over HTTPS.
- A new token is issued when two-factor succeeds, so a token seen before sign-in can't be reused.
- Sessions end after 30 minutes idle or 12 hours in total. People can sign out on every device from Settings.
- Every 5 minutes, sessions, invitations, reset links and link codes that can no longer be used are deleted, so the database holds only live ones.
- Changing a password or replacing recovery codes counts towards the same rate limit and account lock as signing in. Removing a person also withdraws any reset link sent to them.

## Requests

- **Cross-site request forgery.** Every write needs a custom header that browsers will not send across sites without permission, and the `Origin` must match the site. Together with `SameSite=Strict` this blocks forged requests.
- **Host checking.** Requests for any host name other than the configured one are refused, which blocks DNS rebinding.
- **Response headers** on every page: a content security policy with a new script nonce per page (`script-src 'nonce-…'`, `object-src 'none'`, `base-uri 'none'`, `frame-ancestors 'none'`, `form-action 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, cross-origin opener and resource policies, a restrictive permissions policy, and HSTS over HTTPS. The server name is sent without a version.
- Pages and data are sent with `Cache-Control: no-store`. Only the public site's images are cached.
- No third-party scripts, fonts, analytics or content delivery networks, on the public site or in the app.

## Workspaces

- Each workspace has its own SQLite database and file folder, named by a random 128-bit identifier. The server only opens the folder of the signed-in person's workspace, so one workspace's records or files can't be requested from another.
- Roles: the **owner** can invite, reset and remove people and download backups. **Members** do the audit work.
- Uploaded files are stored under generated names, never the uploaded name, and are sent back as downloads with `nosniff`. Control characters are removed from the names people see.
- Each workspace has a storage limit (5 GB by default when anyone can sign up, 25 MB for a demo), and only a few large uploads are handled at once. If a request fails part-way, any file it had already written is removed. Sign-ups are limited to 5 an hour from one address.
- Request bodies are checked before they are read: a missing or malformed length, a saved record over 1 MB, deeply nested data or a pack laid out the wrong way is refused with a message rather than an error.
- Response packs are unpacked with a hard limit on each file, whatever its zip headers claim, so a crafted zip can't expand into a huge amount of memory.
- Everything Assure18 writes (databases, evidence files, backups) is readable only by the account it runs as, including on shared hosting, and the data folder is set to `700` on start.
- Every file gets a SHA-256 fingerprint, checked again when files move between auditor and department in a response pack. An altered file is refused.
- Packs are encrypted in the browser before they are saved: AES-256-GCM, with the key derived from the engagement passphrase by PBKDF2-SHA-256 (600,000 rounds, a new random salt and IV for every pack). The file's header is authenticated too, so any change to the file, or the wrong passphrase, is refused. Request and feedback packs are compressed first. The passphrase is 24 characters from a 32-letter alphabet (120 bits) and is given to the other side separately, not with the pack. Saved engagement passphrases are stored in workspace records and full backups. Protect these like evidence. Review ZIP exports exclude both passphrase records. It does see the pack's contents when one is created or imported, as it always has, over HTTPS.
- File previews read the file in the browser. PDFs and images are shown from a copy whose type is set by Assure18, not by the file. Everything else is read as text and put on the page as text, never as HTML, so nothing in a file can run. Office files are unzipped with a limit on how far they may expand.
- The activity history records changes, sign-ins, sign-outs, invitations, resets and exports with the person's verified name.

## Linked workspaces

- An auditor's workspace and a department's workspace on the same server can be linked. The auditor's owner creates a code: 20 characters from a 32-letter alphabet (100 bits), single use, valid for 7 days, stored only as a SHA-256 hash, and replaced if a new one is created. The department's owner enters it. Attempts are limited to 10 an hour per address.
- A link lets each side send. The auditor can send requests and feedback, and the department can send a response made only of the items it marked ready. Each delivery is built and imported with the same code and checks as a pack file, including fingerprints and the engagement check. Neither side can read, search or change anything else in the other's workspace.
- Only owners can link and unlink, members can send, and links, unlinks and deliveries are recorded in both workspaces' activity histories and the server's event log. Deleting a workspace removes its link. Demo workspaces can only be linked to other demos.
- Checked by `tools/check_links.py`.

## Demo workspaces

- `/demo` creates a new workspace of invented data and an account with no password, and signs the visitor straight into it. It is a normal workspace, kept apart from every other in the same way.
- It is deleted when the visitor ends the demo, and after 2 hours in any case (checked every 5 minutes and whenever a demo starts).
- Each address can start 10 demos an hour, and at most 200 can exist at once.
- Demo accounts can't change account settings, invite or manage people, or upload files. The annual return and audit report in the demo are samples laid out from scratch, so the official templates are never handed to anonymous visitors.
- Deleting a review is owner-only and needs the typed word DELETE plus a current authenticator code (throttled and counted towards the account lock). SQLite's `secure_delete` overwrites the deleted rows, the evidence files are removed from disk, the database is vacuumed, and the deletion is written to both the workspace history and the system event log.
- Logos must be PNG or JPEG under 500 KB and are decoded and checked on the server before they're saved, with a cap on image size, so a crafted image can't be used against the PDF builder.
- The board report is built on the server from figures the browser sends. Every value is type-checked and capped in length and count, and nothing in it is treated as markup.
- Turn it off with `ASSURE18_DEMO=off`. Internal installs from the self-hosted package have it off already.

## What the hosting environment must provide

These are outside the application and are the hosting organisation's responsibility (see `docs/deploy.md`):

- HTTPS, through a reverse proxy in front of the service.
- Disk encryption for the data folder and its backups.
- Hosting and backups at the highest classification stored, in Australia for government information.
- Operating system patching, a firewall, monitoring and log retention.
- Organisational approval before real evidence is uploaded.

## Known limits

- **Secrets at rest.** Two-factor secrets are stored unencrypted in `system.db`, as most authenticator implementations do. Protect the data folder with disk encryption and file permissions (the service runs with `UMask=0077`).
- **No email verification.** New accounts aren't asked to confirm their email address. Without an email server there is no self-service password reset.
- **One process.** The per-address rate limit is held in memory and resets on restart. On cPanel, each worker process keeps its own count, so the limit is per worker. Account lockouts are stored in the database, so they hold across workers and restarts.
- **No single sign-on.** Accounts are local to Assure18. Integration with an organisation's identity provider (SAML or OpenID Connect) is not included.
- **No independent testing yet.** The design has been reviewed and tested by the checks in `tools/`, not by an independent penetration test. Arrange one before holding PROTECTED material.
