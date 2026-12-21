# Security review, December 2026

A full review of Assure18 version 1.0.0: the server, the sign-in and account code, packs and linked workspaces, the demo, the exports, the browser code and file previews, the cPanel adapter, and the deployment settings. It covered every route and every place data enters the program. It used made-up data only.

Each finding below is rated **High**, **Medium**, **Low** or **Note**, and is marked as fixed or as a risk to accept. The fixes are checked by `tools/check_security.py` (17 checks), alongside the existing suites.

## Summary

There were no findings that would let someone sign in without the right credentials, read another workspace, or run script in the browser. The design already covers the main risks: scrypt passwords, required two-factor, hashed session tokens, `SameSite=Strict` cookies with a custom header and `Origin` check, host checking, a nonce-based content security policy, per-workspace databases, text-only rendering in the browser, and spreadsheet formula escaping.

The findings were about **resilience**: ways one account or one crafted request could fill the disk, use up memory, or cause an error instead of a clear refusal. On a public, open-sign-up site such as assure18.com, those are the risks that matter most. All of them are now fixed.

| # | Finding | Rating | Status |
|---|---|---|---|
| 1 | No storage limit per workspace with open sign-up | High | Fixed |
| 2 | Files written by a failed request were left on disk | Medium | Fixed |
| 3 | Data files could be readable by other accounts on shared hosting | Medium | Fixed |
| 4 | Large request bodies held in memory with no limit on how many at once | Medium | Fixed |
| 5 | Saved records could be up to 50 MB each | Medium | Fixed |
| 6 | Unlimited workspace sign-ups from one address | Medium | Fixed |
| 7 | A malformed `Content-Length` caused an error instead of a refusal | Low | Fixed |
| 8 | Hand-made packs laid out the wrong way caused errors part-way through | Low | Fixed |
| 9 | Zip members were trusted to be the size their headers claim | Low | Fixed (second line of defence) |
| 10 | Expired sessions, links and codes stayed in the database | Low | Fixed |
| 11 | The rate-limit memory could grow without limit | Low | Fixed |
| 12 | Password change and recovery-code refresh weren't rate limited or lock-aware | Low | Fixed |
| 13 | Removing a person left their account-reset invitation usable | Low | Fixed |
| 14 | Control characters allowed in uploaded file names and record keys | Low | Fixed |
| 15 | Idle connections held open indefinitely (standalone server) | Low | Fixed |
| 16 | Rate limits are per worker process on cPanel | Note | Documented |
| 17 | Sign-up shows when an email address already has an account | Note | Accepted |
| 18 | Recovery codes are stored as unsalted SHA-256 | Note | Accepted |
| 19 | Two-factor secrets are stored unencrypted | Note | Accepted (already documented) |

## Findings

### 1. No storage limit per workspace (High, fixed)

With `ASSURE18_SIGNUP=open`, anyone can create a workspace and upload files up to 50 MB each, and response packs up to 500 MB, with no total. One account could fill the server's disk and take the site down for everyone.

**Fix.** Each workspace now has a storage limit, set by `ASSURE18_QUOTA_MB`. It defaults to 5 GB when sign-up is open and no limit when it is closed. Demo workspaces are always limited to 25 MB. Linked sends check the receiving workspace's limit. Combined with finding 6, filling a disk now needs many addresses and a lot of time.

### 2. Files left behind by failed requests (Medium, fixed)

When an upload or pack import failed after a file had been written, the database change was rolled back but the file stayed in the workspace folder. Repeated failures could fill the disk with files that nothing refers to, and they would count against no limit.

**Fix.** Each request now keeps a list of the files it wrote and removes them if the request fails, including in linked sends.

### 3. File permissions on shared hosting (Medium, fixed)

The standalone service file sets `UMask=0077`, but under cPanel the files took the host's default permissions, which are often readable by other accounts on the same server. Evidence files and databases could then be read by another hosting customer with shell access.

**Fix.** Assure18 now sets its own umask to `077` when it starts, in every mode, and sets the data folder to `700`. Existing files keep their current permissions, so on assure18.com run this once in cPanel's Terminal:

```bash
chmod -R go-rwx /home/USER/assure18-data
```

### 4. Large request bodies and memory (Medium, fixed)

Uploads and packs are read into memory. Many large uploads at once could use up the server's memory, which on shared hosting can get the app's processes stopped.

**Fix.** Only 3 bodies over 8 MB are handled at once (`ASSURE18_LARGE_UPLOADS`). Others wait up to a minute, then get a "server busy" message.

### 5. Oversized records (Medium, fixed)

The record save endpoint accepted bodies up to the 50 MB upload limit, and every record is sent to the browser on each page load. A few huge records would make a workspace slow for everyone in it and add to the memory pressure above.

**Fix.** A saved record is limited to 1 MB, which is far more than any finding or request needs. The body must be a JSON object with a text key, and deeply nested data is refused.

### 6. Unlimited sign-ups (Medium, fixed)

Sign-up was limited only by the general 30-attempts-in-15-minutes rule, so one address could create about 120 workspaces an hour.

**Fix.** 5 new workspaces an hour from one address.

### 7. Malformed `Content-Length` (Low, fixed)

A non-numeric or negative `Content-Length` raised an unhandled error. The standalone server dropped the connection; the cPanel adapter returned a generic 500 and wrote a traceback to the log. It wasn't exploitable, but it filled logs and hid real errors.

**Fix.** The length must be a whole number, and anything else gets a 400 refusal on every route.

### 8. Malformed packs (Low, fixed)

A hand-made request, feedback or response pack with fields of the wrong type (a list where an object belongs, for example) caused an error part-way through the import. The database change was rolled back, so nothing was half-imported, but the person saw a generic error.

**Fix.** The shape of every pack and manifest is checked before anything is imported, with a clear message.

### 9. Zip member sizes (Low, fixed)

Response packs are checked against a 500 MB unpacked total and 100 MB per file, using the sizes in the zip headers. Python's zip reader already stops at the size a header declares, so a lying header can't expand further, but the import now also reads each file with its own hard limit and turns a damaged or altered member into a clear refusal. This guards against changes in future Python versions.

### 10. Expired secrets kept (Low, fixed)

Expired sessions were only deleted when someone presented them, and used or expired invitations, reset links and link codes were never deleted. They are stored as hashes, so they weren't usable, but the database held more than it needed.

**Fix.** Every 5 minutes (in the standalone server's background task, and during ordinary requests on cPanel), sessions past their time limits and invitations, resets and link codes more than a day past expiry are deleted.

### 11. Rate-limit memory (Low, fixed)

The per-address attempt counts were kept in memory and never removed, so traffic from many addresses would make them grow until restart.

**Fix.** Old entries are removed every 5 minutes, and the table is capped at 50,000 addresses.

### 12. Password change and recovery codes (Low, fixed)

These actions checked the current password or authenticator code and recorded failures, but didn't apply the per-address rate limit and still worked while the account was locked.

**Fix.** Both now count towards the rate limit and are refused while the account is locked. Other actions, such as an owner managing people, still work during a lock, so someone guessing an owner's password can't lock them out of their own workspace.

### 13. Reset invitation after removal (Low, fixed)

An owner can send someone a link to reset their sign-in. If that person was then removed, the link could still be used to set a password, but the account no longer existed, so it failed. It is now withdrawn when the person is removed.

### 14. Control characters (Low, fixed)

Uploaded file names and record keys could contain line breaks and other control characters. They were always shown as text and the download header is percent-encoded, so nothing could be injected, but they could make registers and exports confusing. They are now removed from file names, and refused in record keys.

### 15. Idle connections (Low, fixed)

The standalone server had no socket timeout, so a client could open many connections and send nothing. Connections idle for 60 seconds are now closed. On cPanel, LiteSpeed handles this.

### 16. Rate limits per worker (Note, documented)

On cPanel, LiteSpeed runs several worker processes, and each keeps its own attempt counts. Account lockouts are stored in the database, so 5 wrong passwords still lock an account whichever worker handles them. This is now explained in `docs/security.md`.

### 17. Email addresses at sign-up (Note, accepted)

Sign-in and password reset don't reveal whether an address has an account, but sign-up says the address "can't be used". This is the usual trade-off: hiding it would need email verification on sign-up. The rate limits make checking many addresses slow.

### 18. Recovery codes (Note, accepted)

Recovery codes are 10 random characters from a 31-letter alphabet (about 49 bits). They are stored as SHA-256 hashes without a salt. Each is single use, guessing is limited by the account lock and rate limit, and someone with a copy of the database would already have the two-factor secrets (finding 19). A slow hash would add little.

### 19. Two-factor secrets at rest (Note, accepted)

Already listed in `docs/security.md`. Protect the data folder with disk encryption and the permissions from finding 3.

## Checked and found sound

- **Passwords:** scrypt (N=2^15, r=8, p=1), 12 to 256 characters, common passwords refused, constant-time comparison, the same work done for unknown accounts.
- **Two-factor:** a 160-bit secret, codes accepted 30 seconds either side, and a code can't be used twice (the last step used is stored).
- **Sessions:** 256-bit tokens, stored hashed, `HttpOnly`, `SameSite=Strict`, `__Host-` and `Secure` over HTTPS, a new token after two-factor and after a password change, 30-minute idle and 12-hour absolute limits.
- **Cross-site requests:** every write needs `X-Assure18: 1` and a matching `Origin` (or none). Host names other than the configured one are refused.
- **Access between workspaces:** every query is on the signed-in person's own workspace database. Workspace folders are named by a checked 32-character hex identifier, so paths can't be changed. People management checks the target is in the same workspace. Links require an owner on both sides and only pass content through the same checks as an imported pack.
- **Files:** stored under random names and sent as `application/octet-stream` downloads with `nosniff`. Static files only match a strict name pattern, so `../` can't reach other folders.
- **Browser code:** no `innerHTML`, `eval` or HTML strings anywhere. All content is added as text. Links use fixed addresses, and redirects after sign-in come only from the server.
- **Previews:** PDFs and images are shown from blobs typed by Assure18. SVG is shown in `<img>`, where scripts can't run. Office files are unzipped with a 40 MB limit and their text is inserted as text. HTML files are shown as source.
- **Pack encryption:** AES-256-GCM with the header as additional data, PBKDF2-SHA-256 with 600,000 rounds, and a random salt and IV for every pack. The 120-bit passphrase is never sent to the server.
- **Exports:** spreadsheet cells and CSV values that start with `=`, `+`, `-`, `@`, tab or carriage return are written as text. Word and Excel values are XML-escaped, and template cells holding formulas are never overwritten. Demo visitors can't download the official templates.
- **Email:** headers are built with Python's `EmailMessage`, which refuses line breaks, and addresses are checked against a pattern without whitespace. TLS certificates are verified.
- **cPanel adapter:** the client address comes from the web server, not from a header. It refuses to run from the document root or `public_html`, refuses unknown host names, and starts no threads at load time.
- **Demo:** 10 an hour per address, 200 at once, 2 MB uploads, 25 MB per demo, deleted after 2 hours or on sign-out, and no access to account features or official templates.

## Recommended next steps

1. Run the `chmod` command in finding 3 on assure18.com once, after uploading this version.
2. Arrange an independent penetration test before any workspace holds PROTECTED material, as `docs/security.md` already says.
3. Consider email verification at sign-up, which would also close finding 17.
4. Consider single sign-on (SAML or OpenID Connect) for departments that want sign-in tied to their own identity provider.
