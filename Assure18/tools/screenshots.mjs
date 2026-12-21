// Captures the product screenshots used on the landing page, from made-up demo data.
//
//   node tools/screenshots.mjs
//
// Starts a throwaway server, creates two demo workspaces (a department and an external auditor), fills them
// with invented data, then drives Microsoft Edge or Google Chrome in headless mode. Nothing real is used.
import { spawn } from "node:child_process";
import { createHmac } from "node:crypto";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const PORT = 8050, DEBUG = 9233, BASE = `http://localhost:${PORT}`;
const OUT = join(ROOT, "app", "site", "img");
const PASSWORD = "demo passphrase for screenshots only";
const lib = name => JSON.parse(readFileSync(join(ROOT, "library", `${name}.json`), "utf8"));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const addDays = n => { const d = new Date(); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };

/* ---------------------------------------------------------------- TOTP */
function base32(text) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const ch of text.replace(/[\s=]/g, "")) bits += alphabet.indexOf(ch).toString(2).padStart(5, "0");
  return Buffer.from(bits.match(/.{8}/g).map(b => parseInt(b, 2)));
}
function totp(secret, offset = 0) {
  const step = Math.floor(Date.now() / 30000) + offset, counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const mac = createHmac("sha1", base32(secret)).update(counter).digest(), o = mac[19] & 15;
  return String((mac.readUInt32BE(o) & 0x7fffffff) % 1000000).padStart(6, "0");
}

/* ---------------------------------------------------------------- API client */
class Client {
  cookie = "";
  async call(method, path, body, raw = false) {
    const res = await fetch(BASE + path, { method, headers: { "X-Assure18": "1", "Content-Type": "application/json", Cookie: this.cookie },
      body: body === undefined ? undefined : typeof body === "string" || body instanceof Uint8Array ? body : JSON.stringify(body), redirect: "manual" });
    const set = res.headers.get("set-cookie");
    if (set) this.cookie = set.split(";")[0];
    if (!res.ok) throw new Error(`${method} ${path}: ${res.status} ${await res.text()}`);
    return raw ? new Uint8Array(await res.arrayBuffer()) : res.json();
  }
  put(key, value) { return this.call("PUT", "/api/record", { key, value }); }
  upload(owner, name, type, dated, classification = "OFFICIAL") {
    return this.call("POST", `/api/upload?${new URLSearchParams({ evidence: owner, name, classification, type, dated })}`, `Made-up demo file: ${name}`);
  }
  async signup(name, email, workspace, kind) {
    await this.call("POST", "/auth/signup", { name, email, workspace, kind, password: PASSWORD });
    const { secret } = await this.call("GET", "/auth/enrol");
    await this.call("POST", "/auth/enrol", { code: totp(secret) });
    return secret;
  }
}

/* ---------------------------------------------------------------- demo data (all invented) */
async function seedDepartment(d) {
  await d.put("setting:welcomed", { value: true });
  await d.put("setting:org", { name: "Department of Example Services", size: "Large >1000, <=5000", classification: "OFFICIAL",
    auditType: "external", auditDate: addDays(62), auditor: "Sam Rivers", auditorRole: "Lead auditor, Example Assurance", welcomed: true });
  await d.put("setting:e8target", { value: "2" });
  const people = { "Governance": "Priya Shah", "Risk": "Tom Nguyen", "Cyber security": "Jordan Lee", "ICT operations": "Morgan Hart",
    "Identity and access": "Chris Wong", "People and culture": "Dana Brooks", "Procurement": "Lee Martin", "Facilities": "Pat Kelly",
    "Information management": "Robin Ellis", "Projects and development": "Alex Reid" };
  const items = lib("evidence").items;
  for (const [n, i] of items.entries()) {
    const status = n % 7 === 0 ? "Not requested" : n % 5 === 0 ? "Requested" : n % 3 === 0 ? "Received" : "Accepted";
    const value = { status, contact: people[i.area], due: addDays(n % 4 === 0 ? -3 : 14 + n % 20) };
    if (status === "Accepted") Object.assign(value, { acceptedBy: "Jamie Taylor", acceptedOn: addDays(-n % 9), checks: { final: true, current: true, operating: n % 2 === 0 } });
    await d.put("req:" + i.id, value);
    if (status === "Accepted" || status === "Received") await d.upload(i.id, `${i.id}-2026.pdf`, String(1 + n % 4), addDays(-30 - n * 9));
  }
  const findings = [
    ["majNC", "previous", "A.8.8", "2025-01", "Critical patches for internet-facing services were not applied within the timeframe in the patching standard.", "In progress", 21, "Morgan Hart"],
    ["minNC", "previous", "9.3", "2025-02", "Management review minutes did not record decisions on opportunities for improvement.", "Ready to close", 10, "Priya Shah"],
    ["minNC", "previous", "A.5.18", "2025-03", "Access reviews for two business systems were not completed in the review period.", "Open", -12, "Chris Wong"],
    ["AOC", "previous", "A.6.3", "2025-04", "Security awareness completion was 81% against a 95% target.", "In progress", 30, "Dana Brooks"],
    ["OFI", "previous", "A.5.7", "2025-05", "Threat intelligence could be shared more consistently with system owners.", "Closed", -40, "Jordan Lee"],
    ["minNC", "current", "A.5.18", "2026-01", "Quarterly access reviews for the finance system were not evidenced for Q3.", "Open", 45, "Chris Wong"],
    ["OFI", "current", "6.1.2", "2026-02", "Risk criteria could include climate-related impacts, per ISO/IEC 27001 Amendment 1.", "Open", 60, "Tom Nguyen"],
  ];
  for (const [rating, source, control, issue, description, status, due, officer] of findings)
    await d.put("finding:" + issue.replace("-", ""), { rating, source, control, issue, description, status, due: addDays(due), officer,
      rootCause: status !== "Open" ? "Review tasks were not assigned to a named owner after the 2025 restructure." : "",
      action: status !== "Open" ? "Assign each review to the system owner, schedule it quarterly and report completion to the ISMS committee." : "",
      closure: status === "Closed" || status === "Ready to close" ? "Process updated and checked at the November committee meeting." : "",
      verifiedBy: status === "Closed" ? "Jamie Taylor" : "", verifiedOn: status === "Closed" ? addDays(-35) : "" });
  // Essential Eight: most strategies at level 2, two still short.
  for (const c of lib("essential-eight").criteria) {
    const lv = Number(c.maturityLevel.replace("Level ", "")), weak = ["Application control", "Restrict administrative privileges"].includes(c.strategy);
    if (lv > 2) continue;
    const outcome = weak && lv === 2 && Number(c.id.split("-")[1]) % 3 === 0 ? "Ineffective" : "Effective";
    await d.put("rate:" + c.id, { outcome, quality: lv === 1 ? "Good evidence" : "Fair evidence", officer: "Manager, ICT Operations" });
  }
  for (const [n, q] of lib("qgea-frameworks").criteria.entries())
    if (n % 4 !== 3) await d.put("qgea:" + q.id, { answer: q.options[Math.min(q.options.length - 1, 2 + (n % 2))].text });
}

async function seedAuditor(a) {
  const { id } = await a.call("POST", "/api/engagement");
  await a.put("setting:welcomed", { value: true });
  await a.put("aud:engagement", { id, client: "Department of Example Services", auditType: "external", auditor: "Sam Rivers",
    firm: "Example Assurance", periodStart: "2026-07-01", periodEnd: "2027-06-30", classification: "OFFICIAL", contact: "audit@example.com" });
  const picks = ["policy", "soa", "riskreg", "minutes", "accessreview", "patching", "mfa", "backup", "incidentplan", "training", "suppliers", "mgmtreview"];
  const items = Object.fromEntries(lib("evidence").items.map(i => [i.id, i]));
  for (const [n, idv] of picks.entries()) {
    const i = items[idv], key = `aud:req:r${n}`;
    const status = n < 3 ? "Closed" : n < 7 ? "Received" : n < 9 ? "Returned" : "Sent";
    const value = { ref: `RFI-${String(n + 1).padStart(3, "0")}`, title: i.title, detail: `What good looks like: ${i.good}`, evidenceId: idv, area: i.area,
      clauses: [], due: addDays(n < 9 ? -4 + n : 9), priority: n % 4 === 0 ? "High" : "Normal", status, round: n === 7 ? 2 : 1 };
    if (status !== "Sent") value.deptNote = n === 4 ? "Attached are the Q1 and Q2 access review records. The Q3 review is scheduled for next week." : "Current approved version attached.";
    if (status === "Closed") Object.assign(value, { verdict: "Meets", reviewedOn: addDays(-2), feedbackSent: true });
    if (status === "Returned") Object.assign(value, { verdict: "Does not meet", reason: "Out of date", comment: "The plan was last reviewed in 2023.", needed: "The current plan with its approval record.", feedbackSent: true });
    await a.put(key, value);
    if (status !== "Sent") await a.upload(key, `${idv}-response.pdf`, n === 4 ? "2" : "4", n === 4 ? addDays(-60) : addDays(-400 + n * 40));
  }
  await a.put("aud:finding:f1", { rating: "minNC", source: "current", control: "A.5.18", issue: "2027-01", request: "RFI-005", status: "Open",
    description: "Quarterly access reviews for the finance system were not evidenced for Q3, as required by the access control procedure.",
    action: "Complete the Q3 review and add completion reporting to the ISMS committee agenda." });
  await a.put("aud:finding:f2", { rating: "OFI", source: "current", control: "6.1.2", issue: "2027-02", status: "Open",
    description: "Risk criteria do not yet consider climate-related impacts, which ISO/IEC 27001 Amendment 1 now asks about." });
}

/* ---------------------------------------------------------------- headless browser via DevTools protocol */
function findBrowser() {
  return ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync);
}
async function devtools() {
  for (let i = 0; i < 50; i++) {
    try { return (await (await fetch(`http://127.0.0.1:${DEBUG}/json/list`)).json()).find(t => t.type === "page").webSocketDebuggerUrl; }
    catch { await sleep(200); }
  }
  throw new Error("browser did not start");
}
class Page {
  constructor(url) { this.ws = new WebSocket(url); this.id = 0; this.waiting = new Map(); this.events = []; }
  async open() {
    await new Promise((ok, fail) => { this.ws.onopen = ok; this.ws.onerror = fail; });
    this.ws.onmessage = m => {
      const msg = JSON.parse(m.data);
      if (msg.id && this.waiting.has(msg.id)) { const [ok, fail] = this.waiting.get(msg.id); this.waiting.delete(msg.id); msg.error ? fail(new Error(msg.error.message)) : ok(msg.result); }
    };
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((ok, fail) => this.waiting.set(id, [ok, fail]));
  }
  async eval(expression) {
    const r = await this.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || expression);
    return r.result.value;
  }
  async go(url, settle = 900) {
    // A blank page first, so a change of address that differs only after "#" still loads the page afresh.
    await this.send("Page.navigate", { url: "about:blank" }); await sleep(150);
    await this.send("Page.navigate", { url }); await sleep(settle);
  }
  /** Saves a sharp 2x image and a 1x copy, so small screens and slow connections download less. */
  async shot(name, { width = 1440, height = 900 } = {}) {
    for (const [scale, suffix] of [[2, ""], [1, "-1x"]]) {
      await this.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile: false });
      await sleep(400);
      const { data } = await this.send("Page.captureScreenshot", { format: "webp", quality: scale === 2 ? 86 : 90, captureBeyondViewport: false });
      writeFileSync(join(OUT, `${name}${suffix}.webp`), Buffer.from(data, "base64"));
    }
    await this.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
    console.log(`  ${name}.webp (and 1x)`);
  }
  /** Renders a small HTML document and saves it as an image (social card and icons). */
  async render(file, html, width, height, format) {
    await this.go("about:blank", 200);
    await this.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    const { frameTree } = await this.send("Page.getFrameTree");
    await this.send("Page.setDocumentContent", { frameId: frameTree.frame.id, html });
    await sleep(1200);
    const { data } = await this.send("Page.captureScreenshot", { format, quality: format === "jpeg" ? 90 : undefined, captureBeyondViewport: false });
    writeFileSync(join(OUT, file), Buffer.from(data, "base64"));
    console.log(`  ${file}`);
  }
}
async function setCookie(page, cookie) {
  const [name, value] = cookie.split("=");
  await page.send("Network.setCookie", { name, value, url: BASE, httpOnly: true, sameSite: "Strict" });
}

/* ---------------------------------------------------------------- run */
const data = mkdtempSync(join(tmpdir(), "assure18-shots-"));
const profile = mkdtempSync(join(tmpdir(), "assure18-browser-"));
const server = spawn("python3", [join(ROOT, "app", "server.py")], { env: { ...process.env, PORT: String(PORT), ASSURE18_DATA: data }, stdio: "ignore" });
let browser;
try {
  for (let i = 0; i < 50; i++) { try { await fetch(BASE + "/robots.txt"); break; } catch { await sleep(150); } }
  console.log("Creating demo workspaces with made-up data…");
  const dept = new Client(), aud = new Client();
  await dept.signup("Jamie Taylor", "jamie.taylor@example.gov.au", "Department of Example Services", "department");
  await seedDepartment(dept);
  const audSecret = await aud.signup("Sam Rivers", "sam.rivers@example.com", "Example Assurance", "external");
  await seedAuditor(aud);
  // The department receives a request pack from the auditor, to show its inbox.
  const pack = await aud.call("POST", "/api/exchange/requests", undefined, true);
  await dept.call("POST", "/api/exchange/import-requests", pack);
  const inbox = await dept.call("GET", "/api/state");
  for (const [k, v] of Object.entries(inbox.records).filter(([k]) => k.startsWith("areq:")).slice(0, 4))
    await dept.put(k, { ...v, status: v.ref < "RFI-003" ? "Ready to send" : "In progress" });

  console.log("Capturing screenshots…");
  browser = spawn(findBrowser(), ["--headless=new", `--remote-debugging-port=${DEBUG}`, `--user-data-dir=${profile}`, "--no-first-run",
    "--no-default-browser-check", "--hide-scrollbars", "--force-color-profile=srgb", "about:blank"], { stdio: "ignore" });
  const page = new Page(await devtools());
  await page.open();
  await page.send("Page.enable");
  await page.send("Network.enable");
  await page.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
  await page.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });

  await setCookie(page, dept.cookie);
  await page.go(`${BASE}/app#/home`, 1500);
  await page.shot("dashboard");
  await page.go(`${BASE}/app#/evidence`);
  await page.eval(`openDrawer({ type: "evidence", id: "accessreview" }); document.querySelector(".drawer details.tip").open = true; 1`);
  await page.shot("evidence");
  await page.eval(`closeLayer(); location.hash = "#/technical"; 1`); await sleep(700);
  await page.eval(`ui.open.add("e8:Multi-factor authentication"); render(); 1`);
  await page.shot("essential-eight");
  await page.eval(`location.hash = "#/findings"; 1`); await sleep(600);
  await page.eval(`ui.findingSource = "all"; ui.findingView = "all"; render(); openDrawer({ type: "finding", id: "finding:202601" }); 1`);
  await page.shot("findings");
  await page.eval(`closeLayer(); location.hash = "#/inbox"; 1`); await sleep(600);
  await page.shot("department-inbox");
  await page.eval(`location.hash = "#/reports"; 1`); await sleep(1500);
  await page.shot("reports");
  await page.eval(`location.hash = "#/briefing"; 1`); await sleep(700);
  await page.shot("briefing");

  await setCookie(page, aud.cookie);
  await page.go(`${BASE}/app#/a-home`, 1500);
  await page.shot("auditor-overview");
  const key = await page.eval(`recordsWith("aud:req:").find(r => r.ref === "RFI-005").key`);
  await page.eval(`location.hash = "#/a-requests"; 1`); await sleep(600);
  await page.eval(`openDrawer({ type: "areview", id: ${JSON.stringify(key)} }); 1`); await sleep(300);
  await page.eval(`(async () => { await update(${JSON.stringify(key)}, { verdict: "Partly meets", reason: "Incomplete", reviewedOn: today(),
    comment: "Q1 and Q2 reviews are complete. The Q3 review for the finance system is missing.", needed: "The completed Q3 access review record, signed by the system owner." }); renderLayer(); document.querySelector(".drawer-body").scrollTop = 520; return 1; })()`);
  await page.shot("auditor-review");

  // The sign-in window, at the two-factor step.
  await page.send("Network.clearBrowserCookies");
  await page.go(`${BASE}/signin`, 900);
  await page.eval(`document.getElementById("email").value = "sam.rivers@example.com"; document.getElementById("password").value = ${JSON.stringify(PASSWORD)};
    document.querySelector("form").requestSubmit(); 1`);
  await sleep(1500);
  await page.shot("signin-2fa", { width: 1280, height: 820 });

  // Social sharing card (1200 x 630) and the icon for phone home screens.
  const font = `-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif`;
  // Embedded rather than linked: the server only lets its own pages load its images.
  const dashboard = "data:image/webp;base64," + readFileSync(join(OUT, "dashboard.webp")).toString("base64");
  await page.render("og-card.jpg", `<body style="margin:0;width:1200px;height:630px;overflow:hidden;font-family:${font};
    background:radial-gradient(700px 420px at 100% 0%, #1d4f8f 0, transparent 60%), linear-gradient(125deg,#0a1729,#0e2340 55%,#0f4a46)">
    <div style="position:absolute;left:72px;top:70px;width:520px;color:#fff">
      <div style="display:flex;align-items:center;gap:14px;font-size:30px;font-weight:750">
        <span style="width:52px;height:52px;border-radius:13px;background:linear-gradient(135deg,#4f8ef7,#2bb3a3);display:grid;place-items:center;font-size:19px;font-weight:800">A18</span>Assure18</div>
      <div style="font-size:54px;line-height:1.08;font-weight:780;letter-spacing:-.02em;margin-top:56px">IS18 audit readiness, without the scramble</div>
      <div style="font-size:22px;line-height:1.45;color:rgba(255,255,255,.78);margin-top:24px">Evidence, findings, Essential Eight maturity and the annual return in one secure workspace.</div>
    </div>
    <img src="${dashboard}" style="position:absolute;left:650px;top:96px;width:820px;border-radius:14px;box-shadow:0 30px 80px rgba(0,0,0,.5)">
  </body>`, 1200, 630, "jpeg");
  await page.render("apple-touch-icon.png", `<body style="margin:0;width:180px;height:180px;display:grid;place-items:center;font-family:${font};
    background:linear-gradient(135deg,#4f8ef7,#2bb3a3);color:#fff;font-size:62px;font-weight:800;letter-spacing:-.02em">A18</body>`, 180, 180, "png");
  page.ws.close();
  console.log("Done. Screenshots are in app/site/img. All data shown is invented.");
} finally {
  browser?.kill();
  server.kill();
  await sleep(500);
  rmSync(data, { recursive: true, force: true });
  rmSync(profile, { recursive: true, force: true });
}
