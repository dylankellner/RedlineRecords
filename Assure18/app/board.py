"""The board report: a polished PDF for an executive board or audit and risk committee.

The browser works out the figures (the same ones the executive briefing shows) and sends them here as a small JSON
model; this file only lays them out. Every value is treated as untrusted: strings are capped, numbers are checked,
and missing parts are simply left out of the report.
"""
from datetime import date

from pdfkit import A4, Document, data_url_bytes, width, wrap

NAVY, NAVY2 = "#0F2540", "#16335A"
INK, INK2, MUTED, FAINT = "#18212D", "#3A4656", "#6B7686", "#9AA3B2"
LINE, SOFT, PAPER = "#E2E7EE", "#F4F6FA", "#FFFFFF"
BLUE, TEAL, SKY = "#2563C9", "#14897B", "#7FD1C4"
TONES = {"green": ("#1E8E4E", "#E7F5EC"), "amber": ("#B7791F", "#FDF4DF"), "red": ("#C2362B", "#FBE9E7"), "blue": (BLUE, "#E9F0FC"),
         "grey": (MUTED, SOFT)}
MARK = {"OFFICIAL": "#3A4656", "SENSITIVE": "#B7791F", "PROTECTED": "#C2362B"}
W, H = A4
M = 50                      # page margin
CW = W - 2 * M              # content width


# ------------------------------------------------------------------ the model, checked

def clean(value, depth=0):
    if depth > 6:
        return None
    if isinstance(value, str):
        return value.replace("\r", "")[:700]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return value if abs(value) < 1e9 else 0
    if isinstance(value, list):
        return [clean(v, depth + 1) for v in value[:80]]
    if isinstance(value, dict):
        return {str(k)[:60]: clean(v, depth + 1) for k, v in list(value.items())[:80]}
    return None


def num(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def s(value, default=""):
    return value if isinstance(value, str) else default


def items(value):
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def au_date(iso):
    try:
        d = date.fromisoformat(s(iso)[:10])
    except ValueError:
        return s(iso)
    return f"{d.day} {d:%B %Y}"


# ------------------------------------------------------------------ building blocks

class Report:
    def __init__(self, model, logo):
        self.m = model
        self.org = s(model.get("org"), "Organisation name not set")
        self.mark = s(model.get("classification"), "OFFICIAL") if s(model.get("classification")) in MARK else "OFFICIAL"
        self.year = s(model.get("yearLabel"))
        self.doc = Document(title=f"Information security assurance: board report, {self.org}", author=self.org,
                            subject="IS18 information security audit readiness")
        self.logo = self.doc.add_image(logo) if logo else None
        self.pages = []

    # page furniture
    def marking(self, p, y, on_dark=False):
        label = self.mark
        w = width(label, 7.5, "B") + 1.6 * (len(label) - 1) + 20
        colour = MARK[self.mark]
        p.rect(W / 2 - w / 2, y - 10, w, 15, fill=PAPER if on_dark else None, stroke=None if on_dark else colour, lw=0.8, r=7.5)
        p.text(W / 2, y + 0.6, label, 7.5, "B", colour, "center", spacing=1.6)

    def new_page(self, title, kicker):
        p = self.doc.page()
        self.pages.append(p)
        self.marking(p, 26)
        p.text(M, 58, "BOARD REPORT", 7.5, "B", TEAL, spacing=1.4)
        p.text(M + width("BOARD REPORT", 7.5, "B") + 1.4 * 11 + 8, 58, self.org.upper()[:70], 7.5, "B", FAINT, spacing=1.0)
        if self.year:
            p.text(W - M, 58, self.year, 7.5, "B", FAINT, "right", spacing=1.0)
        p.line(M, 66, W - M, 66, LINE, 0.8)
        p.text(M, 104, kicker.upper(), 8, "B", BLUE, spacing=1.5)
        p.text(M, 132, title, 24, "B", INK)
        return p, 160

    def footers(self):
        total = len(self.pages)
        for n, p in enumerate(self.pages, 1):
            if n == 1:
                continue
            p.line(M, H - 46, W - M, H - 46, LINE, 0.6)
            p.text(M, H - 32, f"{self.org}  ·  Information security assurance", 7.5, "R", MUTED)
            p.text(W - M, H - 32, f"Page {n} of {total}", 7.5, "R", MUTED, "right")
            self.marking(p, H - 14)

    @staticmethod
    def chip(p, x, y, text, tone, size=8):
        """A small rounded label. Returns its width."""
        fg, bg = TONES.get(tone, TONES["grey"])
        w = width(text, size, "B") + 14
        p.rect(x, y - size - 3.5, w, size + 8, fill=bg, r=(size + 8) / 2)
        p.text(x + 7, y, text, size, "B", fg)
        return w

    @staticmethod
    def arrow(p, x, y, up, colour, size=6):
        if up:
            p.polygon([(x, y), (x + size, y), (x + size / 2, y - size * 0.9)], colour)
        else:
            p.polygon([(x, y - size * 0.9), (x + size, y - size * 0.9), (x + size / 2, y)], colour)

    def delta(self, p, x, y, d, size=8):
        """A change against last year: arrow and text, green when better, red when worse, grey when level."""
        if not isinstance(d, dict) or not s(d.get("text")):
            return 0
        good = d.get("good")
        tone = "green" if good is True else "red" if good is False else "grey"
        fg, bg = TONES[tone]
        label = s(d["text"])
        direction = s(d.get("dir"))
        w = width(label, size, "B") + (26 if direction in ("up", "down") else 14)
        p.rect(x, y - size - 3.5, w, size + 8, fill=bg, r=(size + 8) / 2)
        tx = x + 7
        if direction in ("up", "down"):
            self.arrow(p, x + 7, y - 0.6, direction == "up", fg, 5.5)
            tx += 10
        p.text(tx, y, label, size, "B", fg)
        return w

    @staticmethod
    def bar(p, x, y, w, value, tone=None, h=6, track=SOFT):
        value = max(0, min(100, num(value)))
        tone = tone or ("green" if value >= 85 else "amber" if value >= 50 else "red")
        p.rect(x, y, w, h, fill=track, r=h / 2)
        if value:
            p.rect(x, y, max(h, w * value / 100), h, fill=TONES[tone][0], r=h / 2)

    @staticmethod
    def section(p, y, title, note=""):
        p.text(M, y, title, 13, "B", INK)
        if note:
            p.text(W - M, y, note, 8, "R", MUTED, "right")
        p.line(M, y + 8, W - M, y + 8, LINE, 0.8)
        return y + 28

    def gauge(self, p, cx, cy, r, value, tone, label="readiness", lw=11):
        value = max(0, min(100, num(value)))
        p.arc(cx, cy, r, -135, 135, "#E6EAF0", lw, cap=1)
        if value:
            p.arc(cx, cy, r, -135, -135 + 270 * value / 100, TONES[tone][0], lw, cap=1)
        p.text(cx, cy + 6, f"{round(value)}", 30, "B", INK, "center")
        p.text(cx + width(f"{round(value)}", 30, "B") / 2 + 1, cy - 7, "%", 11, "B", MUTED)
        p.text(cx, cy + 22, label.upper(), 6.5, "B", MUTED, "center", spacing=1.2)

    # ------------------------------------------------------------------ pages

    def cover(self):
        p = self.doc.page()
        self.pages.append(p)
        band = 560
        p.rect(0, 0, W, band, fill=NAVY)
        # Quiet geometry: concentric rings and a fine grid, top right.
        p.clip(0, 0, W, band - 6)
        for n, r in enumerate((60, 100, 140, 180, 220)):
            p.circle(W + 10, 70, r, stroke=SKY if n % 2 else "#4C7BD9", lw=0.8, alpha=0.16)
        p.arc(W + 10, 70, 200, 205, 265, SKY, 3, cap=1, alpha=0.6)
        p.arc(W + 10, 70, 120, 185, 240, "#4C7BD9", 3, cap=1, alpha=0.7)
        for n, r in enumerate((40, 80, 120)):
            p.circle(W - 60, band + 10, r, stroke=SKY, lw=0.8, alpha=0.10)
        p.restore()
        p.rect(0, band - 6, W, 6, fill=TEAL)
        p.rect(0, band - 6, W * 0.36, 6, fill=BLUE)
        self.marking(p, 26, on_dark=True)

        # Logo, on a white tile so any logo reads well against the dark cover.
        top = 70
        if self.logo:
            name, iw, ih = self.logo
            box_h = 54
            scale = min((box_h - 16) / ih, 170 / iw)
            tw, th = iw * scale, ih * scale
            p.rect(M, top, tw + 24, box_h, fill=PAPER, r=8)
            p.image(name, M + 12, top + (box_h - th) / 2, tw, th)
        else:
            p.text(M, top + 30, self.org.upper()[:60], 9, "B", "#B9C7DA", spacing=1.6)

        p.text(M, 250, "BOARD REPORT", 10, "B", SKY, spacing=2.4)
        p.text(M, 300, "Information security", 38, "B", PAPER)
        p.text(M, 344, "assurance", 38, "B", PAPER)
        y = p.para(M, 382, 380, "Readiness for this year's IS18 information security audit, and how it compares with last year.",
                   13, 19, "R", "#B9C7DA")
        p.line(M, y + 18, M + 40, y + 18, SKY, 2)
        p.text(M, y + 50, self.org, 15, "B", PAPER)
        meta = "  ·  ".join(x for x in (self.year and f"{self.year} audit year", s(self.m.get("auditType"))) if x)
        if meta:
            p.text(M, y + 70, meta, 10, "R", "#B9C7DA")

        # Headline figures on the white part of the cover.
        status = self.m.get("status") if isinstance(self.m.get("status"), dict) else {}
        tone = s(status.get("tone"), "grey") if s(status.get("tone")) in TONES else "grey"
        y0 = band + 40
        p.text(M, y0, "AT A GLANCE", 8, "B", BLUE, spacing=1.5)
        cards = [("Overall position", s(status.get("label"), "Not assessed"), None, tone)]
        for k in items(self.m.get("kpis"))[:3]:
            cards.append((s(k.get("label")), s(k.get("value")), k.get("delta"), None))
        cw = (CW - 3 * 12) / 4
        for i, (label, value, d, t) in enumerate(cards):
            x = M + i * (cw + 12)
            p.rect(x, y0 + 14, cw, 92, fill=TONES[t][1] if t else SOFT, r=10)
            p.para(x + 14, y0 + 34, cw - 24, label, 8, 10.5, "B", MUTED, max_lines=2)
            size = 20 if width(value, 20, "B") <= cw - 28 else 15
            p.text(x + 14, y0 + 74, value, size, "B", TONES[t][0] if t else INK)
            self.delta(p, x + 14, y0 + 95, d, 7)

        facts = [("Prepared for", s(self.m.get("audience"), "The board, and the audit and risk committee")),
                 ("Prepared by", s(self.m.get("preparedBy"), "Information security team")),
                 ("Date", au_date(self.m.get("preparedOn")) or au_date(date.today().isoformat())),
                 ("Fieldwork", au_date(self.m.get("auditDate")) if self.m.get("auditDate") else "Not scheduled")]
        fy = y0 + 140
        fw = CW / 4
        for i, (k, v) in enumerate(facts):
            p.text(M + i * fw, fy, k.upper(), 6.5, "B", FAINT, spacing=1.2)
            p.para(M + i * fw, fy + 15, fw - 14, v, 9, 12, "B", INK2, max_lines=2)
        p.text(M, H - 34, "Prepared with Assure18 from the organisation's own audit preparation records.", 7.5, "R", FAINT)
        self.marking(p, H - 14)

    def summary(self):
        p, y = self.new_page("Overall position", "Summary")
        status = self.m.get("status") if isinstance(self.m.get("status"), dict) else {}
        tone = s(status.get("tone"), "grey") if s(status.get("tone")) in TONES else "grey"
        fg, bg = TONES[tone]
        reasons = [s(r) for r in status.get("reasons", []) if s(r)][:5] if isinstance(status.get("reasons"), list) else []
        text_w = CW - 190
        lead_lines = wrap(s(status.get("summary")), 11.5, text_w, "R")
        reason_h = sum(len(wrap(r, 9, text_w - 14)) * 12.5 + 3 for r in reasons)
        box_h = max(150, 78 + len(lead_lines) * 16 + (20 + reason_h if reasons else 0) + 22)
        p.rect(M, y, CW, box_h, fill=bg, r=12)
        self.gauge(p, M + 88, y + box_h / 2 + 2, 52, num(self.m.get("acceptedPct")), tone, label="accepted")
        tx = M + 175
        p.text(tx, y + 30, "OVERALL POSITION", 7.5, "B", fg, spacing=1.4)
        p.text(tx, y + 56, s(status.get("label"), "Not assessed"), 22, "B", fg)
        ty = p.para(tx, y + 78, text_w, s(status.get("summary")), 11.5, 16, "R", INK)
        if reasons:
            p.text(tx, ty + 6, "WHY", 6.5, "B", MUTED, spacing=1.2)
            ty += 20
            for r in reasons:
                p.circle(tx + 3, ty - 3, 1.8, fill=fg)
                ty = p.para(tx + 12, ty, text_w - 14, r[0].upper() + r[1:], 9, 12.5, "R", INK2) + 3
        y += box_h + 20

        kpis = items(self.m.get("kpis"))[:4]
        if kpis:
            cw = (CW - (len(kpis) - 1) * 12) / len(kpis)
            for i, k in enumerate(kpis):
                x = M + i * (cw + 12)
                p.rect(x, y, cw, 116, stroke=LINE, lw=0.8, r=10)
                p.para(x + 14, y + 22, cw - 26, s(k.get("label")).upper(), 6.8, 9, "B", MUTED, max_lines=2)
                value = s(k.get("value"))
                p.text(x + 14, y + 60, value, 24 if width(value, 24, "B") < cw - 28 else 17, "B", INK)
                p.para(x + 14, y + 76, cw - 26, s(k.get("detail")), 7.8, 10, "R", MUTED, max_lines=2)
                self.delta(p, x + 14, y + 107, k.get("delta"), 7)
            y += 150

        col = (CW - 24) / 2
        p.text(M, y, "Key messages", 13, "B", INK)
        p.text(M + col + 24, y, "Decisions and support sought", 13, "B", INK)
        p.line(M, y + 8, M + col, y + 8, LINE, 0.8)
        p.line(M + col + 24, y + 8, W - M, y + 8, LINE, 0.8)
        ly = ry = y + 30
        for n, msg in enumerate(items(self.m.get("messages"))[:5], 1):
            p.rect(M, ly - 10, 18, 18, fill="#E9F0FC", r=5)
            p.text(M + 9, ly + 3, str(n), 8.5, "B", BLUE, "center")
            ly = p.para(M + 28, ly + 2, col - 30, s(msg.get("title")), 9.5, 12.6, "B", INK, max_lines=2)
            ly = p.para(M + 28, ly + 1.4, col - 30, s(msg.get("text")), 9, 12.6, "R", INK2) + 10
        asks = items(self.m.get("asks"))[:5]
        if not asks:
            p.para(M + col + 24, ry + 2, col, "Nothing needs a decision at this stage. Preparation is on track.", 9.5, 13.5, "R", INK2)
        for a in asks:
            x = M + col + 24
            p.rect(x, ry - 10, 18, 18, fill=TONES["amber"][1], r=5)
            p.polygon([(x + 6, ry - 3), (x + 13, ry + 1), (x + 6, ry + 5)], TONES["amber"][0])
            ry = p.para(x + 28, ry + 2, col - 30, s(a.get("title")), 9.5, 12.6, "B", INK, max_lines=2)
            ry = p.para(x + 28, ry + 1.4, col - 30, s(a.get("text")), 9, 12.6, "R", INK2) + 10

    def comparison(self):
        p, y = self.new_page("Compared with last year", "Year on year")
        comp = self.m.get("comparison") if isinstance(self.m.get("comparison"), dict) else {}
        rows = items(comp.get("rows"))[:12]
        last, now = s(comp.get("lastLabel"), "Last year"), s(comp.get("nowLabel"), "This year")
        if s(comp.get("note")):
            y = p.para(M, y, CW, s(comp.get("note")), 9.5, 13.5, "R", INK2) + 10
        if rows:
            cols = [M, M + 250, M + 335, M + 420]
            p.rect(M, y, CW, 26, fill=SOFT, r=6)
            for x, label, align in ((cols[0] + 12, "Measure", "left"), (cols[1] + 60, last, "right"), (cols[2] + 60, now, "right"),
                                    (cols[3] + 12, "Change", "left")):
                p.text(x, y + 17, label.upper(), 7, "B", MUTED, align, spacing=1.0)
            y += 26
            for r in rows:
                lines = wrap(s(r.get("metric")), 9.5, 230, "B")
                rh = max(30, 14 + len(lines) * 12)
                p.para(cols[0] + 12, y + 19, 230, s(r.get("metric")), 9.5, 12, "B", INK)
                if s(r.get("hint")):
                    pass
                p.text(cols[1] + 60, y + 19, s(r.get("last"), "–"), 10, "R", MUTED, "right")
                p.text(cols[2] + 60, y + 19, s(r.get("now"), "–"), 10.5, "B", INK, "right")
                self.delta(p, cols[3] + 12, y + 19, r.get("change"), 7.5)
                y += rh
                p.line(M, y, W - M, y, LINE, 0.6)
            y += 26
        else:
            p.rect(M, y, CW, 70, fill=SOFT, r=10)
            p.text(M + 18, y + 28, "No figures from last year yet", 11, "B", INK)
            p.para(M + 18, y + 46, CW - 36, "Enter last year's results in Settings, or save this year's at the end of the audit, and next "
                   "year's report will compare against them.", 9, 12.5, "R", INK2)
            y += 96

        e8 = self.m.get("e8") if isinstance(self.m.get("e8"), dict) else {}
        strategies = items(e8.get("strategies"))[:8]
        if strategies:
            target = int(num(e8.get("target")))
            has_last = any(isinstance(x.get("last"), (int, float)) for x in strategies)
            y = self.section(p, y, "Essential Eight maturity", "Level achieved for each strategy")
            name_w, x0 = 170, M + 180
            span = W - M - 70 - x0
            step = span / 3
            for L in range(4):
                gx = x0 + L * step
                p.text(gx, y - 4, f"ML{L}", 7, "B", MUTED, "center")
            top = y + 4
            if target:
                tx = x0 + target * step
                p.line(tx, top - 2, tx, top + len(strategies) * 26 + 2, BLUE, 1, dash=[3, 2.5])
                p.text(tx, top + len(strategies) * 26 + 13, f"Target ML{target}", 7, "B", BLUE, "center")
            for i, st in enumerate(strategies):
                ry = top + i * 26 + 13
                if i % 2 == 0:
                    p.rect(M, ry - 13, CW, 26, fill="#F8FAFC", r=4)
                p.para(M + 10, ry + 3, name_w, s(st.get("name")), 9, 11, "R", INK, max_lines=1)
                p.line(x0, ry, x0 + span, ry, "#D5DCE6", 1.2, cap=1)
                for L in range(4):
                    p.circle(x0 + L * step, ry, 1.6, fill="#C3CCD8")
                now = max(0, min(3, int(num(st.get("now")))))
                ok = not target or now >= target
                colour = TONES["green" if ok else "amber"][0]
                last = st.get("last")
                if isinstance(last, (int, float)):
                    lx = x0 + max(0, min(3, int(last))) * step
                    if int(last) != now:
                        p.line(lx, ry, x0 + now * step, ry, colour, 2.4, cap=1)
                    p.circle(lx, ry, 5.2, fill=PAPER, stroke=MUTED, lw=1.4)
                p.circle(x0 + now * step, ry, 6, fill=colour)
                note = f"ML{now}"
                if st.get("assessed") is not None and num(st.get("total")) and num(st.get("assessed")) < num(st.get("total")):
                    note += "*"
                p.text(W - M - 10, ry + 3, note, 9, "B", colour, "right")
            ly = top + len(strategies) * 26 + 30
            lx = M + 10
            p.circle(lx + 5, ly - 3, 5, fill=TONES["green"][0])
            lx += 14 + p.text(lx + 14, ly, "This year", 7.5, "R", INK2) + 14
            if has_last:
                p.circle(lx + 5, ly - 3, 4.4, fill=PAPER, stroke=MUTED, lw=1.3)
                lx += 14 + p.text(lx + 14, ly, "Last year", 7.5, "R", INK2) + 14
            p.line(lx, ly - 3, lx + 14, ly - 3, BLUE, 1, dash=[3, 2.5])
            lx += 20 + p.text(lx + 20, ly, "Target", 7.5, "R", INK2) + 14
            if any(num(x.get("assessed")) < num(x.get("total")) for x in strategies if x.get("total")):
                p.text(lx, ly, "* assessment not finished", 7.5, "R", MUTED)
            y = ly + 30

    def raised(self, p, y):
        """Findings raised at last year's audit beside this year's, by rating."""
        f = self.m.get("findings") if isinstance(self.m.get("findings"), dict) else {}
        comp = self.m.get("comparison") if isinstance(self.m.get("comparison"), dict) else {}
        last, now = s(comp.get("lastLabel"), "Last year"), s(comp.get("nowLabel"), "This year")
        by = items(f.get("byRating"))
        if by and y < H - 230:
            y = self.section(p, y, "Findings raised at each audit", f"{last} compared with {now} so far")
            peak = max([num(r.get("lastYear")) for r in by] + [num(r.get("thisYear")) for r in by] + [1])
            colw = CW / len(by)
            base = y + 92
            for i, r in enumerate(by):
                cx = M + i * colw + colw / 2
                for j, (key, colour) in enumerate((("lastYear", "#C3CCD8"), ("thisYear", BLUE))):
                    v = num(r.get(key))
                    h = 74 * v / peak
                    bx = cx - 26 + j * 28
                    if h:
                        p.rect(bx, base - h, 24, h, fill=colour, r=3)
                    else:
                        p.line(bx, base, bx + 24, base, colour, 1.5)
                    p.text(bx + 12, base - h - 5, str(int(v)), 8.5, "B", INK2 if j else MUTED, "center")
                p.line(M + i * colw + 8, base, M + (i + 1) * colw - 8, base, LINE, 0.8)
                p.text(cx, base + 15, s(r.get("name"), s(r.get("rating")))[:34], 8, "B", INK, "center")
            ly = base + 38
            p.rect(M, ly - 8, 9, 9, fill="#C3CCD8", r=2)
            w1 = p.text(M + 14, ly, f"{last} audit", 7.5, "R", INK2)
            p.rect(M + 30 + w1, ly - 8, 9, 9, fill=BLUE, r=2)
            p.text(M + 44 + w1, ly, f"{now} audit (so far)", 7.5, "R", INK2)
            y = ly + 24
        return y

    def findings(self):
        f = self.m.get("findings") if isinstance(self.m.get("findings"), dict) else {}
        p, y = self.new_page("Findings and corrective actions", "Findings")
        prev_total, prev_closed = num(f.get("previousTotal")), num(f.get("previousClosed"))
        tiles = [("Open findings", str(int(num(f.get("open")))), f"{int(num(f.get('overdueCount')))} past the agreed date"),
                 ("Last year's findings closed", f"{int(prev_closed)} of {int(prev_total)}" if prev_total else "None recorded",
                  f"{round(100 * prev_closed / prev_total)}% resolved" if prev_total else "Import last year's findings to track them"),
                 ("Repeat findings", str(int(num(f.get("repeat")))), "raised again against the same control")]
        tw = (CW - 24) / 3
        for i, (label, value, detail) in enumerate(tiles):
            x = M + i * (tw + 12)
            p.rect(x, y, tw, 80, fill=SOFT, r=10)
            p.text(x + 14, y + 22, label.upper(), 6.8, "B", MUTED, spacing=0.8)
            p.text(x + 14, y + 52, value, 21 if width(value, 21, "B") < tw - 28 else 15, "B", INK)
            p.text(x + 14, y + 68, detail[:60], 7.8, "R", MUTED)
            if i == 1 and prev_total:
                self.bar(p, x + tw - 74, y + 46, 60, 100 * prev_closed / prev_total, h=5, track=PAPER)
        y += 104

        by = items(f.get("byRating"))
        if by:
            y = self.section(p, y, "Where findings stand", "By rating, last year's and this year's together")
            total_w = CW - 230
            peak = max([num(r.get("open")) + num(r.get("closed")) for r in by] + [1])
            for r in by:
                p.text(M, y + 4, s(r.get("rating")), 9.5, "B", INK)
                p.text(M, y + 16, s(r.get("name"))[:40], 7.5, "R", MUTED)
                x = M + 150
                segments = [(num(r.get("overdue")), TONES["red"][0]), (num(r.get("open")) - num(r.get("overdue")), TONES["amber"][0]),
                            (num(r.get("closed")), TONES["green"][0])]
                p.rect(x, y - 2, total_w, 12, fill=SOFT, r=6)
                used = sum(max(0, v) for v, _ in segments) * total_w / peak
                if used:
                    p.clip(x, y - 2, used, 12, r=6)
                    for v, colour in segments:
                        if v > 0:
                            sw = total_w * v / peak
                            p.rect(x, y - 2, sw + 0.5, 12, fill=colour)
                            x += sw
                    p.restore()
                p.text(W - M, y + 8, f"{int(num(r.get('open')))} open · {int(num(r.get('closed')))} closed", 8, "R", INK2, "right")
                y += 34
            lx = M + 150
            for label, colour in (("Overdue", TONES["red"][0]), ("Open, on time", TONES["amber"][0]), ("Closed", TONES["green"][0])):
                p.rect(lx, y - 8, 9, 9, fill=colour, r=2)
                lx += 24 + p.text(lx + 14, y, label, 7.5, "R", INK2)
            y += 30

        overdue = items(f.get("overdue"))[:8]
        y = self.section(p, y, "Overdue corrective actions", f"{len(items(f.get('overdue')))} in total" if overdue else "")
        if not overdue:
            p.rect(M, y - 6, CW, 40, fill=TONES["green"][1], r=8)
            p.text(M + 16, y + 18, "No corrective actions are past their agreed date.", 9.5, "B", TONES["green"][0])
            y += 50
        else:
            cols = (M + 8, M + 62, M + 112, M + 336, W - M - 8)
            for x, label, align in ((cols[0], "ID", "left"), (cols[1], "Rating", "left"), (cols[2], "Finding", "left"),
                                    (cols[3], "Action officer", "left"), (cols[4], "Was due", "right")):
                p.text(x, y, label.upper(), 6.8, "B", MUTED, align, spacing=0.8)
            y += 8
            for r in overdue:
                lines = wrap(s(r.get("text")), 8.5, 210)[:2]
                rh = 12 + len(lines) * 11.5
                p.line(M, y, W - M, y, LINE, 0.6)
                p.text(cols[0], y + 15, s(r.get("id"), "–")[:12], 8.5, "B", INK)
                self.chip(p, cols[1], y + 15, s(r.get("rating"))[:8], "red" if s(r.get("rating")) == "majNC" else "amber", 7)
                p.para(cols[2], y + 15, 210, s(r.get("text")), 8.5, 11.5, "R", INK2, max_lines=2)
                p.para(cols[3], y + 15, 96, s(r.get("officer"), "–"), 8.5, 11.5, "R", INK2, max_lines=2)
                p.text(cols[4], y + 15, au_date(r.get("due")), 8.5, "B", TONES["red"][0], "right")
                y += rh
            p.line(M, y, W - M, y, LINE, 0.6)
            y += 24
        y = self.raised(p, y + 6) or y
        if s(f.get("note")) and y < H - 90:
            p.para(M, y, CW, s(f.get("note")), 8, 11, "R", MUTED)

    def readiness(self):
        p, y = self.new_page("Evidence readiness", "Evidence")
        tiles = items(self.m.get("evidenceTiles"))[:3]
        if tiles:
            tw = (CW - 24) / 3
            for i, t in enumerate(tiles):
                x = M + i * (tw + 12)
                p.rect(x, y, tw, 80, fill=SOFT, r=10)
                p.text(x + 14, y + 22, s(t.get("label")).upper()[:40], 6.8, "B", MUTED, spacing=0.8)
                p.text(x + 14, y + 52, s(t.get("value")), 21, "B", INK)
                p.text(x + 14, y + 68, s(t.get("detail"))[:60], 7.8, "R", MUTED)
            y += 108
        reqs = items(self.m.get("requirements"))[:12]
        if reqs:
            y = self.section(p, y, "By IS18 requirement", "Share of evidence collected")
            for r in reqs:
                p.para(M, y + 4, 205, s(r.get("name")), 9, 11, "R", INK, max_lines=1)
                self.bar(p, M + 215, y - 3, CW - 215 - 118, num(r.get("pct")))
                p.text(W - M, y + 4, f"{round(num(r.get('pct')))}%", 9, "B", INK, "right")
                p.text(W - M - 34, y + 4, s(r.get("detail"))[:14], 7.5, "R", MUTED, "right")
                y += 21
            y += 18
        areas = items(self.m.get("areas"))[:14]
        if areas:
            y = self.section(p, y, "By business area", "Furthest behind first")
            for a in areas:
                p.para(M, y + 4, 205, s(a.get("name")), 9, 11, "R", INK, max_lines=1)
                self.bar(p, M + 215, y - 3, CW - 215 - 118, num(a.get("pct")))
                p.text(W - M - 34, y + 4, s(a.get("detail"))[:14], 7.5, "R", MUTED, "right")
                p.text(W - M, y + 4, f"{round(num(a.get('pct')))}%", 9, "B", INK, "right")
                if num(a.get("overdue")):
                    late = f"{int(num(a.get('overdue')))} late"
                    p.text(W - M - 76, y + 4, late, 7, "B", TONES["red"][0], "right")
                y += 21
            y += 18
        actions = [s(x) for x in self.m.get("nextActions", []) if s(x)][:6] if isinstance(self.m.get("nextActions"), list) else []
        if actions and y < H - 150:
            y = self.section(p, y, "What happens next")
            for a in actions:
                if y > H - 90:
                    break
                p.rect(M, y - 7.5, 7, 7, fill=TEAL, r=2)
                y = p.para(M + 18, y, CW - 18, a, 9, 12.5, "R", INK2) + 6

    def notes(self):
        p = self.pages[-1]
        text = ("How to read this report. “Evidence collected” means a document is held, not that the control has been tested. "
                "Accepted means a reviewer marked an item suitable. The gauge covers all requested and outstanding catalogue items. "
                "Closure counts closed findings across both years. A target comparison requires a recorded target. Prior figures can be entered manually or saved from the previous review. This is a preparation summary, not an assurance opinion.")
        p.para(M, H - 92, CW, text, 7, 9.5, "I", MUTED)

    def build(self):
        self.cover()
        self.summary()
        self.comparison()
        self.findings()
        self.readiness()
        self.notes()
        self.footers()
        return self.doc.bytes()


def build(model, logo_url=None):
    model = clean(model) if isinstance(model, dict) else {}
    logo = data_url_bytes(logo_url) if logo_url else None
    return Report(model, logo).build()
