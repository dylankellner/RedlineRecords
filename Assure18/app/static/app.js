"use strict";
/* Shell: workspaces, navigation, settings, welcome and help. */

// Where Queensland Government publishes the annual return spreadsheet and audit report template.
const TEMPLATES_URL = "https://www.forgov.qld.gov.au/information-technology/queensland-government-enterprise-architecture-qgea/qgea-directions-and-guidance/qgea-policies-standards-and-guidelines/information-security-annual-return";

/* ----------------------------------------------------------- Settings */
function settingsPage() {
  const o = org(), set = (k, v) => update("setting:org", { [k]: v }).then(() => { ui.plan = null; });
  return [
    pageHead("Settings", "These details appear on the reports and the annual return."),
    el("div", { class: "stack" },
      el("div", { class: "card card-pad stack" }, el("h2", { text: "Your organisation" }),
        el("div", { class: "form-grid" },
          field("Organisation name in full", input(o.name, v => set("name", v), { placeholder: "e.g. Department of …" })),
          field("Size", selectBox([["", "Choose…"], ...SIZES.map(s => [s, SIZE_LABEL(s)])], o.size || "", v => set("size", v)),
            "Full-time equivalent staff. Your HR or workforce reporting team has the latest figure."),
          field(["Classification for reports (", term("what's this?", "Classification"), ")"], selectBox(["OFFICIAL", "SENSITIVE", "PROTECTED"], o.classification || "OFFICIAL", v => set("classification", v)),
            "Printed on the briefing and the Word draft. Most annual returns are OFFICIAL or SENSITIVE.")),
        logoField()),
      el("div", { class: "card card-pad stack" }, el("h2", { text: "This year's audit" }),
        el("div", { class: "form-grid" },
          field("Type of audit", selectBox([["", "Choose…"], ...Object.entries(AUDIT_TYPES)], o.auditType || "", v => set("auditType", v)),
            AUDIT_TYPE_HELP[o.auditType] || "Your information security manager or the audit contract will say which."),
          field("Audit fieldwork starts", input(o.auditDate, v => set("auditDate", v), { type: "date" }), "Shown as a countdown on the home page."),
          field("Auditor name", input(o.auditor, v => set("auditor", v))),
          field("Auditor position and organisation", input(o.auditorRole, v => set("auditorRole", v), { placeholder: "e.g. Lead auditor, Example Pty Ltd" })),
          field("Audit period starts", input(o.periodStart, v => set("periodStart", v), { type: "date" }), "Usually 1 July. Evidence requests ask for records covering the whole period."),
          field("Audit period ends", input(o.periodEnd, v => set("periodEnd", v), { type: "date" }), "Usually 30 June. Also sets the year shown on the board report."),
          field("Your position", input(o.preparerRole, v => set("preparerRole", v), { placeholder: "e.g. Information Security Manager" }), "Shown beside your name on the board report.")),
        el("p", { class: "small muted", style: "margin:0", text: "Everything on this page saves automatically when you leave each field." })),
      leadsCard(),
      lastYearCard(),
      linkCard(),
      el("div", { class: "card card-pad stack" }, el("h2", { text: "Technical model" }),
        el("p", { class: "muted small", style: "margin:0", text: "Which model the technical controls page and evidence links use. You can switch at any time; ratings for each are kept separately." }),
        seg([["e8", "Essential Eight (used by IS18)"], ["asd", "ASD Essentials (readiness)"]], framework(), v => update("setting:framework", { value: v }), "Technical model")),
      el("div", { class: "card card-pad stack" }, el("h2", { text: "Where to get the official templates" }),
        el("p", { style: "margin:0" }, "The annual return spreadsheet and audit report template are published on the ",
          el("a", { href: TEMPLATES_URL, target: "_blank", rel: "noopener noreferrer", text: "Information security annual return page" }),
          " of the Queensland Government's For government website. Your Cyber Security Unit contact can also send them. Place them in the project's ", el("code", { text: "reference" }), " folder."),
        el("p", { class: "small muted", style: "margin:0", text: `Annual return template ${S.templates.return ? "found" : "not found"} · audit report template ${S.templates.report ? "found" : "not found"}.` })),
      commonSettings()),
  ];
}
/* ----------------------------------------------------------- Logo, leads and last year (department) */
function logoField() {
  const logo = rec("setting:logo");
  const pick = el("input", { type: "file", accept: "image/png,image/jpeg", class: "sr", onchange: async e => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      if (!/^image\/(png|jpeg)$/.test(file.type)) throw new Error("Choose a PNG or JPEG image.");
      if (file.size > 5 * 1024 * 1024) throw new Error("Choose an image under 5 MB.");
      const data = await shrinkImage(file, 900, 300);
      if (await save("setting:logo", { data, name: file.name.slice(0, 200), addedOn: today() })) { toast("Logo added"); render(); }
    } catch (err) { toast(err.message, "error"); }
  } });
  return el("div", { class: "stack", style: "gap:8px" },
    el("b", { class: "small", text: "Logo for reports (optional)" }),
    el("div", { class: "row", style: "align-items:center" },
      logo.data ? el("span", { style: "display:inline-grid;place-items:center;padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:#fff" },
        el("img", { src: logo.data, alt: "Your logo", style: "max-height:44px;max-width:200px;display:block" })) : null,
      el("label", { class: "btn" }, icon("image", 16), logo.data ? "Replace logo" : "Upload logo", pick),
      logo.data ? el("button", { class: "btn ghost", onclick: async () => { if (await save("setting:logo", {})) { toast("Logo removed"); render(); } } }, "Remove") : null),
    el("small", { class: "muted", text: "PNG or JPEG. A wide logo on a transparent or white background works best. It appears on the cover of the board report." }));
}
/** Scales an image down in the browser, so only a small PNG is stored. */
async function shrinkImage(file, maxW, maxH) {
  const url = URL.createObjectURL(file), img = new Image();
  try {
    img.src = url;
    await img.decode();
    const scale = Math.min(1, maxW / img.naturalWidth, maxH / img.naturalHeight);
    const canvas = el("canvas", { width: Math.max(1, Math.round(img.naturalWidth * scale)), height: Math.max(1, Math.round(img.naturalHeight * scale)) });
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    const data = canvas.toDataURL("image/png");
    if (data.length > 650000) throw new Error("That image is too detailed. Try a simpler or smaller version of the logo.");
    return data;
  } catch (e) { throw e instanceof Error && e.message.startsWith("That image") ? e : new Error("That image couldn't be read. Try a PNG or JPEG."); }
  finally { URL.revokeObjectURL(url); }
}
function leadsCard() {
  const all = leads(), items = evidenceItems();
  const set = (role, k, v) => update("setting:leads", { [role]: { ...(all[role] || {}), [k]: v } });
  const filled = LEAD_ROLES.filter(([id]) => all[id]?.lead).length;
  return el("div", { class: "card stack", style: "gap:0" },
    el("div", { class: "card-head" }, el("h2", { text: "Evidence leads and backups" }), el("span", { class: "spacer" }),
      el("span", { class: "small muted", text: `${filled} of ${LEAD_ROLES.length} roles filled` })),
    el("p", { class: "card-pad small muted", style: "margin:0;padding-bottom:4px", text: "Name the person who usually provides each kind of evidence, and a backup. Gather evidence shows them as each item's contact, and requests go to the lead with the backup copied in. A contact typed on an item overrides the lead." }),
    el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["Role", "Lead", "Lead's email", "Backup", "Backup's email"].map(h => el("th", { scope: "col", text: h })))),
      el("tbody", {}, LEAD_ROLES.map(([id, name]) => {
        const v = all[id] || {}, n = items.filter(i => leadRole(i) === id).length;
        const box = (k, props) => input(v[k], x => set(id, k, x), { "aria-label": `${name}: ${k}`, style: "min-width:140px", ...props });
        return el("tr", {}, el("td", {}, el("b", { class: "small", text: name }), el("div", { class: "tiny muted", text: plural(n, "evidence item") })),
          el("td", {}, box("lead", { placeholder: "Name" })), el("td", {}, box("email", { type: "email", placeholder: "Email" })),
          el("td", {}, box("backup", { placeholder: "Name" })), el("td", {}, box("backupEmail", { type: "email", placeholder: "Email" })));
      })))));
}
function lastYearCard() {
  const ly = lastYear(), e8 = framework() === "e8";
  const num = v => v === "" || v == null ? null : Math.max(0, Number(v));
  const set = changes => update("setting:lastyear", { source: "entered in Settings", savedOn: today(), ...changes });
  const n = (k, label, hint, max) => field(label, input(ly[k] ?? "", v => set({ [k]: num(v) }), { type: "number", min: 0, max, inputmode: "numeric" }), hint);
  return el("div", { class: "card card-pad stack" },
    el("div", { class: "row", style: "justify-content:space-between" }, el("h2", { text: "Last year's results" }),
      ly.savedOn ? el("span", { class: "small muted", text: `${ly.source === "entered in Settings" ? "Updated" : "Saved"} ${auDate(ly.savedOn)}` }) : null),
    el("p", { class: "small muted", style: "margin:0", text: "The board report compares this year with these figures. They're saved automatically when you delete a finished review, or you can type them in from last year's records. Leave anything you don't know blank." }),
    el("div", { class: "form-grid" },
      field("Year", input(ly.label, v => set({ label: v }), { placeholder: yearLabel(new Date(Date.now() - 365 * 864e5).toISOString().slice(0, 10)) })),
      n("evidencePct", "Evidence collected (%)", "At the end of last year's preparation.", 100),
      n("openFindings", "Open findings at the end of the audit"),
      n("overdueFindings", "Findings past their agreed date"),
      e8 ? n("atTarget", "Essential Eight strategies at target", "Out of 8.", 8) : null,
      n("qgeaPct", "Framework questions answered (%)", null, 100),
      field("Major non-conformities raised at last year's audit", input(ly.raised?.majNC ?? "", v => set({ raised: { ...(ly.raised || {}), majNC: num(v) } }), { type: "number", min: 0, inputmode: "numeric" }))),
    e8 ? el("details", { class: "group" }, el("summary", {}, icon("chev", 16), el("span", { class: "grow" }, el("b", { text: "Essential Eight level for each strategy" }))),
      el("div", { class: "form-grid", style: "padding:12px 0 0" }, strategies().map(s => field(s,
        selectBox([["", "Not known"], ["0", "Level 0"], ["1", "Level 1"], ["2", "Level 2"], ["3", "Level 3"]], ly.e8?.[s] ?? "",
          v => set({ e8: { ...(ly.e8 || {}), [s]: v === "" ? null : Number(v) } })))))) : null);
}

/** Settings shared by both workspaces: your account, people, preferences, data and history. */
function commonSettings() {
  const me = S.me;
  if (me.demo) return [
    el("div", { class: "card card-pad stack" }, el("h2", { text: "This is a demo" }),
      el("p", { style: "margin:0" }, "Everything here is invented, and the whole workspace is deleted when you end the demo or after 2 hours. Accounts, people and invitations aren't available in the demo."),
      el("div", { class: "row" },
        el("a", { class: "btn primary", href: "/signup" }, "Create your own workspace"),
        el("button", { class: "btn ghost", onclick: signOut }, "End the demo"))),
    el("div", { class: "card card-pad stack" }, el("h2", { text: "Preferences" }),
      el("div", { class: "form-grid" },
        field("Show tips and definitions", toggle(tipsOn(), v => { localStorage.setItem("assure18.tips", v ? "on" : "off"); applyTips(); render(); }, tipsOn() ? "On" : "Off"),
          "Hides the “where to find this” hints and dotted-underline definitions once you know your way around. Applies to this browser."))),
    el("div", { class: "card card-pad stack" }, el("h2", { text: "Your data" }),
      el("div", { class: "row" },
        el("button", { class: "btn", onclick: () => openDrawer({ type: "history" }) }, icon("history", 16), "Activity history"),
        el("button", { class: "btn ghost", onclick: welcome }, icon("help", 16), "Show the welcome guide"))),
    reviewCard(),
  ];
  return [
    el("div", { class: "card card-pad stack" }, el("h2", { text: "Your account" }),
      el("dl", { class: "kv" }, el("dt", { text: "Name" }), el("dd", { text: me.name }), el("dt", { text: "Email" }), el("dd", { text: me.email }),
        el("dt", { text: "Role" }), el("dd", { text: me.role === "owner" ? "Workspace owner" : "Member" }),
        el("dt", { text: "Sign-in" }), el("dd", { text: "Password and authenticator app" })),
      el("div", { class: "row" },
        el("button", { class: "btn", onclick: changePassword }, icon("lock", 16), "Change password"),
        el("button", { class: "btn", onclick: newRecoveryCodes }, icon("shield", 16), "New recovery codes"),
        el("button", { class: "btn ghost", onclick: signOutEverywhere }, "Sign out on all devices"))),
    isOwner() ? peopleCard() : null,
    el("div", { class: "card card-pad stack" }, el("h2", { text: "Preferences" }),
      el("div", { class: "form-grid" },
        field("Show tips and definitions", toggle(tipsOn(), v => { localStorage.setItem("assure18.tips", v ? "on" : "off"); applyTips(); render(); }, tipsOn() ? "On" : "Off"),
          "Hides the “where to find this” hints and dotted-underline definitions once you know your way around. Applies to this browser.")),
      isOwner() ? el("div", { class: "row" }, el("span", { class: "small muted", text: `Workspace type: ${ROLES[role()]?.[0] || "not chosen"}.` }),
        el("button", { class: "btn small", onclick: chooseRole }, icon("swap", 15), "Change workspace type")) : null),
    el("div", { class: "card card-pad stack" }, el("h2", { text: "Your data" }),
      el("p", { style: "margin:0" }, "Everything in this workspace is kept apart from every other workspace, in its own database and file store. Only people in this workspace can see it."),
      el("p", { class: "small muted", style: "margin:0", text: "Backups contain every file in the workspace. Store them at the highest classification of anything in them, and delete them when your retention period ends." }),
      el("div", { class: "row" },
        isOwner() ? el("button", { class: "btn", onclick: () => download("/api/backup.zip", "backup.zip") }, icon("archive", 16), "Download a backup") : null,
        el("button", { class: "btn", onclick: () => openDrawer({ type: "history" }) }, icon("history", 16), "Activity history"),
        el("button", { class: "btn ghost", onclick: welcome }, icon("help", 16), "Show the welcome guide again"))),
    isOwner() ? reviewCard() : null,
  ];
}
/** Export everything in the review, and delete it for good once the audit is finished. */
function reviewCard() {
  const dept = !isAuditor();
  return el("div", { class: "card card-pad stack", style: "border-color:color-mix(in srgb, var(--red) 30%, var(--line))" },
    el("h2", { text: "Export and delete this review" }),
    el("p", { style: "margin:0" }, "When the audit is finished, download everything for your records system, then permanently delete the review from Assure18. ",
      dept ? "Your organisation details, logo, evidence leads and last year's results are kept for next year." : "Your workspace and account stay; the engagement and everything in it go."),
    el("p", { class: "small muted", style: "margin:0", text: "The export holds every file, filed by business area and item under its original name, plus the registers as spreadsheets, all records as JSON and the activity history. Store it at the highest classification of anything in it." }),
    el("div", { class: "row" },
      el("button", { class: "btn", onclick: () => download("/api/export/review.zip", "review-export.zip") }, icon("archive", 16), "Export the review"),
      el("button", { class: "btn", style: "color:var(--red);border-color:color-mix(in srgb, var(--red) 40%, var(--line))", onclick: deleteReview }, icon("trash", 16), "Delete the review permanently")));
}
async function deleteReview() {
  const dept = !isAuditor(), counts = `${plural(Object.keys(S.records).length, "record")} and ${plural(S.files.length, "file")}`;
  const values = await formBox({ title: "Delete this review permanently?", action: "Delete permanently", danger: true,
    intro: `This deletes ${counts}: all evidence, files, findings, ratings, requests and history in this workspace. It cannot be undone, and Assure18 keeps no copy. Export the review first if you need one.`,
    fields: [
      dept ? { name: "snapshot", label: "Keep this year's headline figures so next year's board report can compare against them", type: "checkbox", value: true } : null,
      { name: "confirm", label: "Type DELETE to confirm", required: true, placeholder: "DELETE" },
      S.me.demo ? null : { name: "code", label: "6-digit code from your authenticator app", required: true, placeholder: "123456" },
    ].filter(Boolean) });
  if (!values) return;
  if (values.confirm.trim().toUpperCase() !== "DELETE") return toast("Type DELETE to confirm. Nothing was deleted.", "error");
  try {
    if (values.snapshot) await save("setting:lastyear", yearSnapshot());
    const r = await api("/api/review/delete", { method: "POST", body: JSON.stringify({ confirm: values.confirm, code: values.code || "" }), headers: { "Content-Type": "application/json" } });
    if (dept) {
      const o = org();
      await save("setting:org", Object.fromEntries(Object.entries({ name: o.name, size: o.size, classification: o.classification, preparerRole: o.preparerRole }).filter(([, v]) => v)));
    }
    ui.plan = null;
    await reload();
    toast(`Review deleted: ${r.detail}`);
  } catch (e) { toast(e.message, "error"); }
}

/* ----------------------------------------------------------- Account security */
async function changePassword() {
  const values = await formBox({ title: "Change password", action: "Change password",
    intro: "You'll stay signed in here. Every other device is signed out.",
    fields: [{ name: "current", label: "Current password", type: "password", required: true },
             { name: "password", label: "New password", type: "password", required: true, hint: "At least 12 characters. A short phrase of unrelated words works well." }] });
  if (!values) return;
  try {
    await api("/api/account/password", { method: "POST", body: JSON.stringify(values), headers: { "Content-Type": "application/json" } });
    toast("Password changed");
  } catch (e) { toast(e.message, "error"); }
}
function showCodes(title, intro, lines) {
  const text = lines.join("\n");
  openModal({ title, body: [el("p", { style: "margin:0", text: intro }),
    el("pre", { class: "card card-pad", style: "margin:0;font-size:15px;columns:2", text }),
    el("p", { class: "small muted", style: "margin:0", text: "Keep them in your password manager or another safe place your organisation approves." })],
    foot: [el("button", { class: "btn", onclick: async () => { try { await navigator.clipboard.writeText(text); toast("Copied"); } catch { toast("Copy failed", "error"); } } }, icon("copy", 16), "Copy"),
      el("button", { class: "btn primary", text: "I've saved them", onclick: closeLayer })] });
}
async function newRecoveryCodes() {
  const values = await formBox({ title: "Create new recovery codes", action: "Create codes",
    intro: "Your old recovery codes stop working straight away. Confirm with your authenticator app.",
    fields: [{ name: "code", label: "6-digit code from your authenticator app", required: true, placeholder: "123456" }] });
  if (!values) return;
  try {
    const r = await api("/api/account/recovery", { method: "POST", body: JSON.stringify(values), headers: { "Content-Type": "application/json" } });
    showCodes("Your new recovery codes", "Each code signs you in once if you can't use your authenticator app. They won't be shown again.", r.recovery);
  } catch (e) { toast(e.message, "error"); }
}
async function signOut() {
  await fetch("/auth/signout", { method: "POST", headers: { "X-Assure18": "1" }, credentials: "same-origin" }).catch(() => {});
  location.assign(S.me?.demo ? "/" : "/signin");
}
async function signOutEverywhere() {
  if (!await confirmBox("Sign out on all devices?", "Every session for your account ends, including this one. You'll need your password and authenticator app to sign in again.", "Sign out everywhere", false)) return;
  await api("/api/account/signout-all", { method: "POST" }).catch(() => {});
  location.assign("/signin");
}

/* ----------------------------------------------------------- People (owners) */
function peopleCard() {
  if (!ui.people) api("/api/people").then(p => { ui.people = p; render(); }).catch(e => toast(e.message, "error"));
  const p = ui.people;
  const act = async (url, method, done) => { try { const r = await api(url, { method }); ui.people = null; done?.(r); render(); } catch (e) { toast(e.message, "error"); } };
  return el("div", { class: "card stack", style: "gap:0" },
    el("div", { class: "card-head" }, el("h2", { text: "People in this workspace" }), el("span", { class: "spacer" }),
      el("button", { class: "btn small primary", onclick: invitePerson }, icon("plus", 15), "Invite someone")),
    !p ? el("p", { class: "card-pad muted", text: "Loading…" }) : el("div", { class: "table-wrap" }, el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ["Name", "Email", "Role", "Last sign-in", ""].map(h => el("th", { scope: "col", text: h })))),
      el("tbody", {},
        p.people.map(u => el("tr", {},
          el("td", {}, u.name, u.id === S.me.id ? el("span", { class: "muted small", text: " (you)" }) : null, u.enrolled ? null : el("div", {}, pill("2FA not set up yet", "amber"))),
          el("td", { class: "small", text: u.email }),
          el("td", { class: "small", text: u.role[0].toUpperCase() + u.role.slice(1) }),
          el("td", { class: "small", text: u.last_signin ? auDate(u.last_signin) : "Never" }),
          el("td", { class: "num" }, u.id === S.me.id ? null : el("div", { class: "row", style: "justify-content:flex-end;flex-wrap:nowrap" },
            el("button", { class: "btn small", "aria-label": `Reset sign-in for ${u.name}`, onclick: async () => {
              if (!await confirmBox(`Reset sign-in for ${u.name}?`, "They're signed out now and need the link you'll be given to choose a new password and set up their authenticator app again. Use this if they've forgotten their password or lost their phone.", "Reset sign-in", false)) return;
              act(`/api/people/reset/${u.id}`, "POST", r => showLink(`Send this link to ${u.name}`, r));
            } }, "Reset sign-in"),
            el("button", { class: "btn small danger", "aria-label": `Remove ${u.name}`, onclick: async () => {
              if (!await confirmBox(`Remove ${u.name}?`, "They lose access to this workspace straight away. Their past changes stay in the activity history.", "Remove")) return;
              act(`/api/people/${u.id}`, "DELETE", () => toast(`${u.name} removed`));
            } }, "Remove"))))),
        p.invites.map(i => el("tr", {}, el("td", { class: "muted", text: "Invited" }), el("td", { class: "small", text: i.email }),
          el("td", { class: "small", text: i.role[0].toUpperCase() + i.role.slice(1) }), el("td", { class: "small", text: `Link expires ${auDate(i.expires)}` }), el("td")))))),
    el("p", { class: "card-pad small muted", style: "margin:0;border-top:1px solid var(--line)", text: "Owners can invite and remove people, reset sign-ins and download backups. Everyone must set up two-factor authentication before they can see anything." }));
}
function showLink(title, r) {
  openModal({ title, body: [
    el("p", { style: "margin:0", text: `This link works once and expires in ${r.expires}. Send it through a channel you trust, such as your work email or chat. Anyone with the link can use it.` }),
    el("input", { class: "input", readOnly: true, value: r.link, "aria-label": "Link", onfocus: e => e.target.select() })],
    foot: [el("button", { class: "btn", text: "Done", onclick: closeLayer }),
      el("button", { class: "btn primary", onclick: async () => { try { await navigator.clipboard.writeText(r.link); toast("Link copied"); } catch { toast("Copy failed", "error"); } } }, icon("copy", 16), "Copy link")] });
}
async function invitePerson() {
  const values = await formBox({ title: "Invite someone", action: "Create invite link",
    intro: "You'll get a link to send them. They choose their own password and set up two-factor authentication when they join.",
    fields: [{ name: "email", label: "Their work email address", type: "email", required: true },
             { name: "role", label: "Role", type: "select", value: "member", options: [...(isAuditor() ? [] : [["contributor", "Contributor: assigned requests and uploads only"], ["executive", "Executive: read-only summary counts"]]), ["member", "Member: can view and edit everything in the workspace"], ["owner", "Owner: can also manage people and download backups"]] }] });
  if (!values) return;
  try {
    const r = await api("/api/people/invite", { method: "POST", body: JSON.stringify(values), headers: { "Content-Type": "application/json" } });
    ui.people = null; render();
    showLink(`Send this link to ${values.email}`, r);
  } catch (e) { toast(e.message, "error"); }
}
function historyDrawer() {
  if (!ui.log) api("/api/log").then(rows => { ui.log = rows; renderLayer(); }).catch(e => toast(e.message, "error"));
  const words = { save: "Changed", upload: "Added file", "delete file": "Deleted file", delete: "Deleted", export: "Exported",
    "send requests": "Created request pack", "send feedback": "Created feedback pack", "send response": "Created response pack",
    "receive requests": "Imported requests", "receive feedback": "Imported feedback", "receive response": "Imported response" };
  return { eyebrow: "Who changed what, and when", title: "Activity history",
    body: [el("p", { class: "small muted", style: "margin:0", text: "Every change is recorded here, newest first. Auditors may ask for this to see how evidence was handled." }),
      el("div", {}, el("a", { class: "btn", href: "/api/log.csv" }, icon("download", 16), "Download full history")),
      !ui.log ? el("p", { class: "muted", text: "Loading…" }) : el("div", { class: "table-wrap" }, el("table", { class: "table log" },
        el("thead", {}, el("tr", {}, ["When", "What", "Who"].map(h => el("th", { scope: "col", text: h })))),
        el("tbody", {}, ui.log.map(r => el("tr", {},
          el("td", { class: "tiny", style: "white-space:nowrap", text: new Date(r.at).toLocaleString("en-AU", { dateStyle: "medium", timeStyle: "short" }) }),
          el("td", {}, el("b", { text: (words[r.action] || r.action) + " " }), el("span", { class: "muted", text: describe(r.detail) })),
          el("td", { class: "small", text: r.actor || "–" })))))) ] };
}
/** Turns a record key in the history into words. */
function describe(detail) {
  return String(detail || "").replace(/^req:([\w-]+)/, (_, id) => evidenceItem(id)?.title || id)
    .replace(/^(aud:req|areq):(\w+)/, (_, p, id) => rec(`${p}:${id}`).ref || "request")
    .replace(/^(aud:)?finding:(\w+)/, (m) => "finding " + (rec(m).issue || ""))
    .replace(/^rate:(E8-\d+)/, "Essential Eight statement $1").replace(/^qgea:/, "framework question ").replace(/^scope:/, "scope of ")
    .replace(/^setting:(\w+)/, "settings ($1)").replace(/^aud:engagement/, "engagement");
}

/* ----------------------------------------------------------- Welcome */
async function chooseRole() {
  const current = role();
  let picked = current || "department";
  const draw = () => [el("p", { class: "muted", style: "margin:0", text: "Assure18 has two separate workspaces. Choose the one that describes you; you can switch later in Settings." }),
    el("div", { class: "choice-grid", role: "radiogroup", "aria-label": "Workspace" }, Object.entries(ROLES).map(([k, [t, d, ic]]) =>
      el("button", { type: "button", class: "choice", role: "radio", "aria-label": `${t}: ${d}`, tabindex: picked === k || (!picked && k === "department") ? "0" : "-1", "aria-checked": String(picked === k), onclick: () => { picked = k; renderLayer(); } },
        el("span", { class: "ic" }, icon(ic, 20)), el("div", {}, el("b", { text: t }), el("span", { text: d })))))];
  return new Promise(resolve => openModal({ title: "How will you use Assure18?", body: draw, focus: ".choice[aria-checked=true]",
    foot: () => [el("button", { class: "btn", text: "Cancel", onclick: () => { closeLayer(); resolve(null); } }),
      el("button", { class: "btn primary", text: "Continue", onclick: async () => {
        await save("setting:role", { value: picked });
        closeLayer(); location.hash = isAuditor() ? "#/a-home" : "#/home"; render(); resolve(picked);
      } })] }));
}
function welcome() {
  let step = role() ? 1 : 0, picked = role() || "";
  const first = step;
  const o = { ...org() }, e = { ...rec("aud:engagement") };
  const auditor = () => ["internal", "external"].includes(picked);
  const slides = [
    () => [el("p", { style: "margin:0", text: "Assure18 helps Queensland Government organisations prepare for, and auditors carry out, the annual IS18 information security audit." }),
      el("div", { class: "choice-grid", role: "radiogroup", "aria-label": "How will you use Assure18?" }, Object.entries(ROLES).map(([k, [t, d, ic]]) =>
        el("button", { type: "button", class: "choice", role: "radio", "aria-label": `${t}: ${d}`, tabindex: picked === k || (!picked && k === "department") ? "0" : "-1", "aria-checked": String(picked === k), onclick: () => { picked = k; renderLayer(); } },
          el("span", { class: "ic" }, icon(ic, 20)), el("div", {}, el("b", { text: t }), el("span", { text: d }))))),
      el("div", { class: "callout" }, icon("lock"), el("p", { class: "small", text: "Use Assure18 only on a device your organisation has approved for this information." }))],
    () => auditor() ? [
      el("p", { class: "muted", style: "margin:0", text: "Who are you auditing? You can change these later under Engagement." }),
      el("div", { class: "form-grid" },
        field("Organisation being audited", el("input", { class: "input", value: e.client || "", oninput: ev => e.client = ev.target.value.trim() })),
        field(picked === "internal" ? "Team or unit" : "Firm", el("input", { class: "input", value: e.firm || "", oninput: ev => e.firm = ev.target.value.trim() })),
        field("Type of audit", selectBox([["", "Choose…"], ...Object.entries(AUDIT_TYPES)], e.auditType || picked, v => e.auditType = v)))] : [
      el("p", { class: "muted", style: "margin:0", text: "These appear on your reports. You can change them later in Settings." }),
      el("div", { class: "form-grid" },
        field("Organisation name in full", el("input", { class: "input", value: o.name || "", oninput: ev => o.name = ev.target.value.trim() })),
        field("Size", selectBox([["", "Choose…"], ...SIZES.map(s => [s, SIZE_LABEL(s)])], o.size || "", v => o.size = v), "Full-time equivalent staff.")),
      field("Type of audit this year", selectBox([["", "Not sure yet"], ...Object.entries(AUDIT_TYPES)], o.auditType || "", v => o.auditType = v), "Your information security manager will know."),
      field("Audit fieldwork starts (if known)", el("input", { class: "input", type: "date", value: o.auditDate || "", onchange: ev => o.auditDate = ev.target.value }))],
    () => auditor() ? [el("p", { style: "margin:0", text: "A good order to work in:" }),
      el("ol", { class: "stack", style: "margin:0;padding-left:20px;gap:8px" },
        el("li", {}, el("b", { text: "Build your request list" }), el("div", { class: "small muted", text: "Requests → Add from catalogue. Pick what you need; edit the wording and due dates." })),
        el("li", {}, el("b", { text: "Send the request pack" }), el("div", { class: "small muted", text: "Send and receive → Create request pack, then send the encrypted file to the department and give them the passphrase by phone." })),
        el("li", {}, el("b", { text: "Review each response" }), el("div", { class: "small muted", text: "Meets, partly meets or does not meet, with a reason and what would meet it." })),
        el("li", {}, el("b", { text: "Send feedback and raise findings" }), el("div", { class: "small muted", text: "The department sees your reasons next to each item." })))]
      : [el("p", { style: "margin:0", text: "A good order to work in:" }),
      el("ol", { class: "stack", style: "margin:0;padding-left:20px;gap:8px" },
        el("li", {}, el("b", { text: "Import last year's findings" }), el("div", { class: "small muted", text: "Fix findings → Import from spreadsheet." })),
        el("li", {}, el("b", { text: "Send evidence requests" }), el("div", { class: "small muted", text: "Add your evidence leads in Settings, then open an item in Gather evidence and choose Prepare request. It groups everything the same person holds into one specific email." })),
        el("li", {}, el("b", { text: "Set your Essential Eight target and assess" }), el("div", { class: "small muted", text: "Technical controls. Each strategy says who to ask." })),
        el("li", {}, el("b", { text: "If your auditor uses Assure18" }), el("div", { class: "small muted", text: "Import their request pack under Auditor requests, using the passphrase they give you." }))),
      el("p", { class: "small muted", style: "margin:0" }, "Words with a dotted underline, like ", term("ISMS"), ", explain themselves when selected. Help at the top right has the full glossary.")],
  ];
  const titles = () => ["Welcome to Assure18", auditor() ? "Your engagement" : "About your organisation", "You're ready to start"];
  const show = () => openModal({ title: titles()[step], locked: true, body: slides[step],
    foot: () => [el("span", { class: "small muted", style: "margin-right:auto;align-self:center", text: `Step ${step - first + 1} of ${slides.length - first}` }),
      step > first ? el("button", { class: "btn", text: "Back", onclick: () => { step--; show(); } }) : null,
      el("button", { class: "btn primary", text: step === slides.length - 1 ? "Get started" : "Continue", onclick: () => {
        if (step === 0 && !picked) { toast("Choose how you will use Assure18", "error"); return; }
        step === slides.length - 1 ? finish() : (step++, show());
      } })] });
  async function finish() {
    await save("setting:role", { value: picked });
    if (auditor()) {
      const fy = currentFY(), id = e.id || (await api("/api/engagement", { method: "POST" })).id;
      await save("aud:engagement", { periodStart: fy[0], periodEnd: fy[1], auditor: myName(), ...e, id, auditType: e.auditType || picked });
    } else await save("setting:org", { ...org(), ...o, welcomed: true });
    await save("setting:welcomed", { value: true });
    closeLayer();
    location.hash = auditor() ? "#/a-home" : "#/home";
    render();
  }
  show();
}
function helpDrawer() {
  return { title: "Help and glossary", eyebrow: "Plain-English guide", body: [
    el("div", { class: "callout" }, icon("info"), el("div", {}, el("p", { style: "margin:0", text: "IS18 is the Queensland Government's information and cyber security policy. Each year departments are audited against it and submit an annual return by 30 September." }))),
    el("div", { class: "search" }, icon("search", 16), el("input", { class: "input", type: "search", placeholder: "Find a term", "aria-label": "Find a term", value: ui.glossQ || "",
      oninput: e => { ui.glossQ = e.target.value; renderLayer(); } })),
    el("dl", { class: "gloss" }, GLOSSARY_ORDER.filter(t => !ui.glossQ || (t + GLOSS[t]).toLowerCase().includes(ui.glossQ.toLowerCase()))
      .map(t => [el("dt", { text: t }), el("dd", { text: GLOSS[t] })])),
    el("h3", { text: "Keyboard" }),
    el("p", { class: "small", style: "margin:0", text: "Tab moves between controls, Enter or Space activates them, and Escape closes a panel or dialog. Select “Skip to content” at the top of the page to jump past the menu." }),
    el("p", { class: "small muted", text: "Sources: IS18 v10.0.0 (17 June 2026), the current data submission template, ISO/IEC 27001:2022 with Amendment 1 (2024), and ASD's Essential Eight and Essentials publications on cyber.gov.au." }),
  ] };
}
const DRAWERS = { evidence: evidenceDrawer, finding: findingDrawer, help: helpDrawer, history: historyDrawer, inbox: inboxDrawer,
  areview: reviewDrawer, afinding: auditorFindingDrawer };

/* ----------------------------------------------------------- Shell */
const DEPARTMENT_PAGES = {
  home: ["Home", "home", homePage], evidence: ["Gather evidence", "folder", evidencePage], findings: ["Fix findings", "flag", findingsPage],
  technical: ["Technical controls", "shield", technicalPage], frameworks: ["Queensland frameworks", "landmark", frameworksPage],
  questions: ["Audit questions", "list", questionsPage], inbox: ["Auditor requests", "inbox", inboxPage],
  reports: ["Reports", "file", reportsPage], settings: ["Settings", "settings", settingsPage], briefing: ["Executive briefing", "print", briefingPage],
};
const AUDITOR_PAGES = {
  "a-home": ["Overview", "home", auditorHome], "a-requests": ["Requests", "list", auditorRequests], "a-findings": ["Findings", "flag", auditorFindings],
  "a-exchange": ["Send and receive", "swap", auditorExchange], "a-settings": ["Engagement", "settings", auditorSettings],
};
const pages = () => isAuditor() ? AUDITOR_PAGES : DEPARTMENT_PAGES;
function readRoute() {
  const [path, query] = location.hash.replace(/^#\/?/, "").split("?");
  ui.route = path;
  if (query === "late") ui.findingView = "late";
  if (["overdue", "not-requested", "received"].includes(query)) { ui.statusFilter = { overdue: "Overdue", "not-requested": "Not requested", received: "Received" }[query]; ui.areaFilter = ""; }
  if (query === "returned") ui.inboxView = "Returned";
  if (query === "review" || query === "overdue") ui.reqView = query;
}
window.addEventListener("hashchange", () => {
  readRoute(); ui.search = ""; ui.plan = null; ui.drawer = null; ui.log = null; ui.people = null; renderLayer(); render(); scrollTo(0, 0);
  document.getElementById("main").focus({ preventScroll: true });
});
/* A linked workspace can receive things while this page is open, so look again when someone comes back to the tab.
   Not while they're in the middle of something: a dialog, a panel or a text box. */
let lastLook = Date.now();
function lookAgain() {
  if (!S || !(S.link || S.linkCode) || document.hidden || Date.now() - lastLook < 15000) return;
  if (ui.modal || ui.drawer || document.activeElement?.matches?.("input, textarea, select")) return;
  lastLook = Date.now();
  reload().catch(() => {});
}
document.addEventListener("visibilitychange", lookAgain);
window.addEventListener("focus", lookAgain);
function applyTips() { document.body.classList.toggle("no-tips", !tipsOn()); }

function limitedPortal() {
  const title = S.metrics ? "Executive overview" : "My evidence requests";
  document.title = title + " · Assure18";
  document.getElementById("crumb").textContent = title;
  document.getElementById("nav").replaceChildren(el("span", {class:"workspace-tag", text:S.workspace}));
  document.getElementById("help-btn").hidden = true;
  document.getElementById("me").replaceChildren(el("button",{class:"btn", text:"Sign out", onclick:signOut}));
  const area = el("div", {class:"stack"}, el("h1",{text:title}), el("p",{text:S.workspace + " · " + S.me.name}),
    el("div",{class:"row"}, el("button",{class:"btn",text:"Refresh",onclick:reload}),
      el("button",{class:"btn",text:"Change password",onclick:changePassword}),el("button",{class:"btn",text:"New recovery codes",onclick:newRecoveryCodes})));
  if (S.metrics) {
    area.append(el("p",{text:"Read-only snapshot. Collection and acceptance track preparation. They do not establish control effectiveness."}),
      el("div",{class:"grid g4"},Object.entries(S.metrics).map(([text,n])=>el("div",{class:"card kpi"},
        el("div",{class:"label",text}),el("div",{class:"value",text:String(n)})))));
  } else {
    if (!S.tasks.length) area.append(el("p",{text:"No requests assigned. Your review team can assign an item from Gather evidence."}));
    for (const t of S.tasks) area.append(el("section",{class:"card card-pad stack"},el("h2",{text:t.title}),
      el("b",{text:(t.status || "Assigned") + (t.due ? " · Due " + auDate(t.due) : "")}),
      el("p",{text:t.good}),el("p",{text:"Where to look: " + t.where}),
      t.status === "Accepted" ? null : uploader(t.id)));
  }
  document.getElementById("main").replaceChildren(area);
}

function render() {
  if (!S) return;
  if (S.tasks) return limitedPortal();
  const P = pages();
  if (!P[ui.route]) ui.route = isAuditor() ? "a-home" : "home";
  document.body.classList.toggle("auditor", isAuditor());
  const y = scrollY;
  const link = (key, count, alert, label) => {
    const [name, ic] = P[key];
    return el("a", { href: "#/" + key, "aria-current": ui.route === key || (key === "reports" && ui.route === "briefing") ? "page" : null },
      icon(ic, 18), name, count ? el("span", { class: "count" + (alert ? " alert" : ""), "aria-hidden": "true", text: String(count) }) : null,
      count ? el("span", { class: "sr", text: `, ${count} ${label}` }) : null);
  };
  let nav;
  if (isAuditor()) {
    const reqs = audRequests(), review = reqs.filter(needsReview).length;
    nav = [el("span", { class: "workspace-tag", text: AUDIT_ROLE() }), link("a-home"), el("div", { class: "nav-label", text: "Audit" }),
      link("a-requests", review, false, "to review"), link("a-findings", audFindings().length, false, "raised"), link("a-exchange", feedbackWaiting().length, false, "verdicts to send"),
      el("div", { class: "nav-label", text: "Set up" }), link("a-settings")];
  } else {
    const items = evidenceItems(), late = findings().filter(isLate).length, req = inbox();
    const returned = req.filter(r => r.status === "Returned").length, fresh = req.filter(r => ["New", "Returned"].includes(r.status)).length;
    nav = [link("home"), el("div", { class: "nav-label", text: "Prepare" }),
      link("evidence", items.filter(i => !held(i.id)).length, false, "still to collect"),
      link("findings", late || findings().filter(isOpen).length, !!late, late ? "overdue" : "open"),
      link("technical"), link("frameworks"), link("questions"),
      el("div", { class: "nav-label", text: "Audit" }), link("inbox", fresh, !!returned, returned ? "returned by the auditor" : "new"),
      el("div", { class: "nav-label", text: "Deliver" }), link("reports"), link("settings")];
  }
  document.getElementById("nav").replaceChildren(...nav);
  document.getElementById("tagline").textContent = isAuditor() ? "IS18 audit workspace" : "IS18 audit preparation";
  const mark = isAuditor() ? engagement().classification : org().classification;
  document.getElementById("lock").replaceChildren(icon("lock", 15), el("span", { text: `${S.workspace}${mark ? " · " + mark : ""}` }));
  const me = document.getElementById("me");
  me.replaceChildren(el("span", { class: "small muted", text: S.me.name }),
    el("button", { class: "btn ghost small", type: "button", onclick: signOut }, S.me.demo ? "End demo" : "Sign out"));
  const bar = document.getElementById("demo-bar");
  bar.hidden = !S.me.demo;
  if (S.me.demo && !bar.firstChild) bar.append(icon("info", 16),
    el("span", {}, el("b", { text: "Demo workspace. " }), "Everything here is invented and is deleted when you end the demo, or after 2 hours. Please don't upload real information."),
    el("a", { href: "/signup", text: "Create your own workspace" }));
  document.getElementById("crumb").textContent = P[ui.route][0];
  document.title = `${P[ui.route][0]} · Assure18`;
  const help = document.getElementById("help-btn");
  help.replaceChildren(icon("help", 17), "Help");
  help.onclick = () => openDrawer({ type: "help" });
  const main = document.getElementById("main");
  keepFocus(main, () => main.replaceChildren(...[P[ui.route][2]()].flat(Infinity).filter(Boolean)));
  scrollTo(0, y);
  if (ui.drawer && !ui.modal) renderLayer();
}

document.querySelector(".skip").onclick = () => document.getElementById("main").focus();
applyTips();
readRoute();
reload().then(() => {
  if (S.tasks) return;
  // Before workspaces existed, a department that finished the welcome had setting:org.welcomed.
  if (!role() && org().welcomed) save("setting:role", { value: "department" }).then(render);
  else if (!role() || (!rec("setting:welcomed").value && !org().welcomed)) welcome();
}).catch(e => document.getElementById("main").replaceChildren(el("div", { class: "card empty" }, icon("alert", 40),
  el("b", { text: "Assure18 could not load" }), "Check that the server is still running in the terminal, then refresh. (" + e.message + ")")));
