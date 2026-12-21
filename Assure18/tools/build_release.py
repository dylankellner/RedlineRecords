"""Builds the self-hosted package that the website offers at /download.

    python3 tools/build_release.py

Writes releases/assure18-selfhosted.zip. Everything sits in one folder, assure18-<version>/, with a SHA256SUMS file
listing every file. The official IS18 templates are left out: the audit report template is marked for internal
Queensland Government use, so each organisation downloads the templates itself (see reference/README.md inside).
"""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'^VERSION = "([^"]+)"', (ROOT / "app" / "server.py").read_text(encoding="utf-8"), re.M).group(1)
OUT = ROOT / "releases" / "assure18-selfhosted.zip"
TOP = f"assure18-{VERSION}"

FILES = ["LICENSE", "NOTICE", "TRADEMARKS.md", "README.md", "Dockerfile", "compose.yaml", "assure18.env.example", "deploy/assure18.service", "deploy/Caddyfile",
         "docs/deploy.md", "docs/security.md", "assure18_wsgi.py", "passenger_wsgi.py", "docs/cpanel.md", "tools/serve_wsgi.py", "tools/testkit.py", "tools/check_auth.py", "tools/check_exchange.py",
         "tools/check_security.py", "docs/windows.md"]
FOLDERS = ["app", "library"]
RENAMED = {"docs/self-hosting.md": "INSTALL.md"}

REFERENCE_README = """# Official IS18 templates

Assure18 fills in the official templates, but does not include them. Download the current versions from the
Information security annual return page on the Queensland Government's For government website, or ask your
Cyber Security Unit contact:

    https://www.forgov.qld.gov.au/information-technology/queensland-government-enterprise-architecture-qgea/qgea-directions-and-guidance/qgea-policies-standards-and-guidelines/information-security-annual-return

Then put them here:

    reference/data-submission-template/   the annual return data submission template (.xlsx)
    reference/audit-report-template/      the ISMS assurance audit report template (.docx)

Everything else works without them. The Reports page says when a template is missing.
When a new template is published, replace the old file and check the exported spreadsheet before you submit it.
"""


def wanted(path):
    return path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"


def release_contents():
    """{path inside the package: bytes}. tools/build_msi.py uses this too, so both packages hold the same files."""
    entries = [(ROOT / f, f) for f in FILES]
    entries += [(path, path.relative_to(ROOT).as_posix()) for folder in FOLDERS for path in sorted((ROOT / folder).rglob("*")) if wanted(path)]
    entries += [(ROOT / src, dest) for src, dest in RENAMED.items()]
    missing = [str(src) for src, _ in entries if not src.is_file()]
    if missing:
        sys.exit("Missing: " + ", ".join(missing))
    contents = {dest: src.read_bytes() for src, dest in entries}
    # INSTALL.md sits at the top of the package, so its links to other guides need the docs/ folder added.
    install = contents["INSTALL.md"].decode("utf-8")
    install = re.sub(r"\]\(([a-z-]+\.md)\)", lambda m: f"](docs/{m.group(1)})" if f"docs/{m.group(1)}" in contents else m.group(0), install)
    contents["INSTALL.md"] = install.encode("utf-8")
    contents["reference/README.md"] = REFERENCE_README.encode()
    contents["VERSION"] = f"{VERSION}\n".encode()
    return contents


def windows_installer():
    """The MSI made by tools/build_msi.py for this version, if it has been built. It isn't part of release_contents(),
    because the MSI is itself built from those contents."""
    msi = ROOT / "releases" / f"Assure18-{VERSION}-x64.msi"
    return msi if msi.is_file() else None


def main():
    contents = release_contents()
    msi = windows_installer()
    if msi:
        contents[msi.name] = msi.read_bytes()
    else:
        print(f"Note: no Windows installer in this package. Build releases/Assure18-{VERSION}-x64.msi with tools/build_msi.py first to include it.")
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(contents.items()))
    contents["SHA256SUMS"] = sums.encode()

    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted(contents.items()):
            info = zipfile.ZipInfo(f"{TOP}/{name}", date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    print(f"{OUT.relative_to(ROOT)}: {len(contents)} files, {OUT.stat().st_size / 1024 / 1024:.1f} MB")
    print(f"SHA-256 {digest}")


if __name__ == "__main__":
    main()
