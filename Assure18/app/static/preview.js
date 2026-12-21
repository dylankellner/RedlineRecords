/* Preview attachments without downloading them: PDFs, images, text and CSV, Word, Excel and PowerPoint.
 *
 * Nothing in a file can run code here. PDFs and images are shown from a blob whose type is set by this code, never
 * by the file, so an HTML file can't pass itself off as one. Everything else is read as text or XML and put on the
 * page with textContent, never as HTML. Office files are unzipped with the browser's own DecompressionStream, with
 * a limit on how much they may expand.
 */
const PREVIEW_LIMIT = 40 * 1024 * 1024;   // largest unzipped part read from an Office file
const TEXT_LIMIT = 2 * 1024 * 1024;       // text shown before "the rest is in the download"
const TABLE_ROWS = 500, TABLE_COLS = 40;
const IMAGE_TYPES = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", webp: "image/webp", bmp: "image/bmp", svg: "image/svg+xml" };
const TEXT_TYPES = ["txt", "csv", "tsv", "log", "md", "json", "xml", "yaml", "yml", "ini", "conf", "cfg", "eml", "html", "htm", "ps1", "sh", "py", "sql", "reg", "rtf"];

const extension = name => (String(name).toLowerCase().match(/\.([a-z0-9]+)$/) || [])[1] || "";
const startsWith = (bytes, text) => [...text].every((c, i) => bytes[i] === c.charCodeAt(0));

/* ------------------------------------------------------------ zip (Office files are zip archives) */
async function inflate(bytes, limit) {
  const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
  const parts = []; let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > limit) { reader.cancel(); throw new Error("This file expands to more than can be previewed."); }
    parts.push(value);
  }
  return joinBytes(...parts);
}
function zipEntries(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let end = -1;
  for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65558); i--) if (view.getUint32(i, true) === 0x06054b50) { end = i; break; }
  if (end < 0) throw new Error("This file is damaged or isn't an Office document.");
  const count = view.getUint16(end + 10, true), entries = {};
  let at = view.getUint32(end + 16, true);
  for (let n = 0; n < count && at + 46 <= bytes.length; n++) {
    if (view.getUint32(at, true) !== 0x02014b50) break;
    const method = view.getUint16(at + 10, true), packed = view.getUint32(at + 20, true);
    const nameLength = view.getUint16(at + 28, true), extra = view.getUint16(at + 30, true), comment = view.getUint16(at + 32, true);
    const local = view.getUint32(at + 42, true);
    const name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + nameLength));
    entries[name] = { method, packed, local };
    at += 46 + nameLength + extra + comment;
  }
  return {
    has: name => name in entries,
    names: () => Object.keys(entries),
    async text(name) {
      const e = entries[name];
      if (!e) return "";
      const lv = new DataView(bytes.buffer, bytes.byteOffset + e.local, 30);
      const start = e.local + 30 + lv.getUint16(26, true) + lv.getUint16(28, true);
      const data = bytes.subarray(start, start + e.packed);
      const raw = e.method === 0 ? data : e.method === 8 ? await inflate(data, PREVIEW_LIMIT) : null;
      if (!raw) throw new Error("This document uses a compression method that can't be previewed.");
      return new TextDecoder().decode(raw);
    },
  };
}
const xml = text => new DOMParser().parseFromString(text, "application/xml");
const all = (node, name) => [...node.getElementsByTagNameNS("*", name)];
const kids = (node, name) => [...node.children].filter(c => c.localName === name);
const attr = (node, name) => node?.getAttributeNS?.("http://schemas.openxmlformats.org/wordprocessingml/2006/main", name) ?? node?.getAttribute?.("w:" + name);

/* ------------------------------------------------------------ Word */
function wordParagraph(p) {
  const style = attr(all(p, "pStyle")[0], "val") || "";
  const runs = kids(p, "r").concat(all(p, "hyperlink").flatMap(h => kids(h, "r")));
  const pieces = runs.map(r => {
    const text = [...r.children].map(c => c.localName === "t" ? c.textContent : c.localName === "tab" ? "\t" : c.localName === "br" ? "\n" : "").join("");
    if (!text) return null;
    const props = kids(r, "rPr")[0];
    const bold = props && kids(props, "b").some(b => attr(b, "val") !== "0" && attr(b, "val") !== "false");
    const italic = props && kids(props, "i").some(b => attr(b, "val") !== "0" && attr(b, "val") !== "false");
    return bold ? el("b", { text }) : italic ? el("i", { text }) : text;
  }).filter(Boolean);
  if (!pieces.length) return null;
  const level = (style.match(/^(?:Heading|heading)(\d)$/) || [])[1];
  if (style === "Title" || level === "1") return el("h3", {}, pieces);
  if (level) return el("h4", {}, pieces);
  if (all(p, "numPr").length || /List/i.test(style)) return el("li", {}, pieces);
  return el("p", {}, pieces);
}
function wordTable(tbl) {
  const rows = kids(tbl, "tr").slice(0, TABLE_ROWS).map(tr => el("tr", {}, kids(tr, "tc").slice(0, TABLE_COLS).map(tc =>
    el("td", {}, kids(tc, "p").map(p => all(p, "t").map(t => t.textContent).join("")).filter(Boolean).join("\n")))));
  return el("div", { class: "preview-scroll" }, el("table", { class: "preview-table" }, el("tbody", {}, rows)));
}
async function previewWord(bytes) {
  const doc = xml(await zipEntries(bytes).text("word/document.xml"));
  const body = all(doc, "body")[0];
  if (!body) throw new Error("This Word document is empty or damaged.");
  const blocks = [...body.children].map(n => n.localName === "p" ? wordParagraph(n) : n.localName === "tbl" ? wordTable(n) : null).filter(Boolean);
  return el("div", { class: "preview-doc" }, blocks.length ? blocks : el("p", { class: "muted", text: "This document has no text." }));
}

/* ------------------------------------------------------------ Excel */
const columnIndex = ref => [...(ref.match(/^[A-Z]+/) || ["A"])[0]].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;
const columnName = i => (i >= 26 ? columnName(Math.floor(i / 26) - 1) : "") + String.fromCharCode(65 + (i % 26));
async function previewExcel(bytes) {
  const zip = zipEntries(bytes);
  const shared = zip.has("xl/sharedStrings.xml") ? all(xml(await zip.text("xl/sharedStrings.xml")), "si").map(si => all(si, "t").map(t => t.textContent).join("")) : [];
  const book = xml(await zip.text("xl/workbook.xml"));
  const rels = zip.has("xl/_rels/workbook.xml.rels") ? all(xml(await zip.text("xl/_rels/workbook.xml.rels")), "Relationship") : [];
  const target = id => { const t = rels.find(r => r.getAttribute("Id") === id)?.getAttribute("Target") || ""; return t.startsWith("/") ? t.slice(1) : "xl/" + t.replace(/^\.\//, ""); };
  const sheets = all(book, "sheet").map(s => ({ name: s.getAttribute("name"), path: target(s.getAttributeNS("http://schemas.openxmlformats.org/officeDocument/2006/relationships", "id") || s.getAttribute("r:id")) }))
    .filter(s => zip.has(s.path));
  if (!sheets.length) throw new Error("This workbook has no sheets that can be shown.");
  const area = el("div", { class: "stack", style: "gap:10px" });
  const show = async index => {
    const sheet = xml(await zip.text(sheets[index].path));
    const grid = []; let width = 0;
    for (const row of all(sheet, "row").slice(0, TABLE_ROWS)) {
      const line = [];
      for (const c of kids(row, "c")) {
        const col = columnIndex(c.getAttribute("r") || "A");
        if (col >= TABLE_COLS) continue;
        const type = c.getAttribute("t"), v = kids(c, "v")[0]?.textContent ?? "";
        line[col] = type === "s" ? shared[+v] ?? "" : type === "inlineStr" ? all(c, "t").map(t => t.textContent).join("") : type === "b" ? (v === "1" ? "TRUE" : "FALSE") : v;
        width = Math.max(width, col + 1);
      }
      grid.push(line);
    }
    const table = el("table", { class: "preview-table" },
      el("thead", {}, el("tr", {}, el("th", { text: "" }), Array.from({ length: width }, (_, i) => el("th", { text: columnName(i) })))),
      el("tbody", {}, grid.map((line, r) => el("tr", {}, el("th", { text: String(r + 1) }), Array.from({ length: width }, (_, i) => el("td", { text: line[i] ?? "" }))))));
    area.replaceChildren(...[
      sheets.length > 1 ? el("div", { class: "preview-tabs", role: "tablist" }, sheets.map((s, i) =>
        el("button", { class: "btn small" + (i === index ? " primary" : ""), role: "tab", "aria-selected": String(i === index), onclick: () => show(i) }, s.name))) : null,
      width ? el("div", { class: "preview-scroll" }, table) : el("p", { class: "muted", text: "This sheet is empty." }),
      grid.length >= TABLE_ROWS ? el("p", { class: "small muted", text: `Showing the first ${TABLE_ROWS} rows. Download the file to see the rest.` }) : null].filter(Boolean));
  };
  await show(0);
  return area;
}

/* ------------------------------------------------------------ PowerPoint */
async function previewSlides(bytes) {
  const zip = zipEntries(bytes);
  const slides = zip.names().filter(n => /^ppt\/slides\/slide\d+\.xml$/.test(n)).sort((a, b) => +a.match(/\d+/)[0] - +b.match(/\d+/)[0]);
  if (!slides.length) throw new Error("This presentation has no slides.");
  const cards = [];
  for (const [i, name] of slides.entries()) {
    const paragraphs = all(xml(await zip.text(name)), "p").map(p => all(p, "t").map(t => t.textContent).join("")).filter(Boolean);
    cards.push(el("div", { class: "preview-slide" }, el("b", { text: `Slide ${i + 1}` }),
      paragraphs.length ? paragraphs.map(t => el("p", { style: "margin:0 0 6px", text: t })) : el("p", { class: "muted", style: "margin:0", text: "No text on this slide." })));
  }
  return el("div", { class: "stack", style: "gap:10px" }, el("p", { class: "small muted", style: "margin:0", text: "The text of each slide. Download the file to see the layout and pictures." }), cards);
}

/* ------------------------------------------------------------ text and CSV */
function parseCsv(text, separator) {
  const rows = []; let row = [], cell = "", quoted = false;
  for (let i = 0; i < text.length && rows.length < TABLE_ROWS; i++) {
    const c = text[i];
    if (quoted) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c; }
    else if (c === '"') quoted = true;
    else if (c === separator) { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row.slice(0, TABLE_COLS)); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row.slice(0, TABLE_COLS)); }
  return rows;
}
function previewText(bytes, ext) {
  const cut = bytes.length > TEXT_LIMIT;
  const text = new TextDecoder().decode(bytes.subarray(0, TEXT_LIMIT)).replace(/^﻿/, "");
  const note = cut ? el("p", { class: "small muted", style: "margin:0", text: "Showing the start of this file. Download it to see the rest." }) : null;
  if (ext === "csv" || ext === "tsv") {
    const [head, ...rows] = parseCsv(text, ext === "tsv" ? "\t" : text.split("\n")[0].includes(";") && !text.split("\n")[0].includes(",") ? ";" : ",");
    if (head) return el("div", { class: "stack", style: "gap:8px" }, el("div", { class: "preview-scroll" }, el("table", { class: "preview-table" },
      el("thead", {}, el("tr", {}, head.map(h => el("th", { text: h })))), el("tbody", {}, rows.map(r => el("tr", {}, head.map((_, i) => el("td", { text: r[i] ?? "" }))))))),
      rows.length >= TABLE_ROWS - 1 ? el("p", { class: "small muted", style: "margin:0", text: `Showing the first ${TABLE_ROWS} rows.` }) : null, note);
  }
  return el("div", { class: "stack", style: "gap:8px" }, el("pre", { class: "preview-text", text: text || "(empty file)" }), note);
}

/* ------------------------------------------------------------ the dialog */
let previewUrl = null;
function previewMessage(text) {
  return el("div", { class: "card empty" }, icon("file", 40), el("b", { text }), el("p", { text: "Download the file to open it in its own program." }));
}
async function previewFile(f) {
  if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; }
  const close = () => { if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; } closeLayer(); };
  const area = el("div", { class: "stack", style: "flex:1;min-height:0;gap:12px" }, el("p", { class: "muted", text: "Opening…" }));
  openModal({ title: f.name, viewer: true, body: area, foot: [
    el("a", { class: "btn", href: "/api/file/" + f.id }, icon("download", 16), "Download"),
    el("button", { class: "btn primary", text: "Close", onclick: close })] });
  try {
    const res = await fetch("/api/file/" + f.id, { headers: headers(), credentials: "same-origin" });
    if (!res.ok) throw new Error("The file couldn't be opened.");
    const bytes = new Uint8Array(await res.arrayBuffer());
    const ext = extension(f.name);
    let view;
    if (ext === "pdf" || startsWith(bytes, "%PDF")) {
      previewUrl = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
      view = el("iframe", { class: "preview-frame", src: previewUrl, title: f.name });
    } else if (IMAGE_TYPES[ext]) {
      previewUrl = URL.createObjectURL(new Blob([bytes], { type: IMAGE_TYPES[ext] }));
      view = el("img", { class: "preview-image", src: previewUrl, alt: f.name });
    } else if (ext === "docx" || ext === "docm") view = await previewWord(bytes);
    else if (ext === "xlsx" || ext === "xlsm") view = await previewExcel(bytes);
    else if (ext === "pptx") view = await previewSlides(bytes);
    else if (TEXT_TYPES.includes(ext)) view = previewText(bytes, ext);
    else view = previewMessage(["doc", "xls", "ppt", "msg"].includes(ext)
      ? `Older Office files (.${ext}) can't be previewed here.` : `There's no preview for .${ext || "this type of"} file.`);
    if (ui.modal?.body === area) area.replaceChildren(view);
  } catch (e) {
    if (ui.modal?.body === area) area.replaceChildren(previewMessage(e.message));
  }
}
