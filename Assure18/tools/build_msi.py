"""Builds the Assure18 Windows installer (MSI), with the Python runtime bundled.

    python3 tools/build_msi.py --dry-run                         stage the files and generate the WiX sources only
    python3 tools/build_msi.py --python-zip ZIP                  build releases/Assure18-<version>-x64.msi with WiX v4/v5
    python3 tools/build_msi.py --python-zip ZIP --toolset wixl   build it with msitools' wixl (Linux or macOS)

On Windows, installer/windows/build.ps1 downloads the pinned Python embeddable package, checks its SHA-256 and runs
this. ZIP is that package (python-3.14.x-embed-amd64.zip); its SHA-256 must match installer/windows/pins.json.

What goes in is chosen the same way as tools/build_release.py (it imports that file and uses its FILES, FOLDERS,
RENAMED and wanted()), so the official IS18 templates are never included: the audit report template is for internal
Queensland Government use. Added for Windows: docs/windows.md and service/assure18_service.py. Before anything is
built, the staged files are checked: no settings file, nothing from reference/ except its README, no Office files,
and no file identical to anything in the project's reference/ folder.

The stage folder (default build/msi-stage) ends up holding:
    program/          everything for C:\\Program Files\\Assure18 except the Python runtime
    python/           the extracted embeddable package, for C:\\Program Files\\Assure18\\python
    assure18.ico      made from app/site/img/apple-touch-icon.png
    Files.wxs         generated components for WiX v4/v5      (used with installer/windows/Assure18.wxs)
    Files.wixl.wxs    the same for wixl, in WiX v3 syntax      (used with installer/windows/Assure18.wixl.wxs)
    MANIFEST.txt      every installed file with its size and SHA-256
"""
import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "installer" / "windows"
PINS = HERE / "pins.json"
MAIN = {"wix": HERE / "Assure18.wxs", "wixl": HERE / "Assure18.wixl.wxs"}
NAMESPACE = {"wix": "http://wixtoolset.org/schemas/v4/wxs", "wixl": "http://schemas.microsoft.com/wix/2006/wi"}
FRAGMENT = {"wix": "Files.wxs", "wixl": "Files.wixl.wxs"}
ICON_SOURCE = ROOT / "app" / "site" / "img" / "apple-touch-icon.png"
STAGE_MARK = ".assure18-msi-stage"
# Component GUIDs for generated components are derived from this and the install path, so they never change
# between builds (and the WiX and wixl builds agree).
GUID_NAMESPACE = uuid.UUID("411C25B9-954F-4B25-A67E-92998C108DD0")
# Files the main .wxs refers to by these Ids.
FIXED_IDS = {"program": {"service/assure18_service.py": "ServiceScript", "docs/windows.md": "WindowsGuide"},
             "python": {"pythonw.exe": "PythonwExe"}}
DEFINED_IN_MAIN = {"python": {"python.exe"}}
WINDOWS_EXTRAS = {"docs/windows.md": ROOT / "docs" / "windows.md",
                  "service/assure18_service.py": HERE / "assure18_service.py"}
PYTHON_NEEDS = ["python.exe", "pythonw.exe", "python3*.dll", "python3*.zip", "python3*._pth", "_ctypes.pyd", "_sqlite3.pyd",
                "_hashlib.pyd", "_ssl.pyd", "sqlite3.dll", "libffi-*.dll", "libcrypto-*.dll", "libssl-*.dll", "vcruntime140.dll"]
OFFICE = (".docx", ".docm", ".dotx", ".xlsx", ".xlsm", ".xltx", ".xls", ".doc")
WINDOWS_REFERENCE_NOTE = """
## On Windows

Put the templates in `C:\\ProgramData\\Assure18\\reference\\data-submission-template\\` and
`C:\\ProgramData\\Assure18\\reference\\audit-report-template\\`. Only administrators can open that folder, upgrades
leave it alone and the backup command copies it. Assure18 also still looks in this folder.
"""


class BuildProblem(Exception):
    pass


# ------------------------------------------------------------------ what goes in

def load_build_release():
    spec = importlib.util.spec_from_file_location("assure18_build_release", ROOT / "tools" / "build_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def release_contents(release):
    """{path inside the package: bytes}, exactly as tools/build_release.py chooses them (without its SHA256SUMS)."""
    if callable(getattr(release, "release_contents", None)):
        contents = dict(release.release_contents())
        contents.pop("SHA256SUMS", None)
        return contents
    root = Path(release.ROOT)
    entries = [(root / f, f) for f in release.FILES]
    entries += [(path, path.relative_to(root).as_posix()) for folder in release.FOLDERS
                for path in sorted((root / folder).rglob("*")) if release.wanted(path)]
    entries += [(root / src, dest) for src, dest in release.RENAMED.items()]
    missing = [str(src) for src, _ in entries if not src.is_file()]
    if missing:
        raise BuildProblem("Missing: " + ", ".join(missing))
    contents = {dest: src.read_bytes() for src, dest in entries}
    contents["reference/README.md"] = release.REFERENCE_README.encode()
    contents["VERSION"] = f"{release.VERSION}\n".encode()
    return contents


def read_version():
    text = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
    version = re.search(r'^VERSION = "([^"]+)"', text, re.M).group(1)
    if not re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,5}", version):
        raise BuildProblem(f"VERSION {version!r} in app/server.py isn't a version Windows Installer accepts (such as 1.0.0).")
    return version


def program_contents(release):
    contents = release_contents(release)
    for dest, source in WINDOWS_EXTRAS.items():
        if not source.is_file():
            raise BuildProblem(f"Missing: {source}")
        contents[dest] = source.read_bytes()
    contents["reference/README.md"] = contents["reference/README.md"] + WINDOWS_REFERENCE_NOTE.encode()
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(contents.items()))
    contents["SHA256SUMS"] = sums.encode()
    return contents


def problems_with(rel, data, reference_hashes):
    """Why a file must not be installed, or None."""
    lowered = rel.lower()
    parts = lowered.split("/")
    if parts[-1] == "assure18.env":
        return "a settings file"
    if parts[0] == "reference" and lowered != "reference/readme.md":
        return "an official template folder (only reference/README.md may be included)"
    if lowered.endswith(OFFICE):
        return "an Office document (possibly an official template)"
    if "__pycache__" in parts or parts[-1] in (".ds_store", "thumbs.db") or lowered.endswith((".pyc", ".db", ".sqlite")):
        return "a cache or data file"
    if hashlib.sha256(data).hexdigest() in reference_hashes:
        return "identical to a file in the project's reference/ folder"
    return None


def reference_hashes():
    folder = ROOT / "reference"
    return {hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.rglob("*")
            if path.is_file() and path.name != ".DS_Store"} if folder.is_dir() else set()


# ------------------------------------------------------------------ Python runtime

def load_pins():
    return json.loads(PINS.read_text(encoding="utf-8"))


def check_python_zip(path, pins, allow_unpinned):
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    pinned = pins["python"]["sha256"].strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", pinned):
        if not allow_unpinned:
            raise BuildProblem(f"installer/windows/pins.json has no SHA-256 for Python yet. {Path(path).name} has SHA-256\n  {digest}\n"
                               f"Check that against the one published on {pins['python']['release_page']}, put it in pins.json "
                               "and run this again. (--allow-unpinned-python skips this, for testing only.)")
        print(f"WARNING: Python package not checked against a pinned hash (SHA-256 {digest}). For testing only.")
    elif digest != pinned:
        raise BuildProblem(f"{Path(path).name} has SHA-256 {digest}, but pins.json expects {pinned}. Don't use this file.")
    return digest


def extract_python(path, target, pins):
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():  # check every name before writing anything
            name = info.filename
            if name.startswith(("/", "\\")) or ".." in re.split(r"[/\\]", name) or ":" in name:
                raise BuildProblem(f"Unsafe path in {Path(path).name}: {name}")
        for info in archive.infolist():
            name = info.filename
            if info.is_dir():
                continue
            out = target / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(info))
    missing = [pattern for pattern in PYTHON_NEEDS if not list(target.glob(pattern))]
    if missing:
        raise BuildProblem(f"{Path(path).name} doesn't look like the Windows embeddable package; missing {', '.join(missing)}")
    expected = "python" + "".join(pins["python"]["version"].split(".")[:2]) + "._pth"
    if not (target / expected).is_file():
        raise BuildProblem(f"{Path(path).name} isn't Python {pins['python']['version']} (no {expected}).")


# ------------------------------------------------------------------ icon

def make_icon(png, out):
    """An .ico holding one PNG image, which Windows Vista and later display."""
    data = png.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise BuildProblem(f"{png} is not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    if width > 256 or height > 256:
        raise BuildProblem(f"{png} is larger than 256 pixels")
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", width % 256, height % 256, 0, 0, 1, 32, len(data), 6 + 16)
    out.write_bytes(header + entry + data)


# ------------------------------------------------------------------ staging

def prepare_stage(stage):
    if stage.exists():
        if not (stage / STAGE_MARK).is_file() and any(stage.iterdir()):
            raise BuildProblem(f"{stage} isn't empty and wasn't made by this script, so it won't be cleared. Choose another --stage.")
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    (stage / STAGE_MARK).write_text("Made by tools/build_msi.py. Cleared on every build.\n", encoding="utf-8")


def stage_files(stage, python_zip, pins, allow_unpinned):
    release = load_build_release()
    version = read_version()
    if release.VERSION != version:
        raise BuildProblem(f"tools/build_release.py read version {release.VERSION}, but app/server.py says {version}")
    prepare_stage(stage)
    contents = program_contents(release)
    forbidden = reference_hashes()
    refused = [f"  {rel}: {why}" for rel, data in sorted(contents.items()) if (why := problems_with(rel, data, forbidden))]
    if refused:
        raise BuildProblem("These must not be installed:\n" + "\n".join(refused))
    for rel, data in contents.items():
        out = stage / "program" / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    python_files = {}
    if python_zip:
        digest = check_python_zip(python_zip, pins, allow_unpinned)
        extract_python(python_zip, stage / "python", pins)
        python_files = {p.relative_to(stage / "python").as_posix(): p for p in sorted((stage / "python").rglob("*")) if p.is_file()}
        print(f"Python runtime: {Path(python_zip).name} ({len(python_files)} files, SHA-256 {digest})")
    make_icon(ICON_SOURCE, stage / "assure18.ico")
    program_files = {rel: stage / "program" / rel for rel in sorted(contents)}
    # Check the staged tree on disk too, in case anything else wrote to it.
    for rel, path in {**program_files, **{f"python/{k}": v for k, v in python_files.items()}}.items():
        why = problems_with(rel, path.read_bytes(), forbidden) if not rel.startswith("python/") else \
            ("a settings file" if path.name.lower() == "assure18.env" else None)
        if why:
            raise BuildProblem(f"Staged file {rel} is {why}")
    with open(stage / "MANIFEST.txt", "w", encoding="utf-8", newline="\n") as manifest:
        for prefix, files in (("", program_files), ("python/", python_files)):
            for rel, path in files.items():
                data = path.read_bytes()
                manifest.write(f"{hashlib.sha256(data).hexdigest()}  {len(data):>9}  {prefix}{rel}\n")
    return version, program_files, python_files


# ------------------------------------------------------------------ WiX sources

def ident(prefix, group, rel):
    """A stable MSI identifier (letters, digits, underscores and dots, at most 72 characters)."""
    readable = re.sub(r"[^A-Za-z0-9_]", "_", rel)[-40:].lstrip("_")
    return f"{prefix}_{readable}_{hashlib.sha1(f'{group}/{rel}'.encode()).hexdigest()[:10]}"


def component_guid(group, rel):
    return "{" + str(uuid.uuid5(GUID_NAMESPACE, f"{group}/{rel}")).upper() + "}"


def fragment(dialect, groups):
    """WiX source for every staged file. groups: [(ComponentGroup Id, root Directory Id, group name, {rel: path})]."""
    win64 = ' Win64="yes"' if dialect == "wixl" else ""
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             "<!-- Generated by tools/build_msi.py. Don't edit: run it again. -->",
             f'<Wix xmlns="{NAMESPACE[dialect]}">', "  <Fragment>"]
    for group_id, root_id, group, files in groups:
        tree = {"dirs": {}, "files": []}
        for rel in files:
            if rel in DEFINED_IN_MAIN.get(group, ()):
                continue
            node = tree
            parts = rel.split("/")
            for depth, part in enumerate(parts[:-1]):
                node = node["dirs"].setdefault(part, {"dirs": {}, "files": [], "rel": "/".join(parts[:depth + 1])})
            node["files"].append(rel)
        refs = []

        def emit(node, indent):
            pad = " " * indent
            for rel in node["files"]:
                file_id = FIXED_IDS.get(group, {}).get(rel) or ident("F", group, rel)
                comp_id = ident("C", group, rel)
                refs.append(comp_id)
                lines.append(f"{pad}<Component Id={quoteattr(comp_id)} Guid={quoteattr(component_guid(group, rel))}{win64}>")
                lines.append(f"{pad}  <File Id={quoteattr(file_id)} Name={quoteattr(rel.split('/')[-1])} "
                             f"Source={quoteattr(str(files[rel]))} KeyPath=\"yes\" />")
                lines.append(f"{pad}</Component>")
            for name, child in sorted(node["dirs"].items()):
                lines.append(f"{pad}<Directory Id={quoteattr(ident('D', group, child['rel']))} Name={quoteattr(name)}>")
                emit(child, indent + 2)
                lines.append(f"{pad}</Directory>")

        lines.append(f"    <DirectoryRef Id={quoteattr(root_id)}>")
        emit(tree, 6)
        lines.append("    </DirectoryRef>")
        lines.append(f"    <ComponentGroup Id={quoteattr(group_id)}>")
        lines += [f"      <ComponentRef Id={quoteattr(ref)} />" for ref in refs]
        lines.append("    </ComponentGroup>")
    lines += ["  </Fragment>", "</Wix>", ""]
    return "\n".join(lines)


def write_fragments(stage, program_files, python_files):
    groups = [("ProgramFiles", "INSTALLFOLDER", "program", program_files),
              ("PythonRuntime", "PYTHONFOLDER", "python", python_files)]
    for dialect, name in FRAGMENT.items():
        (stage / name).write_text(fragment(dialect, groups), encoding="utf-8")


def summary(path, dialect):
    """The parts of a .wxs that must agree between the WiX and wixl versions."""
    try:
        tree = ET.parse(path)
    except ET.ParseError as error:
        raise BuildProblem(f"{path} isn't well-formed XML: {error}")
    ns = {"w": NAMESPACE[dialect]}
    root = tree.getroot()
    if root.tag != f"{{{NAMESPACE[dialect]}}}Wix":
        raise BuildProblem(f"{path.name} isn't a {dialect} source (root element {root.tag})")
    product = root.find("w:Package" if dialect == "wix" else "w:Product", ns)
    pick = lambda tag, *attrs: sorted(tuple(e.get(a) for a in attrs) for e in root.iter(f"{{{NAMESPACE[dialect]}}}{tag}"))  # noqa: E731
    customs = []
    for e in root.iter(f"{{{NAMESPACE[dialect]}}}Custom"):
        customs.append((e.get("Action"), e.get("After"), (e.get("Condition") or e.text or "").strip()))
    return {
        "UpgradeCode": product.get("UpgradeCode") if product is not None else None,
        "Version": product.get("Version") if product is not None else None,
        "Components": pick("Component", "Id", "Guid"),
        "Files": pick("File", "Id"),
        "ServiceInstall": pick("ServiceInstall", "Name", "Type", "Start", "ErrorControl", "Arguments", "Account"),
        "ServiceControl": pick("ServiceControl", "Name", "Start", "Stop", "Remove", "Wait"),
        # WiX 4 and later call the file attribute FileRef; WiX 3 and wixl call it FileKey.
        "CustomAction": sorted((e.get("Id"), e.get("FileRef") or e.get("FileKey"), e.get("Directory"), e.get("ExeCommand"), e.get("Execute"),
                                e.get("Impersonate"), e.get("Return")) for e in root.iter(f"{{{NAMESPACE[dialect]}}}CustomAction")),
        "Custom": sorted(customs),
        "Shortcuts": pick("Shortcut", "Id", "Name", "Target", "Arguments"),
        "Port": [p for p in pick("Property", "Id", "Value") if p[0] == "PORT"],
        "Directories": [d for d in pick("Directory", "Id", "Name") if d[1] and d[0] != "TARGETDIR"],
        "MajorUpgrade": pick("MajorUpgrade", "DowngradeErrorMessage"),
    }


def check_sources(stage, with_python):
    """Well-formed XML, the WiX and wixl versions agree, GUIDs are valid and unique, and every [#File] reference exists."""
    guid = re.compile(r"\{[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}")
    main = {dialect: summary(path, dialect) for dialect, path in MAIN.items()}
    wix, wixl = main["wix"], main["wixl"]
    differ = [key for key in wix if wix[key] != wixl[key]]
    if differ:
        details = "\n".join(f"  {key}:\n    wix  {wix[key]}\n    wixl {wixl[key]}" for key in differ)
        raise BuildProblem(f"Assure18.wxs and Assure18.wixl.wxs disagree on: {', '.join(differ)}\n{details}")
    for dialect in MAIN:
        generated = summary(stage / FRAGMENT[dialect], dialect)
        components = main[dialect]["Components"] + generated["Components"]
        guids = [g for _, g in components]
        bad = [g for g in guids if not guid.fullmatch(g or "")]
        if bad:
            raise BuildProblem(f"Invalid component GUIDs ({dialect}): {bad}")
        if len(set(guids)) != len(guids):
            raise BuildProblem(f"Duplicate component GUIDs ({dialect})")
        ids = [i for i, _ in components]
        if len(set(ids)) != len(ids):
            raise BuildProblem(f"Duplicate component Ids ({dialect})")
        file_ids = {f for (f,) in main[dialect]["Files"] + generated["Files"]}
        text = MAIN[dialect].read_text(encoding="utf-8")
        wanted = set(re.findall(r"\[#([A-Za-z0-9_.]+)\]", text))
        if not with_python:
            wanted -= {"PythonwExe", "PythonExe"}
        missing = wanted - file_ids
        if missing:
            raise BuildProblem(f"{MAIN[dialect].name} refers to files that aren't staged: {sorted(missing)}")
    if not guid.fullmatch(wix["UpgradeCode"] or ""):
        raise BuildProblem("The UpgradeCode isn't a valid GUID")
    return wix["UpgradeCode"], len(wix["Components"])


# ------------------------------------------------------------------ building

def build(toolset, stage, version, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    defines = {"Version": version, "PythonDir": str(stage / "python"), "IconFile": str(stage / "assure18.ico")}
    tool = shutil.which("wix" if toolset == "wix" else "wixl")
    if not tool:
        raise BuildProblem("WiX isn't installed: " + load_pins()["wix"]["install"] if toolset == "wix" else
                           "wixl isn't installed (it comes with msitools).")
    if toolset == "wix":
        command = [tool, "build", "-arch", "x64", "-nologo"]
        for key, value in defines.items():
            command += ["-d", f"{key}={value}"]
        command += [str(MAIN["wix"]), str(stage / FRAGMENT["wix"]), "-o", str(out)]
    else:
        command = [tool, "-a", "x64"]
        for key, value in defines.items():
            command += ["-D", f"{key}={value}"]
        command += ["-o", str(out), str(MAIN["wixl"]), str(stage / FRAGMENT["wixl"])]
    print("Running: " + " ".join(command))
    if subprocess.run(command).returncode != 0:
        raise BuildProblem(f"{toolset} failed")
    print(f"{out}: {out.stat().st_size / 1024 / 1024:.1f} MB")
    print(f"SHA-256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Builds the Assure18 Windows installer (MSI).")
    parser.add_argument("--python-zip", type=Path, help="the Python embeddable package (python-3.14.x-embed-amd64.zip)")
    parser.add_argument("--stage", type=Path, default=ROOT / "build" / "msi-stage", help="working folder (default build/msi-stage)")
    parser.add_argument("--toolset", choices=("wix", "wixl"), default="wix", help="wix (WiX v4/v5, default) or wixl (msitools)")
    parser.add_argument("--out", type=Path, help="the MSI to write (default releases/Assure18-<version>-x64.msi)")
    parser.add_argument("--dry-run", action="store_true", help="stage the files and generate and check the WiX sources, but don't build")
    parser.add_argument("--allow-unpinned-python", action="store_true", help="accept a Python package that pins.json has no hash for (testing only)")
    args = parser.parse_args(argv)
    try:
        if not args.dry_run and not args.python_zip:
            raise BuildProblem("--python-zip is needed to build (installer/windows/build.ps1 downloads it). Use --dry-run to only stage.")
        pins = load_pins()
        stage = args.stage.resolve()
        version, program_files, python_files = stage_files(stage, args.python_zip, pins, args.allow_unpinned_python)
        write_fragments(stage, program_files, python_files)
        upgrade_code, main_components = check_sources(stage, with_python=bool(python_files))
        print(f"Assure18 {version}: {len(program_files)} program files and {len(python_files)} Python runtime files staged in {stage}")
        print(f"Checked: no settings file, no official templates, WiX sources well-formed, {main_components} fixed and "
              f"{len(program_files) + len(python_files) - (1 if python_files else 0)} generated components with unique GUIDs, "
              f"UpgradeCode {upgrade_code}, WiX and wixl versions agree.")
        if args.dry_run:
            if not python_files:
                print("No --python-zip given, so the Python runtime isn't staged; a real build needs it.")
            return 0
        build(args.toolset, stage, version, (args.out or ROOT / "releases" / f"Assure18-{version}-x64.msi").resolve())
        return 0
    except BuildProblem as problem:
        print(f"build_msi: {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
