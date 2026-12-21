"""A small PDF writer: A4 pages, Helvetica, vector shapes, transparency and PNG or JPEG images. Standard library only.

Coordinates are in points from the top-left corner of the page (y grows downwards), which is easier to lay out than
PDF's bottom-left origin. Text is measured with the Helvetica metrics below, so it can be wrapped and aligned exactly.
"""
import math
import re
import struct
import zlib

A4 = (595.28, 841.89)

# Advance widths (1/1000 em) for WinAnsi characters 32 to 126, from Adobe's Helvetica and Helvetica-Bold metrics.
_REGULAR = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556,
            556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722,
            778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278,
            556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_BOLD = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556,
         556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611,
         611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
# A few characters outside ASCII that the reports use: typographic quotes, bullet, en dash, ellipsis, middle dot.
_EXTRA = {"\u2018": (222, 278), "\u2019": (222, 278), "\u201c": (333, 500), "\u201d": (333, 500), "\u2022": (350, 350),
          "\u2013": (556, 556), "\u2212": (556, 556), "\u2026": (1000, 1000), "\u00b7": (278, 278), "\u00a0": (278, 278), "\u00e9": (556, 556)}
FONTS = {"R": "Helvetica", "B": "Helvetica-Bold", "I": "Helvetica-Oblique"}


def width(text, size, font="R"):
    bold = font == "B"
    table = _BOLD if bold else _REGULAR
    total = 0
    for ch in text:
        o = ord(ch)
        if 32 <= o <= 126:
            total += table[o - 32]
        else:
            total += _EXTRA.get(ch, (556, 556))[bold]
    return total * size / 1000


def wrap(text, size, max_width, font="R"):
    """Lines of text no wider than max_width. Very long words are split."""
    lines = []
    for paragraph in str(text).split("\n"):
        line = ""
        for word in paragraph.split(" "):
            trial = f"{line} {word}" if line else word
            if width(trial, size, font) <= max_width:
                line = trial
                continue
            if line:
                lines.append(line)
            while width(word, size, font) > max_width:  # a word longer than the line
                cut = len(word)
                while cut > 1 and width(word[:cut], size, font) > max_width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    return lines


def _encode(text):
    # Dashes and the minus sign print as an en dash; arrows as plain text. Anything else outside the font prints as "?".
    text = str(text).replace("\u2014", "\u2013").replace("\u2212", "\u2013").replace("\u2192", "->")
    data = text.encode("cp1252", "replace")
    return data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").replace(b"\r", b"").replace(b"\n", b" ")


def rgb(colour):
    colour = colour.lstrip("#")
    return tuple(int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


class Page:
    def __init__(self, doc, size=A4):
        self.doc, self.w, self.h = doc, size[0], size[1]
        self.ops = []

    # ---------------------------------------------------------------- state
    def _fill(self, colour):
        self.ops.append("%s %s %s rg" % tuple(_num(round(c, 4)) for c in rgb(colour)))

    def _stroke(self, colour):
        self.ops.append("%s %s %s RG" % tuple(_num(round(c, 4)) for c in rgb(colour)))

    def _alpha(self, fill=1.0, stroke=1.0):
        self.ops.append(f"/{self.doc.alpha(fill, stroke)} gs")

    def save(self):
        self.ops.append("q")

    def restore(self):
        self.ops.append("Q")

    def Y(self, y):
        return round(self.h - y, 2)

    # ---------------------------------------------------------------- shapes
    def _rect_path(self, x, y, w, h, r=0):
        if not r:
            self.ops.append(f"{_num(round(x, 2))} {_num(self.Y(y + h))} {_num(round(w, 2))} {_num(round(h, 2))} re")
            return
        r = min(r, w / 2, h / 2)
        k = 0.5523 * r
        x0, y0, x1, y1 = x, self.Y(y + h), x + w, self.Y(y)
        p = lambda *v: " ".join(_num(round(n, 2)) for n in v)  # noqa: E731
        self.ops += [f"{p(x0 + r, y0)} m", f"{p(x1 - r, y0)} l", f"{p(x1 - r + k, y0, x1, y0 + r - k, x1, y0 + r)} c",
                     f"{p(x1, y1 - r)} l", f"{p(x1, y1 - r + k, x1 - r + k, y1, x1 - r, y1)} c", f"{p(x0 + r, y1)} l",
                     f"{p(x0 + r - k, y1, x0, y1 - r + k, x0, y1 - r)} c", f"{p(x0, y0 + r)} l",
                     f"{p(x0, y0 + r - k, x0 + r - k, y0, x0 + r, y0)} c", "h"]

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=1, r=0, alpha=None):
        if w <= 0 or h <= 0:
            return
        self.save()
        if alpha is not None:
            self._alpha(alpha, alpha)
        if fill:
            self._fill(fill)
        if stroke:
            self._stroke(stroke)
            self.ops.append(f"{_num(lw)} w")
        self._rect_path(x, y, w, h, r)
        self.ops.append("B" if fill and stroke else "f" if fill else "S")
        self.restore()

    def clip(self, x, y, w, h, r=0):
        """Limits drawing to a (rounded) rectangle until restore() is called."""
        self.save()
        self._rect_path(x, y, w, h, r)
        self.ops.append("W n")

    def line(self, x1, y1, x2, y2, colour, lw=1, dash=None, cap=0):
        self.save()
        self._stroke(colour)
        self.ops.append(f"{_num(lw)} w {cap} J")
        if dash:
            self.ops.append(f"[{' '.join(_num(d) for d in dash)}] 0 d")
        self.ops.append(f"{_num(round(x1, 2))} {_num(self.Y(y1))} m {_num(round(x2, 2))} {_num(self.Y(y2))} l S")
        self.restore()

    def polygon(self, points, fill):
        self.save()
        self._fill(fill)
        first, *rest = points
        self.ops.append(f"{_num(round(first[0], 2))} {_num(self.Y(first[1]))} m "
                        + " ".join(f"{_num(round(x, 2))} {_num(self.Y(y))} l" for x, y in rest) + " h f")
        self.restore()

    def _arc_ops(self, cx, cy, r, start, end):
        """Bezier segments for an arc from start to end degrees (0 is 12 o'clock, clockwise)."""
        ops, steps = [], max(1, math.ceil(abs(end - start) / 90))
        step = (end - start) / steps
        pt = lambda a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))  # noqa: E731
        x, y = pt(start)
        ops.append(f"{_num(round(x, 2))} {_num(self.Y(y))} m")
        for i in range(steps):
            a0, a1 = start + i * step, start + (i + 1) * step
            k = 4 / 3 * math.tan(math.radians(a1 - a0) / 4) * r
            x0, y0 = pt(a0)
            x3, y3 = pt(a1)
            t0 = (math.cos(math.radians(a0)), math.sin(math.radians(a0)))
            t1 = (math.cos(math.radians(a1)), math.sin(math.radians(a1)))
            c1 = (x0 + k * t0[0], y0 + k * t0[1])
            c2 = (x3 - k * t1[0], y3 - k * t1[1])
            ops.append(" ".join(_num(round(v, 2)) for v in (c1[0], self.Y(c1[1]), c2[0], self.Y(c2[1]), x3, self.Y(y3))) + " c")
        return ops

    def arc(self, cx, cy, r, start, end, colour, lw, cap=1, alpha=None):
        if abs(end - start) < 0.01:
            return
        self.save()
        if alpha is not None:
            self._alpha(alpha, alpha)
        self._stroke(colour)
        self.ops.append(f"{_num(lw)} w {cap} J")
        self.ops += self._arc_ops(cx, cy, r, start, end)
        self.ops.append("S")
        self.restore()

    def circle(self, cx, cy, r, fill=None, stroke=None, lw=1, alpha=None):
        self.save()
        if alpha is not None:
            self._alpha(alpha, alpha)
        if fill:
            self._fill(fill)
        if stroke:
            self._stroke(stroke)
            self.ops.append(f"{_num(lw)} w")
        self.ops += self._arc_ops(cx, cy, r, 0, 360)
        self.ops.append("h " + ("B" if fill and stroke else "f" if fill else "S"))
        self.restore()

    # ---------------------------------------------------------------- text
    def text(self, x, y, text, size=10, font="R", colour="#1B2430", align="left", spacing=0, alpha=None):
        """Draws one line with its baseline at y. Returns the width drawn."""
        text = str(text)
        w = width(text, size, font) + spacing * max(0, len(text) - 1)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        self.save()
        if alpha is not None:
            self._alpha(alpha, alpha)
        self._fill(colour)
        self.ops.append(f"BT /{font} {_num(size)} Tf {_num(spacing)} Tc {_num(round(x, 2))} {_num(self.Y(y))} Td (")
        self.ops[-1] = self.ops[-1].encode("latin-1") + _encode(text) + b") Tj ET"
        self.restore()
        return w

    def para(self, x, y, w, text, size=10, leading=None, font="R", colour="#1B2430", max_lines=None, align="left"):
        """Wrapped text from the top line's baseline at y. Returns the y below the last line."""
        leading = leading or size * 1.4
        lines = wrap(text, size, w, font)
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            while lines[-1] and width(lines[-1] + "\u2026", size, font) > w:
                lines[-1] = lines[-1][:-1]
            lines[-1] = lines[-1].rstrip() + "\u2026"
        for n, line in enumerate(lines):
            tx = x + (w / 2 if align == "center" else w if align == "right" else 0)
            self.text(tx, y + n * leading, line, size, font, colour, align)
        return y + len(lines) * leading

    # ---------------------------------------------------------------- images
    def image(self, name, x, y, w, h):
        self.ops.append(f"q {_num(round(w, 2))} 0 0 {_num(round(h, 2))} {_num(round(x, 2))} {_num(self.Y(y + h))} cm /{name} Do Q")

    def content(self):
        parts = [op if isinstance(op, bytes) else op.encode("latin-1") for op in self.ops]
        return b"\n".join(parts)


class Document:
    def __init__(self, title="", author="", subject=""):
        self.pages, self.images, self._alphas = [], {}, {}
        self.info = {"Title": title, "Author": author, "Subject": subject, "Creator": "Assure18", "Producer": "Assure18"}

    def page(self):
        p = Page(self)
        self.pages.append(p)
        return p

    def alpha(self, fill, stroke):
        key = (round(fill, 3), round(stroke, 3))
        if key not in self._alphas:
            self._alphas[key] = f"GA{len(self._alphas) + 1}"
        return self._alphas[key]

    def add_image(self, data):
        """Registers a PNG or JPEG. Returns (name, width, height), or None if the file can't be used."""
        try:
            img = _jpeg(data) if data[:3] == b"\xff\xd8\xff" else _png(data) if data[:8] == b"\x89PNG\r\n\x1a\n" else None
        except (ValueError, IndexError, KeyError, struct.error, zlib.error):
            img = None
        if not img:
            return None
        name = f"Im{len(self.images) + 1}"
        self.images[name] = img
        return name, img["width"], img["height"]

    def bytes(self):
        objects = []

        def add(body):
            objects.append(body)
            return len(objects)

        def stream(dictionary, data, compress=True):
            if compress:
                data = zlib.compress(data, 9)
                dictionary += " /Filter /FlateDecode"
            return (f"<< {dictionary} /Length {len(data)} >>\nstream\n").encode() + data + b"\nendstream"

        catalog = add(None)
        pages_id = add(None)
        font_ids = {k: add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{v} /Encoding /WinAnsiEncoding >>".encode()) for k, v in FONTS.items()}
        alpha_ids = {name: add(f"<< /Type /ExtGState /ca {_num(f)} /CA {_num(s)} >>".encode()) for (f, s), name in self._alphas.items()}
        image_ids = {}
        for name, img in self.images.items():
            smask = ""
            if img.get("alpha") is not None:
                sid = add(stream(f"/Type /XObject /Subtype /Image /Width {img['width']} /Height {img['height']} /ColorSpace /DeviceGray /BitsPerComponent 8",
                                 img["alpha"]))
                smask = f" /SMask {sid} 0 R"
            if img["filter"] == "DCTDecode":
                body = (f"<< /Type /XObject /Subtype /Image /Width {img['width']} /Height {img['height']} /ColorSpace /{img['space']} "
                        f"/BitsPerComponent 8 /Filter /DCTDecode{smask} /Length {len(img['data'])} >>\nstream\n").encode() + img["data"] + b"\nendstream"
            else:
                body = stream(f"/Type /XObject /Subtype /Image /Width {img['width']} /Height {img['height']} /ColorSpace /{img['space']} /BitsPerComponent 8{smask}",
                              img["data"])
            image_ids[name] = add(body)
        resources = ("<< /Font << " + " ".join(f"/{k} {v} 0 R" for k, v in font_ids.items()) + " >>"
                     + (" /ExtGState << " + " ".join(f"/{k} {v} 0 R" for k, v in alpha_ids.items()) + " >>" if alpha_ids else "")
                     + (" /XObject << " + " ".join(f"/{k} {v} 0 R" for k, v in image_ids.items()) + " >>" if image_ids else "") + " >>")
        page_ids = []
        for p in self.pages:
            content = add(stream("", p.content()))
            page_ids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {_num(p.w)} {_num(p.h)}] "
                                f"/Resources {resources} /Contents {content} 0 R >>".encode()))
        objects[pages_id - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{i} 0 R' for i in page_ids)}] /Count {len(page_ids)} >>".encode()
        objects[catalog - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R /ViewerPreferences << /DisplayDocTitle true >> >>".encode()
        info = add(b"<< " + b" ".join(b"/" + k.encode() + b" (" + _encode(v) + b")" for k, v in self.info.items() if v) + b" >>")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for n, body in enumerate(objects, 1):
            offsets.append(len(out))
            out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
        out += f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


# -------------------------------------------------------------------- images

MAX_PIXELS = 1_200_000

def _jpeg(data):
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError("not a JPEG")
        marker = data[i + 1]
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            components = data[i + 9]
            space = {1: "DeviceGray", 3: "DeviceRGB"}.get(components)
            if not space or not w or not h:
                return None
            return {"width": w, "height": h, "space": space, "filter": "DCTDecode", "data": data}
        i += 2 + length
    return None


def _png(data):
    pos, chunks = 8, {"IDAT": b""}
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        kind = kind.decode("latin-1")
        if kind == "IDAT":
            chunks["IDAT"] += body
        elif kind in ("IHDR", "PLTE", "tRNS"):
            chunks[kind] = body
        if kind == "IEND":
            break
        pos += 12 + length
    w, h, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", chunks["IHDR"])
    if interlace or not w or not h or w * h > MAX_PIXELS:  # logos are small; this keeps decoding quick
        return None
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(colour)
    if channels is None or (colour != 3 and depth != 8) or (colour == 3 and depth not in (1, 2, 4, 8)):
        return None
    bits = channels * depth
    stride, bpp = (w * bits + 7) // 8, max(1, bits // 8)
    raw = zlib.decompressobj().decompress(chunks["IDAT"], h * (stride + 1))  # never more than the image needs
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        kind, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if kind == 1:
                line[x] = (line[x] + a) & 255
            elif kind == 2:
                line[x] = (line[x] + b) & 255
            elif kind == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    colour_out, alpha = bytearray(), bytearray()
    if colour == 3:
        palette = chunks.get("PLTE", b"")
        trns = chunks.get("tRNS", b"")
        per = 8 // depth
        for line in rows:
            for x in range(w):
                byte = line[x // per]
                index = (byte >> (8 - depth * (x % per + 1))) & ((1 << depth) - 1)
                colour_out += palette[index * 3:index * 3 + 3] or b"\0\0\0"
                alpha.append(trns[index] if index < len(trns) else 255)
        has_alpha = bool(trns)
        space = "DeviceRGB"
    else:
        step = channels
        for line in rows:
            if colour in (0, 2):
                colour_out += line
            else:
                for x in range(w):
                    px = line[x * step:(x + 1) * step]
                    colour_out += px[:-1]
                    alpha.append(px[-1])
        has_alpha = colour in (4, 6)
        space = "DeviceGray" if colour in (0, 4) else "DeviceRGB"
    return {"width": w, "height": h, "space": space, "filter": "FlateDecode", "data": bytes(colour_out),
            "alpha": bytes(alpha) if has_alpha else None}


def data_url_bytes(url):
    """The bytes of a data: URL holding a PNG or JPEG, or None."""
    import base64
    m = re.fullmatch(r"data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)", str(url or "").strip())
    if not m:
        return None
    try:
        return base64.b64decode(m.group(2), validate=True)
    except ValueError:
        return None
