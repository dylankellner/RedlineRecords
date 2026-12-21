"use strict";
/* Sign in, create a workspace, accept an invitation, and set up two-factor authentication. */

const main = document.getElementById("auth");
const PAGE = main.dataset.page;

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node[k] = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
  return node;
}

async function post(url, data) {
  const res = await fetch(url, { method: "POST", headers: { "X-Assure18": "1", "Content-Type": "application/json" },
    body: JSON.stringify(data || {}), credentials: "same-origin" });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || "Something went wrong. Try again.");
  return body;
}
async function get(url) {
  const res = await fetch(url, { credentials: "same-origin" });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || "Something went wrong. Try again.");
  return body;
}

/** Shows a step: heading, intro, then content. Focus moves to the heading so screen readers announce the change. */
function show(title, sub, step, ...content) {
  const h = el("h1", { tabindex: "-1", text: title });
  main.replaceChildren(...[
    step ? el("div", { class: "progress", "aria-hidden": "true" }, [1, 2, 3].map(i => el("i", { class: i <= step ? "on" : "" }))) : null,
    h, sub ? el("p", { class: "sub" }, sub) : null, ...content].filter(Boolean));
  h.focus();
  document.title = `${title} · Assure18`;
}
const errorBox = () => el("div", { class: "error", role: "alert" });
let uid = 0;
/** A labelled field. Only the name sits in the label; any hint is linked with aria-describedby so it's read as a description. */
function field(label, input, hint, box = input, ...extra) {
  if (!input.id) input.id = "f" + ++uid;
  const name = typeof label === "string" ? el("label", { text: label }) : label;
  name.setAttribute("for", input.id);
  const small = hint ? el("small", { id: input.id + "-hint", text: hint }) : null;
  if (small) input.setAttribute("aria-describedby", small.id);
  return el("div", { class: "field" }, name, box, ...extra, small);
}

/** Runs a form's submit handler with the button disabled and errors shown in place. */
function form(handler, button, error, ...fields) {
  const f = el("form", { novalidate: true }, error, ...fields, button);
  f.onsubmit = async e => {
    e.preventDefault();
    error.textContent = "";
    const label = button.textContent;
    button.disabled = true; button.textContent = "Please wait…";
    try { await handler(); }
    catch (err) { error.textContent = err.message; }
    finally { button.disabled = false; button.textContent = label; }
  };
  return f;
}

function passwordInput(id, autocomplete, onInput) {
  const input = el("input", { class: "input", id, type: "password", autocomplete, required: true, minlength: "12", maxlength: "256" });
  const toggle = el("button", { type: "button", "aria-pressed": "false", text: "Show", "aria-label": "Show password", onclick: () => {
    const hidden = input.type === "password";
    input.type = hidden ? "text" : "password";
    toggle.textContent = hidden ? "Hide" : "Show";
    toggle.setAttribute("aria-pressed", String(hidden));
    toggle.setAttribute("aria-label", hidden ? "Hide password" : "Show password");
  } });
  if (onInput) input.oninput = () => onInput(input.value);
  return { input, box: el("div", { class: "pw" }, input, toggle) };
}
/** A rough guide only: the server applies the actual rules. */
function strength(value) {
  let score = Math.min(60, value.length * 3.5);
  score += [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter(r => r.test(value)).length * 8;
  if (/^(.)\1+$/.test(value) || value.length < 12) score = Math.min(score, 30);
  return Math.min(100, score);
}
function newPassword(email = () => "", label = "Password") {
  const meter = el("div", { class: "meter", "aria-hidden": "true" }, el("i"));
  const pw = passwordInput("password", "new-password", v => {
    const s = strength(v), bar = meter.firstChild;
    bar.style.width = s + "%";
    bar.style.background = s < 45 ? "var(--red)" : s < 75 ? "var(--amber)" : "var(--green)";
  });
  return { input: pw.input, node: field(label, pw.input, "At least 12 characters. A short phrase of unrelated words is strong and easy to remember.", pw.box, meter) };
}

/* ------------------------------------------------------------------ steps */

function signinStep() {
  const error = errorBox();
  const email = el("input", { class: "input", type: "email", autocomplete: "username", required: true, id: "email" });
  const pw = passwordInput("password", "current-password");
  show("Sign in", "Welcome back. You'll confirm with your authenticator app next.", 0,
    form(async () => {
      if (!email.value || !pw.input.value) throw new Error("Enter your email address and password.");
      const r = await post("/auth/signin", { email: email.value, password: pw.input.value });
      r.next === "enrol" ? enrolStep() : codeStep();
    }, el("button", { class: "btn primary block", type: "submit", text: "Continue" }), error,
      field("Email address", email), field("Password", pw.input, null, pw.box,
        el("a", { class: "field-link", href: "/forgot", text: "Forgot your password?" }))),
    el("p", { class: "alt" }, "New to Assure18? ", el("a", { href: "/signup", text: "Create a workspace" })),
    el("p", { class: "alt", style: "margin-top:4px" }, "Lost your phone and your recovery codes? Ask your workspace owner to reset your sign-in."));
  email.focus();
}

/** The authenticator code field, with a switch to use a recovery code instead. */
function codeField() {
  let recovery = false;
  const code = el("input", { class: "input code", id: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9]*", maxlength: "6", required: true });
  const label = el("label", { text: "6-digit code" });
  const swap = el("button", { type: "button", class: "linkish", text: "Use a recovery code instead", onclick: () => {
    recovery = !recovery;
    code.value = "";
    code.className = recovery ? "input" : "input code";
    code.setAttribute("inputmode", recovery ? "text" : "numeric");
    code.setAttribute("maxlength", recovery ? "11" : "6");
    code.setAttribute("autocomplete", recovery ? "off" : "one-time-code");
    recovery ? code.removeAttribute("pattern") : code.setAttribute("pattern", "[0-9]*");
    label.textContent = recovery ? "Recovery code (like abcde-fghjk)" : "6-digit code";
    swap.textContent = recovery ? "Use my authenticator app instead" : "Use a recovery code instead";
    code.focus();
  } });
  return { input: code, nodes: [field(label, code), el("div", {}, swap)] };
}

/** After a successful sign-in: warn when a recovery code was used, otherwise go straight in. */
function signedIn(r, title = "Signed in with a recovery code") {
  if (r.recoveryLeft === null || r.recoveryLeft === undefined) { location.assign(r.next); return; }
  show(title, null, 0,
    el("div", { class: "note", role: "status" }, `That code can't be used again. You have ${r.recoveryLeft} left. `,
      r.recoveryLeft <= 3 ? "Create new ones soon in Settings, under Your account." : "You can create new ones in Settings, under Your account."),
    el("a", { class: "btn primary block", href: r.next, style: "margin-top:16px", text: "Continue to Assure18" }));
}

function codeStep() {
  const error = errorBox();
  const code = codeField();
  show("Check your authenticator app", "Enter the current code for Assure18 from your authenticator app.", 0,
    form(async () => signedIn(await post("/auth/verify", { code: code.input.value })),
      el("button", { class: "btn primary block", type: "submit", text: "Verify and sign in" }), error, ...code.nodes));
  code.input.focus();
}

async function enrolStep(step) {
  let info;
  try { info = await get("/auth/enrol"); }
  catch (e) { show("Start again", e.message, 0, el("a", { class: "btn primary block", href: "/signin", text: "Back to sign in" })); return; }
  const error = errorBox();
  const code = el("input", { class: "input code", id: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9]*", maxlength: "6", required: true });
  show("Set up two-factor authentication", "Every Assure18 account uses an authenticator app as well as a password. It takes a minute.", step,
    el("ol", { class: "how" },
      el("li", { text: "Open an authenticator app on your phone, such as Microsoft Authenticator, Google Authenticator or your organisation's approved app." }),
      el("li", { text: "Add an account and scan this QR code." }),
      el("li", { text: "Type the 6-digit code it shows." })),
    el("div", { class: "enrol", style: "margin:20px 0" },
      el("img", { src: info.qr, alt: "QR code for adding Assure18 to an authenticator app", width: "180", height: "180" }),
      el("div", {}, el("p", { style: "margin:0 0 6px;font-size:14.5px;color:var(--ink-2)", text: "Can't scan it? Enter this key instead:" }),
        el("div", { class: "secret", text: info.secret }),
        el("p", { style: "margin:8px 0 0;font-size:13.5px;color:var(--muted)", text: `Account: ${info.account}. Time-based, 6 digits.` }))),
    form(async () => {
      const r = await post("/auth/enrol", { code: code.value });
      recoveryStep(r.recovery, step ? step + 1 : 0);
    }, el("button", { class: "btn primary block", type: "submit", text: "Confirm and continue" }), error, field("6-digit code from your app", code)));
}

function recoveryStep(codes, step) {
  const text = "Assure18 recovery codes\nEach code works once, if you can't use your authenticator app.\n\n" + codes.join("\n") + "\n";
  const proceed = el("a", { class: "btn primary block", href: "/app", "aria-disabled": "true", text: "Continue to Assure18",
    onclick: e => { if (proceed.getAttribute("aria-disabled") === "true") { e.preventDefault(); stored.focus(); } } });
  proceed.style.opacity = ".6";
  const stored = el("input", { type: "checkbox", id: "stored", onchange: e => {
    proceed.setAttribute("aria-disabled", String(!e.target.checked));
    proceed.style.opacity = e.target.checked ? "1" : ".6";
  } });
  const status = el("span", { role: "status", style: "font-size:14px;color:var(--green);align-self:center" });
  show("Save your recovery codes", "If you lose your phone, each of these codes lets you sign in once. They won't be shown again.", step,
    el("div", { class: "codes", "aria-label": "Recovery codes" }, codes.map(c => el("span", { text: c }))),
    el("div", { class: "row", style: "margin:16px 0" },
      el("button", { class: "btn ghost", type: "button", text: "Copy", onclick: async () => {
        try { await navigator.clipboard.writeText(text); status.textContent = "Copied"; } catch { status.textContent = "Copy failed. Select and copy them instead."; }
      } }),
      el("button", { class: "btn ghost", type: "button", text: "Download", onclick: () => {
        const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: "assure18-recovery-codes.txt" });
        document.body.append(a); a.click(); a.remove(); status.textContent = "Downloaded";
      } }), status),
    el("p", { class: "note", text: "Keep them in your password manager or another safe place your organisation approves, not on the same phone as your authenticator app." }),
    el("label", { class: "check", style: "margin:16px 0" }, stored, "I've stored these codes somewhere safe"),
    proceed);
}

function signupStep() {
  const error = errorBox();
  const name = el("input", { class: "input", autocomplete: "name", required: true, id: "name" });
  const email = el("input", { class: "input", type: "email", autocomplete: "email", required: true, id: "email" });
  const workspace = el("input", { class: "input", autocomplete: "organization", required: true, id: "workspace" });
  const pw = newPassword();
  const kinds = [["department", "Department team", "Preparing my organisation for its IS18 audit"],
    ["internal", "Internal auditor", "Auditing my own organisation, independent of the ISMS"],
    ["external", "External auditor", "Auditing a department as an independent firm"]];
  const group = el("fieldset", { class: "kinds", style: "border:0;padding:0;margin:0" },
    el("legend", { class: "field", style: "margin-bottom:6px;font-size:14px;font-weight:600;color:var(--ink-2)", text: "How will you use Assure18?" }),
    kinds.map(([v, t, d], i) => el("label", { class: "kind" }, el("input", { type: "radio", name: "kind", value: v, checked: i === 0 }),
      el("div", {}, el("b", { text: t }), el("span", { text: d })))));
  show("Create your workspace", "Your workspace holds your organisation's audit material, separate from every other workspace. You'll be its owner and can invite colleagues.", 1,
    form(async () => {
      await post("/auth/signup", { name: name.value, email: email.value, workspace: workspace.value, password: pw.input.value,
        kind: group.querySelector("input:checked")?.value });
      enrolStep(2);
    }, el("button", { class: "btn primary block", type: "submit", text: "Create workspace" }), error,
      field("Your name", name), field("Work email address", email, "Use your work address. It's how you sign in."),
      field("Organisation or team", workspace, "For example, Department of Example Services or Example Assurance."),
      group, pw.node),
    el("p", { class: "alt" }, "Already have an account? ", el("a", { href: "/signin", text: "Sign in" })));
  name.focus();
}

async function joinStep() {
  const token = location.hash.slice(1);
  // The token leaves the address bar straight away, so it isn't kept in history or shown on screen.
  history.replaceState(null, "", "/join");
  if (!token) { show("This link isn't complete", "Ask the person who invited you to send the whole link again.", 0); return; }
  let info;
  try { info = await post("/auth/join-info", { token }); }
  catch (e) { show("This link can't be used", e.message, 0, el("a", { class: "btn primary block", href: "/signin", text: "Go to sign in" })); return; }
  const error = errorBox();
  const name = el("input", { class: "input", autocomplete: "name", required: true, id: "name" });
  const pw = newPassword();
  show(info.reset ? "Reset your sign-in" : `Join ${info.workspace}`,
    info.reset ? `Choose a new password for ${info.email}, then set up your authenticator app again.`
      : `You've been invited to the ${info.workspace} workspace (${info.kind}) as ${info.email}.`, 1,
    form(async () => {
      await post("/auth/join", { token, name: name.value, password: pw.input.value });
      enrolStep(2);
    }, el("button", { class: "btn primary block", type: "submit", text: info.reset ? "Save password" : "Join workspace" }), error,
      info.reset ? null : field("Your name", name), pw.node));
}

async function forgotStep() {
  let info = { email: true };
  try { info = await get("/auth/forgot"); } catch { /* show the form; the server explains if email is off */ }
  const back = () => el("a", { class: "btn ghost block", href: "/signin", style: "margin-top:16px", text: "Back to sign in" });
  if (!info.email) {
    show("Reset your password", null, 0,
      el("p", { class: "note", text: "Password reset by email isn't turned on for this server. Ask your workspace owner to reset your sign-in from Settings, under People. They'll give you a link to choose a new password." }),
      back());
    return;
  }
  const error = errorBox();
  const email = el("input", { class: "input", type: "email", autocomplete: "username", required: true, id: "email" });
  show("Reset your password", "Enter the email address you sign in with. We'll send you a link to choose a new password.", 0,
    form(async () => {
      if (!email.value.trim()) throw new Error("Enter the email address you sign in with.");
      await post("/auth/forgot", { email: email.value.trim() });
      show("Check your email", `If ${email.value.trim()} has an Assure18 account, a reset link is on its way. It works once, for 30 minutes.`, 0,
        el("p", { class: "note", text: "To finish, you'll also need your authenticator app or one of your recovery codes. Nothing after a few minutes? Check your junk folder, or ask your workspace owner to reset your sign-in." }),
        back());
    }, el("button", { class: "btn primary block", type: "submit", text: "Send reset link" }), error, field("Email address", email)),
    el("p", { class: "alt" }, "Remembered it? ", el("a", { href: "/signin", text: "Sign in" })));
  email.focus();
}

async function resetStep() {
  const token = location.hash.slice(1);
  // The token leaves the address bar straight away, so it isn't kept in history or shown on screen.
  history.replaceState(null, "", "/reset");
  const again = el("a", { class: "btn primary block", href: "/forgot", text: "Ask for a new link" });
  if (!token) { show("This link isn't complete", "Open the whole link from the email, or ask for a new one.", 0, again); return; }
  let info;
  try { info = await post("/auth/reset-info", { token }); }
  catch (e) { show("This link can't be used", e.message, 0, again); return; }
  const error = errorBox();
  const pw = newPassword(() => info.email, "New password");
  const code = codeField();
  show("Choose a new password", `For ${info.email}. To confirm it's you, you'll also need your authenticator app.`, 0,
    form(async () => signedIn(await post("/auth/reset", { token, password: pw.input.value, code: code.input.value }), "Password changed"),
      el("button", { class: "btn primary block", type: "submit", text: "Change password and sign in" }), error, pw.node, ...code.nodes),
    el("p", { class: "alt" }, "Every other session will be signed out."));
  pw.input.focus();
}

function demoStep() {
  const error = errorBox();
  const auditor = new URLSearchParams(location.search).get("view") === "auditor";
  const kinds = [["department", "Department team", "Gather evidence, close findings and produce the annual return"],
    ["auditor", "Auditor", "Request evidence, review responses and raise findings"]];
  const group = el("fieldset", { class: "kinds", style: "border:0;padding:0;margin:0" },
    el("legend", { class: "field", style: "margin-bottom:6px;font-size:14px;font-weight:600;color:var(--ink-2)", text: "Which side would you like to see?" }),
    kinds.map(([v, t, d]) => el("label", { class: "kind" }, el("input", { type: "radio", name: "kind", value: v, checked: (v === "auditor") === auditor }),
      el("div", {}, el("b", { text: t }), el("span", { text: d })))));
  show("Try Assure18", "You'll get a private demo workspace filled with invented data. No account or sign-in needed.", 0,
    form(async () => {
      const r = await post("/auth/demo", { kind: group.querySelector("input:checked")?.value });
      location.assign(r.next);
    }, el("button", { class: "btn primary block", type: "submit", text: "Start the demo" }), error, group,
      el("p", { class: "note", text: "The demo is deleted when you end it, or after 2 hours. Please don't upload real information." })),
    el("p", { class: "alt" }, "Ready for the real thing? ", el("a", { href: "/signup", text: "Create a workspace" })));
}

({ signin: signinStep, signup: signupStep, join: joinStep, forgot: forgotStep, reset: resetStep, demo: demoStep })[PAGE]();
