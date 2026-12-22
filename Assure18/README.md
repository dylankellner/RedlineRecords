# Assure18

[Open source on GitHub](https://github.com/dylankellner/RedlineRecords/tree/main/Assure18) · [Apache 2.0](LICENSE) · In testing

Use synthetic data for evaluation. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) before submitting changes or reporting issues.

Department owners can invite contributors for assigned uploads or executives for read-only summary counts. In Gather evidence, select a contributor on each item after they join. Use Review due to check dates. Saved pack passphrases remain in full backups.

Get ready for the Queensland Government IS18 information security audit, or run one. Departments gather evidence, close findings, assess technical controls and produce the paperwork. Auditors request evidence, review what comes back and give clear feedback. It needs only Python 3, with no third-party packages, and makes no outbound connections.

Try it at [assure18.com](https://assure18.com) (there's a live demo with no sign-in), or run it yourself.

> **Assure18 is an independent project, not a government product.** It is not associated with, run by or endorsed by any government department or agency, including the Queensland Government and the Australian Signals Directorate, or by ISO. IS18, ISO/IEC 27001 and the Essential Eight are referenced for compatibility only.

> **Testing phase.** Everything works, but expect changes. Keep your own copies of anything important.

## Run it

```bash
python3 app/server.py
```

Then open http://localhost:8018. You'll see the public landing page. Choose **Get started** to create a workspace: you pick whether you are a **department team**, an **internal auditor** or an **external auditor**, set a password, and set up two-factor authentication with an authenticator app. The app itself is at `/app` and needs a signed-in session.

| Address | What it is |
|---|---|
| `/` | Home page, with screenshots of made-up demo data |
| `/features`, `/auditors`, `/faq`, `/security`, `/privacy` | Marketing and trust pages |
| `/demo` | Try the app without an account: a private workspace of invented data, deleted after 2 hours |
| `/self-hosted` | Download the self-hosted package (served from `releases/`) |
| `/signup`, `/signin` | Create a workspace, or sign in with password and authenticator code |
| `/forgot`, `/reset` | Reset a forgotten password by email (needs the `ASSURE18_SMTP_*` settings) |
| `/join` | Accept an invitation, or finish a sign-in reset |
| `/app` | The application |

The official IS18 templates aren't included; see [reference/README.md](reference/README.md) for where to get them. Everything except the annual return spreadsheet and audit report draft works without them.

To host it for others, see [docs/deploy.md](docs/deploy.md), or [docs/cpanel.md](docs/cpanel.md) for cPanel hosting. On Windows Server, use the MSI installer: see [docs/windows.md](docs/windows.md). To build the package organisations download and run on their own servers, run `python3 tools/build_release.py`; its install guide is [docs/self-hosting.md](docs/self-hosting.md). The security design, and what the hosting must provide, is in [docs/security.md](docs/security.md).

## Accounts and people

- One workspace per organisation. The person who creates it is the **owner**.
- Owners invite colleagues from **Settings → People**. Each invitation is a single-use link, valid for 7 days. Send it through a channel your organisation approves.
- Everyone uses two-factor authentication and gets ten single-use recovery codes.
- Forgotten password: **Forgot your password?** on the sign-in page emails a single-use link (valid 30 minutes). Setting the new password also needs a code from the authenticator app or a recovery code, so the email alone isn't enough. This needs an email server; see [docs/deploy.md](docs/deploy.md).
- Lost phone and recovery codes: the owner resets that person's sign-in from **Settings → People**, which gives them a new link.
- Each person's name in the activity history comes from their account, not from what they type.

## Department workspace

| Page | What it's for |
|---|---|
| **Home** | Progress at a glance, a "what to do next" list, key dates and readiness against each IS18 requirement. |
| **Gather evidence** | Every item the audit needs, grouped by business area. Click any item to record contacts, due dates and files. *Prepare request* in its panel writes an email saying exactly what's needed, adds anything else the same person holds, and marks the items as requested. |
| **Fix findings** | Last year's and this year's findings, with overdue ones flagged. Import from a CSV, or add by hand. A finding can't be closed without a closure note or evidence. |
| **Technical controls** | Essential Eight statements up to your target maturity level, with a maturity-by-strategy grid. Switch to ASD Essentials for readiness. |
| **Queensland frameworks** | The QGISCF, DES and QGAF questions from the annual return, as multiple choice. |
| **Audit questions** | Likely auditor questions with the evidence that answers each, and the audit scope switches. |
| **Auditor requests** | Requests from an auditor who uses Assure18. Import their request pack, attach files and replies, send one response pack back, and import their feedback. |
| **Reports** | The board report (PDF), the executive briefing, the annual return spreadsheet, the audit report draft and the registers: evidence (with SHA-256 fingerprints), findings and requests. |
| **Settings** | Your account (password, recovery codes, sign out everywhere), people, organisation and audit details, your logo, evidence leads and backups for each role, last year's results, tips on or off, backup, the activity history, and exporting or deleting the review. |

## Auditor workspace

| Page | What it's for |
|---|---|
| **Overview** | Requests sent, responses waiting for review, items returned, findings raised, and what to do next. |
| **Requests** | Add requests from the standard evidence catalogue or write your own. Open one to review the department's response and record *Meets*, *Partly meets* or *Does not meet*, with a reason and what would meet it. |
| **Findings** | Raise findings. Download a findings file the department imports into *Fix findings*, or a draft of the official audit report. |
| **Send and receive** | Create the request pack, import the department's response pack, create the feedback pack. |
| **Engagement** | Who you're auditing, the audit period, your details and the engagement reference. |

### How the two sides exchange files

Nothing travels over a network. Each side saves a file and passes it on through a channel both organisations approve, such as a secure file transfer service:

1. **Request pack** (`.a18`), auditor to department.
2. **Response pack** (`.a18`), department to auditor. Each file carries a SHA-256 fingerprint, and any file altered on the way is refused.
3. **Feedback pack** (`.a18`), auditor to department.

Every pack is compressed and encrypted in the browser before it is saved, with a passphrase for the engagement. The auditor's copy creates the passphrase (24 characters, about 120 bits) with the first pack, and the auditor gives it to the department once, by phone or text message, never with a pack. Each copy remembers it, so nobody types it again unless the auditor creates a new one under Engagement. A pack that has been changed on the way, or opened with the wrong passphrase, is refused.

Each pack also names its engagement, so a pack from another audit is refused. Response packs contain the evidence itself, so handle them at the highest classification inside. Packs from older versions (`.json` and `.zip`) can still be imported, after a warning that they aren't encrypted.

Encryption uses the browser's Web Crypto, which works only over HTTPS or on `localhost`.

### Linked workspaces

When the auditor and the department both use Assure18 on the same site, they can skip the files. The auditor's workspace owner creates a link code under **Engagement** (single use, valid for 7 days), and the department's owner enters it under **Settings** or **Auditor requests**. From then on, each side's Send button delivers straight into the other workspace, through the same checks as a pack file. Neither side can see anything else in the other's workspace. Either owner can unlink at any time; what was already sent stays. A demo workspace can only be linked to another demo.

### Previewing files

Select a file's name, or the eye button, to read it without downloading it: PDFs, images, Word, Excel and PowerPoint files (text only), CSV, and plain text such as logs. The file is read by the browser and shown as text or a picture. Nothing in it can run.

## Help for people new to IS18

- Words with a dotted underline, such as *ISMS* or *QGISCF*, show a plain-English definition when selected. **Help** at the top right has the full glossary.
- Evidence items, Essential Eight strategies, framework questions and clause groups have collapsed tips saying who usually holds the information and where to look.
- Turn tips off in **Settings** once you know your way around.
- The official templates are on the [Information security annual return page](https://www.forgov.qld.gov.au/information-technology/queensland-government-enterprise-architecture-qgea/qgea-directions-and-guidance/qgea-policies-standards-and-guidelines/information-security-annual-return) of the For government website, or ask your Cyber Security Unit contact. Put them in the `reference` folder.

## Reports

- **Board report (PDF)**: a polished five-page pulse check for the board or audit and risk committee: overall position and evidence acceptance, key messages and decisions sought, a year-on-year comparison (from *Settings → Last year's results*, saved automatically when a finished review is deleted), Essential Eight maturity against last year and target, findings and evidence readiness. Your logo goes on the cover if you add one in Settings. Built on the server with the standard library, no third-party code.
- **Executive briefing**: a printable summary for managers and directors. Print it or save it as PDF. The classification is marked at the top and bottom of every page.
- **Annual return spreadsheet**: the official data submission template (put it in `reference/data-submission-template`, and replace it with the newest version each year) with your answers filled in. Only cells the template leaves open for input are written. Formulas, dropdowns, protection and layout are left unchanged, and Excel recalculates on opening. Staffing figures, *Cyber risk* and *Governance context* still need completing by hand. The Reports page lists anything worth fixing first.
- **Audit report draft**: the official ISMS Assurance Audit Report template (put it in `reference/audit-report-template`) with the cover, header, finding counts and finding tables filled in. The narrative sections are left for the author. That template is marked "For internal Queensland Government use only".
- Only findings marked *This year's audit* are counted in the return and the report. Give each one an exact clause or control number (for example 9.2.1 or A.5.15) so it can be counted.
- The *assurance evidence level* column is filled from the evidence type of accepted files. Record the type when you upload.

## Checks

To check sign-in and security controls, that the exports leave the templates' structure unchanged (needs the templates in `reference/`), and that the auditor and department exchange works end to end (all use made-up data in temporary folders):

```bash
python3 tools/check_auth.py
```

```bash
python3 tools/check_exports.py
```

```bash
python3 tools/check_exchange.py
```

```bash
python3 tools/check_links.py
```

```bash
python3 tools/check_security.py
```

```bash
node tools/check_packs.mjs
```

To recapture the landing page screenshots from invented demo data (needs Node.js and Microsoft Edge or Google Chrome):

```bash
node tools/screenshots.mjs
```

The design review behind the current version is in `docs/review-2026-12.md`.

## Keeping confidential material safe

The app sends nothing anywhere. What you type or upload is saved in the data folder (`~/Assure18-data` unless `ASSURE18_DATA` says otherwise), outside this project.

- Run it from your own terminal and browser, or on an approved server, not inside an AI coding tool.
- Do not paste findings or evidence into a chat, or ask an AI assistant to open `~/Assure18-data`, your CSV files or the exported reports.
- For real material, copy this folder to a device your department has approved and run it there.
- Exported files carry the same sensitivity as what's in them. Mark, store and send them accordingly.

## Which technical model

IS18 v10.0.0 requires the Essential Eight, and the annual return template uses it. ASD Essentials for enterprise IT (published 15 October 2026) is included for readiness. Ratings for the two are stored separately and do not convert.

## Limits

- No encryption of its own at rest. Anyone who can read the data folder can read the files, so use disk encryption and keep the folder readable only by the service. See [docs/security.md](docs/security.md) for the other limits, such as no single sign-on.
- Owners back up from *Settings → Your data*. The backup holds every file, so store it at the highest classification inside.
- When an audit is finished, owners can export the whole review (evidence filed by area and item under its original names, registers, records and history) and then permanently delete it from *Settings → Export and delete this review*. Deleting needs the word DELETE and a current authenticator code; the organisation details, logo, evidence leads and last year's results are kept.
- Not yet linked to each system's business impact level (IS18 requirement 4).
- Real department evidence belongs only on a device and in a way your department has approved.
- No AI analysis.
- The questions and evidence links are drafts that no ISO 27001 auditor has checked.
- The framework "indicative implementation" figure is an estimate; the spreadsheet calculates the official one.
- Only the enterprise IT chapter of ASD Essentials is included, not cloud or operational technology.
- Exports were checked by structure tests and by opening them with macOS Quick Look, not yet in Microsoft Excel or Word.

## Build it yourself

Everything the website offers for download is built from this repository, so you can check it or make your own.

The self-hosted package (`releases/assure18-selfhosted.zip`, with a `SHA256SUMS` file listing every file inside):

```bash
python3 tools/build_release.py
```

The Windows installer needs the official Python embeddable package for Windows (x64) and either the WiX Toolset on Windows or `msitools` (`wixl`) on Linux or macOS. The build checks the Python package against its published SHA-256 fingerprint before using it; see the top of `tools/build_msi.py` for the options. Build the installer first if you want it inside the self-hosted package.

Rebuild the evidence list and links after editing them in `tools/build_data.py` (needs the official templates in `reference/`):

```bash
python3 tools/build_data.py
```

## Contributing

Corrections from people who know IS18 are especially welcome, and you don't need to write code: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## Licence

Assure18 is licensed under the [Apache License 2.0](LICENSE). Third-party material and attributions are listed in [NOTICE](NOTICE). Forks are welcome; please give a changed version its own name ([TRADEMARKS.md](TRADEMARKS.md)).
