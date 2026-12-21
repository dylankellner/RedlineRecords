"use strict";
/* Assure18 core: vocabulary, glossary, helpers, state, dialogs and form widgets shared by both workspaces. */

/* ============================================================ vocabulary */
const RATINGS = {
  majNC: { name: "Major non-conformity", short: "Major", tone: "red",
    help: "A requirement is not met, or a control has broken down. It must be fixed before certification is gained or kept." },
  minNC: { name: "Minor non-conformity", short: "Minor", tone: "orange",
    help: "A requirement is only partly met. It needs a corrective action." },
  AOC: { name: "Area of concern", short: "Concern", tone: "amber",
    help: "A one-off lapse. Not a breakdown yet, but it may become a non-conformity if left." },
  OFI: { name: "Opportunity for improvement", short: "Improvement", tone: "blue",
    help: "Nothing is wrong, but a change would help the system work better." },
};
const FINDING_STATUSES = ["Open", "In progress", "Ready to close", "Closed"];
const FINDING_STATUS_HELP = { "Open": "Not started", "In progress": "Being worked on", "Ready to close": "Done, waiting for sign-off", "Closed": "Fixed and verified" };
const FINDING_TONE = { "Open": "red", "In progress": "amber", "Ready to close": "blue", "Closed": "green" };
const STATUSES = ["Not requested", "Requested", "Received", "Accepted"];
const STATUS_HELP = { "Not requested": "Nobody has been asked yet", "Requested": "Asked, waiting for it",
  "Received": "File provided, not yet checked", "Accepted": "Checked and suitable" };
const STATUS_TONE = { "Not requested": "", "Requested": "amber", "Received": "blue", "Accepted": "green" };
const EVIDENCE_TYPES = [
  ["1", "Technical: system settings, logs or reports produced by the system"],
  ["2", "Operational record: completed forms, tickets, minutes, sign-offs"],
  ["3", "Physical: access logs, visitor books, disposal certificates"],
  ["4", "Document: a policy, standard, plan or procedure"],
  ["5", "Observation: someone saw it happen"],
  ["6", "Interview: someone said so"],
];
const E8_OUTCOMES = [
  ["Not assessed", "Not looked at yet."],
  ["Effective", "The control works as the statement describes."],
  ["Alternate control", "A different control achieves the same result. Describe it below."],
  ["Ineffective", "The control is missing or does not work."],
  ["No visibility", "Not enough information to tell."],
  ["Not applicable", "The statement does not apply here. Say why below: the return counts it as met."],
];
const E8_MET = ["Effective", "Alternate control", "Not applicable"];
const E8_QUALITY = [
  ["Excellent evidence", "The control was tested by simulating the activity."],
  ["Good evidence", "Settings were checked in the live system."],
  ["Fair evidence", "A report or copy of the settings was checked."],
  ["Poor evidence", "Only a policy or someone's word."],
];
const ASD_RATINGS = ["Not assessed", "Not effective", "Partially effective", "Fully effective"];
const AUDIT_TYPES = { self: "Self-assurance", internal: "Internal independent audit (ISO 27001 lead auditor)",
  external: "External independent audit (ISO 27001 lead auditor)", certification: "ISO 27001 certification" };
const AUDIT_TYPE_HELP = {
  self: "Your own staff check the ISMS. Lowest level of assurance.",
  internal: "Done by people in your organisation who are independent of the ISMS and hold ISO 27001 lead auditor qualifications.",
  external: "Done by an independent firm with ISO 27001 lead auditors.",
  certification: "An accredited certification body audits for an ISO 27001 certificate.",
};
const SIZES = ["Very small <=25", "Small >25, <=200", "Medium >200, <=1000", "Large >1000, <=5000", "Very large >5000"];
const SIZE_LABEL = s => ({ "Very small <=25": "Very small (up to 25 staff)", "Small >25, <=200": "Small (26 to 200 staff)",
  "Medium >200, <=1000": "Medium (201 to 1,000 staff)", "Large >1000, <=5000": "Large (1,001 to 5,000 staff)",
  "Very large >5000": "Very large (over 5,000 staff)" })[s] || s;
const ROLES = {
  department: ["Department team", "Preparing my organisation for its IS18 audit", "folder"],
  internal: ["Internal auditor", "Auditing my own organisation, independent of the ISMS", "eye"],
  external: ["External auditor", "Auditing a department as an independent firm", "eye"],
};

/* Plain-English definitions. Terms in the interface open these on click. */
const GLOSS = {
  "IS18": "The Queensland Government's Information and cyber security policy. Version 10.0.0 was issued on 17 June 2026 and sets five requirements every department must meet.",
  "ISMS": "Information security management system: the policies, roles, risk processes and reviews an organisation uses to manage security. IS18 requires one based on ISO 27001.",
  "ISO 27001": "The international standard for an ISMS. Clauses 4 to 10 are the management requirements; Annex A lists 93 security controls. The 2022 version is current, with a 2024 amendment adding climate change to clauses 4.1 and 4.2.",
  "Annex A": "The list of 93 security controls in ISO 27001, numbered A.5 (organisational), A.6 (people), A.7 (physical) and A.8 (technological).",
  "Statement of Applicability": "A document listing every Annex A control, whether it applies to your organisation, why, and whether it is in place. Often called the SoA. Your information security manager usually owns it.",
  "Essential Eight": "Eight technical strategies from the Australian Signals Directorate (ASD), such as patching and multi-factor authentication. Each has maturity levels 1 to 3. IS18 and the annual return use it.",
  "ASD Essentials": "ASD's newer model (October 2026) that succeeds the Essential Eight. It is here for readiness only: IS18 still reports on the Essential Eight.",
  "Maturity level": "How fully an Essential Eight strategy is in place. Level 1 is basic and level 3 is strongest. A strategy reaches a level only when every statement up to that level is met. Your department sets a target.",
  "Major non-conformity": RATINGS.majNC.help, "Minor non-conformity": RATINGS.minNC.help,
  "Area of concern": RATINGS.AOC.help, "Opportunity for improvement": RATINGS.OFI.help,
  "Evidence": "Records that show a control exists and works, such as policies, minutes, system reports or screenshots. A document alone shows a control is designed, not that it operates.",
  "Evidence type": "The kind of proof, from strongest to weakest: technical, operational record, physical, document, observation, interview. The annual return asks for the highest level held.",
  "Evidence quality": "For the Essential Eight only: excellent (tested), good (live settings checked), fair (a report checked) or poor (a policy or someone's word). It is a different scale from evidence type.",
  "QGEA frameworks": "Queensland Government Enterprise Architecture frameworks that IS18 requirement 3 refers to: QGISCF, DES and QGAF.",
  "QGISCF": "Queensland Government Information Security Classification Framework: how information is classified (OFFICIAL, SENSITIVE, PROTECTED) and labelled. Usually owned by information management or records.",
  "DES": "The Queensland Government data encryption standard: when and how information must be encrypted. Usually owned by ICT security or architecture.",
  "QGAF": "Queensland Government Authentication Framework: how strongly people and systems must prove who they are. Usually owned by the identity and access team.",
  "Classification": "How sensitive information is under the QGISCF. OFFICIAL is most routine business information; SENSITIVE needs extra care; PROTECTED is the highest and needs approved systems. If unsure, check the marking on the document or ask your information security team.",
  "Business impact level": "A rating of how badly the organisation would be hurt if a system's information were disclosed, altered or unavailable. IS18 expects assurance to match it. Often recorded in the system register as BIL.",
  "Annual return": "The yearly IS18 submission for the financial year ending 30 June, due by 30 September, endorsed through the audit and risk committee and sent to the Cyber Security Unit.",
  "Cyber Security Unit": "The Queensland Government team that runs IS18 reporting and receives the annual return. Often called the CSU.",
  "Accountable officer": "The Director-General or equivalent, who must obtain assurance that security risks are managed.",
  "Audit scope": "Which clauses and controls this year's audit covers. Leaving one out is allowed, but record why.",
  "Request pack": "An encrypted file (.a18) the auditor sends to the department listing what they need. The department opens it in Assure18 with the engagement passphrase.",
  "Response pack": "A file the department sends back with the requested files and notes. Each file carries a fingerprint so the auditor can tell if it changed on the way.",
  "Feedback pack": "A file the auditor sends back saying which items meet the requirement and, for those that don't, why and what would.",
  "Root cause": "The underlying reason a problem happened, not just the symptom. ISO 27001 clause 10.2 asks for it so the fix stops it recurring.",
  "Repeat finding": "A finding raised again against the same control as last year. Auditors often raise the rating when a problem repeats.",
};
const GLOSSARY_ORDER = ["IS18", "ISMS", "ISO 27001", "Annex A", "Statement of Applicability", "Audit scope", "Essential Eight", "ASD Essentials",
  "Maturity level", "Major non-conformity", "Minor non-conformity", "Area of concern", "Opportunity for improvement", "Repeat finding", "Root cause",
  "Evidence", "Evidence type", "Evidence quality", "Classification", "Business impact level", "QGEA frameworks", "QGISCF", "DES", "QGAF",
  "Annual return", "Cyber Security Unit", "Accountable officer", "Request pack", "Response pack", "Feedback pack"];

/* ============================================================ helpers */
const SVGNS = "http://www.w3.org/2000/svg";
const ICONS = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10", link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1", folder: "M3 6h6l2 2h10v11H3z", flag: "M5 21V4M5 4h11l-2 4 2 4H5",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", landmark: "M3 10h18M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 21h18M12 3l9 5H3z",
  list: "M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01", file: "M6 3h8l5 5v13H6zM14 3v5h5M9 13h7M9 17h7",
  settings: "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4",
  help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9.2a2.6 2.6 0 1 1 3.6 2.4c-.7.3-1.1.9-1.1 1.6v.4M12 17h.01",
  upload: "M12 16V4M7 9l5-5 5 5M4 20h16", download: "M12 4v12M7 11l5 5 5-5M4 20h16", check: "M5 12l5 5 9-10",
  alert: "M12 3l10 18H2zM12 10v5M12 18h.01", clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2", x: "M6 6l12 12M18 6L6 18",
  chev: "M9 6l6 6-6 6", mail: "M3 5h18v14H3zM3 6l9 7 9-7", copy: "M8 8h12v12H8zM4 16V4h12",
  print: "M6 9V3h12v6M6 18H4v-7h16v7h-2M6 14h12v7H6z", search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5-5",
  plus: "M12 5v14M5 12h14", trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
  calendar: "M4 5h16v16H4zM4 10h16M8 3v4M16 3v4", arrow: "M5 12h14M13 6l6 6-6 6", lock: "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5h.01", bulb: "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3z",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", send: "M4 12l16-8-6 16-2-7z",
  inbox: "M3 13l3-8h12l3 8v6H3zM3 13h5l1 3h6l1-3h5", history: "M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2",
  swap: "M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7", chart: "M4 20h16M7 16v-5M12 16V6M17 16v-8",
  image: "M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5M15 9.5h.01", archive: "M3 4h18v4H3zM5 8v12h14V8M10 12h4",
};
function icon(name, size = 18) {
  const svg = document.createElementNS(SVGNS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: size, height: size, fill: "none", stroke: "currentColor",
    "stroke-width": "1.9", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false" })) svg.setAttribute(k, v);
  const path = document.createElementNS(SVGNS, "path");
  path.setAttribute("d", ICONS[name]);
  svg.append(path);
  return svg;
}
function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node[k] = v;
    else if (k in node && !k.includes("-") && k !== "list") node[k] = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat(Infinity).filter(k => k !== null && k !== undefined && k !== false));
  return node;
}
const plural = (n, word, many = word + "s") => `${n} ${n === 1 ? word : many}`;
const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
const today = () => new Date().toLocaleDateString("en-CA");
const auDate = iso => iso ? new Date(iso.length === 10 ? iso + "T00:00:00" : iso).toLocaleDateString("en-AU", { day: "numeric", month: "short", year: "numeric" }) : "";
const daysUntil = iso => Math.round((new Date(iso + "T00:00:00") - new Date(today() + "T00:00:00")) / 86400000);
const addDays = (n, from = today()) => { const d = new Date(from + "T00:00:00"); d.setDate(d.getDate() + n); return d.toLocaleDateString("en-CA"); };
const monthsOld = iso => (new Date(today()) - new Date(iso)) / (30.44 * 86400000);
const pill = (text, tone = "", extra = "") => el("span", { class: `pill ${tone} ${extra}`, text });
const uid = () => crypto.randomUUID().replaceAll("-", "").slice(0, 20);
function bar(parts, label) {
  return el("div", { class: "bar", role: "img", "aria-label": label || parts.map(p => `${p[0]}%`).join(", ") },
    parts.filter(p => p[0] > 0).map(([w, cls]) => el("span", { class: cls, style: `width:${w}%` })));
}
function currentFY() {
  const t = new Date(today() + "T00:00:00"), y = t.getMonth() >= 6 ? t.getFullYear() : t.getFullYear() - 1;
  return [`${y}-07-01`, `${y + 1}-06-30`];
}

/* ============================================================ state */
let S;
const ui = { route: "home", drawer: null, modal: null, areaFilter: "", statusFilter: "", search: "", findingView: "open",
  findingSource: "all", open: new Set(), plan: null, allLevels: false, reqView: "all", inboxView: "all" };
const rec = key => S.records[key] || {};
const org = () => rec("setting:org");
const role = () => rec("setting:role").value || "";
const isAuditor = () => ["internal", "external"].includes(role());
const framework = () => rec("setting:framework").value || "e8";
const e8Target = () => rec("setting:e8target").value || "";
const filesFor = id => S.files.filter(f => f.evidence_id === id);
const evidenceItems = () => S.libraries.evidence.items;
const evidenceItem = id => evidenceItems().find(i => i.id === id);
const statusOf = id => rec("req:" + id).status || "Not requested";
const held = id => ["Received", "Accepted"].includes(statusOf(id));
const recordsWith = prefix => Object.entries(S.records).filter(([k]) => k.startsWith(prefix)).map(([key, v]) => ({ ...v, key }));
const findings = () => recordsWith("finding:");
const isOpen = f => f.status !== "Closed";
const isLate = f => isOpen(f) && f.due && f.due < today();
const sourceOf = f => f.source || "previous";
const reqOverdue = id => { const r = rec("req:" + id); return r.due && r.due < today() && !held(id); };

/* Your name comes from your account. Tips are a preference kept in this browser. */
const myName = () => S?.me?.name || "";
const isOwner = () => S?.me?.role === "owner";
const tipsOn = () => localStorage.getItem("assure18.tips") !== "off";

let pending = 0;
function saving(delta) {
  pending += delta;
  const node = document.getElementById("save-state");
  if (!node) return;
  node.classList.toggle("busy", pending > 0);
  node.lastChild.textContent = pending > 0 ? "Saving…" : "All changes saved";
}
const headers = () => ({ "X-Assure18": "1" });
/** Sessions end after 30 minutes idle. When that happens, go back to sign in rather than fail silently. */
function signedOut(res) {
  if (res.status !== 401) return false;
  location.assign("/signin");
  return true;
}
async function api(url, options = {}) {
  const res = await fetch(url, { ...options, headers: { ...headers(), ...(options.headers || {}) }, credentials: "same-origin" });
  if (signedOut(res)) throw new Error("Your session ended. Sign in again.");
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || res.statusText);
  return body;
}
async function save(key, value) {
  saving(1);
  try {
    await api("/api/record", { method: "PUT", body: JSON.stringify({ key, value }) });
    S.records[key] = value;
    return true;
  } catch (e) { toast("Not saved: " + e.message, "error"); return false; }
  finally { saving(-1); }
}
const update = (key, changes) => save(key, { ...rec(key), ...changes }).then(() => render());
async function removeRecord(key) { await api("/api/record?" + new URLSearchParams({ key }), { method: "DELETE" }); }
async function reload() { S = await api("/api/state"); render(); }

function toast(message, kind = "") {
  const node = el("div", { class: "toast " + kind, role: kind === "error" ? "alert" : "status" },
    icon(kind === "error" ? "alert" : "check", 16), message);
  document.getElementById("toasts").append(node);
  setTimeout(() => node.remove(), kind === "error" ? 7000 : 2800);
}
async function saveBlob(res, fallbackName) {
  const name = (res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || fallbackName;
  const a = el("a", { href: URL.createObjectURL(await res.blob()), download: name });
  document.body.append(a); a.click(); a.remove();
  return name;
}
async function download(url, fallbackName, method = "GET", body) {
  try {
    const res = await fetch(url, { method, body, headers: { ...headers(), ...(body ? { "Content-Type": "application/json" } : {}) }, credentials: "same-origin" });
    if (signedOut(res)) return false;
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
    const name = await saveBlob(res, fallbackName);
    toast(`${name} downloaded`);
    return true;
  } catch (e) { toast("Could not create the file: " + e.message, "error"); return false; }
}

/* ============================================================ derived */
function criteria() {
  const L = S.libraries, tag = (list, kind, label) => list.criteria.map(c => ({ ...c, kind, label: label(c) }));
  return [
    ...tag(L.is18, "IS18", c => c.id),
    ...tag(L["iso27001-clauses"], "ISO 27001 clauses", c => "Clause " + c.reference),
    ...tag(L["iso27001-annex-a"], "Annex A controls", c => c.reference),
    ...(framework() === "e8"
      ? tag(L["essential-eight"], "Essential Eight", c => `${c.strategy} ML${c.maturityLevel.replace("Level ", "")}`)
      : tag(L["asd-essentials"], "ASD Essentials", c => c.principle)),
  ];
}
const isoControls = () => [...S.libraries["iso27001-clauses"].criteria, ...S.libraries["iso27001-annex-a"].criteria];
const normaliseControl = text => String(text || "").trim().replace(/^clause\s*/i, "").replace(/^a[ .]*(?=\d)/i, "A.").replace(/\.$/, "");
function matchControls(text) {
  const t = normaliseControl(text), all = isoControls();
  const exact = all.filter(c => c.reference === t);
  return exact.length || !t ? exact : all.filter(c => c.reference.startsWith(t + "."));
}
const controlDatalist = id => el("datalist", { id }, isoControls().map(c => el("option", { value: c.reference, text: c.title })));
function controlHint(value) {
  const controls = matchControls(value), exact = controls.length === 1 && controls[0].reference === normaliseControl(value);
  return !value ? "Start typing a number, or pick from the list." : exact ? `${controls[0].reference} ${controls[0].title}` :
    controls.length ? `Covers ${plural(controls.length, "control")}. Use one exact number so it can be counted.` : "Not recognised. Use an ISO 27001:2022 number such as 9.2.1 or A.5.15.";
}

/* ============================================================ glossary terms and tips */
let termSeq = 0;
/** A word with a dotted underline that opens its plain-English definition. */
function term(label, key = label) {
  const def = GLOSS[key];
  if (!def) return label;
  const id = "term-" + (++termSeq);
  const btn = el("button", { type: "button", class: "term", popovertarget: id }, label, el("span", { class: "sr", text: " (definition)" }));
  const pop = el("span", { id, popover: "auto", class: "term-pop", role: "note" }, el("b", { text: key }), el("p", { text: def }));
  pop.addEventListener("toggle", e => {
    if (e.newState !== "open") return;
    const r = btn.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(r.left, innerWidth - pop.offsetWidth - 8)) + "px";
    const below = r.bottom + 6, above = r.top - pop.offsetHeight - 6;
    pop.style.top = (below + pop.offsetHeight < innerHeight - 8 || above < 8 ? below : above) + "px";
  });
  return el("span", {}, btn, pop);
}
/** A collapsed hint: present for those who want it, out of the way for those who don't. */
function tip(title, ...body) {
  return el("details", { class: "tip" }, el("summary", {}, icon("bulb", 16), title), el("div", { class: "tip-body" }, body));
}
const tipList = pairs => el("dl", {}, pairs.filter(p => p[1]).map(([k, v]) => [el("dt", { text: k }), el("dd", {}, v)]));

/* ============================================================ focus, layers and dialogs */
const FOCUSABLE = "input,select,textarea,button,a[href],summary,[tabindex]";
/* Re-rendering replaces the page, so focus and the text cursor are put back where they were. */
function keepFocus(container, draw) {
  const active = document.activeElement;
  let index = -1, start = null, end = null;
  if (active && container.contains(active)) {
    index = [...container.querySelectorAll(FOCUSABLE)].indexOf(active);
    try { start = active.selectionStart; end = active.selectionEnd; } catch { /* not a text field */ }
  }
  draw();
  const target = index >= 0 ? container.querySelectorAll(FOCUSABLE)[index] : null;
  if (target) {
    target.focus({ preventScroll: true });
    try { if (start !== null) target.setSelectionRange(start, end); } catch { /* not a text field */ }
  }
}

let lastFocus = null;
function closeLayer() { ui.drawer = null; ui.modal = null; renderLayer(); lastFocus?.focus?.(); }
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && (ui.drawer || ui.modal) && !document.querySelector(":popover-open")) {
    if (ui.modal && ui.drawer) { ui.modal = null; renderLayer(); } else closeLayer();
  }
});
function openDrawer(drawer) { lastFocus = document.activeElement; ui.drawer = drawer; renderLayer(true); }
function openModal(modal) { if (!ui.drawer) lastFocus = document.activeElement; ui.modal = modal; renderLayer(true); }

function renderLayer(focus) {
  const layer = document.getElementById("layer");
  const scroll = layer.querySelector(".drawer-body")?.scrollTop || 0;
  // A panel or dialog that is already open is redrawn in place: its opening animation only plays when it first opens,
  // so saving a field or pressing a button doesn't make the screen flash.
  const steady = { drawer: !!layer.querySelector(".drawer"), modal: !!layer.querySelector(".modal") };
  const still = open => open ? " steady" : "";
  const parts = [];
  if (ui.drawer) {
    const d = DRAWERS[ui.drawer.type](ui.drawer.id);
    if (!d) ui.drawer = null;
    else parts.push(el("div", { class: "scrim" + still(steady.drawer), onclick: closeLayer }),
      el("aside", { class: "drawer" + still(steady.drawer), role: "dialog", "aria-modal": "true", "aria-labelledby": "drawer-title", inert: ui.modal ? true : null },
        el("div", { class: "drawer-head" }, el("div", { style: "flex:1;min-width:0" }, d.eyebrow ? el("div", { class: "tiny muted", text: d.eyebrow }) : null,
          el("h2", { id: "drawer-title", text: d.title }), d.sub ? el("div", { class: "row", style: "margin-top:8px" }, d.sub) : null),
          el("button", { class: "icon-btn", "aria-label": "Close panel", onclick: closeLayer }, icon("x", 20))),
        el("div", { class: "drawer-body" }, d.body)));
  }
  if (ui.modal) {
    const m = ui.modal;
    parts.push(el("div", { class: "scrim top" + still(steady.modal), onclick: m.locked ? null : () => { ui.modal = null; renderLayer(); } }),
      el("div", { class: "modal" + (m.wide ? " wide" : "") + (m.viewer ? " viewer" : "") + still(steady.modal), role: m.alert ? "alertdialog" : "dialog", "aria-modal": "true", "aria-labelledby": "modal-title" },
        el("div", { class: "modal-body" }, el("h2", { id: "modal-title", text: m.title }), typeof m.body === "function" ? m.body() : m.body),
        m.foot ? el("div", { class: "modal-foot" }, typeof m.foot === "function" ? m.foot() : m.foot) : null));
  }
  keepFocus(layer, () => layer.replaceChildren(...parts));
  // Everything behind an open panel or dialog is taken out of reach of the keyboard and screen readers.
  document.querySelector(".app").inert = parts.length > 0;
  const body = layer.querySelector(".drawer-body");
  if (body) body.scrollTop = scroll;
  if (focus) {
    const target = ui.modal ? layer.querySelector(ui.modal.focus || ".modal input:not([type=checkbox]):not([type=radio]), .modal textarea, .modal select, .modal-foot .primary")
      : layer.querySelector(".drawer .icon-btn");
    target?.focus();
  }
}
function confirmBox(title, message, action, danger = true) {
  return new Promise(resolve => openModal({ title, alert: true, focus: ".modal-foot .cancel", body: el("p", { text: message }),
    foot: [el("button", { class: "btn cancel", text: "Cancel", onclick: () => { ui.modal = null; renderLayer(); lastFocus?.focus?.(); resolve(false); } }),
      el("button", { class: "btn primary", style: danger ? "background:var(--red);border-color:var(--red)" : "", text: action,
        onclick: () => { ui.modal = null; renderLayer(); resolve(true); } })] }));
}
/* ------------------------------------------------------------ encrypted packs (see packs.js) */
/** The engagement passphrase this workspace has saved, if any. */
function savedPhrase() {
  if (isAuditor()) return rec("aud:packphrase").phrase || "";
  const saved = rec("setting:packphrase");
  return saved.engagementId && saved.engagementId === rec("setting:engagement").id ? saved.phrase : "";
}
async function keepPhrase(phrase) {
  if (normalisePhrase(phrase) === normalisePhrase(savedPhrase())) return;
  if (isAuditor()) await save("aud:packphrase", { phrase });
  else await save("setting:packphrase", { phrase, engagementId: rec("setting:engagement").id });
}
function phraseBlock(phrase, what = "Passphrase") {
  return el("div", { class: "row", style: "gap:10px;align-items:center" },
    el("code", { class: "phrase", text: phrase }),
    el("button", { class: "btn small", type: "button", onclick: async () => {
      try { await navigator.clipboard.writeText(phrase); toast(`${what} copied`); } catch { toast(`Select the ${what.toLowerCase()} and copy it`, "error"); } } }, "Copy"));
}
/** The auditor's first pack: create the engagement passphrase and say how to share it. */
function createPhrase() {
  const phrase = newPassphrase();
  return new Promise(resolve => openModal({ title: "Create the engagement passphrase", body: [
    el("p", { style: "margin:0" }, "Packs are encrypted so only the department can open them. Give them this passphrase once, by phone or text message. Never send it with a pack."),
    phraseBlock(phrase),
    el("p", { class: "small muted", style: "margin:0" }, "Every pack for this engagement uses it, in both directions. You'll find it again in Engagement settings.")],
    foot: [el("button", { class: "btn", text: "Cancel", onclick: () => { closeLayer(); resolve(""); } }),
      el("button", { class: "btn primary", text: "I've noted it, create the pack", onclick: async () => { closeLayer(); await keepPhrase(phrase); resolve(phrase); } })] }));
}
async function askPhrase(why) {
  const answer = await formBox({ title: "Enter the engagement passphrase", intro: why, action: "Continue",
    fields: [{ name: "phrase", label: "Passphrase", required: true, placeholder: "XXXX-XXXX-XXXX-XXXX-XXXX-XXXX",
      hint: isAuditor() ? "It's in Engagement settings." : "Your auditor gave it to you separately from the pack, such as by phone or text message." }] });
  return answer?.phrase?.trim() || "";
}
/** Creates a pack on the server, then encrypts and saves it in the browser. */
async function sendPack(url, fallbackName, kind) {
  let phrase = savedPhrase();
  if (!phrase) phrase = isAuditor() ? await createPhrase()
    : await askPhrase("Response packs are encrypted with the passphrase your auditor gave you.");
  if (!phrase) return false;
  try {
    const res = await fetch(url, { method: "POST", headers: headers(), credentials: "same-origin" });
    if (signedOut(res)) return false;
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.statusText);
    const name = ((res.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || fallbackName).replace(/\.[a-z]+$/i, "") + ".a18";
    const sealed = await sealPack(new Uint8Array(await res.arrayBuffer()), phrase, kind !== "response");
    if (!isAuditor()) await keepPhrase(phrase);
    const a = el("a", { href: URL.createObjectURL(new Blob([sealed], { type: "application/octet-stream" })), download: name });
    document.body.append(a); a.click(); a.remove();
    toast(`${name} downloaded, encrypted`);
    await reload();
    packNext(kind);
    return true;
  } catch (e) { toast("Could not create the pack: " + e.message, "error"); return false; }
}
/** Decrypts a pack in the browser, then imports it. Unencrypted packs from older versions need a confirmation. */
async function receivePack(url, file, done) {
  try {
    let bytes = new Uint8Array(await file.arrayBuffer());
    if (isSealedPack(bytes)) {
      let phrase = savedPhrase(), problem = "";
      for (;;) {
        if (!phrase) phrase = await askPhrase(problem || "Packs are encrypted. Enter the passphrase for this engagement to open it.");
        if (!phrase) return;
        try { bytes = await openPack(bytes, phrase); break; } catch (e) {
          problem = phrase === savedPhrase()
            ? "The passphrase saved here didn't open this pack. It may be for a new engagement, or the sender may have created a new passphrase. Enter the one they gave you."
            : e.message;
          phrase = "";
        }
      }
      const res = await fetch(url, { method: "POST", headers: headers(), body: bytes, credentials: "same-origin" });
      if (signedOut(res)) return;
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.error || res.statusText);
      await reload();
      await keepPhrase(phrase);
      return done(body);
    }
    if (!await confirmBox("This pack isn't encrypted", "It may have been read or changed on the way. Import it only if it came straight from someone you trust, through an approved channel.", "Import anyway", false)) return;
    const res = await fetch(url, { method: "POST", headers: headers(), body: bytes, credentials: "same-origin" });
    if (signedOut(res)) return;
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.error || res.statusText);
    await reload();
    done(body);
  } catch (e) { toast(e.message, "error"); }
}
const PACK_FILES = ".a18,.json,.zip,application/json,application/zip";

/* ------------------------------------------------------------ linked workspaces
 * When the auditor and the department both use Assure18 on the same site, their workspaces can be linked. Packs then go
 * straight from one to the other when someone presses Send, through the same checks as a pack file. */
const LINK_SENT = {
  requests: r => `${plural(r.added + r.updated, "request")} delivered to ${r.partner}`,
  feedback: r => `Feedback delivered to ${r.partner}: ${r.accepted} accepted, ${r.returned} returned`,
  response: r => `${plural(r.updated, "response")} and ${plural(r.files, "file")} delivered to ${r.partner}`,
};
/** Send directly when linked, otherwise create an encrypted pack file. */
async function sendOut(url, fallbackName, kind) {
  if (!S.link) return sendPack(url, fallbackName, kind);
  try {
    const result = await api("/api/link/send/" + kind, { method: "POST" });
    toast(LINK_SENT[kind](result));
    if (result.problems?.length) toast(result.problems[0], "error");
    await reload();
    return true;
  } catch (e) { toast("Could not send: " + e.message, "error"); return false; }
}
const sendLabel = (linked, unlinked) => S.link ? linked : unlinked;
function linkedNote() {
  if (!S.link) return null;
  return el("div", { class: "callout good", style: "margin-bottom:16px" }, icon("link"),
    el("p", {}, "Linked to ", el("b", { text: S.link.partner }), ` (${S.link.partnerKind.toLowerCase()}). `,
      isAuditor() ? "Requests and feedback go straight to their workspace when you send them, and their responses arrive here."
        : "Your responses go straight to their workspace when you send them, and their requests and feedback arrive here.",
      " No files or passphrases needed. ", el("a", { href: isAuditor() ? "#/a-settings" : "#/settings", text: "Manage the link" })));
}
async function createLinkCode() {
  try {
    const { code, expires } = await api("/api/link/code", { method: "POST" });
    await reload();
    openModal({ title: "Link code created", body: el("div", { class: "stack" },
      el("p", { style: "margin:0", text: "Give this code to the owner of the department's Assure18 workspace. They choose Enter a link code under Settings, or under Auditor requests before any requests arrive." }),
      phraseBlock(code, "Code"),
      el("p", { class: "small muted", style: "margin:0", text: `It works once, until ${auDate(expires.slice(0, 10))}. It is shown only now, so copy it before closing. Give it by phone, text message or email to someone you know.` }),
      el("p", { class: "small muted", style: "margin:0", text: "Once linked, your requests and feedback go straight to their workspace, and they send responses straight to yours. Neither side can see anything else in the other's workspace." })),
      foot: [el("button", { class: "btn primary", text: "Done", onclick: closeLayer })] });
  } catch (e) { toast(e.message, "error"); }
}
async function enterLinkCode() {
  const answer = await formBox({ title: "Link to your auditor", action: "Link",
    intro: "If your auditor uses Assure18 on this site, they can link their workspace to yours. Responses then go straight to them when you send, with no files to pass around.",
    fields: [{ name: "code", label: "Link code from your auditor", required: true, placeholder: "XXXXX-XXXXX-XXXXX-XXXXX",
      hint: "The auditor creates it under Engagement. Check who it's from before you link: they'll receive whatever you send." }] });
  if (!answer?.code) return;
  try {
    const link = await api("/api/link/accept", { method: "POST", body: JSON.stringify({ code: answer.code }) });
    toast(`Linked to ${link.partner}`);
    await reload();
  } catch (e) { toast(e.message, "error"); }
}
async function unlinkWorkspaces() {
  if (!await confirmBox(`Unlink from ${S.link.partner}?`, "Nothing already sent is removed from either workspace. After this, packs are sent as encrypted files again, until you link again.", "Unlink", false)) return;
  try { await api("/api/link", { method: "DELETE" }); toast("Unlinked"); await reload(); } catch (e) { toast(e.message, "error"); }
}
function linkCard() {
  const owner = S.me.role === "owner", link = S.link;
  const body = link
    ? [el("p", { style: "margin:0" }, "Linked to ", el("b", { text: link.partner }), ` (${link.partnerKind.toLowerCase()}) since ${auDate(link.since.slice(0, 10))}.`),
      el("p", { class: "small muted", style: "margin:0", text: isAuditor()
        ? "Requests and feedback go straight to their workspace when you send them. Their responses arrive here when they send them. You can't see anything else in their workspace, and they can't see yours."
        : "Responses go straight to the auditor when you send them, and only the items you mark ready. Their requests and feedback arrive here. They can't see anything else in your workspace." }),
      owner ? el("div", {}, el("button", { class: "btn", onclick: unlinkWorkspaces }, icon("link", 16), "Unlink")) : null]
    : isAuditor()
      ? [el("p", { style: "margin:0", text: "If the department uses Assure18 on this same site, link your workspaces. Requests, responses and feedback then go straight between them when either side presses Send, with no files or passphrases." }),
        S.linkCode ? el("p", { class: "small", style: "margin:0", text: `A link code is waiting to be used, until ${auDate(S.linkCode.slice(0, 10))}. Codes are shown only once, so create a new one if it was lost.` }) : null,
        owner ? el("div", { class: "row" }, el("button", { class: "btn", onclick: createLinkCode }, icon("link", 16), S.linkCode ? "Create a new code" : "Create a link code"),
          S.linkCode ? el("button", { class: "btn", onclick: async () => { await api("/api/link/code", { method: "DELETE" }); toast("Code cancelled"); reload(); } }, "Cancel the code") : null) : null]
      : [el("p", { style: "margin:0", text: "If your auditor uses Assure18 on this same site, link your workspace to theirs. Responses then go straight to them when you send, with no files or passphrases." }),
        owner ? el("div", {}, el("button", { class: "btn", onclick: enterLinkCode }, icon("link", 16), "Enter a link code")) : null];
  return el("div", { class: "card card-pad stack" }, el("h2", { text: isAuditor() ? "Link to the department" : "Link to your auditor" }), body,
    owner ? null : el("p", { class: "small muted", style: "margin:0", text: "Only the workspace owner can link or unlink." }));
}

/** View or change the engagement passphrase. */
function phraseCard() {
  const current = savedPhrase();
  const change = async () => {
    if (isAuditor()) {
      if (current && !await confirmBox("Create a new passphrase?", "Packs you've already sent still need the old one. Give the department the new passphrase before sending them another pack.", "Create new", false)) return;
      await keepPhrase(newPassphrase());
    } else {
      const phrase = await askPhrase("Enter the passphrase your auditor gave you for this engagement.");
      if (phrase) await keepPhrase(phrase);
    }
    render();
  };
  return el("div", { class: "card card-pad stack" }, el("h2", { text: "Pack passphrase" }),
    el("p", { style: "margin:0" }, isAuditor()
      ? "Every pack for this engagement is encrypted with this passphrase. Give it to the department once, by phone or text message, never in the same message as a pack."
      : "Your auditor gave you this. It opens their packs and encrypts your responses."),
    current ? phraseBlock(current) : el("p", { class: "muted", style: "margin:0", text: isAuditor() ? "Not created yet. It's created when you send your first pack, or now." : "Not saved yet. You'll be asked for it when you import your first pack." }),
    el("div", {}, el("button", { class: "btn", onclick: change }, icon("lock", 16),
      isAuditor() ? (current ? "Create a new passphrase" : "Create passphrase") : (current ? "Change passphrase" : "Enter passphrase"))));
}
function phraseDialog() {
  openModal({ title: "Engagement passphrase", body: phraseCard(), foot: [el("button", { class: "btn primary", text: "Close", onclick: closeLayer })] });
}

/** After a pack downloads: what the file is and what to do with it, so a download isn't a dead end. */
const PACK_NEXT = {
  requests: ["Request pack downloaded", "department", [
    "Send the file to your contact at the department, by email or a file transfer service your organisations approve.",
    "Give them the engagement passphrase separately, by phone or text message, if they don't have it yet.",
    "They import it in Assure18 under Auditor requests, gather the evidence and send you a response pack.",
    "Import their response pack in step 2 on this page to review what they sent."]],
  feedback: ["Feedback pack downloaded", "department", [
    "Send the file to the department. They open it with the engagement passphrase they already have.",
    "They import it under Auditor requests and see each verdict, with your reasons and what's still needed.",
    "Anything you marked as not meeting the requirement comes back to you in their next response pack."]],
  response: ["Response pack downloaded", "auditor", [
    "Send the file to your auditor, through a channel approved for the highest classification of the files inside. It's encrypted with the engagement passphrase.",
    "They import it in Assure18. Every file is checked against its fingerprint, so changes on the way are refused.",
    "Their verdicts come back to you in a feedback pack, which you import on this page."]],
};
function packNext(kind) {
  const [title, other, steps] = PACK_NEXT[kind];
  const demo = S.me?.demo;
  const close = () => { ui.modal = null; renderLayer(); lastFocus?.focus?.(); };
  openModal({ title, body: [
    el("p", { style: "margin:0" }, "The encrypted file (.a18) is in your downloads folder. Only someone with the engagement passphrase can open it, and any change to it on the way is detected."),
    el("ol", { class: "stack", style: "gap:8px;margin:0;padding-left:20px" }, steps.map(t => el("li", { text: t }))),
    demo ? el("div", { class: "callout" }, icon("info"), el("p", { style: "margin:0" },
      `This is a demo, so there's no ${other} to send it to. To see the other side, `,
      el("a", { href: other === "auditor" ? "/demo?view=auditor" : "/demo", text: `start the ${other} demo` }),
      other === "department" ? ": it already holds requests from this auditor." : ".")) : null],
    foot: [el("button", { class: "btn primary", text: "Got it", onclick: close })] });
}
/** A small form in a dialog. fields: [{ name, label, type, value, required, hint, options }] */
function formBox({ title, intro, fields, action, wide, danger }) {
  return new Promise(resolve => {
    const values = Object.fromEntries(fields.map(f => [f.name, f.value ?? (f.type === "checkbox" ? false : "")]));
    const error = el("p", { class: "small", style: "color:var(--red);margin:0", role: "alert" });
    const controls = fields.map(f => {
      if (f.type === "checkbox") return el("label", { class: "switch", style: "font-size:14px;color:var(--ink)" },
        el("input", { type: "checkbox", role: "switch", checked: values[f.name], onchange: e => values[f.name] = e.target.checked }), f.label);
      const props = { onchange: e => values[f.name] = e.target.value, oninput: e => values[f.name] = e.target.value, required: f.required };
      const control = f.type === "select" ? selectBox(f.options, values[f.name], v => values[f.name] = v, props)
        : f.type === "textarea" ? el("textarea", { class: "input", rows: 3, value: values[f.name], ...props })
          : el("input", { class: "input", type: f.type || "text", value: values[f.name], placeholder: f.placeholder, ...props });
      return field(f.label, control, f.hint, f.required);
    });
    openModal({ title, wide, body: [intro ? el("p", { class: "muted", style: "margin:0" }, intro) : null, el("div", { class: "stack", style: "gap:14px" }, controls), error],
      foot: [el("button", { class: "btn", text: "Cancel", onclick: () => { ui.modal = null; renderLayer(); resolve(null); } }),
        el("button", { class: "btn primary", text: action, style: danger ? "background:var(--red);border-color:var(--red)" : null, onclick: () => {
          const missing = fields.find(f => f.required && !String(values[f.name]).trim());
          if (missing) { error.textContent = `${missing.label} is required.`; return; }
          ui.modal = null; renderLayer(); resolve(values);
        } })] });
  });
}

/* Return in a dialog's text box presses its main button, as in any form. */
document.addEventListener("keydown", e => {
  if (e.key !== "Enter" || e.isComposing || !e.target.matches?.(".modal input:not([type=checkbox]):not([type=radio])")) return;
  const main = e.target.closest(".modal")?.querySelector(".modal-foot .btn.primary:not([disabled])");
  if (main) { e.preventDefault(); main.click(); }
});

/* Radio-style button groups follow the usual arrow-key pattern. */
document.addEventListener("keydown", e => {
  const current = e.target.closest?.("[role=radiogroup] > [role=radio]");
  if (!current || !["ArrowDown", "ArrowRight", "ArrowUp", "ArrowLeft"].includes(e.key)) return;
  const all = [...current.parentElement.querySelectorAll(":scope > [role=radio]:not([disabled])")];
  const next = all[(all.indexOf(current) + (["ArrowDown", "ArrowRight"].includes(e.key) ? 1 : all.length - 1)) % all.length];
  e.preventDefault();
  next.click();
  requestAnimationFrame(() => document.querySelector(`[role=radiogroup] > [role=radio][aria-checked=true]`)?.focus());
});

/* ============================================================ form widgets */
const input = (value, onsave, props = {}) => el("input", { class: "input", value: value || "", onchange: e => onsave(e.target.value.trim()), ...props });
const textarea = (value, onsave, props = {}) => el("textarea", { class: "input", value: value || "", onchange: e => onsave(e.target.value.trim()), ...props });
function selectBox(options, value, onchange, props = {}) {
  const s = el("select", { class: "input", onchange: e => onchange(e.target.value), ...props },
    options.map(o => Array.isArray(o) ? el("option", { value: o[0], text: o[1] }) : el("option", { value: o, text: o })));
  s.value = value ?? "";
  return s;
}
const field = (label, control, hint, required) => el("label", { class: "field" }, el("span", { class: required ? "is-required" : "" }, label), control,
  hint ? el("small", {}, hint) : null);
function seg(options, value, onchange, label) {
  return el("div", { class: "seg", role: "group", "aria-label": label },
    options.map(([v, text]) => el("button", { type: "button", text, "aria-pressed": String(v === value), onclick: () => onchange(v) })));
}
const toggle = (checked, onchange, label, props = {}) => el("label", { class: "switch", ...props },
  el("input", { type: "checkbox", role: "switch", checked, onchange: e => onchange(e.target.checked) }), label);

function uploader(ownerId, onUploaded) {
  if (S.me?.demo) return el("div", { class: "callout" }, icon("info"), el("p", { class: "small", style: "margin:0" },
    "Uploading files is turned off in the demo. The sample documents already attached show how evidence looks once it arrives. ",
    el("a", { href: "/signup", text: "Create your own workspace" }), " to add real files."));
  const meta = { classification: "", type: "", dated: "" };
  const status = el("span", { class: "small muted", role: "status" });
  const warn = el("div");
  const pick = el("input", { type: "file", class: "sr", multiple: true, onchange: e => send([...e.target.files]) });
  async function send(files) {
    if (!files.length) return;
    if (!meta.classification) { toast("Choose the security classification first", "error"); return; }
    for (const f of files) {
      if (f.size > 50 * 1024 * 1024) { toast(`${f.name} is larger than 50 MB`, "error"); continue; }
      status.textContent = `Uploading ${f.name}…`;
      try {
        const q = new URLSearchParams({ evidence: ownerId, name: f.name, classification: meta.classification, covers: covers.value,
          type: meta.type, dated: meta.dated });
        await api("/api/upload?" + q, { method: "POST", body: f });
        toast(`${f.name} added`);
      } catch (err) { toast("Upload failed: " + err.message, "error"); }
    }
    status.textContent = "";
    if (onUploaded) await onUploaded();
    await reload();
  }
  const covers = el("input", { class: "input", placeholder: "e.g. July to December 2026" });
  const drop = el("div", { class: "drop",
      ondragover: e => { e.preventDefault(); drop.classList.add("over"); },
      ondragleave: () => drop.classList.remove("over"),
      ondrop: e => { e.preventDefault(); drop.classList.remove("over"); send([...e.dataTransfer.files]); } },
    el("div", { class: "form-grid" },
      field("Security classification", selectBox([["", "Choose…"], "OFFICIAL", "SENSITIVE", "PROTECTED"], "", v => {
        meta.classification = v;
        warn.replaceChildren(v === "PROTECTED" ? el("div", { class: "callout warn" }, icon("alert"), el("p", { class: "small",
          text: "PROTECTED information may only be stored on systems approved for it. Check with your information security team before adding it here." })) : "");
      }), ["As marked on the document. ", term("What do these mean?", "Classification")], true),
      field("Type of evidence", selectBox([["", "Choose…"], ...EVIDENCE_TYPES.map(([v, t]) => [v, t])], "", v => meta.type = v),
        ["Strongest first. ", term("Why it matters", "Evidence type")]),
      field("Date of the document", el("input", { class: "input", type: "date", onchange: e => meta.dated = e.target.value }),
        "When it was approved, produced or last reviewed."),
      field("Period it covers (optional)", covers)),
    warn,
    el("div", { class: "row" }, el("label", { class: "btn" }, icon("upload", 16), "Choose files", pick),
      el("span", { class: "small muted", text: "or drag and drop here · up to 50 MB each" }), status));
  return drop;
}
function fileList(ownerId, { readOnly = false } = {}) {
  const files = filesFor(ownerId);
  if (!files.length) return el("p", { class: "small muted", style: "margin:0", text: "No files yet." });
  return el("div", { class: "stack", style: "gap:8px" }, files.map(f => {
    const duplicate = f.sha256 && S.files.some(other => other.id !== f.id && other.sha256 === f.sha256);
    const stale = f.dated && monthsOld(f.dated) > 12;
    const type = EVIDENCE_TYPES.find(t => t[0] === f.evidence_type)?.[1].split(":")[0];
    return el("div", { class: "file" }, icon("file", 18),
      el("div", { style: "flex:1;min-width:0" }, el("button", { class: "name-btn", title: "Preview " + f.name, onclick: () => previewFile(f), text: f.name }),
        el("div", { class: "tiny muted", text: [f.classification, type, f.dated ? `dated ${auDate(f.dated)}` : "", f.covers,
          `added ${auDate(f.uploaded)}`, f.source === "Response pack" ? "from the department" : ""].filter(Boolean).join(" · ") }),
        duplicate ? el("div", {class:"tiny muted", text:"Identical file already held in this workspace"}) : null,
        stale ? el("div", { style: "margin-top:4px" }, pill("Over 12 months old: check it is still current", "amber")) : null),
      el("button", { class: "icon-btn", "aria-label": "Preview " + f.name, title: "Preview", onclick: () => previewFile(f) }, icon("eye", 17)),
      el("a", { class: "icon-btn", href: "/api/file/" + f.id, "aria-label": "Download " + f.name, title: "Download" }, icon("download", 17)),
      readOnly ? null : el("button", { class: "icon-btn", "aria-label": "Delete " + f.name, title: "Delete", onclick: async () => {
        if (!await confirmBox("Delete this file?", `${f.name} will be removed from Assure18. This cannot be undone.`, "Delete file")) return;
        await api("/api/file/" + f.id, { method: "DELETE" }); toast("File deleted"); reload();
      } }, icon("trash", 17)));
  }));
}
function evidenceChips(ids) {
  return el("div", { class: "evid" }, ids.map(id => {
    const item = evidenceItem(id);
    return el("span", { class: held(id) ? "have" : "" }, (held(id) ? "✓ " : "") + item.title, el("span", { class: "sr", text: held(id) ? " (collected)" : " (not collected)" }));
  }));
}

/* ============================================================ page parts */
function pageHead(title, intro, actions) {
  return el("div", { class: "page-head" }, el("div", {}, el("h1", { text: title }), intro ? el("p", {}, intro) : null),
    actions ? el("div", { class: "row" }, actions) : null);
}
function kpi(label, iconName, value, of, parts, note, link) {
  return el("div", { class: "card kpi" },
    el("div", { class: "label" }, icon(iconName, 17), label),
    el("div", { class: "value" }, String(value), of !== undefined ? el("small", { text: ` / ${of}` }) : null),
    parts ? bar(parts, `${value} of ${of}`) : null, note ? el("div", { class: "note" }, note) : null,
    link ? el("a", { href: link[1] }, link[0], " →") : null);
}
function searchBox(placeholder) {
  return el("div", { class: "search" }, icon("search", 16), el("input", { class: "input", type: "search", placeholder, "aria-label": placeholder,
    value: ui.search, oninput: e => { ui.search = e.target.value; render(); } }));
}
const rowLink = (text, open) => el("button", { type: "button", class: "row-link", text, onclick: e => { e.stopPropagation(); open(); } });
function stepList(steps, empty) {
  return steps.length ? el("ul", { class: "steps" }, steps.slice(0, 7).map(([tone, ic, title, why, action, href]) => el("li", {},
    el("span", { class: "dot " + tone }, icon(ic, 18)), el("div", { class: "text" }, el("b", { text: title }), el("span", { text: why })),
    typeof href === "function" ? el("button", { class: "btn small", onclick: href }, action) : el("a", { class: "btn small", href }, action))))
    : el("div", { class: "empty" }, icon("check", 40), el("b", { text: empty[0] }), empty[1]);
}
function filePicker(label, accept, onfile, primary = true) {
  return el("label", { class: "btn" + (primary ? " primary" : "") }, icon("upload", 16), label,
    el("input", { type: "file", accept, class: "sr", onchange: e => { const f = e.target.files[0]; e.target.value = ""; if (f) onfile(f); } }));
}
