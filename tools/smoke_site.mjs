// Walk the site the way a judge might: every team, every map it played, every screen and view, and report what breaks.
//
// Usage:  node tools/smoke_site.mjs [site address] [--teams N] [--phone]
//         node tools/smoke_site.mjs [site address] --team <id>
// --phone: a 390 px wide touch screen; also reports anything wider than the screen.
//         (the site must be running, e.g. `cd web && npm run dev`; default http://localhost:5173/)
// Needs Chrome or Edge; set CHROME to its path if it is not in the usual place. Drives the browser through the DevTools
// protocol, so nothing has to be installed. Exit code 1 when a page throws, logs an error or shows broken text.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const args = process.argv.slice(2);
const base = args.find((a) => /^https?:/.test(a)) ?? "http://localhost:5173/";
const limit = Number(args[args.indexOf("--teams") + 1]) || Infinity;
const only = args.includes("--team") ? args[args.indexOf("--team") + 1].split(",") : null; // team ids, comma separated
const phone = args.includes("--phone");
const PORT = 9341;
const browser = [process.env.CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "/usr/bin/google-chrome", "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find((p) => p && existsSync(p));
if (!browser) throw new Error("No Chrome or Edge found: set CHROME to its path.");

const profile = mkdtempSync(join(tmpdir(), "shift-smoke-"));
const chrome = spawn(browser, ["--headless=new", "--disable-gpu", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  "--window-size=1440,900", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

async function connect() {
  for (let i = 0; i < 50; i++) {
    try {
      const pages = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const page = pages.find((p) => p.type === "page");
      if (page) return new WebSocket(page.webSocketDebuggerUrl);
    } catch { /* not up yet */ }
    await sleep(200);
  }
  throw new Error("The browser did not start.");
}

const ws = await connect();
await new Promise((done) => ws.addEventListener("open", done, { once: true }));
let next = 0;
const waiting = new Map();
const caught = []; // errors since the last state was checked
ws.addEventListener("message", ({ data }) => {
  const m = JSON.parse(data);
  if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); return; }
  if (m.method === "Runtime.exceptionThrown") caught.push(`exception: ${m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text}`);
  if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") caught.push(`console: ${m.params.args.map((a) => a.value ?? a.description).join(" ")}`);
  if (m.method === "Log.entryAdded" && m.params.entry.level === "error") caught.push(`log: ${m.params.entry.text} ${m.params.entry.url ?? ""}`);
});
// A reply can be lost when the page reloads under a call (the dev server reloads it after every code change): give up after 20 s.
const send = (method, params = {}) => new Promise((done) => {
  const id = ++next;
  const timer = setTimeout(() => { waiting.delete(id); done({ error: { message: `no reply to ${method} in 20 s` } }); }, 20000);
  waiting.set(id, (m) => { clearTimeout(timer); done(m); });
  ws.send(JSON.stringify({ id, method, params }));
});
async function run(fn, ...input) {
  const r = await send("Runtime.evaluate", { expression: `(${fn})(...${JSON.stringify(input)})`, awaitPromise: true, returnByValue: true });
  if (r.error) throw new Error(`browser: ${r.error.message}`);
  if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description ?? "evaluation failed");
  return r.result.result.value;
}

await send("Runtime.enable");
await send("Log.enable");
await send("Page.enable");
if (phone) await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 3, mobile: true });
async function load() {
  await send("Page.navigate", { url: base });
  for (let i = 0; i < 100; i++) {
    try { if (await run(() => Boolean(document.querySelector("#app main")))) return; } catch { /* still loading */ }
    await sleep(100);
  }
}
await load();

// In the page: open an address and wait until the screen is drawn.
const open = async (hash) => {
  const app = document.querySelector("#app");
  const changed = new Promise((done) => { addEventListener("hashchange", done, { once: true }); setTimeout(done, 3000); });
  location.hash = hash;
  await changed;
  const until = Date.now() + 8000;
  // Frames do not come in a hidden tab, so wait on time, not on frames.
  while (Date.now() < until) {
    await new Promise((done) => setTimeout(done, 30));
    if (!app.classList.contains("loading") && app.querySelector("main")) {
      await new Promise((done) => setTimeout(done, 150)); // let a late screen of the last address finish first
      if (!app.classList.contains("loading")) return true;
    }
  }
  return false;
};
// In the page: the screen on show. Addresses typed one after another faster than a person could may be overtaken by the
// previous screen writing its own address; then the walk opens the address again.
const showing = () => document.querySelector('nav [aria-current="page"]')?.dataset.key?.replace("screen:", "");
// In the page: what a judge would see as broken.
const check = (screen) => {
  const app = document.querySelector("#app"), found = [];
  const text = app.innerText;
  const bad = text.match(/\b(NaN|undefined|null|Infinity)\b|\[object \w+\]/);
  if (bad) found.push(`text shows "${bad[0]}": …${text.slice(Math.max(0, bad.index - 60), bad.index + 40).replace(/\s+/g, " ")}…`);
  const main = app.querySelector("main");
  if (!main || !main.textContent.trim()) found.push("empty screen");
  if (screen === "map" && !app.querySelector("main svg.map")) {
    const tab = app.querySelector('nav [aria-current="page"]')?.dataset.key, head = app.querySelector("main h2")?.textContent;
    found.push(`no map on the utility map (showing ${tab}: "${head}"; address now ${location.hash})`);
  }
  if (document.documentElement.scrollWidth > innerWidth + 1) {
    // The outermost element that sticks out, unless it sits in a box that scrolls sideways on purpose.
    const scrolls = (e) => { for (let p = e.parentElement; p; p = p.parentElement) if (/auto|scroll/.test(getComputedStyle(p).overflowX)) return true; return false; };
    const out = [...app.querySelectorAll("*")].find((e) => e.getBoundingClientRect().right > innerWidth + 1 && !scrolls(e));
    const name = out ? `${out.tagName.toLowerCase()}${out.className && typeof out.className === "string" ? "." + out.className.trim().split(/\s+/).join(".") : ""}` : "?";
    found.push(`page is ${document.documentElement.scrollWidth} px wide on a ${innerWidth} px screen (first: ${name})`);
  }
  const notes = [...app.querySelectorAll(".no-evidence")];
  return { found, notes: notes.length, bare: notes.filter((n) => !n.querySelector(".fixes")).length };
};

const index = await run(async () => (await fetch("index.json")).json());
const teams = index.teams.filter((t) => !only || only.includes(t.id)).slice(0, limit);
const problems = new Map(); // message -> addresses
let states = 0, notes = 0, bare = 0;
const started = Date.now();
for (const [t, team] of teams.entries()) {
  const maps = await run(async (id) => {
    const data = await (await fetch(`teams/${id}.json`)).json();
    return [...new Set(data.utility.contexts.filter((c) => !c.patch && !c.comp.length).map((c) => c.map))];
  }, team.id);
  const addresses = [{ screen: "home", scope: "all" }];
  for (const map of maps) {
    addresses.push({ screen: "home", scope: "map", map },
      { screen: "map", map, side: "def", view: "all" }, { screen: "map", map, side: "att", view: "all" },
      { screen: "map", map, side: "def", view: "zones" }, { screen: "map", map, side: "def", view: "grid", phase: "any" },
      { screen: "predict", map }, { screen: "tells", map },
      { screen: "operator", map, side: "def" }, { screen: "operator", map, side: "att" });
  }
  for (const a of addresses) {
    const hash = new URLSearchParams({ team: team.id, ...a }).toString();
    caught.length = 0;
    let seen;
    try {
      let settled = await run(open, hash);
      for (let i = 0; i < 2 && (await run(showing)) !== a.screen; i++) settled = await run(open, `${hash}&again=${i}`);
      seen = await run(check, a.screen);
      if (!settled) seen.found.push("the screen did not finish loading in 8 s");
    } catch (error) {
      seen = { found: [`could not check the screen: ${error.message}`], notes: 0, bare: 0 };
      await load(); // start again from a fresh page
    }
    states++; notes += seen.notes; bare += seen.bare;
    for (const message of [...caught, ...seen.found]) {
      if (!problems.has(message)) { problems.set(message, []); process.stdout.write(`\n  ${message}  (#${hash})\n`); }
      problems.get(message).push(`#${hash}`);
    }
  }
  process.stdout.write(`\r${t + 1}/${teams.length} teams, ${states} screens, ${problems.size} problems`);
}
process.stdout.write("\n");
ws.close();
chrome.kill();
await sleep(500);
try { rmSync(profile, { recursive: true, force: true }); } catch { /* the browser may still hold a file */ }

console.log(`${states} screens in ${Math.round((Date.now() - started) / 1000)} s; ${notes} not-enough-evidence notes, ${bare} of them without a way out.`);
for (const [message, where] of problems) console.log(`\n${message}\n  ${where.length} screens, e.g. ${where.slice(0, 3).join("  ")}`);
console.log(problems.size ? `\n${problems.size} problem(s).` : "No problems.");
process.exit(problems.size ? 1 : 0);
