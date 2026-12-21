"use strict";
/* Auditor workspace: requesting evidence from a department, reviewing what comes back, and giving feedback. */

const VERDICTS = [["Meets", "green", "The evidence satisfies the request."], ["Partly meets", "amber", "Some of it is there; something is missing."],
  ["Does not meet", "red", "The evidence does not satisfy the request."]];
/* Reasons are worded for the department, with what usually fixes each one. */
const FEEDBACK_REASONS = {
  "Out of date": "Provide a version approved or reviewed within the last 12 months, or one that covers the audit period.",
  "Not approved or signed": "Provide the final version showing who approved it and when.",
  "Doesn't cover the full scope": "Provide evidence that covers every part of the ISMS scope, or explain why some areas are excluded.",
  "Shows design only, not operation": "A policy or procedure shows what should happen. Provide records that show it did happen: logs, tickets, minutes, reports.",
  "Wrong period": "Provide evidence from within the audit period.",
  "Incomplete": "Some of what was asked for is missing. See the comment for what is still needed.",
  "Not the requested item": "The file provided is not what was asked for. See the request wording.",
  "Can't verify source": "Provide it in a form that shows where it came from, such as a system export rather than a retyped copy.",
  "Other": "",
};
const REQ_STATUSES = ["Draft", "Sent", "Received", "Returned", "Closed", "Withdrawn"];
const REQ_TONE = { Draft: "", Sent: "amber", Received: "blue", Returned: "orange", Closed: "green", Withdrawn: "" };
const REQ_HELP = { Draft: "Not sent yet", Sent: "Waiting for the department", Received: "Response to review", Returned: "Sent back with feedback",
  Closed: "Meets the requirement", Withdrawn: "No longer needed" };
const AUDIT_ROLE = () => role() === "internal" ? "Internal audit" : "External audit";

const engagement = () => rec("aud:engagement");
const audRequests = () => recordsWith("aud:req:").sort((a, b) => (a.ref || "").localeCompare(b.ref || ""));
const audFindings = () => recordsWith("aud:finding:").sort((a, b) => (a.issue || "").localeCompare(b.issue || ""));
const needsReview = r => r.status === "Received" && !r.verdict;
const feedbackWaiting = () => audRequests().filter(r => VERDICTS.some(v => v[0] === r.verdict) && !r.feedbackSent);
function nextRef() {
  const n = Math.max(0, ...audRequests().map(r => Number((r.ref || "").replace(/\D/g, "")) || 0)) + 1;
  return "RFI-" + String(n).padStart(3, "0");
}

/* ----------------------------------------------------------- Overview */
function auditorHome() {
  const e = engagement(), all = audRequests().filter(r => r.status !== "Withdrawn");
  const by = s => all.filter(r => r.status === s).length, review = all.filter(needsReview), waiting = feedbackWaiting();
  const overdue = all.filter(r => r.status === "Sent" && r.due && r.due < today());
  const fs = audFindings(), steps = [];
  if (!e.id) steps.push(["blue", "settings", "Set up the engagement", "Who you are auditing, the period and your details. Every pack carries it.", "Set up", "#/a-settings"]);
  else if (!all.length) steps.push(["blue", "plus", "Build your request list", "Pick from the standard evidence catalogue or write your own.", "Add requests", "#/a-requests"]);
  if (by("Draft")) steps.push(["amber", "send", `${plural(by("Draft"), "request")} not sent yet`, "Create a request pack and send it to the department.", "Send", "#/a-exchange"]);
  if (review.length) steps.push(["blue", "eye", `${plural(review.length, "response")} to review`, "Decide whether each meets the requirement, and say why if not.", "Review", "#/a-requests?review"]);
  if (waiting.length) steps.push(["amber", "send", `Feedback on ${plural(waiting.length, "item")} not sent`, "Create a feedback pack so the department knows what to fix.", "Send feedback", "#/a-exchange"]);
  if (overdue.length) steps.push(["red", "clock", `${plural(overdue.length, "request")} overdue`, "The department hasn't responded by the due date.", "See requests", "#/a-requests?overdue"]);
  return [
    pageHead(e.client ? `Auditing ${e.client}` : "Audit overview", [AUDIT_ROLE(), e.periodStart ? ` · audit period ${auDate(e.periodStart)} to ${auDate(e.periodEnd)}` : "",
      ". Request evidence, review what comes back, and tell the department clearly what does and doesn't meet the requirement."]),
    el("div", { class: "grid g4" },
      kpi("Requests sent", "send", all.length - by("Draft"), all.length, [[pct(by("Closed"), all.length), "g"], [pct(all.length - by("Draft") - by("Closed"), all.length), "b"]],
        `${by("Closed")} closed · ${by("Draft")} draft`, ["Requests", "#/a-requests"]),
      kpi("Waiting for review", "eye", review.length, undefined, null, review.length ? "Responses from the department" : "Nothing waiting", ["Review", "#/a-requests?review"]),
      kpi("Returned for more", "swap", by("Returned"), undefined, null, "Waiting for the department to respond again"),
      kpi("Findings raised", "flag", fs.length, undefined, null, Object.keys(RATINGS).map(k => `${fs.filter(f => f.rating === k).length} ${k}`).join(" · "), ["Findings", "#/a-findings"])),
    el("div", { class: "grid g2", style: "margin-top:16px;align-items:start" },
      el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", { text: "What to do next" })),
        stepList(steps, ["All caught up", "Nothing needs your attention right now."])),
      el("div", { class: "card card-pad stack", style: "gap:12px" }, el("h2", { text: "How the exchange works" }),
        el("p", { class: "small muted", style: "margin:0", text: "You and the department each run Assure18 on your own computers. Nothing travels over the network by itself: you pass small files to each other through a channel both organisations approve." }),
        el("div", { class: "flow" },
          el("div", {}, el("b", { text: "1. You send requests" }), "A ", term("request pack", "Request pack"), " lists what you need and by when."),
          el("div", {}, el("b", { text: "2. They respond" }), "A ", term("response pack", "Response pack"), " brings back the files, each checked by fingerprint."),
          el("div", {}, el("b", { text: "3. You give feedback" }), "A ", term("feedback pack", "Feedback pack"), " says what meets the requirement, and why not if it doesn't.")),
        el("a", { class: "btn", href: "#/a-exchange", style: "align-self:flex-start" }, icon("swap", 16), "Send and receive"))),
  ];
}

/* ----------------------------------------------------------- Requests */
function auditorRequests() {
  const all = audRequests(), q = ui.search.toLowerCase();
  const views = [["all", "All"], ["review", "To review"], ["overdue", "Overdue"], ...REQ_STATUSES.map(s => [s, s])];
  const match = r => ui.reqView === "all" || (ui.reqView === "review" ? needsReview(r) : ui.reqView === "overdue" ? r.status === "Sent" && r.due && r.due < today() : r.status === ui.reqView);
  const shown = all.filter(r => match(r) && (!q || [r.ref, r.title, r.area, ...(r.clauses || [])].some(x => (x || "").toLowerCase().includes(q))));
  const count = v => all.filter(r => (v === "all" ? true : v === "review" ? needsReview(r) : v === "overdue" ? r.status === "Sent" && r.due && r.due < today() : r.status === v)).length;
  return [
    pageHead("Requests", "Everything you have asked the department for. Open a request to review the response and record your verdict.",
      [el("a", { class: "btn", href: "/api/audit-requests.csv" }, icon("download", 16), "Request register"),
       el("button", { class: "btn", onclick: () => editRequest() }, icon("plus", 16), "Write a request"),
       el("button", { class: "btn primary", onclick: catalogueModal }, icon("list", 16), "Add from catalogue")]),
    el("div", { class: "row", style: "margin-bottom:14px" }, searchBox("Search requests, areas or clauses"),
      selectBox(views.map(([v, t]) => [v, `${t} (${count(v)})`]), ui.reqView, v => { ui.reqView = v; render(); }, { style: "width:auto", "aria-label": "Show" })),
    el("p", { class: "sr", role: "status", text: `${plural(shown.length, "request")} shown` }),
    shown.length ? el("div", { class: "card" }, el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["Ref", "Request", "Due", "Files", "Status", "Verdict"].map((h, i) => el("th", { scope: "col", text: h, class: i === 3 ? "num" : "" })))),
      el("tbody", {}, shown.map(r => {
        const open = () => openDrawer({ type: "areview", id: r.key });
        return el("tr", { class: "click", onclick: open },
          el("td", { class: "small", text: r.ref }),
          el("td", { style: "max-width:420px" }, rowLink(r.title, open), el("div", { class: "tiny muted", text: [r.area, (r.clauses || []).join(", "), r.round > 1 ? `Round ${r.round}` : ""].filter(Boolean).join(" · ") })),
          el("td", { class: "small" }, r.due ? (r.status === "Sent" && r.due < today() ? pill(auDate(r.due), "red") : auDate(r.due)) : "–"),
          el("td", { class: "num", text: String(filesFor(r.key).length) }),
          el("td", {}, pill(r.status || "Draft", REQ_TONE[r.status || "Draft"]), needsReview(r) ? el("span", { class: "sr", text: " needs review" }) : null),
          el("td", {}, r.verdict ? pill(r.verdict + (r.feedbackSent ? "" : " · not sent"), VERDICTS.find(v => v[0] === r.verdict)[1]) : needsReview(r) ? pill("To review", "blue") : "–"));
      }))))) :
      el("div", { class: "card empty" }, icon("list", 40), el("b", { text: all.length ? "Nothing in this view" : "No requests yet" }),
        all.length ? "Try another filter." : el("div", { class: "stack", style: "gap:10px;align-items:center" },
          el("span", { text: "Start from the standard IS18 evidence catalogue, or write your own." }),
          el("button", { class: "btn primary", onclick: catalogueModal }, icon("list", 16), "Add from catalogue"))),
  ];
}
function catalogueModal() {
  const items = evidenceItems(), areas = [...new Set(items.map(i => i.area))].sort();
  const already = new Set(audRequests().map(r => r.evidenceId).filter(Boolean));
  const chosen = new Set();
  let filter = "", due = addDays(21), priority = "Normal";
  const supports = id => criteria().filter(c => c.evidence.includes(id) && c.kind !== "Essential Eight" && c.kind !== "ASD Essentials").map(c => c.reference || c.id);
  const list = el("div", { class: "stack", style: "gap:12px;max-height:46vh;overflow:auto;padding-right:4px" });
  const counter = el("span", { class: "small muted", style: "margin-right:auto;align-self:center", role: "status" });
  const draw = () => {
    const q = filter.toLowerCase();
    list.replaceChildren(...areas.map(a => {
      const rows = items.filter(i => i.area === a && (!q || (i.title + " " + i.owner).toLowerCase().includes(q)));
      if (!rows.length) return null;
      const free = rows.filter(i => !already.has(i.id));
      return el("fieldset", { class: "checklist", style: "border:0;padding:0;margin:0" },
        el("legend", { class: "row", style: "width:100%;margin-bottom:6px" }, el("b", { text: a }),
          free.length ? el("button", { type: "button", class: "btn ghost small", text: free.every(i => chosen.has(i.id)) ? "Clear" : "Select all",
            "aria-label": `${free.every(i => chosen.has(i.id)) ? "Clear" : "Select all"} in ${a}`,
            onclick: () => { const all = free.every(i => chosen.has(i.id)); free.forEach(i => all ? chosen.delete(i.id) : chosen.add(i.id)); draw(); } }) : null),
        rows.map(i => el("label", {}, el("input", { type: "checkbox", checked: chosen.has(i.id) || already.has(i.id), disabled: already.has(i.id),
            onchange: e => { e.target.checked ? chosen.add(i.id) : chosen.delete(i.id); counter.textContent = `${chosen.size} selected`; } }),
          el("span", {}, i.title, el("span", { class: "tiny muted", style: "display:block", text: already.has(i.id) ? "Already requested" : `Usually held by ${i.owner}` })))));
    }));
    counter.textContent = `${chosen.size} selected`;
  };
  draw();
  openModal({ title: "Add requests from the catalogue", wide: true,
    body: [el("p", { class: "muted", style: "margin:0", text: "The standard evidence an IS18 audit usually needs, grouped by who in the department holds it. Each becomes a request you can edit." }),
      el("div", { class: "form-grid" },
        field("Search", el("input", { class: "input", type: "search", oninput: e => { filter = e.target.value; draw(); } })),
        field("Due date for these", el("input", { class: "input", type: "date", value: due, onchange: e => due = e.target.value })),
        field("Priority", selectBox(["High", "Normal", "Low"], priority, v => priority = v))),
      list],
    foot: [counter, el("button", { class: "btn", text: "Cancel", onclick: closeLayer }),
      el("button", { class: "btn primary", onclick: async () => {
        if (!chosen.size) { toast("Select at least one item", "error"); return; }
        for (const id of items.filter(i => chosen.has(i.id)).map(i => i.id)) {
          const i = evidenceItem(id);
          await save("aud:req:" + uid(), { ref: nextRef(), title: i.title, detail: `What good looks like: ${i.good}`, evidenceId: id, area: i.area,
            clauses: supports(id).slice(0, 8), due, priority, status: "Draft", round: 1 });
        }
        toast(`${plural(chosen.size, "request")} added as drafts`); closeLayer(); render();
      } }, icon("plus", 16), "Add selected")] });
}
async function editRequest(key) {
  const r = key ? rec(key) : {};
  const values = await formBox({ title: key ? `Edit ${r.ref}` : "Write a request", action: key ? "Save" : "Add request", wide: true,
    intro: "Say exactly what you need and for which period. Plain language helps: the person gathering it may not be a security specialist.",
    fields: [
      { name: "title", label: "What you need", value: r.title || "", required: true, placeholder: "e.g. Firewall rule review records for July to December 2026" },
      { name: "detail", label: "More detail (optional)", type: "textarea", value: r.detail || "", hint: "What form it should take, and what you will check." },
      { name: "area", label: "Business area", value: r.area || "", placeholder: "e.g. ICT operations" },
      { name: "clauses", label: "Clauses or controls", value: (r.clauses || []).join(", "), placeholder: "e.g. A.8.20, A.8.22", hint: "Separate with commas." },
      { name: "due", label: "Due", type: "date", value: r.due || addDays(21) },
      { name: "priority", label: "Priority", type: "select", options: ["High", "Normal", "Low"], value: r.priority || "Normal" },
    ] });
  if (!values) return renderLayer();
  const value = { ...r, title: values.title.trim(), detail: values.detail.trim(), area: values.area.trim(), due: values.due, priority: values.priority,
    clauses: values.clauses.split(",").map(c => normaliseControl(c)).filter(Boolean) };
  if (!key) Object.assign(value, { ref: nextRef(), status: "Draft", round: 1, evidenceId: null });
  await save(key || "aud:req:" + uid(), value);
  toast(key ? "Request updated" : "Request added as a draft");
  render(); renderLayer();
}
function reviewDrawer(key) {
  const r = rec(key);
  if (!r.title) return null;
  const set = async changes => { await save(key, { ...rec(key), ...changes }); render(); renderLayer(); };
  const tone = VERDICTS.find(v => v[0] === r.verdict)?.[1], canReview = ["Received", "Returned", "Closed"].includes(r.status);
  const files = filesFor(key);
  return {
    eyebrow: `${r.ref}${r.area ? " · " + r.area : ""}${r.round > 1 ? ` · round ${r.round}` : ""}`, title: r.title,
    sub: [pill(r.status || "Draft", REQ_TONE[r.status || "Draft"]), r.priority === "High" ? pill("High priority", "red") : null,
      r.due ? pill("Due " + auDate(r.due), r.status === "Sent" && r.due < today() ? "red" : "") : null],
    body: [
      el("section", { class: "stack", style: "gap:8px" }, el("h3", { text: "What you asked for" }),
        r.detail ? el("p", { style: "margin:0;white-space:pre-wrap", text: r.detail }) : null,
        (r.clauses || []).length ? el("p", { class: "small muted", style: "margin:0", text: "Relates to " + r.clauses.join(", ") }) : null,
        el("div", { class: "row" }, el("button", { class: "btn small", onclick: () => editRequest(key) }, "Edit request"),
          r.status === "Draft" ? el("button", { class: "btn ghost small", onclick: async () => {
            if (!await confirmBox("Delete this draft?", `${r.ref} has not been sent, so it will simply be removed.`, "Delete draft")) return;
            await removeRecord(key); ui.drawer = null; await reload(); renderLayer(); } }, "Delete draft")
          : r.status !== "Withdrawn" && r.status !== "Closed" ? el("button", { class: "btn ghost small", onclick: async () => {
            if (await confirmBox("Withdraw this request?", "It stays in your register as withdrawn and is left out of future request packs. The department's copy is not changed.", "Withdraw", false)) set({ status: "Withdrawn" }); } }, "Withdraw")
          : r.status === "Withdrawn" ? el("button", { class: "btn ghost small", onclick: () => set({ status: "Sent" }) }, "Reinstate") : null)),
      el("section", { class: "stack", style: "gap:10px" }, el("h3", { text: "The department's response" }),
        r.status === "Draft" ? el("p", { class: "small muted", style: "margin:0", text: "Not sent yet. Send it from Send and receive." })
          : r.status === "Sent" && !files.length ? el("p", { class: "small muted", style: "margin:0", text: "Waiting for the department." }) : null,
        r.deptNote ? el("div", { class: "callout" }, icon("info"), el("div", {}, el("b", { class: "small", text: "Their note" }), el("p", { style: "margin:0;white-space:pre-wrap", text: r.deptNote }))) : null,
        fileList(key), files.length ? el("p", { class: "tiny muted", style: "margin:0", text: "Files from a response pack were checked against their SHA-256 fingerprint when imported. Ones over 12 months old are flagged." }) : null,
        el("details", {}, el("summary", { class: "small", style: "cursor:pointer;color:var(--accent)", text: "Add a file yourself (for example, a screenshot taken on site)" }),
          el("div", { style: "margin-top:10px" }, uploader(key)))),
      canReview || r.verdict ? el("section", { class: "stack", style: "gap:12px;border-top:1px solid var(--line);padding-top:18px" },
        el("h3", { text: "Your verdict" }),
        r.feedbackSent ? el("div", { class: "callout" + (tone === "green" ? " good" : " warn") }, icon(tone === "green" ? "check" : "send"),
          el("p", { class: "small", text: `Feedback sent: ${r.verdict}${r.reason ? " · " + r.reason : ""}. If the department responds again, the request returns to “Received” for another look.` })) : null,
        el("div", { class: "choice-grid", role: "radiogroup", "aria-label": "Verdict", style: "grid-template-columns:repeat(3,1fr)" },
          VERDICTS.map(([v, t, help]) => el("button", { type: "button", class: "choice", role: "radio", "aria-label": `${v}: ${help}`, "aria-checked": String(r.verdict === v), disabled: r.feedbackSent,
            tabindex: r.verdict === v || (!r.verdict && v === "Meets") ? "0" : "-1",
            onclick: () => set({ verdict: v, reviewedOn: today(), reviewedBy: myName(), ...(v === "Meets" ? { reason: "" } : {}) }) },
            el("div", {}, el("b", {}, pill(v, t)), el("span", { text: help }))))),
        r.verdict && r.verdict !== "Meets" ? [
          field("Main reason", selectBox([["", "Choose…"], ...Object.keys(FEEDBACK_REASONS)], r.reason || "", v => set({ reason: v }), { disabled: r.feedbackSent }),
            r.reason ? FEEDBACK_REASONS[r.reason] || "Explain in the comment." : "The department sees this with the hint shown here.", true),
          field("Comment", textarea(r.comment, v => set({ comment: v }), { rows: 3, disabled: r.feedbackSent, placeholder: "What you saw, in plain words. e.g. The policy is dated March 2024 and has not been reviewed since." })),
          field("What would meet the requirement", textarea(r.needed, v => set({ needed: v }), { rows: 2, disabled: r.feedbackSent, placeholder: "e.g. The current policy with the approval page, or the minutes of the meeting that reviewed it." }),
            "Specific is kinder: it saves a second round.")] :
          r.verdict === "Meets" ? field("Comment (optional)", textarea(r.comment, v => set({ comment: v }), { rows: 2, disabled: r.feedbackSent })) : null,
        r.verdict && r.verdict !== "Meets" ? el("div", { class: "row" }, el("button", { class: "btn", onclick: () => raiseFinding(key) }, icon("flag", 16), "Raise a finding from this")) : null,
        r.verdict && !r.feedbackSent ? el("p", { class: "small muted", style: "margin:0" }, "Saved. It goes to the department in the next ", el("a", { href: "#/a-exchange", text: "feedback pack" }), ".") : null,
        (r.history || []).length ? el("details", { class: "group" }, el("summary", {}, icon("chev", 16), el("b", { class: "grow", text: "Earlier rounds" })),
          el("div", { class: "items" }, r.history.map((h, i) => el("div", { class: "item small" }, el("b", { text: `Round ${i + 1}: ${h.verdict}${h.reason ? " · " + h.reason : ""}` }), h.comment)))) : null)
        : null,
    ],
  };
}
async function raiseFinding(fromKey) {
  const r = fromKey ? rec(fromKey) : {};
  const key = "aud:finding:" + uid(), year = (engagement().periodEnd || today()).slice(0, 4);
  const n = audFindings().filter(f => (f.issue || "").startsWith(year)).length + 1;
  await save(key, { rating: r.verdict === "Does not meet" ? "minNC" : "AOC", status: "Open", source: "current", control: (r.clauses || []).find(c => /^(A\.)?\d/.test(c)) || "",
    issue: `${year}-${String(n).padStart(2, "0")}`, description: r.comment || "", request: r.ref || "", raisedOn: today() });
  toast("Finding drafted"); render();
  openDrawer({ type: "afinding", id: key });
}

/* ----------------------------------------------------------- Findings */
function auditorFindings() {
  const all = audFindings(), order = Object.keys(RATINGS);
  const sorted = [...all].sort((a, b) => order.indexOf(a.rating) - order.indexOf(b.rating) || (a.issue || "").localeCompare(b.issue || ""));
  return [
    pageHead("Findings", "Findings you raise in this audit. Give the department the findings file: they import it into their Fix findings page to track each one to closure.",
      [el("a", { class: "btn", href: "/api/audit-findings.csv" }, icon("download", 16), "Findings file for the department"),
       el("button", { class: "btn", disabled: !S.templates.report, onclick: () => download("/api/export/report.docx?for=auditor", "audit-report.docx") }, icon("file", 16), "Audit report draft"),
       el("button", { class: "btn primary", onclick: () => raiseFinding() }, icon("plus", 16), "Raise a finding")]),
    el("div", { class: "grid g4" }, order.map(k => el("div", { class: "card kpi" }, el("div", { class: "label" }, pill(RATINGS[k].name, RATINGS[k].tone)),
      el("div", { class: "value", text: String(all.filter(f => f.rating === k).length) }), el("div", { class: "note", text: RATINGS[k].help })))),
    el("div", { style: "margin-top:18px" }),
    sorted.length ? el("div", { class: "card" }, el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["ID", "Rating", "Finding", "Control", "From request"].map(h => el("th", { scope: "col", text: h })))),
      el("tbody", {}, sorted.map(f => {
        const open = () => openDrawer({ type: "afinding", id: f.key });
        return el("tr", { class: "click", onclick: open }, el("td", { class: "small", text: f.issue || "–" }),
          el("td", {}, pill(RATINGS[f.rating]?.short, RATINGS[f.rating]?.tone)),
          el("td", { style: "max-width:460px" }, rowLink(f.description || "No description yet", open)),
          el("td", { class: "small" }, f.control ? normaliseControl(f.control) : pill("Needs a control", "amber")),
          el("td", { class: "small", text: f.request || "–" }));
      }))))) : el("div", { class: "card empty" }, icon("flag", 40), el("b", { text: "No findings raised" }),
        "Raise one here, or from a request you have reviewed."),
  ];
}
function auditorFindingDrawer(key) {
  if (!S.records[key]) return null;
  const f = rec(key), set = async (k, v) => { await save(key, { ...rec(key), [k]: v }); render(); renderLayer(); };
  return {
    eyebrow: `This audit${f.request ? " · from " + f.request : ""}`, title: f.description || "New finding",
    sub: [pill(RATINGS[f.rating]?.name, RATINGS[f.rating]?.tone)],
    body: [
      el("section", { class: "form-grid" },
        field("Issue ID", input(f.issue, v => set("issue", v)), "Year, then number. The department keeps this reference."),
        field("Rating", selectBox(Object.entries(RATINGS).map(([k, v]) => [k, v.name]), f.rating, v => set("rating", v)), RATINGS[f.rating]?.help),
        field("Clause or Annex A control", el("div", {}, input(f.control, v => set("control", v), { list: "a-control-list", placeholder: "e.g. 9.2.1 or A.5.15" }), controlDatalist("a-control-list")),
          controlHint(f.control), true)),
      field("Finding", textarea(f.description, v => set("description", v), { rows: 4, placeholder: "The requirement, what you found, and the evidence you based it on." }),
        "Written for the department: say what the requirement is and what was missing, in plain words."),
      field("Recommendation (optional)", textarea(f.action, v => set("action", v), { rows: 2, placeholder: "What would address it" }),
        "Goes to the department as a suggested corrective action. They decide the actual action."),
      tip("Choosing a rating", el("dl", {}, Object.values(RATINGS).map(r => [el("dt", { text: r.name }), el("dd", { text: r.help })]))),
      el("div", { class: "row", style: "border-top:1px solid var(--line);padding-top:16px" }, el("button", { class: "btn danger", onclick: async () => {
        if (!await confirmBox("Delete this finding?", "It will be removed from your findings. This cannot be undone.", "Delete finding")) return;
        await removeRecord(key); ui.drawer = null; await reload(); renderLayer(); } }, icon("trash", 16), "Delete finding")),
    ],
  };
}

/* ----------------------------------------------------------- Send and receive */
function auditorExchange() {
  const e = engagement(), all = audRequests(), drafts = all.filter(r => (r.status || "Draft") === "Draft").length;
  const active = all.filter(r => r.status !== "Withdrawn").length, waiting = feedbackWaiting().length;
  const importResponse = f => receivePack("/api/exchange/import-response", f, r => {
    toast(`${plural(r.updated, "response")} and ${plural(r.files, "new file")} received${r.organisation ? " from " + r.organisation : ""}`);
    if (r.problems.length) openModal({ title: "Some files were not accepted", body: [el("p", { text: "These were skipped. Ask the department to send them again." }),
      el("ul", {}, r.problems.map(p => el("li", { class: "small", text: p })))], foot: [el("button", { class: "btn primary", text: "OK", onclick: closeLayer })] });
  });
  const step = (n, title, text, action, done) => el("div", { class: "card stepcard" },
    el("span", { class: "num", "aria-hidden": "true", text: done ? "✓" : String(n) }),
    el("div", {}, el("h2", { text: `${n}. ${title}` }), el("p", { class: "muted", style: "margin:6px 0 0" }, text)), el("div", { class: "row" }, action));
  return [
    pageHead("Send and receive", S.link ? `Your workspace is linked to ${S.link.partner}, so everything goes straight between the two workspaces when either side sends.`
      : "Packs are encrypted, compressed files (.a18). Only someone with the engagement passphrase can open them. Send them through a channel both organisations approve, and share the passphrase separately."),
    !e.id ? el("div", { class: "callout warn", style: "margin-bottom:16px" }, icon("alert"), el("p", {}, "Set up the engagement first in ", el("a", { href: "#/a-settings", text: "Engagement settings" }), ".")) : null,
    linkedNote(),
    e.id && !S.link ? el("p", { class: "small muted", style: "margin:0 0 14px" }, "Department on this site too? ", el("a", { href: "#/a-settings", text: "Link your workspaces" }), " and skip the files.") : null,
    el("div", { class: "stack" },
      step(1, "Send requests", [`${S.link ? "Sends" : "Creates a request pack with"} all ${plural(active, "active request")}${drafts ? `, including ${drafts} not sent before` : ""}. Sending again is safe: the department's copy updates rather than duplicates.`],
        el("button", { class: "btn primary", disabled: !e.id || !active, onclick: () => sendOut("/api/exchange/requests", "requests.a18", "requests") }, icon("send", 16), sendLabel(`Send to ${S.link?.partner}`, "Create request pack")), !drafts && active),
      S.link ? step(2, "Receive the response", [`Responses arrive here when ${S.link.partner} sends them, already checked against their fingerprints. Review them under Requests.`],
        el("a", { class: "btn", href: "#/a-requests" }, "Review responses"), false)
        : step(2, "Receive the response", ["Choose the response pack (.a18) the department sent. It's opened with the engagement passphrase, each file is checked against its fingerprint, and anything altered on the way is refused."],
          filePicker("Import response pack", PACK_FILES, importResponse), false),
      step(3, "Send feedback", [waiting ? `${plural(waiting, "verdict")} ready to send. Items that meet the requirement close; the rest go back with your reasons.` : "Review responses first. Verdicts you record appear here, ready to send."],
        el("button", { class: "btn primary", disabled: !waiting, onclick: () => sendOut("/api/exchange/feedback", "feedback.a18", "feedback") }, icon("send", 16), sendLabel("Send feedback", "Create feedback pack")), false)),
    el("div", { class: "callout", style: "margin-top:16px" }, icon("lock"), el("p", { text: "Response packs carry the department's evidence. Store them at the highest classification inside, and delete your copies when your firm's retention period ends." })),
  ];
}

/* ----------------------------------------------------------- Engagement settings */
function auditorSettings() {
  const e = engagement(), set = (k, v) => update("aud:engagement", { [k]: v });
  const fy = currentFY();
  return [
    pageHead("Engagement", "Who you are auditing and for which period. This goes on every pack, so the department's copy of Assure18 can tell your packs from anyone else's."),
    el("div", { class: "stack" },
      el("div", { class: "card card-pad stack" }, el("h2", { text: "The engagement" }),
        el("div", { class: "form-grid" },
          field("Organisation being audited", input(e.client, v => set("client", v), { placeholder: "e.g. Department of …" }), null, true),
          field("Type of audit", selectBox([["", "Choose…"], ...Object.entries(AUDIT_TYPES)], e.auditType || "", v => set("auditType", v)), AUDIT_TYPE_HELP[e.auditType]),
          field("Audit period starts", input(e.periodStart || fy[0], v => set("periodStart", v), { type: "date" })),
          field("Audit period ends", input(e.periodEnd || fy[1], v => set("periodEnd", v), { type: "date" }), "IS18 reports on the financial year to 30 June."),
          field("Classification for audit documents", selectBox(["OFFICIAL", "SENSITIVE", "PROTECTED"], e.classification || "OFFICIAL", v => set("classification", v))))),
      el("div", { class: "card card-pad stack" }, el("h2", { text: "You" }),
        el("div", { class: "form-grid" },
          field("Lead auditor", input(e.auditor || myName(), v => set("auditor", v)), null, true),
          field(role() === "internal" ? "Team or unit" : "Firm", input(e.firm, v => set("firm", v), { placeholder: role() === "internal" ? "e.g. Internal Audit" : "e.g. Example Assurance Pty Ltd" })),
          field("Contact for the department", input(e.contact, v => set("contact", v), { placeholder: "Email or phone" })))),
      el("div", { class: "card card-pad stack" }, el("h2", { text: "Engagement reference" }),
        e.id ? [el("p", { style: "margin:0" }, "Reference ", el("code", { text: e.id }), ". It is created once and stays the same for the whole audit."),
          el("p", { class: "small muted", style: "margin:0", text: "Starting a new engagement for a different audit means the department's copy will treat your packs as a new audit. Your existing requests and findings stay here." }),
          el("div", {}, el("button", { class: "btn", onclick: async () => {
            if (!await confirmBox("Start a new engagement reference?", "Packs from the old reference will no longer be accepted by this copy, and the department will see a new audit. Do this only for a different audit.", "Start new", false)) return;
            const { id } = await api("/api/engagement", { method: "POST" }); await save("aud:packphrase", {}); update("aud:engagement", { id });
          } }, "Start a new engagement"))]
          : el("div", {}, el("button", { class: "btn primary", onclick: async () => {
            if (!e.client) { toast("Enter the organisation being audited first", "error"); return; }
            const { id } = await api("/api/engagement", { method: "POST" });
            await update("aud:engagement", { id, periodStart: e.periodStart || fy[0], periodEnd: e.periodEnd || fy[1], auditor: e.auditor || myName() });
            toast("Engagement created");
          } }, icon("check", 16), "Create engagement"))),
      e.id ? linkCard() : null,
      e.id && !S.link ? phraseCard() : null,
      commonSettings()),
  ];
}
