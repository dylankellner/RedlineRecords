# Contributing to Assure18

Thanks for helping. Assure18 gets better when people who work with IS18 every day say what's wrong or missing.

## The most useful help

- **IS18 knowledge.** Corrections to the evidence list, the "what I need" wording in evidence requests, audit questions, tips on where to look, and anything out of date after a new IS18 version or template. Use the **Suggest a library correction** issue form. You don't need to write code.
- **Bugs.** Use the **Report a bug** form, with the steps that cause it.
- **Code.** Open an issue first for anything larger than a small fix, so we can agree on the approach before you spend time on it.

## Never share confidential material

Don't put real findings, evidence, audit reports, screenshots of a real workspace or anything else from your organisation in an issue, pull request or test. Use invented examples (Department of Example Services, `example.gov.au`, `example.org`). Everything on GitHub is public.

To report a security vulnerability, don't open an issue: see [SECURITY.md](SECURITY.md).

## How the project is put together

- Python standard library only, and plain JavaScript with no build step or third-party packages. Please keep it that way: it's a large part of why organisations can approve it.
- `app/server.py` is the web server and API. `app/static/` is the application, `app/site/` the public website.
- `library/` holds the IS18 content as JSON. `tools/build_data.py` rebuilds the evidence list and links.
- `tools/` holds the checks and the release builders.

## Running it and checking your change

```bash
python3 app/server.py
```

Then open http://localhost:8018. Data goes in `~/Assure18-data` unless `ASSURE18_DATA` points somewhere else.

Before you open a pull request, run the checks. They use invented data in temporary folders:

```bash
python3 tools/check_auth.py
python3 tools/check_security.py
python3 tools/check_links.py
python3 tools/check_exchange.py
node tools/check_packs.mjs
```

`tools/check_exports.py` also needs the official templates in `reference/` (see [reference/README.md](reference/README.md)).

## Writing style

The interface and documents use plain Australian English: short sentences, active voice, no jargon where a plain word works. No em dashes.

## Licence

By contributing, you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), the same as the rest of the project.
