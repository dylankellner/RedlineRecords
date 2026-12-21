"use strict";
/* Department workspace: preparing an organisation for its IS18 audit. */

const REQUIREMENTS = [
  ["1", "Run an information security management system", ["An ", term("ISMS"), " based on ", term("ISO 27001"), ", operating across all services, information and technology."]],
  ["2", "Manage security risk systematically", "A repeatable way to find, assess and treat information security risks."],
  ["3", "Apply the Queensland frameworks and the Essential Eight", ["The ", term("QGEA frameworks"), " plus ", term("Essential Eight"), " targets."]],
  ["4", "Give the accountable officer assurance", ["Assurance matched to each system's ", term("business impact level", "Business impact level"), ", and an incident exercise every year."]],
  ["5", "Report through the audit and risk committee", "Endorsed annual return, attestation, annual report statement and an approved uplift plan."],
  ["R", "Meet the reporting duties", ["The ", term("annual return", "Annual return"), " by 30 September, incident reporting, offshore data and ICT profiling."]],
];

/* Who to ask and what to ask for, for team leads who don't work in these areas every day. */
const E8_HINTS = {
  "Patch applications": ["Desktop or vulnerability management team", "Vulnerability scanner reports and the patch compliance dashboard, showing release dates against install dates for browsers, Office, PDF readers and internet-facing services.", "Tenable, Qualys, Microsoft Defender Vulnerability Management, Intune or Configuration Manager reports."],
  "Patch operating systems": ["Desktop and server teams", "Patch compliance reports for workstations and servers, and the list of unsupported operating systems.", "Intune, Configuration Manager or WSUS compliance reports; server patching runbooks."],
  "Multi-factor authentication": ["Identity and access team", "Conditional access or MFA policy exports showing who must use MFA, for which services, and which methods are allowed.", "The identity platform's admin console (for example Microsoft Entra ID conditional access), exported as a report."],
  "Restrict administrative privileges": ["Identity and access team, server team", "The list of privileged accounts with justifications, recent access reviews, and how admin access is requested and logged.", "Active Directory or Entra ID group exports, privileged access management tool reports."],
  "Application control": ["Desktop engineering", "The application control policy and recent logs of blocked programs.", "Windows Defender Application Control or AppLocker policy exports, event logs in the SIEM."],
  "Restrict Microsoft Office macros": ["Desktop engineering", "The Office macro settings applied to users and the list of anyone allowed to run macros.", "Group policy or Intune configuration profile exports for Microsoft 365 Apps."],
  "User application hardening": ["Desktop engineering", "Browser and Office hardening settings, and PowerShell logging configuration.", "Group policy or Intune configuration exports; browser management policies."],
  "Regular backups": ["Infrastructure or backup team", "Backup schedules, who can reach or delete backups, and the last restore test result.", "The backup tool's console reports and restore test records."],
};
const QGEA_HINTS = {
  "QGISCF": ["Information management or records team", "Information asset register, classification procedure, labelling guidance and training material.", "Records management system, intranet policy library, learning system."],
  "DES": ["ICT security or enterprise architecture", "Encryption standard, key management procedure and configuration showing encryption at rest and in transit.", "Architecture or security standards library; configuration exports from storage, email and web services."],
  "QGAF": ["Identity and access team", "Authentication standard, assessments of how strongly each service authenticates users, and MFA policies.", "Identity platform policy exports; system security plans."],
};
const CLAUSE_HINTS = {
  "IS18": "Governance, the CIO's office and the information security manager hold most of this. The annual return pack from last year is a good starting point.",
  "ISO 27001 clauses": "These are about how the ISMS is run: scope, leadership, risk, documents, internal audit and management review. The information security manager usually holds them, often in an ISMS manual and committee papers.",
  "ISO 27001 Annex A": "These are the security controls themselves. Ownership is spread: governance (A.5), human resources (A.6), facilities (A.7) and ICT (A.8). Your Statement of Applicability says which apply and who owns each.",
};

function homePage() {
  const items = evidenceItems(), all = findings(), open = all.filter(isOpen);
  const heldN = items.filter(i => held(i.id)).length, accepted = items.filter(i => statusOf(i.id) === "Accepted").length;
  const tech = framework() === "e8" ? e8Progress() : asdProgress(), q = qgeaProgress();
  const hour = new Date().getHours(), greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const name = org().name, first = myName().split(" ")[0];
  return [
    pageHead(`${greet}${first ? ", " + first : ""}`, name ? `Here is where ${name} stands on IS18 audit preparation.` : "Here is where your IS18 audit preparation stands."),
    el("div", { class: "grid g4" },
      kpi("Evidence collected", "folder", heldN, items.length,
        [[pct(accepted, items.length), "g"], [pct(heldN - accepted, items.length), "b"]], `${accepted} checked and accepted`, ["Gather evidence", "#/evidence"]),
      kpi("Open findings", "flag", open.length, undefined, null,
        open.length ? `${open.filter(isLate).length} overdue · ${open.filter(f => ["majNC", "minNC"].includes(f.rating)).length} non-conformities` : all.length ? "All findings closed" : "None recorded yet",
        ["Fix findings", "#/findings"]),
      kpi(framework() === "e8" ? "Essential Eight assessed" : "ASD Essentials assessed", "shield", tech.assessed, tech.total,
        [[pct(tech.assessed, tech.total), "b"]], framework() === "e8" ? (e8Target() ? `Target: maturity level ${e8Target()}` : "Target level not set") : "Readiness only", ["Assess controls", "#/technical"]),
      kpi("Framework questions", "landmark", q.answered, q.total, [[pct(q.answered, q.total), "b"]], [term("QGISCF"), ", ", term("DES"), " and ", term("QGAF")], ["Answer questions", "#/frameworks"])),
    el("div", { class: "grid g2", style: "margin-top:16px;align-items:start" },
      el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", { text: "What to do next" }), el("span", { class: "spacer" }),
          el("span", { class: "small muted", text: nextSteps().length ? plural(nextSteps().length, "item") : "" })),
        stepList(nextSteps(), ["You're on track", "Nothing needs attention right now."])),
      el("div", { class: "stack" },
        el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", { text: "Key dates" })),
          el("ul", { class: "steps" }, keyDates().map(([label, d]) => {
            const n = daysUntil(d);
            return el("li", {}, el("span", { class: "dot " + (n < 30 ? "red" : n < 90 ? "amber" : "blue") }, icon("calendar", 18)),
              el("div", { class: "text" }, el("b", { text: label }), el("span", { text: auDate(d) })),
              el("strong", { text: n === 0 ? "Today" : plural(n, "day") }));
          })),
          org().auditDate ? null : el("div", { class: "card-pad small muted", style: "border-top:1px solid var(--line)" },
            "Add your audit date in ", el("a", { href: "#/settings", text: "Settings" }), " to count down to it.")),
        el("div", { class: "callout" }, icon("info"), el("div", {},
          el("p", {}, el("b", { text: "Collected is not the same as working. " }),
            "A document shows a control is designed. Auditors also want proof it operates: records, reports and system settings from the audit period."))))),
    el("div", { class: "section-title" }, el("h2", {}, term("IS18"), " requirements"), el("a", { class: "small", href: "#/questions", text: "See all audit questions →" })),
    el("p", { class: "small muted", style: "margin-top:-6px", text: "The bar shows evidence collected (blue) and checked (green) for each requirement. It is not a compliance score." }),
    el("div", { class: "card" }, REQUIREMENTS.map(([key, title, sub]) => {
      const s = requirementStats(key), p = pct(s.held, s.ids.length);
      return el("div", { class: "req" }, el("span", { class: "no", "aria-hidden": "true", text: key }),
        el("div", {}, el("b", { text: (key === "R" ? "" : `Requirement ${key}: `) + title }), el("span", {}, sub)),
        el("div", { class: "stack", style: "gap:6px" }, el("div", { class: "row small", style: "justify-content:space-between" },
          el("span", { text: `${s.held} of ${s.ids.length} evidence items` }), el("b", { text: p + "%" })),
          bar([[pct(s.accepted, s.ids.length), "g"], [pct(s.held - s.accepted, s.ids.length), "b"]], `${p}% collected`)));
    })),
  ];
}

function requirementStats(key) {
  const list = S.libraries.is18.criteria.filter(c => key === "R" ? c.requirement.startsWith("Reporting") : c.requirement[0] === key);
  const ids = [...new Set(list.flatMap(c => c.evidence))];
  return { criteria: list, ids, held: ids.filter(held).length, accepted: ids.filter(id => statusOf(id) === "Accepted").length };
}
const e8List = () => S.libraries["essential-eight"].criteria;
const level = c => Number(c.maturityLevel.replace("Level ", ""));
const e8Rating = c => rec("rate:" + c.id);
const e8Assessed = c => { const r = e8Rating(c); return r.outcome && r.outcome !== "Not assessed" && r.quality; };
const e8Met = c => { const r = e8Rating(c); return E8_MET.includes(r.outcome) && !!r.quality; };
const strategies = () => [...new Set(e8List().map(c => c.strategy))];
function strategyMaturity(strategy) {
  const rows = e8List().filter(c => c.strategy === strategy);
  let achieved = 0;
  for (const L of [1, 2, 3]) if (rows.some(c => level(c) === L) && rows.filter(c => level(c) <= L).every(e8Met)) achieved = L;
  const target = Number(e8Target()) || 0, inScope = rows.filter(c => !target || level(c) <= target);
  return { rows, achieved, target, assessed: inScope.filter(e8Assessed).length, total: inScope.length, levels: [1, 2, 3].map(L => rows.some(c => level(c) === L)) };
}
function e8Progress() {
  const target = Number(e8Target()) || 3, rows = e8List().filter(c => level(c) <= target);
  return { assessed: rows.filter(e8Assessed).length, total: rows.length };
}
function asdProgress() {
  const pairs = S.libraries["asd-essentials"].criteria.flatMap(c => c.domains.map(d => `rate:${c.id}:${d}`));
  return { assessed: pairs.filter(k => (rec(k).outcome || "Not assessed") !== "Not assessed").length, total: pairs.length };
}
function qgeaProgress(name) {
  const list = S.libraries["qgea-frameworks"].criteria.filter(c => !name || c.framework === name);
  const answered = list.filter(c => rec("qgea:" + c.id).answer);
  const score = answered.reduce((sum, c) => {
    const o = c.options.find(o => o.text === rec("qgea:" + c.id).answer);
    return sum + (Number(o?.score) || 0) / (Math.max(...c.options.map(o => Number(o.score) || 0)) || 1);
  }, 0);
  return { answered: answered.length, total: list.length, level: answered.length ? Math.round(100 * score / answered.length) : null };
}
function keyDates() {
  const t = new Date(today() + "T00:00:00"), y = t.getFullYear();
  const next = (m, d) => { const c = new Date(y, m - 1, d); return (c < t ? new Date(y + 1, m - 1, d) : c).toLocaleDateString("en-CA"); };
  const dates = [];
  if (org().auditDate) dates.push(["Audit fieldwork starts", org().auditDate]);
  const due = inbox().filter(r => !["Sent", "Accepted by auditor"].includes(r.status) && r.due && r.due >= today()).map(r => r.due).sort()[0];
  if (due) dates.push(["Next auditor request due", due]);
  dates.push(["Financial year ends", next(6, 30)], ["Annual return due to the Cyber Security Unit", next(9, 30)]);
  return dates.filter(([, d]) => daysUntil(d) >= 0).sort((a, b) => a[1].localeCompare(b[1]));
}
function nextSteps() {
  const steps = [], items = evidenceItems(), all = findings(), requests = inbox();
  const late = all.filter(isLate), ready = all.filter(f => f.status === "Ready to close");
  const notRequested = items.filter(i => statusOf(i.id) === "Not requested"), overdueReq = items.filter(i => reqOverdue(i.id));
  const toReview = items.filter(i => statusOf(i.id) === "Received");
  const returned = requests.filter(r => r.status === "Returned"), fresh = requests.filter(r => r.status === "New");
  if (!org().name) steps.push(["blue", "settings", "Add your organisation's details", "Used on reports and the annual return.", "Open settings", "#/settings"]);
  if (returned.length) steps.push(["red", "inbox", `${plural(returned.length, "item")} returned by the auditor`, "Read the auditor's reasons, fix and send again.", "See feedback", "#/inbox?returned"]);
  if (fresh.length) steps.push(["amber", "inbox", `${plural(fresh.length, "new auditor request")}`, "Gather what the auditor asked for and send a response.", "Open requests", "#/inbox"]);
  if (late.length) steps.push(["red", "alert", `${plural(late.length, "finding")} past the due date`, "Auditors check that agreed actions were completed on time.", "Review findings", "#/findings?late"]);
  if (overdueReq.length) steps.push(["red", "clock", `${plural(overdueReq.length, "evidence request")} overdue`, "Follow up with the business areas involved.", "Follow up", "#/evidence?overdue"]);
  if (notRequested.length) steps.push(["amber", "mail", `${plural(notRequested.length, "evidence item")} not yet requested`, "Open an item and choose Prepare request. Everything the same person holds goes in one email.", "Send requests", "#/evidence?not-requested"]);
  if (toReview.length) steps.push(["blue", "check", `${plural(toReview.length, "item")} of evidence to check`, "Mark each accepted once you have checked it is suitable.", "Check evidence", "#/evidence?received"]);
  if (ready.length) steps.push(["green", "flag", `${plural(ready.length, "finding")} ready to close`, "Confirm the fix was verified, then close.", "Review", "#/findings"]);
  if (framework() === "e8" && !e8Target()) steps.push(["amber", "shield", "Choose your Essential Eight target maturity level", "This sets which statements need assessing.", "Set target", "#/technical"]);
  else if (framework() === "e8") { const p = e8Progress(); if (p.assessed < p.total) steps.push(["blue", "shield", `${plural(p.total - p.assessed, "Essential Eight statement")} to assess`, "Choose an outcome and an evidence quality for each.", "Assess", "#/technical"]); }
  const q = qgeaProgress();
  if (q.answered < q.total) steps.push(["blue", "landmark", `${plural(q.total - q.answered, "framework question")} unanswered`, "Classification, encryption and authentication questions for the annual return.", "Answer", "#/frameworks"]);
  return steps;
}

/* ----------------------------------------------------------- Evidence leads */
/* Each evidence item names who usually holds it. Settings maps those to a named lead and backup for each role. */
const LEAD_ROLES = [
  ["cio", "CIO or CISO", ["CIO or CISO"]],
  ["ism", "Information security manager", ["Information security manager", "ICT security", "Information security or"]],
  ["risk", "Risk management", ["Risk management"]],
  ["infra", "ICT infrastructure", ["ICT infrastructure", "Messaging"]],
  ["network", "Network team", ["Network team"]],
  ["desktop", "Desktop and server engineering", ["Desktop"]],
  ["iam", "Identity and access", ["Identity and access"]],
  ["secops", "Security operations", ["Security operations"]],
  ["itsm", "ICT service management", ["ICT service management"]],
  ["dev", "Application development and projects", ["Application development", "Project management office"]],
  ["info", "Information management and records", ["Information management"]],
  ["hr", "Human resources", ["Human resources"]],
  ["facilities", "Facilities and property", ["Facilities"]],
  ["bcm", "Business continuity", ["Business continuity"]],
  ["procurement", "Procurement and contracts", ["Procurement"]],
  ["gov", "Governance and executive services", ["Governance", "Executive services"]],
  ["comms", "Communications", ["Communications"]],
  ["audit", "Internal audit", ["Internal audit"]],
  ["finance", "Finance", ["Finance"]],
];
/** The lead role for an evidence item: the role named earliest in "usually held by". */
function leadRole(item) {
  let best = null, at = Infinity;
  for (const [id, , keys] of LEAD_ROLES) for (const k of keys) { const i = (item?.owner || "").indexOf(k); if (i >= 0 && i < at) { at = i; best = id; } }
  return best;
}
const leads = () => rec("setting:leads");
/** Who to ask for an item: the contact entered on the item, otherwise the lead from Settings. */
function contactOf(id) {
  const r = rec("req:" + id), role = leadRole(evidenceItem(id)), l = (role && leads()[role]) || {};
  const isLead = !r.contact || r.contact === l.lead; // the lead's email and backup only apply when the lead is the one being asked
  return { role, roleName: LEAD_ROLES.find(x => x[0] === role)?.[1] || "", name: r.contact || l.lead || "", email: r.email || (isLead && l.email) || "",
    backup: (isLead && l.backup) || "", backupEmail: (isLead && l.backupEmail) || "", fromLead: !r.contact && !!l.lead };
}

/* What to ask for, item by item, so a request says exactly what is needed. {period} is the audit period. */
const NEED = {
  "isms-scope": "The approved ISMS scope statement, showing who approved it and when.",
  policy: "The current information security policy and each topic policy, as approved versions showing the approver, approval date and next review date.",
  publish: "Evidence that staff were told about the policies or acknowledged them during {period}, such as the intranet notice, an all-staff message or acknowledgement records.",
  minutes: "Papers and minutes from security committee and audit and risk committee meetings held during {period} where information security was discussed.",
  roles: "The current role descriptions and delegations for security roles (for example CISO, information security manager, system owners) and the organisational chart showing them.",
  context: "The current context analysis (internal and external issues) and the register of interested parties or obligations, with the date it was last reviewed.",
  objectives: "The approved security objectives and the latest progress reports against them from {period}.",
  resourcing: "The current security budget and staffing plan, or the extract of the ICT or corporate budget that covers security.",
  uplift: "The approved cyber uplift plan and the most recent progress report against it.",
  attest: "Last year's signed endorsement or attestation, the annual report extract on information security, and the receipt for last year's annual return.",
  mgmtreview: "The agenda, papers, minutes and action list for each ISMS management review held during {period}.",
  audit: "The internal audit programme covering information security, reports from audits completed during {period}, and the auditors' appointment or independence records.",
  corrective: "The current corrective action register, with the status, owner and closure evidence for each of last year's findings.",
  docreg: "The ISMS document register, showing each document's version, approver, approval date and next review date.",
  metrics: "Security metrics reports produced during {period}, and any actions that came out of them.",
  riskmethod: "The approved risk assessment and treatment method, including risk appetite and acceptance criteria.",
  riskreg: "An export of the current security risk register (and enterprise register entries for security risks), with owners, ratings and last review dates.",
  soa: "The current approved Statement of Applicability and risk treatment plan, showing owner approvals and dates.",
  exceptions: "The exceptions or departures register, with the approval and expiry date for each exception.",
  assurance: "The system assurance plan, plus assessment and penetration test reports completed during {period} and their remediation status.",
  systems: "An export of the system register showing each system's business impact level and owner.",
  assets: "A dated export of the asset inventory (hardware, software and data) and a recent output from the discovery tool.",
  incidentplan: "The current approved incident response plan and the procedures or playbooks that support it.",
  incidents: "An export of the incident register for {period}, post-incident review reports, and copies of reports made to authorities (for example ASD or the Cyber Security Unit).",
  exercise: "The plan, attendance list, report and action list for the most recent cyber incident exercise, ideally held during {period}.",
  threat: "The threat intelligence sources you subscribe to, and examples from {period} of advisories received and the action taken.",
  logging: "The logging standard, the list of systems sending logs to the SIEM, and dated screenshots or exports of the log retention and protection settings.",
  detection: "The list of detection rules or use cases, sample alert triage records from {period}, and the most recent coverage review.",
  vulnscan: "The vulnerability scanning schedule, the most recent scan reports, and one report from earlier in {period}.",
  patching: "Patch compliance reports from {period} showing when patches were released and when they were applied, for operating systems and applications.",
  unsupported: "The current list of unsupported or legacy technology, with the treatment or risk acceptance for each.",
  baseline: "The approved hardening baselines, configuration exports showing they are applied, and recent drift or compliance reports.",
  appcontrol: "An export of the application control policy and a sample of blocked or audited events from {period}.",
  office: "Dated exports or screenshots of the Office macro, browser hardening and application hardening settings as applied.",
  change: "The change management procedure and a sample of change records from {period}, including any emergency changes.",
  backup: "The backup schedule, and dated screenshots or exports showing who can access backups and the immutability settings.",
  restore: "Results of restore tests and disaster recovery exercises carried out during {period}, including any issues found.",
  continuity: "The current approved business continuity and disaster recovery plans, and any capacity or redundancy reviews.",
  network: "Current network diagrams, the segmentation design, and the most recent firewall rule review with its date.",
  filtering: "Dated exports or screenshots of the email and web filtering, malware protection and data loss prevention settings.",
  endpoint: "The endpoint, mobile device and remote working standards, and dated exports showing the configuration applied.",
  crypto: "The encryption and key management policy, and dated evidence of the configuration (for example disk encryption and TLS settings).",
  accessproc: "The access control standard, and a sample of joiner, mover and leaver records from {period}.",
  accessreview: "Access review records from {period}, including privileged accounts, showing who reviewed, when, and what changed as a result.",
  privileged: "The current list of privileged accounts, and dated screenshots or exports of admin workstation and just-in-time access settings.",
  mfa: "A dated export of the MFA and authentication policies, including the settings that block legacy authentication protocols.",
  secrets: "The list of service accounts with owners, the secret vault configuration, and credential scanning results from {period}.",
  training: "Awareness and role-based training completion reports for {period}, and a copy or outline of the course content.",
  hr: "The screening procedure, standard employment and confidentiality terms, and a sample of screening and exit records from {period}.",
  suppliers: "An export of the supplier register, security risk assessments for key suppliers, and the assurance you hold (for example ISO 27001 certificates or SOC 2 reports).",
  contracts: "The standard contract security clauses, and supplier performance reviews from {period}, including cloud services.",
  physical: "The physical security plan, and samples from {period} of access logs, visitor records and equipment disposal records.",
  classification: "The information asset register and the current classification and labelling procedure.",
  records: "The current privacy, records retention and disposal, and information transfer rules, and the register of legal and regulatory obligations.",
  offshore: "The offshore data register and any correspondence with the Cyber Security Unit about offshore data during {period}.",
  devsec: "The secure development standard, and samples from {period} of code reviews, security testing results and evidence that environments are kept separate.",
  projects: "Security assessments completed for projects and major changes during {period}.",
  ot: "The operational technology inventory, its risk assessment and the governance record (for example steering group minutes).",
  ai: "The AI use register, the name of the accountable executive, and risk assessments for AI systems in use.",
};
const sentence = t => { t = String(t || "").trim(); return t && !/[.!?]$/.test(t) ? t + "." : t; };
const auditPeriod = () => { const o = org(); return o.periodStart && o.periodEnd ? `${auDate(o.periodStart)} to ${auDate(o.periodEnd)}` : ""; };
const needFor = item => (NEED[item.id] || `The current version of: ${item.title.charAt(0).toLowerCase() + item.title.slice(1)}.`).replaceAll("{period}", "the audit period");

/* ----------------------------------------------------------- Evidence */
function evidencePage() {
  const items = evidenceItems(), all = criteria();
  const areas = [...new Set(items.map(i => i.area))].sort();
  const counts = Object.fromEntries(STATUSES.map(s => [s, items.filter(i => statusOf(i.id) === s).length]));
  const q = ui.search.toLowerCase();
  const shown = items.filter(i => (!ui.areaFilter || i.area === ui.areaFilter)
    && (!ui.statusFilter || (ui.statusFilter === "Review due" ? rec("req:"+i.id).reviewBy && rec("req:"+i.id).reviewBy <= today() : ui.statusFilter === "Overdue" ? reqOverdue(i.id) : statusOf(i.id) === ui.statusFilter))
    && (!q || [i.title, i.owner, contactOf(i.id).name, contactOf(i.id).roleName].some(x => (x || "").toLowerCase().includes(q))));
  return [
    pageHead("Gather evidence", ["Each item is collected once and reused for every audit check it supports. Open an item to prepare a request for it (and anything else the same person holds), then check what comes back. ",
      term("What counts as evidence?", "Evidence")],
      [el("a", { class: "btn", href: "/api/requests.csv?" + new URLSearchParams({ area: ui.areaFilter }) }, icon("download", 16), "Download list")]),
    el("div", { class: "grid g4" }, STATUSES.map(s => el("button", { type: "button", class: "card kpi", style: "text-align:left;cursor:pointer;border-color:" + (ui.statusFilter === s ? "var(--accent)" : "var(--line)"),
        onclick: () => { ui.statusFilter = ui.statusFilter === s ? "" : s; render(); }, "aria-pressed": String(ui.statusFilter === s), "aria-label": `${s}: ${counts[s]} of ${items.length}. ${STATUS_HELP[s]}. Select to filter.` },
      el("div", { class: "label" }, pill(s, STATUS_TONE[s])), el("div", { class: "value" }, String(counts[s]), el("small", { text: ` / ${items.length}` })),
      el("div", { class: "note", text: STATUS_HELP[s] })))),
    el("div", { class: "row", style: "margin:20px 0 14px" }, searchBox("Search evidence or people"),
      selectBox([["", "All business areas"], ...areas], ui.areaFilter, v => { ui.areaFilter = v; render(); }, { style: "width:auto", "aria-label": "Business area" }),
      selectBox([["", "Any status"], ...STATUSES, ["Overdue", "Overdue"], ["Review due", "Review due"]], ui.statusFilter, v => { ui.statusFilter = v; render(); }, { style: "width:auto", "aria-label": "Status" }),
      (ui.areaFilter || ui.statusFilter || ui.search) ? el("button", { class: "btn ghost small", text: "Clear filters", onclick: () => { ui.areaFilter = ui.statusFilter = ui.search = ""; render(); } }) : null),
    el("p", { class: "sr", role: "status", text: `${plural(shown.length, "item")} shown` }),
    shown.length ? areas.filter(a => shown.some(i => i.area === a)).map(a => {
      const list = shown.filter(i => i.area === a), inArea = items.filter(i => i.area === a), outstanding = inArea.filter(i => !held(i.id));
      return el("section", { class: "card", style: "margin-bottom:16px", "aria-label": a },
        el("div", { class: "card-head" }, el("h2", { text: a }),
          el("span", { class: "small muted", text: `${inArea.length - outstanding.length} of ${inArea.length} collected` }), el("span", { class: "spacer" }),
          outstanding.length ? null : pill("All collected", "green")),
        el("div", { class: "table-wrap" }, el("table", { class: "table" },
          el("thead", {}, el("tr", {}, ["Evidence", "Contact", "Due", "Status", "Files"].map((h, i) => el("th", { scope: "col", text: h, class: i === 4 ? "num" : "" })))),
          el("tbody", {}, list.map(i => {
            const r = rec("req:" + i.id), supports = all.filter(c => c.evidence.includes(i.id)).length, of = openFindingsFor(i.id).length;
            const asked = inbox().filter(x => x.evidenceId === i.id && x.status !== "Accepted by auditor").length;
            const open = () => openDrawer({ type: "evidence", id: i.id });
            return el("tr", { class: "click", onclick: open },
              el("td", {}, rowLink(i.title, open), el("div", { class: "tiny muted", text: [`Used for ${plural(supports, "audit check")}`,
                of ? plural(of, "open finding") : "", asked ? "Requested by your auditor" : ""].filter(Boolean).join(" · ") })),
              el("td", { class: "small" }, contactOf(i.id).name || "–", contactOf(i.id).fromLead ? el("div", { class: "tiny muted", text: "Lead from Settings" }) : null),
              el("td", { class: "small" }, r.due ? (reqOverdue(i.id) ? pill("Overdue " + auDate(r.due), "red") : auDate(r.due)) : "–"),
              el("td", {}, pill(statusOf(i.id), STATUS_TONE[statusOf(i.id)])),
              el("td", { class: "num", text: String(filesFor(i.id).length) }));
          })))));
    }) : el("div", { class: "card empty" }, icon("search", 40), el("b", { text: "Nothing matches" }), "Try clearing the filters."),
  ];
}
const findingEvidence = f => [...new Set(matchControls(f.control).flatMap(c => c.evidence))];
const openFindingsFor = id => findings().filter(f => isOpen(f) && findingEvidence(f).includes(id));

async function acceptEvidence(id) {
  const item = evidenceItem(id), files = filesFor(id);
  const values = await formBox({ title: "Accept this evidence", action: "Accept",
    intro: files.length ? `Record who checked “${item.title}”. Auditors look for this.` : `No files are attached to “${item.title}”. You can still accept it if the evidence is held elsewhere; say where in the note.`,
    fields: [
      { name: "by", label: "Checked by", value: myName(), required: true },
      { name: "final", label: "It is the final, approved version (not a draft)", type: "checkbox" },
      { name: "current", label: "It is current: reviewed in the last 12 months, or covers the audit period", type: "checkbox" },
      { name: "operating", label: "It shows the control operating, not only that it is designed", type: "checkbox" },
      { name: "note", label: "Note (optional)", type: "textarea", value: "", hint: "For example, what you compared it against, or where the original is kept." },
    ] });
  if (!values) return renderLayer();
  await update("req:" + id, { status: "Accepted", acceptedBy: values.by.trim(), acceptedOn: today(), acceptNote: values.note.trim(),
    checks: { final: values.final, current: values.current, operating: values.operating } });
  toast("Evidence accepted");
  renderLayer();
}
function evidenceDrawer(id) {
  const item = evidenceItem(id);
  if (!item) return null;
  const key = "req:" + id, r = rec(key), supports = criteria().filter(c => c.evidence.includes(id));
  const byKind = {};
  supports.forEach(c => (byKind[c.kind] = byKind[c.kind] || []).push(c));
  const related = openFindingsFor(id), asked = inbox().filter(x => x.evidenceId === id);
  const setStatus = s => s === "Accepted" ? acceptEvidence(id) : update(key, { status: s, ...(s !== "Accepted" ? { acceptedBy: "", acceptedOn: "" } : {}) }).then(renderLayer);
  const checks = r.checks || {};
  const role = leadRole(item), lead = (role && leads()[role]) || {}, roleName = LEAD_ROLES.find(x => x[0] === role)?.[1] || "";
  return {
    eyebrow: item.area, title: item.title,
    sub: [r.reviewBy && r.reviewBy < today() ? pill("Review overdue", "amber") : null, pill(statusOf(id), STATUS_TONE[statusOf(id)]), reqOverdue(id) ? pill("Overdue", "red") : null],
    body: [
      tip("Where to find this", tipList([["Usually held by", item.owner], ["Where to look", item.where], ["What good looks like", item.good]])),
      el("div", { class: "row", style: "justify-content:space-between" },
        el("span", { class: "small muted", style: "display:inline-flex;align-items:center;gap:6px" }, icon("check", 15), "Everything here saves automatically."),
        held(id) && statusOf(id) === "Accepted" ? null : el("button", { class: "btn primary small", onclick: () => requestModal(id) }, icon("mail", 15), "Prepare request")),
      asked.length ? el("div", { class: "callout" }, icon("inbox"), el("div", {}, el("p", {}, el("b", { text: "Your auditor asked for this. " }),
        asked.map(a => `${a.ref}${a.due ? `, due ${auDate(a.due)}` : ""}`).join("; ") + ". "),
        el("a", { href: "#/inbox", text: "Open auditor requests" }))) : null,
      el("section", { class: "stack", style: "gap:8px", "aria-labelledby": "ev-status" }, el("h3", { id: "ev-status", text: "Where is it up to?" }),
        el("div", { class: "stepper" }, STATUSES.map(s => el("button", { type: "button", "aria-pressed": String(statusOf(id) === s), onclick: () => setStatus(s) },
          el("b", { text: s }), el("small", { text: STATUS_HELP[s] })))),
        r.acceptedBy && statusOf(id) === "Accepted" ? el("div", { class: "small muted" },
          `Accepted by ${r.acceptedBy} on ${auDate(r.acceptedOn)}. `,
          [checks.final && "Final version", checks.current && "current", checks.operating && "shows operation"].filter(Boolean).join(", ") || "No checks ticked",
          r.acceptNote ? `. ${r.acceptNote}` : "") : null),
      el("section", { class: "form-grid" },
        S.contributors?.length ? field("Contributor access", selectBox([["", "No contributor"], ...S.contributors.map(u => [u.id, u.name + " (" + u.email + ")"])], r.contributorId || "", v => update(key, {contributorId:v}).then(renderLayer)), "This person can view the request and upload files. Contact details alone do not grant access.") : null,
        field("Contact", input(r.contact, v => update(key, { contact: v }).then(renderLayer), { placeholder: lead.lead || "Name or role" }),
          lead.lead && !r.contact ? `${lead.lead} is the ${roleName.toLowerCase()} lead in Settings. Type a name to ask someone else.` : null),
        field("Contact email", input(r.email, v => update(key, { email: v }).then(renderLayer), { type: "email", placeholder: lead.email || "name@example.qld.gov.au" })),
        field("Due date", input(r.due, v => update(key, { due: v }).then(renderLayer), { type: "date" }))),
      field("Review evidence by", input(r.reviewBy, v => update(key, { reviewBy: v }).then(renderLayer), {type: "date"}), "Review the evidence again by this date, even if it was previously accepted."),
      field("Notes", textarea(r.notes, v => update(key, { notes: v }).then(renderLayer), { rows: 2, placeholder: "e.g. ask for the signed version, not the draft" })),
      el("section", { class: "stack", style: "gap:10px", "aria-labelledby": "ev-files" }, el("h3", { id: "ev-files", text: "Files" }), fileList(id),
        uploader(id, () => held(id) ? null : save(key, { ...rec(key), status: "Received" }))),
      related.length ? el("div", { class: "callout warn" }, icon("flag"), el("div", {},
        el("p", {}, el("b", { text: `Linked to ${plural(related.length, "open finding")}` })),
        el("ul", {}, related.map(f => el("li", {}, el("a", { href: "#", text: `${f.issue || RATINGS[f.rating].short}: ${f.description || "no description"}`,
          onclick: e => { e.preventDefault(); openDrawer({ type: "finding", id: f.key }); } })))))) : null,
      el("section", { class: "stack", style: "gap:10px" }, el("h3", { text: `Used as evidence for ${plural(supports.length, "audit check")}` }),
        Object.entries(byKind).map(([kind, list]) => el("details", { class: "group" },
          el("summary", {}, icon("chev", 16), el("span", { class: "grow" }, el("b", { text: kind })), el("span", { class: "small muted", text: String(list.length) })),
          el("div", { class: "items" }, list.map(c => el("div", { class: "item small" }, el("div", {}, el("span", { class: "tag", text: c.label }), " ",
            c.question || c.statement || c.action || c.title))))))),
    ],
  };
}
function requestModal(id) {
  const first = evidenceItem(id), c0 = contactOf(id);
  const same = i => { // the same person: by email, then name, then (when nobody is named) the same lead role
    const c = contactOf(i.id);
    if (c.email && c0.email) return c.email.toLowerCase() === c0.email.toLowerCase();
    if (c.name && c0.name) return c.name === c0.name;
    return !c.name && !c0.name && leadRole(i) === c0.role;
  };
  const others = evidenceItems().filter(i => i.id !== id && !held(i.id) && (i.area === first.area || same(i)));
  const options = [first, ...others.filter(same), ...others.filter(i => !same(i))];
  const chosen = new Set([id, ...others.filter(i => same(i) && i.area === first.area).map(i => i.id)]);
  const o = org(), period = auditPeriod();
  const due = el("input", { class: "input", type: "date", value: rec("req:" + id).due || "" });
  const who = el("input", { class: "input", value: c0.name, placeholder: c0.roleName || "Name or role" });
  const email = el("input", { class: "input", type: "email", value: c0.email, placeholder: "name@example.qld.gov.au" });
  const cc = el("input", { class: "input", type: "email", value: c0.backupEmail, placeholder: "Backup's email (optional)" });
  const list = () => options.filter(i => chosen.has(i.id));
  const supports = item => {
    const labels = criteria().filter(c => c.evidence.includes(item.id)).map(c => c.label);
    return labels.length ? labels.slice(0, 6).join(", ") + (labels.length > 6 ? ` and ${labels.length - 6} more` : "") : "";
  };
  const subject = () => `IS18 audit: evidence needed from ${new Set(list().map(i => i.area)).size > 1 ? "multiple teams" : first.area}${due.value ? ` by ${auDate(due.value)}` : ""}`;
  const text = () => {
    const items = list(), greet = (who.value || "").trim().split(/[ ,]/)[0];
    return [`Hi ${greet || "there"},`, "",
      `We're preparing for this year's IS18 information security audit${o.name ? ` of ${o.name}` : ""}${o.auditDate ? `, with fieldwork starting ${auDate(o.auditDate)}` : ""}. `
        + `You've been identified as the right person to provide the evidence below${c0.backup && cc.value ? `, with ${c0.backup} as backup` : ""}.`, "",
      `Could you please send the following${due.value ? ` by ${auDate(due.value)}` : ""}:`, "",
      ...items.flatMap((i, n) => {
        const notes = rec("req:" + i.id).notes;
        return [`${n + 1}. ${i.title}`,
          `   What I need: ${needFor(i)}`,
          `   What the auditor will check: ${sentence(i.good)}`,
          `   Where to look: ${sentence(i.where)}`,
          supports(i) ? `   Audit checks it supports: ${supports(i)}` : null,
          notes ? `   Note: ${notes}` : null, ""].filter(x => x !== null);
      }),
      period ? `The audit period is ${period}. Where records are asked for, please cover the whole period, not just the latest month.` : "Where records are asked for, please cover the whole audit period, not just the latest month.", "",
      "How to send it",
      "  - Send the final, approved version, not a draft.",
      "  - Tell me the security classification of each document. Please don't email anything marked PROTECTED: let me know and we'll arrange another way.",
      "  - A link to where it's kept (for example SharePoint or the records system) is fine, as long as I can open it.",
      "  - If something doesn't exist, or someone else holds it, just reply and say so. That's useful to know too.", "",
      `Thank you${myName() ? "\n" + myName() : ""}`].join("\n");
  };
  const preview = el("textarea", { class: "input", rows: 16, value: text(), style: "font-size:13px", "aria-label": "Message" });
  const subjectBox = el("input", { class: "input", value: subject(), "aria-label": "Subject" });
  const refresh = () => { preview.value = text(); subjectBox.value = subject(); };
  due.onchange = who.oninput = cc.oninput = refresh;
  const picker = el("div", { class: "stack", style: "gap:6px;max-height:180px;overflow:auto" }, options.map(i => el("label", { class: "switch", style: "align-items:flex-start" },
    el("input", { type: "checkbox", checked: chosen.has(i.id), disabled: i.id === id, onchange: e => { e.target.checked ? chosen.add(i.id) : chosen.delete(i.id); refresh(); } }),
    el("span", {}, i.area + " / " + i.title, el("span", { class: "tiny muted", text: ` · ${contactOf(i.id).name || LEAD_ROLES.find(x => x[0] === leadRole(i))?.[1] || i.owner}` })))));
  openModal({ title: `Request evidence: ${first.title}`, wide: true,
    body: [el("p", { class: "muted", style: "margin:0" }, "Add anything else the same person holds, check the wording, then open it in your email or copy it. ",
        el("span", { text: "Contacts and leads come from each item and from Settings." })),
      el("div", { class: "form-grid" }, field("Addressed to", who), field("Email", email), field("Cc (backup)", cc, c0.backup ? `${c0.backup}, from Settings` : null), field("Needed by", due)),
      field("Items to include", picker, options.length > 1 ? "Other areas for this contact are available below. Check the recipient before including them." : null),
      field("Subject", subjectBox),
      field("Message", preview),
      el("label", { class: "switch" }, el("input", { type: "checkbox", role: "switch", id: "mark-requested", checked: true }), "Mark these items as requested")],
    foot: [el("button", { class: "btn", text: "Cancel", onclick: closeLayer }),
      el("a", { class: "btn", href: "mailto:", onclick: e => {
        const q = new URLSearchParams();
        if (cc.value.trim()) q.set("cc", cc.value.trim());
        q.set("subject", subjectBox.value); q.set("body", preview.value);
        e.currentTarget.href = `mailto:${encodeURIComponent(email.value.trim())}?${q.toString().replaceAll("+", "%20")}`;
        finish(false);
      } }, icon("mail", 16), "Open in email"),
      el("button", { class: "btn primary", onclick: async () => {
        const full = `Subject: ${subjectBox.value}\n\n${preview.value}`;
        try { await navigator.clipboard.writeText(full); } catch { preview.select(); document.execCommand("copy"); }
        toast("Message copied"); finish(true);
      } }, icon("copy", 16), "Copy message")] });
  async function finish(close) {
    const items = list();
    if (document.getElementById("mark-requested")?.checked) {
      for (const i of items) {
        const r = rec("req:" + i.id), c = contactOf(i.id);
        await save("req:" + i.id, { ...r, status: r.status && r.status !== "Not requested" ? r.status : "Requested", due: due.value || r.due,
          contact: who.value.trim() && who.value.trim() !== c.name ? who.value.trim() : r.contact,
          email: email.value.trim() && email.value.trim() !== c.email ? email.value.trim() : r.email, requestedOn: r.requestedOn || today() });
      }
      toast(`${plural(items.length, "item")} marked as requested`);
    }
    if (close) closeLayer(); else renderLayer();
    render();
  }
}

/* ----------------------------------------------------------- Findings */
/** Last year's findings against the same clause or control as this one. */
function repeatOf(f) {
  if (sourceOf(f) !== "current" || !f.control) return [];
  const mine = normaliseControl(f.control);
  return findings().filter(p => sourceOf(p) === "previous" && p.control && (normaliseControl(p.control) === mine
    || mine.startsWith(normaliseControl(p.control) + ".") || normaliseControl(p.control).startsWith(mine + ".")));
}
function findingsPage() {
  const all = findings(), open = all.filter(isOpen), order = Object.keys(RATINGS);
  let shown = all.filter(f => ui.findingView === "all" || (ui.findingView === "late" ? isLate(f) : isOpen(f)));
  if (ui.findingSource !== "all") shown = shown.filter(f => sourceOf(f) === ui.findingSource);
  shown.sort((a, b) => order.indexOf(a.rating) - order.indexOf(b.rating) || (a.issue || "").localeCompare(b.issue || ""));
  return [
    pageHead("Fix findings", "Track every finding from last year's audit to closure, and record new ones as this year's audit raises them. Auditors check that agreed actions were finished on time and that the fix worked.",
      [el("button", { class: "btn", onclick: importModal }, icon("upload", 16), "Import from spreadsheet"),
       el("button", { class: "btn primary", onclick: addFinding }, icon("plus", 16), "Add finding")]),
    el("div", { class: "grid g4" }, order.map(r => el("div", { class: "card kpi" }, el("div", { class: "label" }, pill(RATINGS[r].name, RATINGS[r].tone)),
      el("div", { class: "value", text: String(open.filter(f => f.rating === r).length) }), el("div", { class: "note", text: RATINGS[r].help })))),
    el("div", { class: "row", style: "margin:20px 0 14px" },
      seg([["open", `Open (${open.length})`], ["late", `Overdue (${all.filter(isLate).length})`], ["all", `All (${all.length})`]], ui.findingView, v => { ui.findingView = v; render(); }, "Which findings"),
      seg([["all", "Any audit"], ["previous", "Last year's"], ["current", "This year's"]], ui.findingSource, v => { ui.findingSource = v; render(); }, "Which audit")),
    shown.length ? el("div", { class: "card" }, el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["Rating", "Finding", "Control", "Action officer", "Due", "Status"].map(h => el("th", { scope: "col", text: h })))),
      el("tbody", {}, shown.map(f => {
        const open = () => openDrawer({ type: "finding", id: f.key });
        return el("tr", { class: "click", onclick: open },
          el("td", {}, pill(RATINGS[f.rating]?.short || f.rating, RATINGS[f.rating]?.tone)),
          el("td", { style: "max-width:420px" }, rowLink(f.description || "No description yet", open),
            el("div", { class: "tiny muted" }, [f.issue, sourceOf(f) === "current" ? "This year's audit" : "Last year's audit"].filter(Boolean).join(" · "),
              repeatOf(f).length ? [" · ", el("span", { style: "color:var(--red);font-weight:600", text: "Repeat finding" })] : null)),
          el("td", { class: "small", text: normaliseControl(f.control) || "–" }),
          el("td", { class: "small", text: f.officer || "–" }),
          el("td", { class: "small" }, f.due ? (isLate(f) ? pill(auDate(f.due), "red") : auDate(f.due)) : "–"),
          el("td", {}, pill(f.status, FINDING_TONE[f.status])));
      }))))) :
      el("div", { class: "card empty" }, icon("flag", 40), el("b", { text: all.length ? "No findings in this view" : "No findings yet" }),
        all.length ? "Try another filter." : el("span", {}, "Import last year's findings from a spreadsheet, or add one by hand. ", el("a", { href: "/api/findings.csv", text: "Download a blank template" }), ".")),
  ];
}
async function addFinding() {
  const key = "finding:" + uid();
  if (await save(key, { rating: "minNC", status: "Open", source: "current" })) { render(); openDrawer({ type: "finding", id: key }); }
}
async function closeFinding(key) {
  const f = rec(key);
  if (!f.closure?.trim() && !filesFor(key).length) { toast("Add a closure note or closure evidence before closing", "error"); return renderLayer(); }
  const values = await formBox({ title: "Close this finding", action: "Close finding",
    intro: "ISO 27001 asks that corrective actions are checked to have worked. Record who checked.",
    fields: [{ name: "by", label: "Verified by", value: f.verifiedBy || myName(), required: true, hint: "Someone other than the action officer, ideally." },
             { name: "on", label: "Verified on", type: "date", value: f.verifiedOn || today(), required: true }] });
  if (!values) return renderLayer();
  await update(key, { status: "Closed", verifiedBy: values.by.trim(), verifiedOn: values.on });
  toast("Finding closed"); renderLayer();
}
function findingDrawer(key) {
  if (!S.records[key]) return null;
  const f = { ...rec(key), key };
  const set = async (name, value) => {
    if (name === "status" && value === "Closed") return closeFinding(key);
    await save(key, { ...rec(key), [name]: value }); render(); renderLayer();
  };
  const linked = findingEvidence(f), repeats = repeatOf(f);
  return {
    eyebrow: (sourceOf(f) === "current" ? "This year's audit" : "Last year's audit") + (f.issue ? " · " + f.issue : ""),
    title: f.description || "New finding",
    sub: [pill(RATINGS[f.rating]?.name || f.rating, RATINGS[f.rating]?.tone), pill(f.status, FINDING_TONE[f.status]), isLate(f) ? pill("Overdue", "red") : null,
      repeats.length ? pill("Repeat finding", "red") : null],
    body: [
      repeats.length ? el("div", { class: "callout warn" }, icon("alert"), el("div", {}, el("p", {}, el("b", {}, term("Repeat finding"), ". "),
        `Last year's ${repeats.map(p => p.issue || RATINGS[p.rating].short).join(", ")} was raised against the same area. Auditors often raise the rating when a problem repeats, so check the earlier fix.`))) : null,
      field("What was found", textarea(f.description, v => set("description", v), { rows: 3, placeholder: "Describe the finding as the auditor wrote it" })),
      el("section", { class: "form-grid" },
        field("Rating", selectBox(Object.entries(RATINGS).map(([k, v]) => [k, v.name]), f.rating, v => set("rating", v)), RATINGS[f.rating]?.help),
        field("Raised in", selectBox([["previous", "Last year's audit"], ["current", "This year's audit"]], sourceOf(f), v => set("source", v)),
          "Only this year's findings are counted in the annual return.")),
      el("section", { class: "form-grid" },
        field("Issue ID", input(f.issue, v => set("issue", v), { placeholder: "e.g. 2026-01" }), "The auditor's reference: year, then number."),
        field("Clause or Annex A control", el("div", {}, input(f.control, v => set("control", v), { list: "control-list", placeholder: "e.g. 9.2.1 or A.5.15" }), controlDatalist("control-list")),
          controlHint(f.control)),
        field("Action officer", input(f.officer, v => set("officer", v), { placeholder: "Name or role" }), "The person responsible for the fix."),
        field("Due date", input(f.due, v => set("due", v), { type: "date" }))),
      tip("How to write a good corrective action", el("p", { style: "margin:0", text: "Find the root cause first: ask “why did this happen?” until you reach something you can change, such as a missing step in a process. Then write an action that removes that cause, with an owner and a date, and say how you will check it worked. Auditors look for all three: cause, action and check." })),
      field(["What caused it (", term("root cause", "Root cause"), ")"], textarea(f.rootCause, v => set("rootCause", v), { rows: 2, placeholder: "e.g. access reviews were nobody's responsibility after the restructure" })),
      field("Corrective action", textarea(f.action, v => set("action", v), { rows: 2, placeholder: "e.g. assign reviews to system owners, schedule quarterly, report completion to the ISMS committee" })),
      el("section", { class: "stack", style: "gap:8px" }, el("h3", { text: "Status" }),
        el("div", { class: "stepper" }, FINDING_STATUSES.map(s => el("button", { type: "button", "aria-pressed": String(f.status === s), onclick: () => set("status", s) },
          el("b", { text: s }), el("small", { text: FINDING_STATUS_HELP[s] })))),
        f.status === "Closed" && f.verifiedBy ? el("div", { class: "small muted", text: `Verified by ${f.verifiedBy} on ${auDate(f.verifiedOn)}.` }) : null),
      field("Closure note", textarea(f.closure, v => set("closure", v), { rows: 3, placeholder: "What was done, and how you checked it worked" }), "Needed before closing, unless you attach closure evidence."),
      el("section", { class: "stack", style: "gap:10px" }, el("h3", { text: "Closure evidence" }), fileList(key), uploader(key)),
      linked.length ? el("section", { class: "stack", style: "gap:8px" }, el("h3", { text: "Related evidence for this control" }), evidenceChips(linked)) : null,
      el("div", { class: "row", style: "border-top:1px solid var(--line);padding-top:16px" }, el("button", { class: "btn danger", onclick: async () => {
        if (!await confirmBox("Delete this finding?", "The finding and its closure evidence will be removed. This cannot be undone.", "Delete finding")) return;
        await removeRecord(key); toast("Finding deleted"); ui.drawer = null; await reload(); renderLayer();
      } }, icon("trash", 16), "Delete finding")),
    ],
  };
}
function parseCsv(text) {
  const rows = [[""]];
  let quoted = false;
  text = text.replace(/^﻿/, "");
  for (let i = 0; i < text.length; i++) {
    const c = text[i], row = rows[rows.length - 1];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
      else if (c === '"') quoted = false;
      else row[row.length - 1] += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") row.push("");
    else if (c === "\n") rows.push([""]);
    else if (c !== "\r") row[row.length - 1] += c;
  }
  return rows.filter(r => r.some(v => v.trim()));
}
function isoDate(value) {
  const au = value.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  const iso = au ? `${au[3]}-${au[2].padStart(2, "0")}-${au[1].padStart(2, "0")}` : value;
  const d = new Date(iso + "T00:00:00Z");
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) && !isNaN(d) && d.toISOString().startsWith(iso) ? iso : "";
}
function importModal() {
  let source = "previous", result = null;
  const pick = el("input", { type: "file", accept: ".csv", class: "sr", onchange: async e => {
    if (!e.target.files[0]) return;
    result = await importFindings(e.target.files[0], source);
    renderLayer(true);
  } });
  const body = () => result ? [
      el("div", { class: "callout good", role: "status" }, icon("check"), el("div", {}, el("b", { text: `${result.added} added, ${result.updated} updated` }),
        el("p", { class: "small", text: "Findings with the same Issue ID as an existing one update it rather than duplicate it." }))),
      result.problems.length ? el("div", { class: "callout warn" }, icon("alert"), el("div", {}, el("b", { text: "Check these rows" }),
        el("ul", {}, result.problems.map(p => el("li", { class: "small", text: p }))))) : null] : [
      el("p", { style: "margin:0", text: "Bring in findings from a spreadsheet saved as CSV. The file is read on this computer and is not uploaded anywhere." }),
      el("ol", { class: "small", style: "margin:0;padding-left:18px;color:var(--ink-2)" },
        el("li", {}, el("a", { href: "/api/findings.csv", text: "Download the template" }), ", or use your own. It needs at least Rating and Description columns."),
        el("li", { text: "Copy your findings in. Ratings can be majNC, minNC, AOC, OFI or written in full. Dates can be DD/MM/YYYY." }),
        el("li", { text: "In Excel choose File, Save As, and pick CSV. Then choose the file below." })),
      el("div", { class: "callout" }, icon("info"), el("div", {},
        el("p", { class: "small", style: "margin:0 0 6px" }, el("b", { text: "Let an AI assistant do the copying. " }),
          "Download the template above, then give it to Microsoft Copilot (or another AI assistant your department has approved for this classification) together with last year's IS18 audit report, and ask it to fill in one row per finding."),
        el("p", { class: "small muted", style: "margin:0", text: "Check every row against the report before importing: ratings, clause numbers, due dates and wording. Only use an assistant approved for the report's classification, and never a public one." }))),
      field("These findings came from", seg([["previous", "Last year's audit"], ["current", "This year's audit"]], source, v => { source = v; renderLayer(); }, "Source"),
        "If your auditor sent a findings file from Assure18, it already says which audit each came from."),
      el("label", { class: "btn primary", style: "align-self:flex-start" }, icon("upload", 16), "Choose CSV file", pick)];
  openModal({ title: "Import findings", body, focus: ".modal label.btn input", foot: () => [el("button", { class: "btn" + (result ? " primary" : ""), text: result ? "Done" : "Cancel", onclick: closeLayer })] });
}
async function importFindings(file, source) {
  const [header = [], ...rows] = parseCsv(await file.text());
  const column = (...names) => header.findIndex(h => names.some(n => h.trim().toLowerCase().startsWith(n)));
  const at = { rating: column("rating"), control: column("clause", "control", "annex"), issue: column("issue id", "id"),
    description: column("description", "issue description", "finding"), officer: column("action officer", "owner"),
    due: column("due"), status: column("status"), closure: column("closure"), from: column("from", "raised in"),
    rootCause: column("root cause"), action: column("corrective action"), verifiedBy: column("verified by"), verifiedOn: column("verified on") };
  if (at.rating < 0 || at.description < 0) return { added: 0, updated: 0, problems: ["The file needs at least Rating and Description columns."] };
  const problems = [];
  let added = 0, updated = 0;
  for (const [n, row] of rows.entries()) {
    const get = k => at[k] < 0 ? "" : (row[at[k]] || "").trim().replace(/^'(?=[=+\-@])/, "");
    const rating = Object.keys(RATINGS).find(k => [k, RATINGS[k].name].some(v => v.toLowerCase() === get("rating").toLowerCase()));
    if (!rating) { problems.push(`Row ${n + 2}: rating “${get("rating")}” not recognised, so the row was skipped.`); continue; }
    const existing = get("issue") && findings().find(f => f.issue === get("issue"));
    const key = existing ? existing.key : "finding:" + uid();
    const from = get("from"), rowSource = /this/i.test(from) ? "current" : /last|previous/i.test(from) ? "previous" : source;
    const value = { ...(existing ? rec(key) : { status: "Open" }), rating, source: rowSource };
    for (const k of ["control", "issue", "description", "officer", "closure", "rootCause", "action", "verifiedBy"]) if (get(k)) value[k] = get(k);
    for (const k of ["due", "verifiedOn"]) if (get(k)) {
      if (isoDate(get(k))) value[k] = isoDate(get(k));
      else problems.push(`Row ${n + 2}: date “${get(k)}” could not be read.`);
    }
    if (get("status")) {
      const status = FINDING_STATUSES.find(s => s.toLowerCase() === get("status").toLowerCase());
      if (status) value.status = status;
      else problems.push(`Row ${n + 2}: status “${get("status")}” not recognised, kept as ${value.status}.`);
    }
    const matches = value.control ? matchControls(value.control) : [];
    if (value.control && !matches.length) problems.push(`Row ${n + 2}: control “${value.control}” not recognised as ISO 27001:2022.`);
    else if (rowSource === "current" && matches.length > 1) problems.push(`Row ${n + 2}: “${value.control}” covers ${matches.length} controls. Give one exact number so the annual return can count it.`);
    if (value.status === "Closed" && !value.closure && !filesFor(key).length) {
      value.status = "Ready to close";
      problems.push(`Row ${n + 2}: marked closed but has no closure note, so it is set to Ready to close.`);
    }
    await save(key, value);
    existing ? updated++ : added++;
  }
  render();
  return { added, updated, problems };
}

/* ----------------------------------------------------------- Technical controls */
function technicalPage() {
  const e8 = framework() === "e8";
  return [
    pageHead("Technical controls", e8 ? ["Assess each ", term("Essential Eight"), " statement up to your target ", term("maturity level", "Maturity level"), ". The annual return uses these results."]
      : ["Assess ", term("ASD Essentials"), " actions to get ready for the newer model. This does not replace Essential Eight reporting."],
      [seg([["e8", "Essential Eight"], ["asd", "ASD Essentials"]], framework(), v => update("setting:framework", { value: v }), "Technical model")]),
    el("div", { class: "callout" + (e8 ? "" : " warn"), style: "margin-bottom:18px" }, icon(e8 ? "info" : "alert"), el("div", {}, e8
      ? el("p", {}, "IS18 v10.0.0 and the annual return use the Essential Eight. A statement only counts once it has both an outcome and an ", term("evidence quality", "Evidence quality"), ".")
      : el("p", { text: "ASD Essentials (published 15 October 2026) succeeds the Essential Eight, but IS18 still reports on the Essential Eight until Queensland says otherwise. Ratings do not convert between the two models." }))),
    e8 ? e8Section() : asdSection(),
  ];
}
function e8Section() {
  const target = e8Target(), summary = strategies().map(s => ({ s, ...strategyMaturity(s) }));
  const meets = summary.filter(x => target && x.achieved >= Number(target)).length;
  return [
    el("div", { class: "grid g2", style: "align-items:start" },
      el("div", { class: "card card-pad stack", style: "gap:12px" },
        el("h2", { text: "Target maturity level" }),
        el("p", { class: "muted small", style: "margin:0", text: "Use the target in your department's approved maturity uplift plan. Statements above it are hidden unless you show all levels." }),
        seg([["", "Not set"], ["1", "Level 1"], ["2", "Level 2"], ["3", "Level 3"]], target, v => update("setting:e8target", { value: v }), "Target level"),
        target ? el("div", { class: "row" }, el("b", { text: `${meets} of 8` }), el("span", { class: "muted", text: "strategies meet the target" })) : null,
        tip("Not sure who to ask?", el("p", { style: "margin:0", text: "Most Essential Eight evidence sits with your ICT teams: desktop engineering, identity and access, infrastructure and security operations. Each strategy below has its own hint saying who and what to ask for. Ask for exports and reports from the systems themselves, not screenshots of policies: those score higher." }))),
      el("div", { class: "card card-pad" }, el("h2", { text: "Maturity by strategy", style: "margin-bottom:6px" }),
        el("table", { class: "maturity" }, el("caption", { class: "sr", text: "Maturity level achieved for each strategy" }),
          el("tbody", {}, summary.map(x => el("tr", {},
            el("th", { scope: "row", class: "small", style: "font-weight:550;text-align:left" }, x.s),
            [1, 2, 3].map(L => el("td", { class: "lv" }, el("div", {
              class: `lvbox ${x.levels[L - 1] ? (x.achieved >= L ? "met" : "") : "na"} ${Number(target) === L ? "target" : ""}`,
              text: x.levels[L - 1] ? (x.achieved >= L ? `✓ ML${L}` : `ML${L}`) : "–",
              "aria-label": x.levels[L - 1] ? `Level ${L} ${x.achieved >= L ? "met" : "not met"}${Number(target) === L ? ", target" : ""}` : `No level ${L} statements in the template` }))))))),
        el("p", { class: "tiny muted", style: "margin:8px 0 0", text: "Green means every statement up to that level is met. The blue outline is your target. A dash means the template has no statements at that level." }))),
    el("div", { class: "section-title" }, el("h2", { text: "Statements" }), toggle(ui.allLevels, v => { ui.allLevels = v; render(); }, "Show all levels")),
    el("div", { class: "stack", style: "gap:10px" }, summary.map(x => {
      const rows = x.rows.filter(c => ui.allLevels || !target || level(c) <= Number(target)), name = "e8:" + x.s, h = E8_HINTS[x.s];
      return el("details", { class: "group", open: ui.open.has(name), ontoggle: e => e.target.open ? ui.open.add(name) : ui.open.delete(name) },
        el("summary", {}, icon("chev", 16), el("div", { class: "grow" }, el("b", { text: x.s }),
            el("div", { class: "tiny muted", text: `${x.assessed} of ${x.total} assessed${target ? ` up to level ${target}` : ""}` })),
          el("div", { style: "width:140px" }, bar([[pct(x.assessed, x.total), "b"]], `${pct(x.assessed, x.total)}% assessed`)),
          x.achieved ? pill(`Level ${x.achieved}`, target && x.achieved >= Number(target) ? "green" : "amber") : pill("Level 0")),
        el("div", { class: "items" }, h ? el("div", { class: "item" }, tip("Who to ask and what to ask for", tipList([["Ask", h[0]], ["Ask for", h[1]], ["Usually found in", h[2]]]))) : null,
          rows.map(c => e8Item(c))));
    })),
  ];
}
function e8Item(c) {
  const key = "rate:" + c.id, r = rec(key), outcome = r.outcome || "Not assessed", more = "more:" + c.id;
  const needsReason = outcome === "Not applicable", needsAlt = outcome === "Alternate control";
  return el("div", { class: "item" },
    el("div", { class: "row", style: "align-items:flex-start;flex-wrap:nowrap" }, el("span", { class: "tag", text: "ML" + level(c) }), el("div", { style: "flex:1", text: c.statement })),
    el("div", { class: "form-grid" },
      field("Outcome", selectBox(E8_OUTCOMES.map(([v]) => v), outcome, v => update(key, { outcome: v })), E8_OUTCOMES.find(o => o[0] === outcome)?.[1]),
      field(["Evidence quality (", term("what's this?", "Evidence quality"), ")"], selectBox([["", "Choose…"], ...E8_QUALITY.map(([v]) => v)], r.quality || "", v => update(key, { quality: v })),
        r.quality ? E8_QUALITY.find(q => q[0] === r.quality)?.[1] : outcome !== "Not assessed" ? "Needed for the statement to count." : "How strong the proof is.")),
    needsReason ? field("Why doesn't it apply?", input(r.reason, v => update(key, { reason: v }), { placeholder: "e.g. no internet-facing servers in this environment" }),
      r.reason ? null : "Required: the return counts not applicable as met, so auditors check the reason.", true) : null,
    el("details", { open: ui.open.has(more) || needsAlt, ontoggle: e => e.target.open ? ui.open.add(more) : ui.open.delete(more) },
      el("summary", { class: "small", style: "cursor:pointer;color:var(--accent)", text: "Responsible officer, alternate controls and evidence" }),
      el("div", { class: "stack", style: "gap:12px;margin-top:10px" },
        el("div", { class: "form-grid" },
          field("Responsible officer (role)", input(r.officer, v => update(key, { officer: v }), { placeholder: "e.g. Manager, ICT Operations" })),
          field("Compensating or alternate controls", input(r.compensating, v => update(key, { compensating: v }), { placeholder: "What else achieves the same result" }),
            needsAlt && !r.compensating ? "Describe the alternate control: the return relies on it." : null, needsAlt)),
        el("div", {}, el("div", { class: "small muted", style: "margin-bottom:6px", text: "Evidence that supports this statement" }), evidenceChips(c.evidence)))));
}
function asdSection() {
  const list = S.libraries["asd-essentials"].criteria, domains = [...new Set(list.flatMap(c => c.domains))];
  return el("div", { class: "stack", style: "gap:10px" }, domains.map(domain => {
    const rows = list.filter(c => c.domains.includes(domain)), key = c => `rate:${c.id}:${domain}`;
    const done = rows.filter(c => (rec(key(c)).outcome || "Not assessed") !== "Not assessed").length;
    const full = rows.filter(c => rec(key(c)).outcome === "Fully effective").length, name = "asd:" + domain;
    return el("details", { class: "group", open: ui.open.has(name), ontoggle: e => e.target.open ? ui.open.add(name) : ui.open.delete(name) },
      el("summary", {}, icon("chev", 16), el("div", { class: "grow" }, el("b", { text: domain }),
        el("div", { class: "tiny muted", text: `${done} of ${rows.length} assessed · ${full} fully effective` })),
        el("div", { style: "width:140px" }, bar([[pct(full, rows.length), "g"], [pct(done - full, rows.length), "b"]], `${done} of ${rows.length} assessed`))),
      el("div", { class: "items" }, rows.map(c => el("div", { class: "item" },
        el("div", { class: "row", style: "align-items:flex-start;flex-wrap:nowrap" }, el("span", { class: "tag", text: c.principle }), el("div", { style: "flex:1", text: c.action })),
        el("div", { class: "row" }, seg(ASD_RATINGS.map(r => [r, r]), rec(key(c)).outcome || "Not assessed", v => update(key(c), { outcome: v }), "Rating")),
        evidenceChips(c.evidence)))));
  }));
}

/* ----------------------------------------------------------- Queensland frameworks */
function frameworksPage() {
  const list = S.libraries["qgea-frameworks"].criteria, names = [...new Set(list.map(c => c.framework))];
  return [
    pageHead("Queensland frameworks", ["IS18 requirement 3 asks you to apply three ", term("Queensland Government frameworks", "QGEA frameworks"),
      ". These are the questions from the annual return. Pick the answer that best describes where you are today, not where you plan to be."]),
    el("div", { class: "grid g3" }, names.map(n => {
      const p = qgeaProgress(n), short = n.match(/\(([^)]+)\)/)?.[1] || n;
      return el("div", { class: "card kpi" }, el("div", { class: "label" }, icon("landmark", 17), term(short)),
        el("div", { class: "value" }, String(p.answered), el("small", { text: ` / ${p.total} answered` })), bar([[pct(p.answered, p.total), "b"]], `${p.answered} of ${p.total} answered`),
        el("div", { class: "note", text: p.level === null ? n.replace(/ \([^)]+\)/, "") : `Indicative implementation: ${p.level}%. The spreadsheet calculates the official figure.` }));
    })),
    el("div", { class: "stack", style: "gap:10px;margin-top:18px" }, names.map(n => {
      const qs = list.filter(c => c.framework === n), name = "q:" + n, short = n.match(/\(([^)]+)\)/)?.[1], h = QGEA_HINTS[short];
      return el("details", { class: "group", open: ui.open.has(name), ontoggle: e => e.target.open ? ui.open.add(name) : ui.open.delete(name) },
        el("summary", {}, icon("chev", 16), el("div", { class: "grow" }, el("b", { text: n })), el("span", { class: "small muted", text: `${qgeaProgress(n).answered} of ${qs.length}` })),
        el("div", { class: "items" }, h ? el("div", { class: "item" }, tip("Who can answer these?", tipList([["Ask", h[0]], ["Evidence to look for", h[1]], ["Usually found in", h[2]]]),
            el("p", { style: "margin:0", text: "“Must” questions are mandatory under the framework; “Should” are recommended. Answer honestly: the return feeds whole-of-government planning, not a pass or fail." }))) : null,
          qs.map(c => {
            const key = "qgea:" + c.id, r = rec(key), group = "g-" + c.id;
            return el("div", { class: "item" },
              el("div", { class: "row", style: "align-items:flex-start;flex-wrap:nowrap" },
                el("span", { class: "tag", text: c.obligation === "Must" ? "MUST" : c.obligation === "Should" ? "SHOULD" : "OTHER" }),
                el("b", { id: group, style: "flex:1;font-weight:550", text: c.question })),
              el("div", { class: "options", role: "radiogroup", "aria-labelledby": group }, c.options.map(o => el("label", { class: "option" + (r.answer === o.text ? " chosen" : "") },
                el("input", { type: "radio", name: key, checked: r.answer === o.text, onchange: () => update(key, { answer: o.text }) }), el("span", { text: o.text })))),
              el("div", { class: "row" }, el("div", { style: "flex:1" }, input(r.note, v => update(key, { note: v }), { placeholder: "Notes for the return (optional)", "aria-label": "Notes" })),
                r.answer ? el("button", { class: "btn ghost small", text: "Clear answer", onclick: () => update(key, { answer: "" }) }) : null));
          })));
    })),
  ];
}

/* ----------------------------------------------------------- Audit questions */
async function setScope(c, inScope) {
  const key = "scope:" + c.id;
  if (inScope) return update(key, { inScope: true, reason: "" });
  const values = await formBox({ title: `Take ${c.reference} out of scope?`, action: "Mark out of scope",
    intro: "Leaving a clause or control out of this year's audit is allowed, but the annual return records it and auditors ask why.",
    fields: [{ name: "reason", label: "Reason", type: "textarea", required: true, hint: "e.g. covered by last year's audit under a three-year rotation; not applicable per the Statement of Applicability." }] });
  if (values) await update(key, { inScope: false, reason: values.reason.trim() });
  else render();
}
function questionsPage() {
  const L = S.libraries, q = ui.search.toLowerCase();
  const match = c => !q || [c.question, c.title, c.reference, c.id].some(x => (x || "").toLowerCase().includes(q));
  const block = (name, list, label, scoped, hint) => {
    const shown = list.filter(match), id = "qs:" + name;
    if (!shown.length) return null;
    const heldAll = shown.filter(c => c.evidence.length && c.evidence.every(held)).length;
    return el("details", { class: "group", open: q ? true : ui.open.has(id), ontoggle: e => e.target.open ? ui.open.add(id) : ui.open.delete(id) },
      el("summary", {}, icon("chev", 16), el("div", { class: "grow" }, el("b", { text: name }),
        el("div", { class: "tiny muted", text: `${shown.length} questions · ${heldAll} with all evidence collected` })),
        el("div", { style: "width:140px" }, bar([[pct(heldAll, shown.length), "g"]], `${heldAll} of ${shown.length} with evidence`))),
      el("div", { class: "items" }, el("div", { class: "item" }, tip("Who usually holds this?", el("p", { style: "margin:0", text: hint }))),
        shown.map(c => {
          const scope = rec("scope:" + c.id), inScope = scope.inScope !== false;
          return el("div", { class: "item" },
            el("div", { class: "row", style: "align-items:flex-start;flex-wrap:nowrap" },
              el("span", { class: "tag", text: label(c) }),
              el("div", { style: "flex:1" + (inScope ? "" : ";opacity:.7") }, c.title ? el("div", { class: "small muted", text: c.title }) : null, el("div", { style: "font-weight:550", text: c.question })),
              scoped ? toggle(inScope, v => setScope(c, v), "In scope", { title: "Covered by this year's audit" }) : null),
            !inScope ? el("div", { class: "small", style: "color:var(--amber)" }, el("b", { text: "Out of scope: " }), scope.reason || "no reason recorded") : null,
            c.evidence.length ? evidenceChips(c.evidence) : null);
        })));
  };
  return [
    pageHead("Audit questions", "The questions an auditor is likely to ask, with the evidence that answers each one. Use them to rehearse with each business area and to check nothing is missing. Wording is original and has not yet been checked by an ISO 27001 lead auditor."),
    el("div", { class: "row", style: "margin-bottom:14px" }, searchBox("Search questions or numbers"),
      el("span", { class: "small muted" }, "“In scope” switches set the ", term("audit scope", "Audit scope"), " column in the annual return.")),
    el("div", { class: "stack", style: "gap:10px" },
      block("IS18 requirements and reporting", L.is18.criteria, c => c.id.replace("IS18-", ""), false, CLAUSE_HINTS["IS18"]),
      block("ISO 27001 clauses 4 to 10 (how the ISMS is run)", L["iso27001-clauses"].criteria, c => c.reference, true, CLAUSE_HINTS["ISO 27001 clauses"]),
      block("ISO 27001 Annex A (the security controls)", L["iso27001-annex-a"].criteria, c => c.reference, true, CLAUSE_HINTS["ISO 27001 Annex A"])),
  ];
}

/* ----------------------------------------------------------- Auditor requests (department inbox) */
const INBOX_STATUSES = ["New", "In progress", "Ready to send", "Sent", "Returned", "Accepted by auditor"];
const INBOX_TONE = { "New": "amber", "In progress": "blue", "Ready to send": "blue", "Sent": "", "Returned": "red", "Accepted by auditor": "green" };
const INBOX_HELP = { "New": "Just arrived", "In progress": "Being gathered", "Ready to send": "Goes in the next response pack",
  "Sent": "With the auditor", "Returned": "Auditor needs more", "Accepted by auditor": "Meets the requirement" };
const inbox = () => recordsWith("areq:").filter(r => r.engagementId === rec("setting:engagement").id).sort((a, b) => (a.ref || "").localeCompare(b.ref || ""));
function inboxPage() {
  const eng = rec("setting:engagement"), all = inbox();
  const ready = all.filter(r => r.status === "Ready to send").length;
  const shown = all.filter(r => ui.inboxView === "all" || r.status === ui.inboxView);
  const importRequests = f => receivePack("/api/exchange/import-requests", f, r => toast(`${r.added} new and ${r.updated} updated requests from ${r.auditor || "your auditor"}`));
  const importFeedback = f => receivePack("/api/exchange/import-feedback", f, r => toast(`${r.accepted} accepted, ${r.returned} returned with feedback`));
  if (!eng.id) return [
    pageHead("Auditor requests", "When your auditor uses Assure18, they send you a request pack listing what they need. Import it here to track each request and send everything back in one go."),
    el("div", { class: "card empty" }, icon("inbox", 44), el("b", { text: "No requests yet" }),
      el("p", { text: "Your auditor will send an encrypted file ending in .a18 (a request pack), and give you its passphrase separately. Save the file, then choose it here." }),
      S.link ? el("p", { class: "small", text: `Linked to ${S.link.partner}. Their requests appear here as soon as they send them.` })
        : el("div", { class: "row", style: "justify-content:center" }, filePicker("Import request pack", PACK_FILES, importRequests),
          S.me.role === "owner" ? el("button", { class: "btn", onclick: enterLinkCode }, icon("link", 16), "Enter a link code") : null),
      S.link ? null : el("p", { class: "small muted", style: "margin:0", text: "If your auditor uses Assure18 on this site too, they can give you a link code instead, so nothing needs to be passed around as files." })),
    el("div", { class: "flow", style: "margin-top:16px" },
      el("div", {}, el("b", { text: "1. Import the request pack" }), "Each request appears here with its due date and priority."),
      el("div", {}, el("b", { text: "2. Gather and attach" }), "Requests linked to an evidence item reuse what you've already collected."),
      el("div", {}, el("b", { text: "3. Send a response pack" }), "One encrypted file with every ready item, fingerprinted so the auditor can trust it.")),
  ];
  return [
    pageHead("Auditor requests", ["From ", el("b", { text: [eng.auditor, eng.firm].filter(Boolean).join(", ") || "your auditor" }),
      eng.periodStart ? ` · audit period ${auDate(eng.periodStart)} to ${auDate(eng.periodEnd)}` : "",
      ...(S.link ? [". Mark each request ready, then send them straight to your auditor together."] : [". Mark each request ready, then send them back together as a ", term("response pack", "Response pack"), "."])],
      [S.link ? null : el("button", { class: "btn", onclick: phraseDialog }, icon("lock", 16), "Passphrase"),
       S.link ? null : filePicker("Import feedback", PACK_FILES, importFeedback, false),
       S.link ? null : filePicker("Import updated requests", PACK_FILES, importRequests, false),
       el("button", { class: "btn primary", disabled: !ready, onclick: () => sendOut("/api/exchange/response", "response.a18", "response") },
         icon("send", 16), (S.link ? "Send to auditor" : "Send response") + (ready ? ` (${ready})` : ""))]),
    S.link ? linkedNote() : el("div", { class: "callout", style: "margin-bottom:16px" }, icon("lock"), el("p", { text: "The response pack contains the files themselves. Send it only through a channel your department approves for the highest classification inside it, such as a secure file transfer service, and never by personal email." })),
    el("div", { class: "row", style: "margin-bottom:14px" }, seg([["all", `All (${all.length})`], ...INBOX_STATUSES.map(s => [s, `${s} (${all.filter(r => r.status === s).length})`])],
      ui.inboxView, v => { ui.inboxView = v; render(); }, "Filter requests")),
    shown.length ? el("div", { class: "card" }, el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["Ref", "Request", "Priority", "Due", "Status"].map(h => el("th", { scope: "col", text: h })))),
      el("tbody", {}, shown.map(r => {
        const open = () => openDrawer({ type: "inbox", id: r.key });
        return el("tr", { class: "click", onclick: open }, el("td", { class: "small", text: r.ref }),
          el("td", {}, rowLink(r.title, open), el("div", { class: "tiny muted", text: [r.area, (r.clauses || []).join(", ")].filter(Boolean).join(" · ") })),
          el("td", {}, r.priority === "High" ? pill("High", "red") : el("span", { class: "small", text: r.priority })),
          el("td", { class: "small" }, r.due ? (r.due < today() && !["Sent", "Accepted by auditor"].includes(r.status) ? pill(auDate(r.due), "red") : auDate(r.due)) : "–"),
          el("td", {}, pill(r.status, INBOX_TONE[r.status])));
      }))))) : el("div", { class: "card empty" }, icon("inbox", 40), el("b", { text: "Nothing in this view" })),
  ];
}
function inboxDrawer(key) {
  const r = rec(key);
  if (!r.title) return null;
  const item = r.evidenceId && evidenceItem(r.evidenceId), last = (r.feedback || []).slice(-1)[0];
  const set = (k, v) => update(key, { [k]: v }).then(renderLayer);
  const own = filesFor(key).length + (item ? filesFor(item.id).length : 0);
  return {
    eyebrow: `${r.ref} · ${r.area || "Auditor request"}`, title: r.title,
    sub: [pill(r.status, INBOX_TONE[r.status]), r.priority === "High" ? pill("High priority", "red") : null, r.due ? pill("Due " + auDate(r.due), r.due < today() ? "red" : "") : null],
    body: [
      last ? el("div", { class: "feedback" + (last.verdict === "Meets" ? " meets" : ""), role: "note" },
        el("b", { text: `Auditor's verdict: ${last.verdict}${last.reason ? " · " + last.reason : ""}` }),
        last.comment ? el("p", { style: "margin:4px 0 0", text: last.comment }) : null,
        last.needed ? el("p", { style: "margin:6px 0 0" }, el("b", { style: "display:inline", text: "What would meet it: " }), last.needed) : null,
        last.reason && FEEDBACK_REASONS[last.reason] ? el("p", { class: "small muted", style: "margin:6px 0 0", text: FEEDBACK_REASONS[last.reason] }) : null) : null,
      r.detail ? el("section", {}, el("h3", { text: "What the auditor asked for", style: "margin-bottom:6px" }), el("p", { style: "white-space:pre-wrap;margin:0", text: r.detail })) : null,
      (r.clauses || []).length ? el("p", { class: "small muted", style: "margin:0", text: "Relates to " + r.clauses.join(", ") }) : null,
      item ? el("div", { class: "callout" }, icon("folder"), el("div", {}, el("p", {}, "This is your evidence item ", el("b", { text: item.title }),
        `. Its ${plural(filesFor(item.id).length, "file")} will be sent with the response.`),
        el("button", { class: "btn small", onclick: () => openDrawer({ type: "evidence", id: item.id }) }, "Open the evidence item"))) : null,
      item ? tip("Where to find this", tipList([["Usually held by", item.owner], ["Where to look", item.where], ["What good looks like", item.good]])) : null,
      el("section", { class: "stack", style: "gap:10px" }, el("h3", { text: item ? "Extra files for this request" : "Files" }), fileList(key), uploader(key)),
      field("Your reply to the auditor", textarea(r.response, v => set("response", v), { rows: 3, placeholder: "e.g. The signed version is attached; the draft was superseded in October." }),
        "Explain anything the files don't, or why something doesn't exist."),
      el("div", { class: "row" },
        r.status === "Ready to send" ? el("button", { class: "btn", onclick: () => set("status", "In progress") }, "Not ready yet")
          : el("button", { class: "btn primary", onclick: () => { if (!own && !r.response) { toast("Attach a file or write a reply first", "error"); return; } set("status", "Ready to send"); } }, icon("check", 16), "Mark ready to send"),
        r.status === "New" ? el("button", { class: "btn ghost", onclick: () => set("status", "In progress") }, "Mark in progress") : null),
      (r.feedback || []).length > 1 ? el("details", { class: "group" }, el("summary", {}, icon("chev", 16), el("b", { class: "grow", text: "Earlier feedback" })),
        el("div", { class: "items" }, r.feedback.slice(0, -1).reverse().map(f => el("div", { class: "item small" }, el("b", { text: `${f.verdict}${f.reason ? " · " + f.reason : ""} (${auDate(f.reviewedOn)})` }), f.comment)))) : null,
    ],
  };
}

/* ----------------------------------------------------------- Board report */
/** Australian financial year label for a date, e.g. 2026-27. */
function yearLabel(iso) {
  const d = new Date((iso || today()) + "T00:00:00"), y = d.getFullYear() - (d.getMonth() < 6 ? 1 : 0);
  return `${y}-${String((y + 1) % 100).padStart(2, "0")}`;
}
/** This year's headline figures, kept so next year's board report can compare against them. */
function yearSnapshot() {
  const r = readiness(), o = r.o;
  return { label: yearLabel(o.periodEnd || o.auditDate), savedOn: today(), source: "saved at the end of the review",
    acceptedPct: pct(r.accepted, r.items.length), evidencePct: r.evidencePct, openFindings: r.open.length, overdueFindings: r.late.length,
    atTarget: r.target ? r.maturity.filter(m => m.achieved >= r.target).length : null, e8Total: r.maturity.length, e8Target: r.target || null,
    qgeaPct: pct(r.q.answered, r.q.total), e8: Object.fromEntries(r.maturity.map(m => [m.name, m.achieved])),
    raised: Object.fromEntries(Object.keys(RATINGS).map(k => [k, r.all.filter(f => f.rating === k && sourceOf(f) === "current").length])) };
}
const lastYear = () => rec("setting:lastyear");
const logoSet = () => !!rec("setting:logo").data;
const isNum = v => typeof v === "number" && Number.isFinite(v);
/** A change against last year, worded for a board: "+12 pts", "3 fewer", "No change". */
function change(now, last, { unit = "", higherIsBetter = true, noun = "" } = {}) {
  if (!isNum(now) || !isNum(last)) return null;
  const d = Math.round((now - last) * 10) / 10;
  if (!d) return { text: "No change", good: null, dir: "" };
  const better = higherIsBetter ? d > 0 : d < 0;
  const text = unit ? `${d > 0 ? "+" : "−"}${Math.abs(d)} ${unit}` : !higherIsBetter ? `${Math.abs(d)} ${d < 0 ? "fewer" : "more"}${noun}` : `${d > 0 ? "+" : "−"}${Math.abs(d)}${noun}`;
  return { text, good: better, dir: d > 0 ? "up" : "down" };
}
function boardModel() {
  const r = readiness(), o = r.o, ly = lastYear(), has = Object.keys(ly).length > 0;
  const nowLabel = yearLabel(o.periodEnd || o.auditDate), lastLabel = ly.label || "Last year";
  const atTarget = r.target ? r.maturity.filter(m => m.achieved >= r.target).length : null, qPct = pct(r.q.answered, r.q.total);
  const acceptedPct = pct(r.accepted, r.items.length);
  const closed = r.all.length - r.open.length;
  const withLast = (d, suffix) => d && d.text !== "No change" ? { ...d, text: `${d.text} ${suffix}` } : d;
  const prev = r.all.filter(f => sourceOf(f) === "previous"), cur = r.all.filter(f => sourceOf(f) === "current");
  const audited = cur.length > 0 || (o.auditDate && o.auditDate <= today()); // this year's findings only compare once the audit has started
  const kpis = [
    { label: "Evidence collected", value: `${r.evidencePct}%`, detail: `${r.heldN} of ${r.items.length} items, ${r.accepted} checked`,
      delta: withLast(change(r.evidencePct, ly.evidencePct, { unit: "pts" }), "on last year") },
    { label: "Evidence accepted", value: acceptedPct + "%", detail: r.accepted + " of " + r.items.length + " items",
      delta: withLast(change(acceptedPct, ly.acceptedPct, { unit: "pts" }), "on last year") },
    r.e8 ? { label: "Strategies at target", value: r.target ? `${atTarget} of ${r.maturity.length}` : "No target", detail: r.target ? `Target maturity level ${r.target}` : "Set a target level",
      delta: r.target ? withLast(change(atTarget, ly.atTarget), "on last year") : null }
      : { label: "ASD Essentials assessed", value: `${pct(r.tech.assessed, r.tech.total)}%`, detail: `${r.tech.assessed} of ${r.tech.total} ratings`, delta: null },
    { label: "Findings closed", value: r.all.length ? pct(closed, r.all.length) + "%" : "N/A",
      detail: r.all.length ? closed + " of " + r.all.length + " closed, " + r.late.length + " overdue" : "No findings recorded", delta: null },
  ];
  const rows = has ? [
    ["Evidence collected", ly.evidencePct, r.evidencePct, "%", { unit: "pts" }],
    ["Open findings", ly.openFindings, r.open.length, "", { higherIsBetter: false }],
    ["Findings past the agreed date", ly.overdueFindings, r.late.length, "", { higherIsBetter: false }],
    r.e8 && r.target ? ["Essential Eight strategies at target", ly.atTarget, atTarget, ` of ${r.maturity.length}`, {}] : null,
    ["Framework questions answered", ly.qgeaPct, qPct, "%", { unit: "pts" }],
    audited ? ["Major non-conformities raised at the audit", isNum(ly.raised?.majNC) ? ly.raised.majNC : (prev.length ? prev.filter(f => f.rating === "majNC").length : undefined),
      cur.filter(f => f.rating === "majNC").length, "", { higherIsBetter: false }] : null,
  ].filter(Boolean).filter(([, last]) => isNum(last)).map(([metric, last, now, suffix, opts]) =>
    ({ metric, last: `${last}${suffix}`, now: `${now}${suffix}`, change: change(now, last, opts) })) : [];
  const reasons = r.reasons.map(x => x.charAt(0).toUpperCase() + x.slice(1));
  return {
    org: o.name || "", classification: r.mark, yearLabel: nowLabel, auditType: AUDIT_TYPES[o.auditType] || "", auditDate: o.auditDate || "",
    preparedBy: [myName(), o.preparerRole].filter(Boolean).join(", "), preparedOn: today(), audience: o.boardAudience || "",
    acceptedPct, status: { tone: r.rating[0], label: r.rating[1], summary: r.rating[2], reasons },
    kpis,
    messages: [
      { title: "Evidence", text: `${r.heldN} of ${r.items.length} items held (${r.evidencePct}%), ${r.accepted} checked as suitable.${r.areaRows[0] && r.areaRows[0].pc < 100 ? ` Furthest behind: ${r.areaRows[0].a} (${r.areaRows[0].pc}%).` : ""}` },
      { title: "Findings", text: `${r.open.length ? `${r.open.length} open, ${r.late.length} past the agreed date.` : "No open findings."}${prev.length ? ` ${prev.filter(f => !isOpen(f)).length} of last year's ${prev.length} closed.` : ""}` },
      r.e8 ? { title: "Essential Eight", text: !r.target ? "No target maturity level is set yet." : r.below.length
        ? `${r.maturity.length - r.below.length} of ${r.maturity.length} strategies at target level ${r.target}${isNum(ly.atTarget) ? `, compared with ${ly.atTarget} last year` : ""}. Lowest: ${[...r.below].sort((a, b) => a.achieved - b.achieved)[0].name} (level ${[...r.below].sort((a, b) => a.achieved - b.achieved)[0].achieved}).`
        : `All ${r.maturity.length} strategies at target level ${r.target}.` } : null,
      r.requests.length ? { title: "Auditor requests", text: `${r.requests.length} received, ${r.requests.filter(x => ["Sent", "Accepted by auditor"].includes(x.status)).length} answered.` } : null,
    ].filter(Boolean),
    asks: r.asks.map(([title, text]) => ({ title, text })),
    comparison: { lastLabel, nowLabel, rows, note: has ? `${lastLabel} figures are ${ly.source === "entered in Settings" ? "as entered in Settings" : "those saved at the end of last year's review"}${ly.savedOn ? ` (${auDate(ly.savedOn)})` : ""}. This year's are as at ${auDate(today())}.` : "" },
    e8: r.e8 ? { target: r.target, strategies: r.maturity.map(m => ({ name: m.name, now: m.achieved, last: isNum(ly.e8?.[m.name]) ? ly.e8[m.name] : null, assessed: m.assessed, total: m.total })) } : null,
    findings: { open: r.open.length, overdueCount: r.late.length, previousTotal: prev.length, previousClosed: prev.filter(f => !isOpen(f)).length,
      repeat: cur.filter(f => repeatOf(f).length).length,
      byRating: Object.entries(RATINGS).map(([k, v]) => { const list = r.all.filter(f => f.rating === k);
        return { rating: k, name: v.name, lastYear: isNum(ly.raised?.[k]) ? ly.raised[k] : prev.filter(f => f.rating === k).length, thisYear: cur.filter(f => f.rating === k).length,
          open: list.filter(isOpen).length, overdue: list.filter(isLate).length, closed: list.filter(f => !isOpen(f)).length }; }),
      overdue: r.late.map(f => ({ id: f.issue || "", rating: f.rating, text: f.description || "", officer: f.officer || "", due: f.due || "" })) },
    evidenceTiles: [
      { label: "Evidence held", value: `${r.heldN} of ${r.items.length}`, detail: `${r.evidencePct}% of items` },
      { label: "Checked as suitable", value: String(r.accepted), detail: `${r.heldN - r.accepted} waiting to be checked` },
      { label: "Requests overdue", value: String(r.items.filter(i => reqOverdue(i.id)).length), detail: `across ${plural(r.areaRows.filter(a => a.overdue).length, "business area")}` }],
    requirements: REQUIREMENTS.map(([k, t]) => { const st = requirementStats(k); return { name: `${k === "R" ? "Reporting" : k}. ${t}`, pct: pct(st.held, st.ids.length), detail: `${st.held} of ${st.ids.length}` }; }),
    areas: r.areaRows.map(a => ({ name: a.a, pct: a.pc, detail: `${a.got} of ${a.list.length}`, overdue: a.overdue })),
    nextActions: r.steps.slice(0, 6).map(st => sentence(st[2].charAt(0).toUpperCase() + st[2].slice(1))),
  };
}
function downloadBoardReport() {
  return download("/api/export/board.pdf", "board-report.pdf", "POST", JSON.stringify(boardModel()));
}

/* ----------------------------------------------------------- Reports */
function reportsPage() {
  if (!ui.plan) api("/api/export/plan").then(p => { ui.plan = p; if (ui.route === "reports") render(); }).catch(() => {});
  const plan = ui.plan, t = S.templates;
  const card = (iconName, title, who, what, actions, extra) => el("div", { class: "card card-pad stack", style: "gap:12px" },
    el("div", { class: "row", style: "flex-wrap:nowrap;align-items:flex-start" }, el("span", { style: "width:40px;height:40px;border-radius:10px;display:grid;place-items:center;background:var(--accent-soft);color:var(--accent);flex:none" }, icon(iconName, 20)),
      el("div", {}, el("h2", { text: title }), el("div", { class: "small muted", text: who }))),
    el("p", { style: "margin:0" }, what), extra, el("div", { class: "row", style: "margin-top:auto" }, actions));
  return [
    pageHead("Reports", "Everything is generated on this computer from what you have entered. Check each file before you send it on."),
    S.templates.sample ? el("div", { class: "callout", style: "margin-bottom:16px" }, icon("info"), el("p", { class: "small", style: "margin:0" },
      "In the demo, the spreadsheet and Word draft are samples laid out from scratch with the same answers. In your own workspace they fill the official IS18 templates.")) : null,
    el("div", { class: "grid g2" },
      card("chart", "Board report (PDF)", "For: the board, audit and risk committee, director-general",
        ["A polished pulse check for executive or board level: the overall position, how this year compares with last year, findings and corrective actions, and evidence readiness. ",
          logoSet() ? "Your logo is on the cover." : el("span", {}, el("a", { href: "#/settings", text: "Add your logo" }), " to put it on the cover.")],
        [el("button", { class: "btn primary", onclick: downloadBoardReport }, icon("download", 16), "Download PDF")],
        Object.keys(lastYear()).length ? null : el("div", { class: "callout" }, icon("info"), el("p", { class: "small", style: "margin:0" },
          "No figures from last year yet, so the report can't compare years. ", el("a", { href: "#/settings", text: "Enter last year's results" }), " in Settings."))),
      card("print", "Executive briefing", "For: managers and directors",
        "A detailed summary of readiness: evidence by business area, findings, Essential Eight maturity against target and the next actions. Print it or save it as PDF.",
        [el("a", { class: "btn primary", href: "#/briefing" }, icon("arrow", 16), "Open briefing")]),
      card("download", "Annual return spreadsheet", "For: the Cyber Security Unit, via your audit and risk committee",
        "The official data submission template with your answers filled in. Only input cells are written, and the template's formulas recalculate when you open it.",
        [el("button", { class: "btn primary", disabled: !t.return, onclick: () => download("/api/export/return.xlsx", "annual-return.xlsx") }, icon("download", 16), t.sample ? "Download sample spreadsheet" : "Download spreadsheet")],
        plan ? el("div", { class: "stack", style: "gap:10px" },
          el("ul", { class: "small", style: "margin:0;padding-left:18px;color:var(--ink-2)" }, plan.summary.map(s => el("li", { text: s }))),
          plan.attention.length ? el("div", { class: "callout warn" }, icon("alert"), el("div", {}, el("b", { class: "small", text: "Worth fixing first" }),
            el("ul", { class: "small" }, plan.attention.slice(0, 6).map(s => el("li", { text: s })), plan.attention.length > 6 ? el("li", { text: `and ${plan.attention.length - 6} more` }) : null))) : null)
          : el("p", { class: "small muted", text: "Checking what will be filled…" })),
      card("file", "Audit report draft (Word)", "For: whoever writes this year's audit report",
        "The official ISMS Assurance Audit Report template with the cover, finding counts and finding tables filled in, plus last year's open non-conformities. The narrative sections are left for the author.",
        [el("button", { class: "btn primary", disabled: !t.report, onclick: () => download("/api/export/report.docx", "audit-report.docx") }, icon("download", 16), t.sample ? "Download sample Word draft" : "Download Word draft")],
        !t.report ? el("div", { class: "callout warn" }, icon("alert"), el("p", { class: "small", text: "Put the official report template (.docx) in reference/audit-report-template to enable this." })) : null),
      card("list", "Registers for the auditor", "For: the auditor, action officers and business areas",
        ["The evidence register lists every file with its classification, ", term("evidence type", "Evidence type"), ", who accepted it and a SHA-256 fingerprint, so an auditor can confirm a file hasn't changed."],
        [el("a", { class: "btn", href: "/api/evidence-register.csv" }, icon("download", 16), "Evidence register"),
         el("a", { class: "btn", href: "/api/findings.csv" }, icon("download", 16), "Findings"),
         el("a", { class: "btn", href: "/api/requests.csv" }, icon("download", 16), "Evidence requests")])),
    el("div", { class: "callout", style: "margin-top:18px" }, icon("lock"), el("div", {},
      el("p", {}, el("b", { text: "Handle exported files like the material in them. " }), "Mark and store them at the right classification, and only send them through channels your department has approved."))),
  ];
}
/** The figures behind the executive briefing and the board report, worked out once. */
function readiness() {
  const o = org(), items = evidenceItems(), all = findings(), open = all.filter(isOpen), late = open.filter(isLate);
  const areas = [...new Set(items.map(i => i.area))].sort();
  const heldN = items.filter(i => held(i.id)).length, accepted = items.filter(i => statusOf(i.id) === "Accepted").length;
  const e8 = framework() === "e8", tech = e8 ? e8Progress() : asdProgress(), q = qgeaProgress();
  const mark = ["OFFICIAL", "SENSITIVE", "PROTECTED"].includes(o.classification) ? o.classification : "OFFICIAL";
  const steps = nextSteps().filter(s => !String(s[5]).includes("settings")), requests = inbox();
  const evidencePct = pct(heldN, items.length), auditIn = o.auditDate ? daysUntil(o.auditDate) : null;
  const target = Number(e8Target()) || 0, maturity = e8 ? strategies().map(s => ({ name: s, ...strategyMaturity(s) })) : [];
  const below = maturity.filter(m => target && m.achieved < target), lateMajor = late.filter(f => f.rating === "majNC");
  const returned = requests.filter(r => r.status === "Returned"), requestsLate = requests.filter(r => r.due && r.due < today() && !["Sent", "Accepted by auditor"].includes(r.status));
  const areaRows = areas.map(a => {
    const list = items.filter(i => i.area === a), got = list.filter(i => held(i.id)).length;
    return { a, list, got, pc: pct(got, list.length), overdue: list.filter(i => reqOverdue(i.id)).length, notAsked: list.filter(i => statusOf(i.id) === "Not requested").length };
  }).sort((x, y) => x.pc - y.pc || y.overdue - x.overdue);

  // Overall rating: the reasons are shown, so the rating is never a black box.
  const red = [], amber = [];
  if (evidencePct < 50) red.push(`only ${evidencePct}% of evidence is collected`);
  else if (evidencePct < 85) amber.push(`${100 - evidencePct}% of evidence is still to collect`);
  const majors = open.filter(f => f.rating === "majNC");
  if (majors.length > lateMajor.length) red.push("major non-conformities remain open");
  const expired = items.filter(i => rec("req:" + i.id).reviewBy && rec("req:" + i.id).reviewBy < today());
  if (expired.length) amber.push(expired.length + " evidence items need a fresh review");
  if (accepted < heldN) amber.push((heldN - accepted) + " collected items still need acceptance");
  if (q.answered < q.total) amber.push("framework questions remain unanswered");
  if (!e8) amber.push("check the Essential Eight assessment before reporting");
  if (lateMajor.length) red.push(`${plural(lateMajor.length, "major non-conformity", "major non-conformities")} past the agreed date`);
  if (late.length > lateMajor.length) amber.push(`${plural(late.length - lateMajor.length, "finding")} past the agreed date`);
  if (auditIn !== null && auditIn <= 30 && evidencePct < 80) red.push(`fieldwork starts in ${plural(auditIn, "day")}`);
  if (below.length) amber.push(`${plural(below.length, "Essential Eight strategy", "Essential Eight strategies")} below the target level`);
  if (e8 && tech.assessed < tech.total) amber.push("the Essential Eight assessment isn't finished");
  if (e8 && !target) amber.push("no Essential Eight target level is set");
  if (returned.length) amber.push(`${plural(returned.length, "auditor request")} returned for more work`);
  if (requestsLate.length) amber.push(`${plural(requestsLate.length, "auditor request")} overdue`);
  const rating = red.length ? ["red", "Not ready", "Significant gaps need attention before the audit."]
    : amber.length ? ["amber", "At risk", "Preparation is under way, with some gaps to close."]
      : ["green", "On track", "Evidence, findings and maturity are where they should be."];
  const reasons = [...red, ...amber];

  // What an executive can do about it.
  const asks = [];
  if (lateMajor.length || late.length) asks.push(["Confirm owners and new dates for overdue findings",
    `${plural(late.length, "finding")} overdue${lateMajor.length ? `, ${lateMajor.length} of them major` : ""}. Auditors check that agreed actions were completed on time.`]);
  const slow = areaRows.filter(r => r.list.length >= 2 && r.pc < 50).slice(0, 3);
  if (slow.length) asks.push(["Ask business areas to supply outstanding evidence", slow.map(r => `${r.a} (${r.got} of ${r.list.length})`).join(", ") + "."]);
  if (below.length) asks.push(["Support uplift where maturity is below target", below.slice(0, 4).map(m => `${m.name} (level ${m.achieved} of ${target})`).join(", ") + "."]);
  if (e8 && !target) asks.push(["Endorse an Essential Eight target maturity level", "It sets what the organisation is assessed against and planned to reach."]);
  const returnDue = keyDates().find(([n]) => n.startsWith("Annual return"));
  if (returnDue && daysUntil(returnDue[1]) <= 120) asks.push(["Schedule the audit and risk committee", `The annual return is due ${auDate(returnDue[1])} and needs the committee's endorsement first.`]);
  return { o, items, all, open, late, areas, heldN, accepted, e8, tech, q, mark, steps, requests, evidencePct, auditIn, target, maturity, below, lateMajor, returned, requestsLate, areaRows, rating, reasons, asks };
}
function briefingPage() {
  const { o, items, all, open, late, areas, heldN, accepted, e8, tech, q, mark, steps, requests, evidencePct, auditIn, target, maturity, below, lateMajor, returned, requestsLate, areaRows, rating, reasons, asks } = readiness();

  const bar = (value, tone) => el("span", { class: "bar", role: "img", "aria-label": `${value}%` }, el("i", { class: tone || (value >= 85 ? "green" : value >= 50 ? "amber" : "red"), style: `width:${Math.max(0, Math.min(100, value))}%` }));
  const table = (heads, rows, cls) => el("table", { class: cls || null }, el("thead", {}, el("tr", {}, heads.map(h => el("th", { scope: "col", text: h })))),
    el("tbody", {}, rows.map(r => el("tr", {}, r.map(c => el("td", {}, c))))));
  const kpi = (value, label, detail, barValue) => el("div", {}, el("b", { text: value }), el("span", { text: label }), barValue == null ? null : bar(barValue), detail ? el("small", { text: detail }) : null);
  return [
    el("div", { class: "row no-print", style: "justify-content:space-between;margin-bottom:18px" },
      el("a", { class: "btn", href: "#/reports" }, "← Back to reports"),
      el("div", { class: "row" }, el("span", { class: "small muted", text: "Choose “Save as PDF” in the print window for a PDF." }),
        el("button", { class: "btn primary", onclick: () => print() }, icon("print", 16), "Print or save as PDF"))),
    el("style", { text: `@page { @top-center { content: "${mark}"; font: 700 9pt sans-serif; letter-spacing: .12em; color: #9b1c14; }
      @bottom-center { content: "${mark}"; font: 700 9pt sans-serif; letter-spacing: .12em; color: #9b1c14; }
      @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8pt sans-serif; color: #666; } }` }),
    el("article", { class: "doc briefing", "aria-label": "Briefing document" },
      el("div", { class: "mark", text: mark }),
      el("div", { class: "masthead" },
        el("div", {}, el("div", { class: "kicker", text: "Executive briefing" }), el("h1", { text: "IS18 audit readiness" }),
          el("div", { class: "sub", text: [o.name || "Organisation name not set", AUDIT_TYPES[o.auditType]].filter(Boolean).join(" · ") })),
        el("dl", { class: "facts" },
          el("dt", { text: "Prepared" }), el("dd", { text: `${auDate(today())}${myName() ? ", " + myName() : ""}` }),
          o.auditDate ? [el("dt", { text: "Fieldwork" }), el("dd", { text: `${auDate(o.auditDate)}${auditIn >= 0 ? ` (in ${plural(auditIn, "day")})` : ""}` })] : null,
          o.auditor ? [el("dt", { text: "Auditor" }), el("dd", { text: [o.auditor, o.auditorRole].filter(Boolean).join(", ") })] : null)),
      el("section", { class: "verdict " + rating[0] },
        el("div", { class: "verdict-badge" }, el("span", { text: "Overall" }), el("b", { text: rating[1] })),
        el("div", {}, el("p", { class: "verdict-lead", text: rating[2] }),
          reasons.length ? el("p", { text: "Because " + (reasons.length > 1 ? reasons.slice(0, -1).join(", ") + " and " + reasons.at(-1) : reasons[0]) + "." }) : null)),
      el("div", { class: "kpis" },
        kpi(`${evidencePct}%`, "evidence collected", `${heldN} of ${items.length} items, ${accepted} checked`, evidencePct),
        kpi(String(open.length), "open findings", late.length ? `${late.length} overdue` : "none overdue", null),
        e8 ? kpi(target ? `${maturity.filter(m => m.achieved >= target).length} of ${maturity.length}` : "–", "strategies at target", target ? `target maturity level ${target}` : "no target set", null)
          : kpi(`${pct(tech.assessed, tech.total)}%`, "ASD Essentials assessed", null, pct(tech.assessed, tech.total)),
        kpi(`${pct(q.answered, q.total)}%`, "framework questions answered", `${q.answered} of ${q.total}`, pct(q.answered, q.total))),
      el("div", { class: "two" },
        el("section", {}, el("h2", { text: "Key messages" }),
          el("ul", { class: "messages" },
            el("li", {}, el("b", { text: "Evidence. " }), `${heldN} of ${items.length} items held (${evidencePct}%), ${accepted} checked as suitable.${areaRows[0] && areaRows[0].pc < 100 ? ` Furthest behind: ${areaRows[0].a} (${areaRows[0].pc}%).` : ""}`),
            el("li", {}, el("b", { text: "Findings. " }), open.length ? `${open.length} open, ${late.length} past the agreed date.` : "No open findings.",
              all.filter(f => !isOpen(f)).length ? ` ${all.filter(f => !isOpen(f)).length} closed.` : ""),
            e8 ? el("li", {}, el("b", { text: "Essential Eight. " }), !target ? "No target level set yet." : below.length
              ? `${maturity.length - below.length} of ${maturity.length} strategies at target level ${target}. Lowest: ${[...below].sort((a, b) => a.achieved - b.achieved)[0].name} (level ${[...below].sort((a, b) => a.achieved - b.achieved)[0].achieved}).`
              : `All ${maturity.length} strategies at target level ${target}.`) : null,
            requests.length ? el("li", {}, el("b", { text: "Auditor requests. " }), `${requests.length} received, ${requests.filter(r => ["Sent", "Accepted by auditor"].includes(r.status)).length} answered, ${requests.filter(r => r.status === "Accepted by auditor").length} accepted${returned.length ? `, ${returned.length} returned` : ""}.`) : null)),
        el("section", {}, el("h2", { text: "Where your support is needed" }),
          asks.length ? el("ol", { class: "asks" }, asks.map(([t, d]) => el("li", {}, el("b", { text: t }), el("span", { text: d }))))
            : el("p", { text: "Nothing needs a decision at this stage. Preparation is on track." }))),
      e8 ? [el("h2", { text: "Essential Eight maturity" }),
        el("div", { class: "maturity" }, maturity.map(m => el("div", { class: "mrow" },
          el("span", { class: "mname", text: m.name }),
          el("span", { class: "levels", role: "img", "aria-label": `Level ${m.achieved}${target ? ` of target ${target}` : ""}` },
            [1, 2, 3].map(L => el("i", { class: [L <= m.achieved ? (target && m.achieved < target ? "amber" : "green") : "", L === target ? "target" : ""].join(" ").trim() || null, text: String(L) }))),
          el("span", { class: "mnote", text: !target ? `Level ${m.achieved}` : m.achieved >= target ? "Meets target" : m.assessed < m.total ? `Level ${m.achieved}, assessment incomplete` : `Level ${m.achieved}, below target` })))),
        el("p", { class: "legend", text: target ? `Filled boxes show the level achieved. The outlined box is the target, level ${target}.` : "Filled boxes show the level achieved. Set a target level to compare against it." })]
        : [el("h2", { text: "ASD Essentials readiness" }), el("p", { text: `${tech.assessed} of ${tech.total} action and domain ratings recorded. Readiness only: IS18 reporting still uses the Essential Eight.` })],
      el("h2", { text: "Readiness by IS18 requirement" }),
      table(["Requirement", "Evidence collected", ""], REQUIREMENTS.map(([k, t]) => {
        const st = requirementStats(k), v = pct(st.held, st.ids.length);
        return [`${k === "R" ? "Reporting" : k}. ${t}`, `${st.held} of ${st.ids.length}, ${st.accepted} checked`, bar(v)];
      }), "with-bars"),
      el("h2", { text: "Evidence by business area" }),
      table(["Business area", "Collected", "", "Not yet asked", "Overdue"], areaRows.map(r =>
        [r.a, `${r.got} of ${r.list.length}`, bar(r.pc), String(r.notAsked), r.overdue ? el("b", { class: "late", text: String(r.overdue) }) : "0"]), "with-bars"),
      el("p", { class: "legend", text: "Business areas furthest behind are listed first." }),
      el("h2", { text: "Findings" }),
      table(["Rating", "Open from last year", "Open from this year", "Overdue", "Closed"], Object.entries(RATINGS).map(([k, v]) => {
        const list = all.filter(f => f.rating === k);
        return [v.name, String(list.filter(f => isOpen(f) && sourceOf(f) === "previous").length), String(list.filter(f => isOpen(f) && sourceOf(f) === "current").length),
          String(list.filter(isLate).length), String(list.filter(f => !isOpen(f)).length)];
      })),
      late.length ? [el("h3", { text: "Overdue findings" }),
        table(["ID", "Rating", "Finding", "Action officer", "Was due"], late.map(f => [f.issue || "–", RATINGS[f.rating]?.short || f.rating, f.description || "", f.officer || "–", auDate(f.due)]))] : null,
      requests.length ? [el("h2", { text: "Auditor requests" }), table(["Status", "Requests"], INBOX_STATUSES.map(st => [st, String(requests.filter(r => r.status === st).length)]).filter(r => r[1] !== "0"))] : null,
      el("h2", { text: "Next actions for the security team" }),
      steps.length ? el("ul", {}, steps.slice(0, 8).map(st => el("li", {}, el("b", { text: st[2] + ". " }), st[3]))) : el("p", { text: "No outstanding actions." }),
      el("div", { class: "foot", text: "“Collected” means a document is held, not that the control has been tested. The overall rating is worked out from the evidence collected, overdue findings, Essential Eight results and auditor requests, and the reasons are listed beside it. Maturity levels count statements marked effective, alternate control or not applicable with an evidence quality recorded. Prepared with Assure18." })),
  ];
}
