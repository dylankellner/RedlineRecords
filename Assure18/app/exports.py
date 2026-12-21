"""Fills the official IS18 templates without changing their structure.

Only the Python standard library is used, so nothing has to be installed on a department device.
Both templates are edited as raw XML: every byte outside the cells and text we fill is copied as is.

  Annual return (XLSX): writes only cells the template leaves unlocked for input, refuses any cell
  holding a formula, and asks Excel to recalculate the template's own formulas when the file opens.

  Audit report (DOCX): replaces the cover and header placeholders and fills the summary and findings
  tables. Everything else, including the narrative sections, is left for the author.
"""
import html
import io
import re
import zipfile
from datetime import date

# Values exactly as they appear in the template's hidden "Template data" sheet.
AUDIT_TYPES = {
    "self": "Self-assurance",
    "internal": "Internal independent audit assurance \n(ISO 27001 lead auditor)",
    "external": "External independent audit assurance \n(ISO 27001 lead auditor)",
    "certification": "ISO certification",
}
ENTITY_SIZES = ("Very small <=25", "Small >25, <=200", "Medium >200, <=1000",
                "Large >1000, <=5000", "Very large >5000")
CLASSIFICATIONS = ("OFFICIAL", "SENSITIVE", "PROTECTED")
E8_OUTCOMES = ("Effective", "Ineffective", "Alternate control", "Not applicable", "No visibility")
E8_QUALITY = ("Excellent evidence", "Good evidence", "Fair evidence", "Poor evidence")
EVIDENCE_LEVELS = {"1": "1. Technical Evidence \n(System Logs & Configurations)", "2": "2. Operational Records",
                   "3": "3. Physical Evidence", "4": "4. Documentary Evidence \n(Policies & Procedures)",
                   "5": "5. Observational Evidence", "6": "6. Interview/Testimonial Evidence"}
RATINGS = ("majNC", "minNC", "AOC", "OFI")
RATING_COLUMN = dict(zip(RATINGS, "FGHI"))

SHEET_FILES = {"About your entity": "sheet1.xml", "ISMS audit": "sheet2.xml",
               "QGEA mandatory frameworks": "sheet4.xml", "Essential Eight": "sheet5.xml"}


class ExportError(Exception):
    pass


def normalise_control(text):
    """'Clause 4.1' -> '4.1'; 'A 5.1', 'A5.1', 'a.5.1' -> 'A.5.1'."""
    t = re.sub(r"^clause\s*", "", str(text or "").strip(), flags=re.I)
    t = re.sub(r"^a[\s.]*(?=\d)", "A.", t, flags=re.I)
    return t.rstrip(".")


def audit_findings(findings):
    """Findings raised by this year's audit. Findings with no source were imported before sources existed,
    which only happened for last year's findings."""
    return [f for f in findings if f.get("source", "previous") == "current" and f.get("rating") in RATINGS]


# ---------------------------------------------------------------- annual return (XLSX)

def plan_return(libraries, records, findings, files=()):
    """Works out every cell the annual return export will write, plus anything needing attention.

    Returns {"cells": {sheet: {ref: value}}, "summary": [...], "attention": [...]}.
    """
    org = records.get("setting:org", {})
    cells = {name: {} for name in SHEET_FILES}
    attention, summary = [], []

    def put(sheet, ref, value):
        if value not in (None, ""):
            cells[sheet][ref] = value

    # About your entity
    put("About your entity", "C11", org.get("name", "").strip())
    if org.get("size") in ENTITY_SIZES:
        put("About your entity", "C12", org["size"])
    if org.get("classification") in CLASSIFICATIONS:
        put("About your entity", "C27", org["classification"])
    if not org.get("name"):
        attention.append("Your organisation's name is not set (Settings).")

    audit_type = AUDIT_TYPES.get(org.get("auditType"))
    for sheet, type_cell, name_cell in (("ISMS audit", "C9", "C10"), ("QGEA mandatory frameworks", "D11", "D12"),
                                       ("Essential Eight", "D13", "D14")):
        put(sheet, type_cell, audit_type)
        put(sheet, name_cell, org.get("auditor", "").strip())
    if not audit_type:
        attention.append("The audit type is not set (Settings).")

    # ISMS audit: scope and number of findings for each clause and Annex A control
    rows = {}
    for lib in ("iso27001-clauses", "iso27001-annex-a"):
        for c in libraries[lib]["criteria"]:
            rows[c["reference"]] = (c, int(c["templateCell"].split("!")[1]))
    counted = 0
    counts = {}
    for f in audit_findings(findings):
        ref = normalise_control(f.get("control"))
        if ref in rows:
            counts.setdefault(ref, {}).setdefault(f["rating"], 0)
            counts[ref][f["rating"]] += 1
            counted += 1
        else:
            label = f.get("issue") or (f.get("description") or "")[:40] or "untitled"
            attention.append(f"Finding {label}: control “{f.get('control') or 'blank'}” is not a single clause or "
                             "Annex A control, so it is not counted in the return. Give it an exact number such as 9.2.1 or A.5.15.")
    # Highest level of evidence (1 is strongest) among files of accepted evidence linked to each row.
    best_type = {}
    for f in files:
        if f.get("evidence_type") in EVIDENCE_LEVELS and records.get(f"req:{f['evidence_id']}", {}).get("status") == "Accepted":
            best_type[f["evidence_id"]] = min(best_type.get(f["evidence_id"], "9"), f["evidence_type"])
    in_scope = levels = 0
    unexplained = []
    for ref, (c, row) in rows.items():
        scope = records.get(f"scope:{c['id']}", {})
        scoped = scope.get("inScope", True)
        in_scope += scoped
        if not scoped and not scope.get("reason", "").strip():
            unexplained.append(ref)
        put("ISMS audit", f"E{row}", "Y" if scoped else "N")
        level = min((best_type[e] for e in c.get("evidence", []) if e in best_type), default=None)
        if scoped and level:
            put("ISMS audit", f"J{row}", EVIDENCE_LEVELS[level])
            levels += 1
        for rating in RATINGS:
            put("ISMS audit", f"{RATING_COLUMN[rating]}{row}", counts.get(ref, {}).get(rating, 0) if scoped else None)
    summary.append(f"Audit scope set for {len(rows)} clauses and controls ({in_scope} in scope).")
    summary.append(f"Assurance evidence level filled for {levels} rows, from the evidence type of accepted files.")
    if unexplained:
        attention.append(f"{len(unexplained)} clause(s) or control(s) are marked out of scope with no reason "
                         f"({', '.join(unexplained[:5])}{'…' if len(unexplained) > 5 else ''}). Auditors ask why.")
    summary.append(f"{counted} finding(s) from this year's audit counted against their clause or control.")

    # QGEA frameworks
    answered = 0
    for c in libraries["qgea-frameworks"]["criteria"]:
        answer = records.get(f"qgea:{c['id']}", {})
        options = [o["text"] for o in c["options"]]
        if answer.get("answer") in options:
            ref = c["templateCell"].split("!")[1]
            put("QGEA mandatory frameworks", ref, answer["answer"])
            put("QGEA mandatory frameworks", "G" + ref[1:], answer.get("note", "").strip())
            answered += 1
    total = len(libraries["qgea-frameworks"]["criteria"])
    summary.append(f"{answered} of {total} Queensland framework questions answered.")
    if answered < total:
        attention.append(f"{total - answered} Queensland framework question(s) unanswered (Frameworks page).")

    # Essential Eight
    target = str(records.get("setting:e8target", {}).get("value", ""))
    if target in ("1", "2", "3"):
        put("Essential Eight", "H4", int(target))
    else:
        attention.append("The Essential Eight target maturity level is not set (Technical controls).")
    complete = partial = no_reason = no_alternate = 0
    for c in libraries["essential-eight"]["criteria"]:
        rating = records.get("rate:" + c["id"], {})
        row = int(c["templateCell"].split("!")[1])
        outcome = rating.get("outcome") if rating.get("outcome") in E8_OUTCOMES else None
        quality = rating.get("quality") if rating.get("quality") in E8_QUALITY else None
        put("Essential Eight", f"E{row}", outcome)
        put("Essential Eight", f"F{row}", quality)
        note = rating.get("compensating", "").strip()
        if outcome == "Not applicable":
            reason = rating.get("reason", "").strip()
            no_reason += not reason
            note = "; ".join(x for x in (f"Not applicable: {reason}" if reason else "", note) if x)
        if outcome == "Alternate control" and not note:
            no_alternate += 1
        put("Essential Eight", f"J{row}", note)
        put("Essential Eight", f"K{row}", rating.get("officer", "").strip())
        if outcome and quality:
            complete += 1
        elif outcome or quality:
            partial += 1
    summary.append(f"{complete} of {len(libraries['essential-eight']['criteria'])} Essential Eight statements fully assessed.")
    if partial:
        attention.append(f"{partial} Essential Eight statement(s) have an outcome or an evidence quality but not both. "
                         "The return only counts a statement when both are chosen.")

    if no_reason:
        attention.append(f"{no_reason} Essential Eight statement(s) are marked not applicable without a reason. "
                         "The return counts them as met, so auditors look closely at these.")
    if no_alternate:
        attention.append(f"{no_alternate} Essential Eight statement(s) rely on an alternate control that is not described.")
    summary.append("Not filled, complete these in the spreadsheet: staffing figures, Cyber risk, Governance context.")
    return {"cells": cells, "summary": summary, "attention": attention}


def _unlocked_styles(styles_xml):
    xfs = re.search(r"<cellXfs[^>]*>(.*?)</cellXfs>", styles_xml, re.S).group(1)
    unlocked = set()
    for i, xf in enumerate(re.findall(r"<xf\b[^>]*?(?:/>|>.*?</xf>)", xfs, re.S)):
        if re.search(r'<protection\b[^>]*locked="0"', xf):
            unlocked.add(str(i))
    return unlocked


def _cell_xml(ref, style, value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
    text = html.escape(str(value), quote=False)
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def _fill_sheet(xml, values, unlocked):
    for ref, value in values.items():
        pattern = re.compile(r'<c r="%s"(?P<attrs>[^>]*?)(?:/>|>(?P<body>.*?)</c>)' % ref, re.S)
        match = pattern.search(xml)
        if not match:
            raise ExportError(f"Cell {ref} is missing from the template")
        style = (re.search(r'\bs="(\d+)"', match.group("attrs")) or [None, "0"])[1]
        if style not in unlocked:
            raise ExportError(f"Cell {ref} is locked in the template, so it was not written")
        if "<f" in (match.group("body") or ""):
            raise ExportError(f"Cell {ref} holds a formula, so it was not written")
        xml = xml[:match.start()] + _cell_xml(ref, style, value) + xml[match.end():]
    return xml


def build_return(template_path, plan):
    source = zipfile.ZipFile(io.BytesIO(open(template_path, "rb").read()))  # read whole, so the file is released at once
    unlocked = _unlocked_styles(source.read("xl/styles.xml").decode("utf-8"))
    changed = {}
    for sheet, values in plan["cells"].items():
        name = "xl/worksheets/" + SHEET_FILES[sheet]
        changed[name] = _fill_sheet(source.read(name).decode("utf-8"), values, unlocked).encode("utf-8")
    workbook = source.read("xl/workbook.xml").decode("utf-8")
    workbook = re.sub(r"<calcPr\b(?![^>]*fullCalcOnLoad)", '<calcPr fullCalcOnLoad="1"', workbook, count=1)
    changed["xl/workbook.xml"] = workbook.encode("utf-8")
    return _rezip(source, changed)


def _rezip(source, changed):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for info in source.infolist():
            target.writestr(info, changed.get(info.filename, source.read(info.filename)), info.compress_type)
    return out.getvalue()


# ---------------------------------------------------------------- audit report (DOCX)

_TEXT = re.compile(r"<w:t(?P<attrs>(?:\s[^>]*)?)>(?P<text>[^<]*)</w:t>")


def _replace_text(xml, old, new):
    """Replaces text even when Word has split it across several runs."""
    segments = list(_TEXT.finditer(xml))
    texts = [html.unescape(m.group("text")) for m in segments]
    joined = "".join(texts)
    starts, position = [], 0
    for t in texts:
        starts.append(position)
        position += len(t)
    found = [m.start() for m in re.finditer(re.escape(old), joined)]
    if not found:
        return xml, 0
    for begin in reversed(found):
        end = begin + len(old)
        first = max(i for i, s in enumerate(starts) if s <= begin)
        last = max(i for i, s in enumerate(starts) if s < end)
        for i in range(first, last + 1):
            lo, hi = starts[i], starts[i] + len(texts[i])
            keep_before = texts[i][:max(0, begin - lo)] if i == first else ""
            keep_after = texts[i][end - lo:] if i == last and end < hi else ""
            texts[i] = keep_before + (new if i == first else "") + keep_after
    out, previous = [], 0
    for m, t in zip(segments, texts):
        attrs = m.group("attrs")
        if 'xml:space' not in attrs:
            attrs += ' xml:space="preserve"'
        out.append(xml[previous:m.start()] + f"<w:t{attrs}>{html.escape(t, quote=False)}</w:t>")
        previous = m.end()
    out.append(xml[previous:])
    return "".join(out), len(found)


def _tables(xml):
    spans, depth, start = [], 0, 0
    for m in re.finditer(r"<w:tbl>|</w:tbl>", xml):
        if m.group(0) == "<w:tbl>":
            start = m.start() if depth == 0 else start
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                spans.append((start, m.end()))
    return spans


def _rows(table):
    return list(re.finditer(r"<w:tr[ >].*?</w:tr>", table, re.S))


def _set_cell(cell, text):
    text = html.escape(str(text), quote=False)
    if _TEXT.search(cell):
        first = [True]

        def repl(m):
            value = text if first[0] else ""
            first[0] = False
            return f'<w:t xml:space="preserve">{value}</w:t>'
        return _TEXT.sub(repl, cell)
    paragraph = re.search(r"<w:p\b[^>]*?(/?)>", cell)
    mark = re.search(r"<w:pPr>.*?(<w:rPr>.*?</w:rPr>).*?</w:pPr>", cell, re.S)
    run = f'<w:r>{mark.group(1) if mark else ""}<w:t xml:space="preserve">{text}</w:t></w:r>'
    if paragraph.group(1):
        tag = paragraph.group(0)[:-2] + ">"
        return cell[:paragraph.start()] + tag + run + "</w:p>" + cell[paragraph.end():]
    ppr = re.search(r"</w:pPr>", cell[paragraph.end():])
    at = paragraph.end() + (ppr.end() if ppr and cell.find("<w:pPr>", paragraph.end()) == paragraph.end() else 0)
    return cell[:at] + run + cell[at:]


def _set_row(row, values):
    cells = list(re.finditer(r"<w:tc>.*?</w:tc>", row, re.S))
    out, previous = [], 0
    for m, value in zip(cells, values):
        out.append(row[previous:m.start()] + (m.group(0) if value is None else _set_cell(m.group(0), value)))
        previous = m.end()
    out.append(row[previous:])
    return re.sub(r'\sw14:(?:paraId|textId)="[^"]*"', "", "".join(out))


def _au_date(value):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", value or "")
    return f"{m[3]}/{m[2]}/{m[1]}" if m else (value or "")


def _finding_rows(template_row, findings, columns, rating):
    if not findings:
        blank = ["" for _ in columns]
        blank[0] = rating
        blank[columns.index("description")] = "None recorded."
        return _set_row(template_row, blank)
    return "".join(_set_row(template_row, [
        rating if c == "rating" else _au_date(f.get("due")) if c == "due"
        else normalise_control(f.get("control")) if c == "control" else f.get(c, "")
        for c in columns]) for f in findings)


def _edit_table(table, edit):
    rows = _rows(table)
    return edit(table, rows)


def build_report(template_path, records, findings):
    org = records.get("setting:org", {})
    source = zipfile.ZipFile(io.BytesIO(open(template_path, "rb").read()))  # read whole, so the file is released at once
    name = org.get("name", "").strip() or "<agency name>"
    classification = org.get("classification") or "OFFICIAL"
    today = date.today()
    changed = {}

    for part in source.namelist():
        if re.match(r"word/(header|footer)\d*\.xml$", part):
            xml = source.read(part).decode("utf-8")
            xml, a = _replace_text(xml, "<insert agency name>", name)
            xml, b = _replace_text(xml, "<DOCUMENT CLASSIFICATION>", classification)
            if a or b:
                changed[part] = xml.encode("utf-8")

    xml = source.read("word/document.xml").decode("utf-8")
    xml, _ = _replace_text(xml, "<agency name>", name)
    xml, _ = _replace_text(xml, "< month year>", today.strftime("%B %Y"))
    xml, _ = _replace_text(xml, "< OFFICIAL / SENSITIVE / PROTECTED >", classification)

    current = audit_findings(findings)
    clause = [f for f in current if not normalise_control(f.get("control")).startswith("A")]
    annex = [f for f in current if normalise_control(f.get("control")).startswith("A")]
    carried = [f for f in findings if f.get("source", "previous") == "previous" and f.get("status") != "Closed"
               and f.get("rating") in ("majNC", "minNC")]

    def count(group, rating):
        return sum(1 for f in group if f["rating"] == rating)

    def head(f, annex_theme=False):
        ref = normalise_control(f.get("control"))
        if annex_theme:
            m = re.match(r"A\.(\d+)", ref)
            return f"A.{m[1]}" if m else ""
        m = re.match(r"(\d+)", ref)
        return m[1] if m else ""

    order = sorted(current, key=lambda f: (RATINGS.index(f["rating"]), f.get("issue", "")))
    spans = _tables(xml)
    if len(spans) != 11:
        raise ExportError("The audit report template has an unexpected layout, so it was not filled")
    tables = [xml[a:b] for a, b in spans]

    def doc_control(t, rows):
        r = rows[1]
        return t[:r.start()] + _set_row(r.group(0), ["0.1", today.strftime("%d/%m/%Y"),
                                                       "Draft prepared with Assure18", "", ""]) + t[r.end():]

    def auditor(t, rows):
        r = rows[1]
        role = " | ".join(x for x in (org.get("auditorRole", ""), name) if x.strip())
        return t[:r.start()] + _set_row(r.group(0), [org.get("auditor", ""), role, None]) + t[r.end():]

    def totals(t, rows):
        r = rows[1]
        values = []
        for rating in RATINGS:
            values += [str(count(current, rating)), None]
        return t[:r.start()] + _set_row(r.group(0), values[:7]) + t[r.end():]

    def grouped(keys, annex_theme):
        def edit(t, rows):
            out, previous = [], 0
            for r in rows[2:]:
                ident = re.sub(r"<[^>]+>", "", r.group(0)).strip()
                key = next((k for k in keys if ident.startswith(k)), None)
                if key is None:
                    continue
                group = [f for f in (annex if annex_theme else clause) if head(f, annex_theme) == key]
                out.append(t[previous:r.start()] + _set_row(
                    r.group(0), [None, None] + [str(count(group, x)) for x in RATINGS]))
                previous = r.end()
            out.append(t[previous:])
            return "".join(out)
        return edit

    def carried_over(t, rows):
        columns = ["rating", "control", "issue", "description", "officer", "due"]
        body = "".join(_finding_rows(rows[1 if rating == "majNC" else 2].group(0),
                                     [f for f in carried if f["rating"] == rating], columns, rating)
                       for rating in ("majNC", "minNC"))
        return t[:rows[1].start()] + body + t[rows[2].end():]

    def by_rating(group):
        def edit(t, rows):
            columns = ["rating", "issue", "control", "description", "officer", "due"]
            out, previous = [], 0
            for index, rating in zip((1, 3, 5, 7), RATINGS):
                r = rows[index]
                chosen = [f for f in order if f in group and f["rating"] == rating]
                out.append(t[previous:r.start()] + _finding_rows(r.group(0), chosen, columns, rating))
                previous = r.end()
            out.append(t[previous:])
            return "".join(out)
        return edit

    edits = {0: doc_control, 3: auditor, 4: totals,
             5: grouped(["10", "4", "5", "6", "7", "8", "9"], False),
             6: grouped(["A.5", "A.6", "A.7", "A.8"], True),
             7: carried_over, 8: by_rating(clause), 9: by_rating(annex)}
    for index, edit in edits.items():
        tables[index] = _edit_table(tables[index], edit)
    out, previous = [], 0
    for (a, b), table in zip(spans, tables):
        out.append(xml[previous:a] + table)
        previous = b
    out.append(xml[previous:])
    changed["word/document.xml"] = "".join(out).encode("utf-8")
    return _rezip(source, changed)


# ------------------------------------------------------------------ samples for the demo
# Demo visitors don't receive the official templates, so these lay out the same answers from scratch.

ENTITY_CELLS = {"C11": "Organisation name", "C12": "Organisation size", "C27": "Classification of this return",
                "C9": "Audit type", "C10": "Auditor", "D11": "Audit type", "D12": "Auditor", "D13": "Audit type", "D14": "Auditor"}
COLUMN_NAMES = {"ISMS audit": {"E": "In scope", "F": "Major non-conformities", "G": "Minor non-conformities", "H": "Areas of concern",
                               "I": "Opportunities for improvement", "J": "Highest evidence level", "K": "Note"},
                "Essential Eight": {"E": "Implementation", "F": "Evidence quality", "J": "Alternate control", "K": "Note"},
                "QGEA mandatory frameworks": {"E": "Answer", "G": "Note"}}


def _row_labels(libraries):
    labels = {}
    for lib in libraries.values():
        for c in lib.get("criteria", []) if isinstance(lib, dict) else []:
            cell = c.get("templateCell", "")
            if "!" not in cell:
                continue
            sheet, ref = cell.split("!", 1)
            row = int(re.sub(r"\D", "", ref) or 0)
            text = (c.get("reference") and f"{c['reference']} {c.get('title', '')}") or \
                   (c.get("strategy") and f"{c['strategy']}, {c.get('maturityLevel', '')}: {c.get('statement', '')}") or c.get("question", "")
            labels[(sheet, row)] = text.strip()[:160]
    return labels


def sample_return(libraries, plan):
    from samples import xlsx, STAMP
    labels = _row_labels(libraries)
    sheets = {"Read me": [["About this file"],
                          ["SAMPLE ONLY. This is a demo layout of the answers Assure18 writes into the official annual return."],
                          ["In your own workspace, the export fills the official data submission template instead."],
                          [STAMP]] + [[f"Attention: {a}"] for a in plan.get("attention", [])[:20]]}
    for sheet, cells in plan["cells"].items():
        if not cells:
            continue
        rows = [["Cell", "What it records", "Answer"]]
        for ref in sorted(cells, key=lambda r: (int(re.sub(r"\D", "", r) or 0), r)):
            m = re.match(r"([A-Z]+)(\d+)", ref)
            col, row = (m[1], int(m[2])) if m else ("", 0)
            what = ENTITY_CELLS.get(ref) if sheet != "Essential Eight" or row < 20 else None
            what = what or " · ".join(x for x in (labels.get((sheet, row), ""), COLUMN_NAMES.get(sheet, {}).get(col, "")) if x) or ref
            value = cells[ref]
            rows.append([ref, what, value if isinstance(value, (int, float)) else str(value)])
        sheets[sheet[:31]] = rows
    return xlsx(sheets)


def sample_report(records, findings):
    from samples import docx
    org = records.get("setting:org", {})
    current = audit_findings(findings)
    carried = [f for f in findings if f.get("source", "previous") == "previous" and f.get("status") != "Closed"
               and f.get("rating") in ("majNC", "minNC")]
    names = {"majNC": "Major non-conformity", "minNC": "Minor non-conformity", "AOC": "Area of concern", "OFI": "Opportunity for improvement"}
    blocks = [("p", "SAMPLE ONLY. A demo layout of what Assure18 fills into the official ISMS Assurance Audit Report template. "
                    "In your own workspace, the export fills the official template instead."),
              ("h", "Report details"),
              ("table", [["Item", "Detail"], ["Organisation", org.get("name") or "<agency name>"],
                         ["Classification", org.get("classification") or "OFFICIAL"], ["Prepared", date.today().strftime("%B %Y")],
                         ["Audit type", AUDIT_TYPES.get(org.get("auditType"), "Not set")], ["Auditor", org.get("auditor") or "Not set"]]),
              ("h", "Summary of findings"),
              ("table", [["Rating", "Clauses", "Annex A controls", "Total"]] + [
                  [names[r], str(sum(1 for f in current if f["rating"] == r and not normalise_control(f.get("control")).startswith("A"))),
                   str(sum(1 for f in current if f["rating"] == r and normalise_control(f.get("control")).startswith("A"))),
                   str(sum(1 for f in current if f["rating"] == r))] for r in RATINGS])]
    if current:
        blocks += [("h", "Findings from this audit"),
                   ("table", [["ID", "Rating", "Control", "Finding"]] + [
                       [f.get("issue") or "-", names.get(f["rating"], f["rating"]), f.get("control") or "-", (f.get("description") or "")[:400]]
                       for f in sorted(current, key=lambda f: (RATINGS.index(f["rating"]), f.get("issue", "")))])]
    else:
        blocks.append(("p", "No findings from this year's audit are recorded yet."))
    if carried:
        blocks += [("h", "Open non-conformities from the previous audit"),
                   ("table", [["ID", "Rating", "Finding", "Status", "Due"]] + [
                       [f.get("issue") or "-", names.get(f.get("rating"), ""), (f.get("description") or "")[:300], f.get("status") or "Open", f.get("due") or "-"]
                       for f in carried])]
    blocks.append(("p", "The narrative sections (scope, methodology, conclusions) are left for the report's author."))
    return docx("ISMS assurance audit report (sample draft)", blocks)
