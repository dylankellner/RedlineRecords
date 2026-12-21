"""Checks that the exports fill the official templates without changing their structure.

    python3 tools/check_exports.py [output-folder]

Uses made-up data only. Writes the two filled files to the output folder (default: a temporary folder)
so they can be opened and inspected.
"""
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import exports  # noqa: E402

XLSX = next((ROOT / "reference" / "data-submission-template").glob("*.xlsx"), None)
DOCX = next((ROOT / "reference" / "audit-report-template").glob("*.docx"), None)
if not (XLSX and DOCX):
    sys.exit("Skipped: put the official templates in reference/ first (see reference/README.md).")
LIBS = {n: json.loads((ROOT / "library" / f"{n}.json").read_text(encoding="utf-8")) for n in
        ("iso27001-clauses", "iso27001-annex-a", "essential-eight", "qgea-frameworks")}

RECORDS = {
    "setting:org": {"name": "Department of Example Services", "size": "Large >1000, <=5000",
                    "classification": "OFFICIAL", "auditType": "internal", "auditor": "Sam Example",
                    "auditorRole": "Lead auditor"},
    "setting:e8target": {"value": "2"},
    "scope:ISO-A.7.4": {"inScope": False},
    "qgea:QGEA-26": {"answer": LIBS["qgea-frameworks"]["criteria"][0]["options"][2]["text"], "note": "Register being rebuilt"},
    "rate:E8-29": {"outcome": "Effective", "quality": "Good evidence", "officer": "ICT Operations Manager"},
    "rate:E8-30": {"outcome": "Ineffective"},
}
FINDINGS = [
    {"rating": "majNC", "control": "9.2.1", "issue": "2026-01", "description": "Internal audit programme not run",
     "officer": "A. Person", "due": "2027-03-31", "status": "Open", "source": "current"},
    {"rating": "OFI", "control": "A 5.15", "issue": "2026-02", "description": "Access reviews could be automated",
     "status": "Open", "source": "current"},
    {"rating": "minNC", "control": "A.8", "issue": "2026-03", "description": "Theme-level finding", "source": "current"},
    {"rating": "minNC", "control": "6.1.2", "issue": "2025-04", "description": "Risk criteria not approved",
     "officer": "B. Person", "due": "2026-06-30", "status": "In progress", "source": "previous"},
]

RECORDS["req:policy"] = {"status": "Accepted"}
RECORDS["rate:E8-31"] = {"outcome": "Not applicable", "quality": "Fair evidence"}
FILES = [{"evidence_id": "policy", "evidence_type": "4"}, {"evidence_id": "policy", "evidence_type": "2"}]

PRESERVED = ("sheetProtection", "dataValidations", "mergeCells", "conditionalFormatting", "extLst", "cols", "sheetPr")


def cells(xml):
    return {m.group(1): m.group(0) for m in re.finditer(r'<c r="([A-Z]+\d+)"[^>]*?(?:/>|>.*?</c>)', xml, re.S)}


def check_return(out_dir):
    plan = exports.plan_return(LIBS, RECORDS, FINDINGS, FILES)
    data = exports.build_return(XLSX, plan)
    (out_dir / "annual-return-test.xlsx").write_bytes(data)
    before, after = zipfile.ZipFile(XLSX), zipfile.ZipFile(out_dir / "annual-return-test.xlsx")
    assert before.namelist() == after.namelist(), "file list changed"
    planned = {exports.SHEET_FILES[s]: set(v) for s, v in plan["cells"].items()}
    for name in before.namelist():
        a, b = before.read(name), after.read(name)
        if name.endswith(".xml"):
            ET.fromstring(b)  # still well formed
        if not name.startswith("xl/worksheets/sheet"):
            assert a == b or name == "xl/workbook.xml", f"{name} changed"
            continue
        a, b = a.decode(), b.decode()
        for tag in PRESERVED:
            pa = re.search(rf"<{tag}\b.*?</{tag}>|<{tag}\b[^>]*/>", a, re.S)
            pb = re.search(rf"<{tag}\b.*?</{tag}>|<{tag}\b[^>]*/>", b, re.S)
            assert (pa and pa.group(0)) == (pb and pb.group(0)), f"{name}: {tag} changed"
        ca, cb = cells(a), cells(b)
        assert ca.keys() == cb.keys(), f"{name}: cells added or removed"
        changed = {ref for ref in ca if ca[ref] != cb[ref]}
        assert changed <= planned.get(Path(name).name, set()), f"{name}: unplanned change {changed - planned.get(Path(name).name, set())}"
        for ref in changed:
            assert "<f" not in ca[ref], f"{name}!{ref}: formula overwritten"
    workbook = after.read("xl/workbook.xml").decode()
    assert 'fullCalcOnLoad="1"' in workbook
    assert re.sub(r' fullCalcOnLoad="1"', "", workbook) == before.read("xl/workbook.xml").decode()
    isms = after.read("xl/worksheets/sheet2.xml").decode()
    row = next(c["templateCell"] for c in LIBS["iso27001-clauses"]["criteria"] if c["reference"] == "9.2.1").split("!")[1]
    assert f'<c r="F{row}"' in isms and re.search(rf'<c r="F{row}"[^>]*><v>1</v>', isms), "majNC not counted"
    assert any("A.8" in line for line in plan["attention"]), "theme-level finding not flagged"
    assert any("not applicable without a reason" in line for line in plan["attention"]), "unexplained N/A not flagged"
    assert any("out of scope with no reason" in line for line in plan["attention"]), "unexplained exclusion not flagged"
    row = next(c["templateCell"] for c in LIBS["iso27001-annex-a"]["criteria"] if c["reference"] == "A.5.1").split("!")[1]
    assert re.search(rf'<c r="J{row}"[^>]*t="inlineStr"><is><t xml:space="preserve">2. Operational Records</t>', isms), \
        "evidence level not filled from the strongest accepted file"
    print("Annual return: structure unchanged;", sum(map(len, plan["cells"].values())), "input cells written")
    for line in plan["summary"] + plan["attention"]:
        print("   ", line)


def check_report(out_dir):
    data = exports.build_report(DOCX, RECORDS, FINDINGS)
    path = out_dir / "audit-report-test.docx"
    path.write_bytes(data)
    before, after = zipfile.ZipFile(DOCX), zipfile.ZipFile(path)
    assert before.namelist() == after.namelist()
    for name in after.namelist():
        if name.endswith(".xml"):
            ET.fromstring(after.read(name))
    doc = after.read("word/document.xml").decode()
    text = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", doc))
    assert "Department of Example Services" in text and "&lt;agency name&gt;" not in text
    assert "Internal audit programme not run" in text and "Risk criteria not approved" in text
    assert doc.count("<w:tbl>") == before.read("word/document.xml").decode().count("<w:tbl>")
    headers = "".join(after.read(n).decode() for n in after.namelist() if re.match(r"word/header\d+\.xml", n))
    assert "insert agency name" not in headers
    print("Audit report: placeholders replaced, findings tables filled, all parts well formed")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="assure18-check-"))
    out.mkdir(parents=True, exist_ok=True)
    check_return(out)
    check_report(out)
    print("Test files in", out)
