"""Invented example documents for the demo workspaces, in the formats departments really send: PDF, Word, Excel,
CSV, images and logs. Everything is made up and says so. Built with the standard library only, when a demo starts.
"""
import io
import zipfile
from datetime import date, timedelta

ORG = "Department of Example Services"
STAMP = "Made-up demonstration document. Nothing in it is real."


def day(offset):
    return (date.today() + timedelta(days=offset)).strftime("%d %B %Y").lstrip("0")


def iso(offset):
    return (date.today() + timedelta(days=offset)).isoformat()


# ------------------------------------------------------------------ PDF

def _wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + ([line] if line else [])


def pdf(title, blocks):
    """blocks: ("h", text), ("p", text) or ("li", text). A4, Helvetica, wrapped onto as many pages as needed."""
    esc = lambda t: t.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    pages, ops, y = [], [], 770

    def emit(font, size, x, text, gap):
        nonlocal y, ops
        if y < 70:
            pages.append(ops)
            ops, y = [], 790
        ops.append(f"BT /{font} {size} Tf {x} {y} Td ({esc(text)}) Tj ET")
        y -= gap

    emit("F2", 9, 56, ORG.upper(), 30)
    emit("F2", 20, 56, title, 30)
    for kind, text in blocks:
        if kind == "h":
            y -= 6
            emit("F2", 12.5, 56, text, 18)
        else:
            lines = _wrap(text, 92 if kind == "p" else 88)
            for n, line in enumerate(lines):
                emit("F1", 10.5, 56 if kind == "p" else 70, ("- " if kind == "li" and n == 0 else "  " if kind == "li" else "") + line, 14.5)
            y -= 5
    pages.append(ops)
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for number, page_ops in enumerate(pages, 1):
        footer = [f"BT /F1 8 Tf 56 36 Td ({esc(STAMP)}) Tj ET", f"BT /F1 8 Tf 500 36 Td (Page {number} of {len(pages)}) Tj ET"]
        stream = "\n".join(page_ops + footer).encode("latin-1")
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {len(objects)} 0 R "
                       "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + (obj if isinstance(obj, bytes) else obj.encode()) + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objects) + 1} /Root 1 0 R /Info << /Title ({esc(title)}) /Producer (Assure18 demo) >> >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# ------------------------------------------------------------------ Office files

def _x(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _zip(parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in parts.items():
            z.writestr(name, content)
    return out.getvalue()


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def docx(title, blocks):
    """blocks: ("h", text), ("p", text), ("li", text) or ("table", [header, *rows])."""
    def para(text, style=None, bold=False):
        props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        run = f'<w:r>{"<w:rPr><w:b/></w:rPr>" if bold else ""}<w:t xml:space="preserve">{_x(text)}</w:t></w:r>'
        return f"<w:p>{props}{run}</w:p>"
    body = [para(ORG.upper(), "Subtitle"), para(title, "Title")]
    for kind, value in blocks:
        if kind == "table":
            rows = "".join("<w:tr>" + "".join(f"<w:tc>{para(c, bold=(r == 0))}</w:tc>" for c in row) + "</w:tr>" for r, row in enumerate(value))
            borders = "".join(f'<w:{s} w:val="single" w:sz="4" w:color="BFC6D1"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{borders}</w:tblBorders></w:tblPr>{rows}</w:tbl>')
            body.append(para(""))
        else:
            body.append(para(value, {"h": "Heading1", "li": "ListBullet"}.get(kind)))
    body.append(para(STAMP, "Subtitle"))
    styles = (f'<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/><w:sz w:val="40"/><w:color w:val="0F2540"/></w:rPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:rPr><w:sz w:val="16"/><w:color w:val="666666"/></w:rPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:spacing w:before="240" w:after="80"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/><w:color w:val="1F3A5F"/></w:rPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="ListBullet"><w:name w:val="List Bullet"/><w:pPr><w:ind w:left="360"/></w:pPr></w:style></w:styles>')
    return _zip({
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                               '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
        "_rels/.rels": f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/styles" Target="styles.xml"/></Relationships>',
        "word/styles.xml": '<?xml version="1.0" encoding="UTF-8"?>' + styles,
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document {W}><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                             '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="709" w:footer="709" w:gutter="0"/></w:sectPr></w:body></w:document>',
    })


def xlsx(sheets):
    """sheets: {name: [header, *rows]}. Numbers stay numbers; the header row is bold."""
    S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    col = lambda i: (col(i // 26 - 1) if i >= 26 else "") + chr(65 + i % 26)
    parts = {}
    for n, (name, rows) in enumerate(sheets.items(), 1):
        xml_rows = []
        for r, row in enumerate(rows, 1):
            cells = []
            for c, value in enumerate(row):
                ref, style = f"{col(c)}{r}", ' s="1"' if r == 1 else ""
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    cells.append(f'<c r="{ref}"{style}><v>{value}</v></c>')
                else:
                    cells.append(f'<c r="{ref}"{style} t="inlineStr"><is><t>{_x(value)}</t></is></c>')
            xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
        widths = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{min(60, max(10, max(len(str(row[i])) for row in rows if i < len(row)) + 2))}" customWidth="1"/>'
                         for i in range(len(rows[0])))
        parts[f"xl/worksheets/sheet{n}.xml"] = (f'<?xml version="1.0" encoding="UTF-8"?><worksheet {S}><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews>'
                                                f'<cols>{widths}</cols><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
    names = list(sheets)
    parts["xl/workbook.xml"] = (f'<?xml version="1.0" encoding="UTF-8"?><workbook {S} xmlns:r="{REL}"><sheets>'
                                + "".join(f'<sheet name="{_x(nm)}" sheetId="{i}" r:id="rId{i}"/>' for i, nm in enumerate(names, 1)) + "</sheets></workbook>")
    parts["xl/_rels/workbook.xml.rels"] = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                           + "".join(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(names) + 1))
                                           + f'<Relationship Id="rId{len(names) + 1}" Type="{REL}/styles" Target="styles.xml"/></Relationships>')
    parts["xl/styles.xml"] = (f'<?xml version="1.0" encoding="UTF-8"?><styleSheet {S}><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                              '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders>'
                              '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>')
    parts["_rels/.rels"] = f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    parts["[Content_Types].xml"] = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                                    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                                    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                                    + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                                              for i in range(1, len(names) + 1)) + "</Types>")
    return _zip(parts)


def csv_bytes(rows):
    quote = lambda v: f'"{v}"' if any(ch in str(v) for ch in ',"\n') else str(v)
    return ("\r\n".join(",".join(quote(v) for v in row) for row in rows) + "\r\n").encode("utf-8")


# ------------------------------------------------------------------ a dashboard picture

def dashboard_svg(title, bars):
    """A simple dashboard image: bars of (label, percent, target)."""
    height = 136 + 56 * len(bars)
    rows = []
    for n, (label, value, target) in enumerate(bars):
        y = 116 + n * 56
        colour = "#1f7a4d" if value >= target else "#b26b00"
        rows.append(f'<text x="32" y="{y}" font-size="15" fill="#17202c">{_x(label)}</text>'
                    f'<rect x="32" y="{y + 10}" width="560" height="16" rx="8" fill="#e6eaf0"/>'
                    f'<rect x="32" y="{y + 10}" width="{560 * value / 100:.0f}" height="16" rx="8" fill="{colour}"/>'
                    f'<line x1="{32 + 560 * target / 100:.0f}" x2="{32 + 560 * target / 100:.0f}" y1="{y + 4}" y2="{y + 32}" stroke="#0f2540" stroke-width="2"/>'
                    f'<text x="612" y="{y + 23}" font-size="15" font-weight="700" fill="{colour}">{value}%</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="{height}" viewBox="0 0 700 {height}" font-family="Segoe UI, Helvetica, Arial, sans-serif">'
            f'<rect width="700" height="{height}" fill="#fff"/><rect width="700" height="56" fill="#1f3a5f"/>'
            f'<text x="32" y="35" font-size="19" font-weight="700" fill="#fff">{_x(title)}</text>'
            f'<text x="32" y="80" font-size="12.5" fill="#5b6676">Snapshot {day(-3)}. Line marks the target. {STAMP}</text>{"".join(rows)}</svg>').encode()


# ------------------------------------------------------------------ the documents

def documents():
    """Example submissions for particular evidence items: id -> (file name, bytes, evidence type)."""
    return {
        "policy": ("Information Security Policy v4.2.pdf", pdf("Information Security Policy", [
            ("p", f"Version 4.2. Approved by the Director-General on {day(-120)}. Next review due {day(245)}."),
            ("h", "1. Purpose"),
            ("p", "This policy sets the department's commitment to protecting the confidentiality, integrity and availability of the information it holds, "
                  "and to operating an information security management system (ISMS) aligned with ISO/IEC 27001 and the Queensland Government Information Security Policy (IS18)."),
            ("h", "2. Scope"),
            ("p", "All staff, contractors and suppliers who use the department's information or systems, at every location and on every device."),
            ("h", "3. Policy statements"),
            ("li", "Information is classified under the Queensland Government Information Security Classification Framework and handled to match."),
            ("li", "Access is granted on least privilege and reviewed every quarter by system owners."),
            ("li", "Multi-factor authentication is required for remote access, privileged accounts and internet-facing services."),
            ("li", "Security risks are assessed and treated in line with the risk management framework, and reported to the ISMS committee."),
            ("li", "Incidents are reported immediately to the Cyber Security team and managed under the incident response plan."),
            ("li", "Suppliers handling departmental information are assessed before engagement and at least every year."),
            ("h", "4. Roles"),
            ("p", "The Director-General is accountable for information security. The Chief Information Security Officer leads the ISMS. "
                  "Business area managers own the risks and controls in their areas. Every person is responsible for following this policy."),
            ("h", "5. Review"),
            ("p", "This policy is reviewed every year, and after any significant change or incident, by the ISMS committee."),
        ]), "4"),
        "soa": ("Statement of Applicability 2026.xlsx", xlsx({"Statement of Applicability": [
            ["Control", "Title", "Applicable", "Implemented", "Justification", "Owner"],
            ["A.5.1", "Policies for information security", "Yes", "Yes", "Required by IS18 and the ISMS", "CISO"],
            ["A.5.9", "Inventory of information and other associated assets", "Yes", "Partly", "Asset register being consolidated", "ICT Operations"],
            ["A.5.15", "Access control", "Yes", "Yes", "Core control for all systems", "Identity and access"],
            ["A.5.17", "Authentication information", "Yes", "Yes", "Password and MFA standards in force", "Identity and access"],
            ["A.5.19", "Information security in supplier relationships", "Yes", "Yes", "Many services are outsourced", "Procurement"],
            ["A.5.23", "Information security for use of cloud services", "Yes", "Partly", "Cloud register in progress", "ICT Operations"],
            ["A.5.24", "Incident management planning and preparation", "Yes", "Yes", "Incident response plan approved", "Cyber security"],
            ["A.6.3", "Information security awareness, education and training", "Yes", "Yes", "Annual training for all staff", "People and culture"],
            ["A.7.4", "Physical security monitoring", "Yes", "Yes", "Building access logs and CCTV", "Facilities"],
            ["A.8.5", "Secure authentication", "Yes", "Yes", "MFA for remote and privileged access", "Identity and access"],
            ["A.8.8", "Management of technical vulnerabilities", "Yes", "Partly", "Finding 2025-01 open", "ICT Operations"],
            ["A.8.13", "Information backup", "Yes", "Yes", "Daily backups, quarterly restore tests", "ICT Operations"],
            ["A.8.15", "Logging", "Yes", "Yes", "Central log platform", "Cyber security"],
            ["A.8.24", "Use of cryptography", "Yes", "Yes", "Encryption standard approved", "Cyber security"],
            ["A.7.12", "Cabling security", "No", "n/a", "All cabling is managed by the building owner under the lease", "Facilities"],
        ]}), "4"),
        "riskreg": ("Information security risk register.xlsx", xlsx({"Risks": [
            ["ID", "Risk", "Likelihood", "Consequence", "Rating", "Treatment", "Owner", "Next review"],
            ["R-01", "Ransomware disrupts client services", "Possible", "Major", "High", "Application control, offline backups, incident exercises", "CISO", iso(40)],
            ["R-02", "Privileged account misuse", "Unlikely", "Major", "Medium", "Quarterly access reviews, privileged access workstation", "Identity and access", iso(40)],
            ["R-03", "Supplier data breach", "Possible", "Moderate", "Medium", "Supplier assessments, contract clauses", "Procurement", iso(70)],
            ["R-04", "Unpatched internet-facing service exploited", "Likely", "Major", "High", "Patch within 48 hours, vulnerability scanning", "ICT Operations", iso(14)],
            ["R-05", "Phishing leads to account compromise", "Likely", "Moderate", "High", "MFA, awareness training, email filtering", "Cyber security", iso(40)],
            ["R-06", "Loss of records through poor disposal", "Rare", "Moderate", "Low", "Disposal authority and secure bins", "Information management", iso(100)],
        ], "Rating matrix": [
            ["Likelihood", "Minor", "Moderate", "Major"],
            ["Rare", "Low", "Low", "Medium"], ["Unlikely", "Low", "Medium", "Medium"], ["Possible", "Medium", "Medium", "High"], ["Likely", "Medium", "High", "High"],
        ]}), "4"),
        "minutes": ("ISMS committee minutes.docx", docx("ISMS Committee: minutes", [
            ("p", f"Meeting held {day(-35)}, 10:00 to 11:30, Level 5 boardroom."),
            ("table", [["Attendee", "Role"], ["Priya Shah", "Chair, Director Governance"], ["Jordan Lee", "Chief Information Security Officer"],
                       ["Morgan Hart", "Manager, ICT Operations"], ["Chris Wong", "Manager, Identity and Access"], ["Tom Nguyen", "Principal Risk Adviser"]]),
            ("h", "1. Risk register"),
            ("p", "The committee reviewed the six information security risks. R-04 (unpatched internet-facing services) remains high while finding 2025-01 is open."),
            ("h", "2. Essential Eight"),
            ("p", "Maturity level 2 is met for six of eight strategies. Application control and restricting administrative privileges remain at level 1."),
            ("h", "3. Decisions"),
            ("li", "Endorsed the uplift plan for application control, with funding sought in the next budget round."),
            ("li", "Agreed quarterly access review completion will be reported at each meeting."),
            ("h", "4. Actions"),
            ("table", [["Action", "Owner", "Due"], ["Report access review completion", "Chris Wong", day(20)],
                       ["Close finding 2025-01 with evidence of patch timeliness", "Morgan Hart", day(21)], ["Update supplier assessment schedule", "Lee Martin", day(45)]]),
        ]), "4"),
        "accessreview": ("Access review Q1-Q2 finance system.csv", csv_bytes([
            ["System", "Account", "Role", "Reviewer", "Decision", "Reviewed on"],
            ["Finance system", "a.reid", "Accounts payable officer", "Lee Martin", "Keep", iso(-150)],
            ["Finance system", "d.brooks", "Read only", "Lee Martin", "Remove (changed role)", iso(-150)],
            ["Finance system", "svc-finance-int", "Service account", "Morgan Hart", "Keep (documented)", iso(-150)],
            ["Finance system", "p.kelly", "Approver", "Lee Martin", "Keep", iso(-60)],
            ["Finance system", "admin.mhart", "Administrator", "Chris Wong", "Keep (privileged, justified)", iso(-60)],
            ["Finance system", "contractor.jl", "Accounts payable officer", "Lee Martin", "Remove (contract ended)", iso(-60)],
        ]), "2"),
        "patching": ("Patch compliance dashboard.svg", dashboard_svg("Patch compliance, all managed devices", [
            ("Internet-facing services patched within 48 hours", 96, 95), ("Workstations, critical patches within 2 weeks", 98, 95),
            ("Servers, critical patches within 2 weeks", 91, 95), ("Office and browsers up to date", 97, 95), ("Unsupported operating systems removed", 100, 100),
        ]), "2"),
        "mfa": ("Conditional access policy export.pdf", pdf("Conditional access policy export", [
            ("p", f"Exported from the identity platform on {day(-10)} by Chris Wong, Manager, Identity and Access."),
            ("h", "Policy: Require MFA for all users"),
            ("li", "Applies to: all users, excluding two break-glass accounts monitored by alert."),
            ("li", "Cloud apps: all. Conditions: any location, any device."),
            ("li", "Grant: require phishing-resistant multi-factor authentication."),
            ("h", "Policy: Block legacy authentication"),
            ("li", "Applies to: all users. Client apps: other clients and Exchange ActiveSync. Grant: block."),
            ("h", "Policy: Privileged roles"),
            ("li", "Applies to: 14 directory roles. Grant: phishing-resistant MFA and a compliant privileged access workstation."),
            ("li", "Sign-in frequency: every 4 hours."),
        ]), "2"),
        "backup": ("Backup job log.txt", "\n".join(
            [f"{iso(-n)} 01:{10 + n % 40:02d}:04  JOB nightly-servers  STATUS Success  SIZE {812 + n * 3} GB  DURATION 2h{14 + n % 30:02d}m" for n in range(14, 0, -1)]
            + [f"{iso(-30)} 09:00:00  RESTORE TEST finance-db to isolated host  STATUS Success  VERIFIED BY Morgan Hart",
               f"{iso(-30)} 09:52:10  RESTORE TEST file-share sample of 500 files  STATUS Success  CHECKSUMS MATCH 500/500", "", STAMP]).encode(), "1"),
        "incidentplan": ("Cyber incident response plan v3.docx", docx("Cyber incident response plan", [
            ("p", f"Version 3.0, approved by the CISO on {day(-210)}. Exercised {day(-90)}."),
            ("h", "1. When to use this plan"),
            ("p", "Use this plan for any suspected or confirmed event that affects the confidentiality, integrity or availability of departmental information or systems."),
            ("h", "2. Response stages"),
            ("li", "Detect and report: anyone who suspects an incident calls the Service Desk straight away."),
            ("li", "Assess: the Cyber Security team rates severity within 30 minutes using the severity matrix."),
            ("li", "Contain, eradicate and recover, keeping evidence intact."),
            ("li", "Report externally where required, including to the Queensland Government Cyber Security Unit."),
            ("li", "Review lessons learned within 10 business days."),
            ("h", "3. Contacts"),
            ("table", [["Role", "Name", "Phone"], ["Incident manager", "Jordan Lee", "07 0000 0001"], ["ICT Operations", "Morgan Hart", "07 0000 0002"],
                       ["Communications", "Dana Brooks", "07 0000 0003"], ["Executive sponsor", "Priya Shah", "07 0000 0004"]]),
        ]), "4"),
        "training": ("Security awareness completion.csv", csv_bytes([
            ["Business area", "Staff", "Completed", "Completion rate"],
            ["Governance", 42, 41, "98%"], ["ICT operations", 118, 109, "92%"], ["Client services", 640, 503, "79%"], ["People and culture", 35, 35, "100%"],
            ["Procurement", 28, 24, "86%"], ["Facilities", 19, 13, "68%"], ["Total", 882, 725, "82%"],
        ]), "2"),
        "suppliers": ("Supplier security assessments.xlsx", xlsx({"Suppliers": [
            ["Supplier", "Service", "Information held", "Last assessed", "Result", "Next assessment"],
            ["Example Cloud Pty Ltd", "Email and collaboration", "OFFICIAL, SENSITIVE", iso(-200), "Satisfactory", iso(165)],
            ["Example Payroll Services", "Payroll processing", "SENSITIVE (personal)", iso(-90), "Satisfactory with actions", iso(275)],
            ["Example Records Storage", "Offsite archive boxes", "OFFICIAL", iso(-420), "Overdue for review", iso(-55)],
            ["Example Network Co", "Managed network", "OFFICIAL", iso(-30), "Satisfactory", iso(335)],
        ]}), "4"),
        "mgmtreview": ("Management review record.docx", docx("ISMS management review", [
            ("p", f"Held {day(-60)} with the executive leadership team."),
            ("h", "Inputs considered"),
            ("li", "Status of actions from the previous review, and of last year's audit findings."),
            ("li", "Changes in risks, including the move of client services to a new platform."),
            ("li", "Performance: 82% awareness completion, 96% patch timeliness, two notifiable incidents."),
            ("h", "Outputs and decisions"),
            ("li", "Awareness target of 95% retained, with reporting by business area."),
            ("li", "Funding for application control uplift endorsed."),
            ("li", "Opportunities for improvement recorded and assigned (see table)."),
            ("table", [["Opportunity", "Owner"], ["Share threat intelligence with system owners monthly", "Jordan Lee"], ["Add climate impacts to risk criteria", "Tom Nguyen"]]),
        ]), "4"),
    }


def generic(item):
    """A short example document for any other evidence item."""
    return pdf(item["title"], [
        ("p", f"Example evidence supplied by {item.get('area') or 'the business area'} for the IS18 audit."),
        ("h", "What this document shows"),
        ("p", item.get("good") or "The control is in place and operating."),
        ("h", "Record"),
        ("li", f"Prepared {day(-45)}, approved {day(-40)}."),
        ("li", "Classification: OFFICIAL."),
    ])
