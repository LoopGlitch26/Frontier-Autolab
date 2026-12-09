"use strict";
// Frontier Autolab: a thin client of the local daemon. Every number on screen comes from the daemon's records.

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ic = (name, cls = "") => `<i class="ic ${cls}" data-lucide="${name}"></i>`;
const num = (label) => Number(String(label).slice(1));
const sc = (v) => (v == null ? "–" : String(Math.round(v * 10) / 10));
const money = (v) => `$${(v || 0).toFixed(2)}`;
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// "9 of 13 tests passing" from unittest's "FAILED (failures=1, errors=3)", not "13 tests failing"
const testLine = (t) => {
  const m = /FAILED \(([^)]*)\)/.exec(t.output || "");
  const bad = m ? m[1].split(",").reduce((n, part) => n + (parseInt(part.split("=")[1], 10) || 0), 0) : 0;
  const line = t.passed ? `${t.ran} tests passing` : bad && bad <= t.ran ? `${t.ran - bad} of ${t.ran} tests passing` : `${t.ran} tests, failing`;
  return line + (t.repaired ? " after one repair" : "");
};
const short = (id) => String(id || "").replace(/^[a-z]+_/, "").slice(0, 6);
const ago = (t) => { const s = Date.now() / 1000 - t; return s < 60 ? "now" : s < 3600 ? `${Math.floor(s / 60)}m` : s < 86400 ? `${Math.floor(s / 3600)}h` : `${Math.floor(s / 86400)}d`; };
const dur = (s) => (s < 60 ? `${Math.round(s)}s` : s < 3600 ? `${Math.floor(s / 60)}m ${Math.round(s % 60)}s` : `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`);

const DEPT = {
  "Executive": ["E", "#20744A"], "Frontier Research": ["F", "#7a66b8"], "Product & Engineering": ["P", "#368080"],
  "Market & Capital": ["M", "#a0673c"], "Governance": ["R", "#b06260"], "Judges": ["J", "#8a7a3a"], "Ideas": ["I", "#3f6fb5"],
};
const GROUPS = Object.keys(DEPT);
const tile = (dept) => { const [l, c] = DEPT[dept] || ["?", "#555"]; return `<span class="tile" style="background:${c}">${l}</span>`; };
const AVATAR = ["#368080", "#7a66b8", "#a0673c", "#3f6fb5", "#b06260", "#8a7a3a", "#20744A"];
const avatar = (s) => AVATAR[[...String(s)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7) % AVATAR.length];

// models are named "provider:model"; labs made before providers used Claude Code's short names
const PRETTY = { "claude-opus-5-5": "Claude Opus 5.5", "claude-sonnet-5-5": "Claude Sonnet 5.5", "claude-haiku-5-5": "Claude Haiku 5.5", "claude-fable-5-2": "Claude Fable 5.2", "claude-fable-5-1": "Claude Fable 5.1" };
const LEGACY = { opus: "claude-code:claude-opus-5-5", sonnet: "claude-code:claude-sonnet-5-5", haiku: "claude-code:claude-haiku-5-5", fable: "claude-code:claude-fable-5-1" };
const MENU_MODELS = 10; // lean: the menu shows each provider's first ten models; a searchable picker comes when people connect providers with hundreds
function modelName(ref, withProvider = false) {
  if (!ref || ref === "dry") return "Dry run";
  if (ref === "lab") return "Lab model";
  const full = LEGACY[ref] || ref, i = full.indexOf(":");
  const pid = full.slice(0, i), name = PRETTY[full.slice(i + 1)] || full.slice(i + 1);
  const p = S.providers.find((x) => x.id === pid);
  return withProvider ? `${name} · ${p ? p.label : pid}` : name;
}
const readyModels = () => S.providers.filter((p) => p.ready).flatMap((p) => p.models.slice(0, MENU_MODELS).map((m) => [`${p.id}:${m}`, p]));
const WORLD = { founder: "Founder · live market", sim: "Simulated market", history: "History replay" };
const WORLD_HELP = { founder: "Real web research; each bet scored in code from verified evidence", sim: "Bets scored in seconds by a market with hidden rules", history: "Eras from 1990; answer-key scoring is not wired in yet" };
const TARGET = { research: "Deep research only", validate: "Research and validate", mvp: "All the way to a built product" };
const TARGET_HELP = { research: "Market map, bets and evidence", validate: "Adds the Red Team, the board and a decision memo", mvp: "Adds a product spec and a working, tested codebase" };
const INDEP = { ask_first: "Ask first", independent: "Independent" };
const INDEP_HELP = { ask_first: "In a live market, asks you to approve the contract and each board decision", independent: "Runs to the goal; still asks before running code a model wrote" };
const STEPS = ["briefing", "baseline", "memos", "testing", "red_team", "board", "judge", "done"];
const STATUS_BADGE = { completed: "ok", in_progress: "run", ready: "", planned: "", failed: "bad", cancelled: "" };

const S = {
  view: "home", labId: null, tab: "overview", agentId: null, file: null, codefile: null, menu: null, menuAt: null, rp: "board", peeks: [], peek: null,
  term: { open: false, lines: [], running: null, from: 0, back: 0 },
  form: { goal: "", model: "dry", world: "sim", target: "mvp", independence: "ask_first", spend_cap: 5, compute: "local" },
  compute: { settings: { ssh: "", command: "" }, choices: [] }, cform: null, // where an MVP's tests can run
  labs: [], lab: null, files: [], text: {}, tl: {}, latest: [], roles: [], skills: [], providers: [], runs: [], run: null,
  open: new Set(), claim: null, source: null, editRole: null, draft: "", connected: false, err: null, busy: false,
  pform: {}, checks: {}, // what the person is typing on the Providers screen, and each provider's last check
  rform: {}, editReview: false, // the founder's review being written on a lab's Results page
  tform: {}, // a real test result being written on a lab's Results page
  replies: {}, // what a named customer replied, being pasted in, by pursuit id
};

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

// ---------- loading ----------
async function loadLab() {
  if (!S.labId) return;
  const id = S.labId;
  const [lab, files, latest] = await Promise.all([api(`/api/labs/${id}`), api(`/api/labs/${id}/files`), api(`/api/labs/${id}/timeline?last=8`)]);
  if (id !== S.labId) return;
  S.lab = lab; S.files = files; S.latest = latest;
  const want = new Set();
  if (S.tab === "agents") { const a = agentSel(); if (a) { want.add(a.id); if (a.role === "ceo") want.add("lab"); } }
  if (S.tab === "tasks") lab.tasks.filter((t) => S.open.has(t.id) && t.agent_id).forEach((t) => want.add(t.agent_id));
  await Promise.all([...want].map(async (aid) => { S.tl[aid] = await api(`/api/labs/${id}/timeline?agent=${encodeURIComponent(aid)}&last=300`); }));
  const doc = S.tab === "files" ? S.file || defaultFile() : S.tab === "code" ? S.codefile || codeFiles()[0] : null;
  const open = [doc, S.rp === "files" ? S.peek : null].filter((p, i, all) => p && all.indexOf(p) === i && files.some((f) => f.path === p));
  await Promise.all(open.map(async (p) => { S.text[p] = (await api(`/api/labs/${id}/files/${p.split("/").map(encodeURIComponent).join("/")}`)).text; }));
  if (S.tab === "evidence" && S.claim) await loadSource();
}

async function loadSource() {
  const c = S.lab && S.lab.claims.find((x) => x.id === S.claim);
  const sid = c && c.type === "quote" && c.basis[0].source_id;
  if (sid && (!S.source || S.source.id !== sid)) S.source = await api(`/api/labs/${S.labId}/sources/${sid}`);
}

async function refresh() {
  try {
    S.labs = await api("/api/labs");
    if (S.view === "lab") await loadLab();
    if (S.view === "roles" || S.view === "home") S.roles = await api("/api/roles");
    if (["home", "roles", "providers"].includes(S.view)) S.providers = await api("/api/providers");
    S.err = null;
  } catch (e) { S.err = String(e.message || e); }
  render();
}

let pending = null;
function soon() { clearTimeout(pending); pending = setTimeout(refresh, 350); }

function connect() {
  const es = new EventSource("/api/events");
  es.onopen = () => { S.connected = true; render(); };
  es.onerror = () => { S.connected = false; render(); };
  for (const kind of ["lab", "cycle", "agent", "task", "claim", "timeline", "approval", "source", "file"]) {
    es.addEventListener(kind, (ev) => { const d = JSON.parse(ev.data); if (kind === "lab" || d.lab_id === S.labId) soon(); });
  }
  es.addEventListener("workspaces", async () => { S.runs = await api("/api/workspaces"); render(); });
}

// ---------- lab helpers ----------
const D = () => S.lab;
const bets = () => D().tasks.filter((t) => t.label).sort((a, b) => num(a.label) - num(b.label));
const agentById = (id) => D().agents.find((a) => a.id === id);
const agentByRole = (role) => D().agents.find((a) => a.role === role);
const agentSel = () => (S.lab ? agentById(S.agentId) || agentByRole("ceo") : null);
const claimsOf = (t) => D().claims.filter((c) => c.task_id === t.id);
const running = () => D().agents.filter((a) => a.state === "running");
const live = () => ["running", "needs_input"].includes(D().lab.status);
const docFiles = () => S.files.map((f) => f.path).filter((p) => !p.startsWith("code/"));
const codeFiles = () => S.files.map((f) => f.path).filter((p) => p.startsWith("code/"));
const defaultFile = () => (docFiles().includes("reports/final-report.md") ? "reports/final-report.md" : docFiles()[0]);
const fileOf = (path) => S.files.find((f) => f.path === path);
const fileIcon = (path) => ic(path.endsWith(".md") ? "file-text" : path.endsWith(".json") ? "file-json" : /\.(py|js|ts|sh)$/.test(path) ? "file-code" : "file", "s13 fm");
const kb = (n) => (n < 1024 ? `${n} B` : `${(n / 1024).toFixed(1)} KB`);

// a file the lab wrote, named anywhere in the chat or a document, opens as a tab in the right panel (S.peeks)
const flink = (path, label = path) => `<button class="flink" data-peek="${esc(path)}" title="Open ${esc(path)} beside the chat">${esc(label)}</button>`;
let fileNames = { for: null };
function linkFiles(html) {  // html is already escaped; lab paths are plain names, so escaping leaves them as they are
  if (fileNames.for !== S.files) {
    const names = new Map();
    for (const f of S.files) { names.set(f.path, f.path); if (f.path.startsWith("code/")) names.set(f.path.slice(5), f.path); }
    const alt = [...names.keys()].sort((a, b) => b.length - a.length).map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    fileNames = { for: S.files, names, re: alt.length ? new RegExp(`(?<![\\w/.-])(${alt.join("|")})(?![\\w/-])`, "g") : null };
  }
  return fileNames.re ? html.replace(fileNames.re, (m) => flink(fileNames.names.get(m), m)) : html;
}
function fileCard(path, title) {
  const f = fileOf(path);
  if (!f) return "";
  return `<button class="fcard${S.peek === path && S.rp === "files" ? " on" : ""}" data-peek="${esc(path)}">${fileIcon(path)}<span><b>${esc(title)}</b><small>${esc(path)} · ${kb(f.size)}</small></span>${ic("panel-right-open", "s13 fx")}</button>`;
}
function peek(path) {
  S.peeks = [...S.peeks.filter((p) => p !== path), path].slice(-8);
  S.peek = path; S.rp = "files";
}
function unpeek(path) {
  const i = S.peeks.indexOf(path);
  S.peeks = S.peeks.filter((p) => p !== path);
  if (S.peek === path) S.peek = S.peeks[Math.min(i, S.peeks.length - 1)] || null;
  if (!S.peeks.length && S.rp === "files") S.rp = "board";
}
const pickBet = () => {
  const d = D();
  const dec = [...d.cycles].reverse().find((c) => c.decision);
  const chosen = dec && d.tasks.find((t) => t.id === dec.decision.chosen_bet && t.score != null);
  return chosen || [...bets()].filter((t) => t.score != null).sort((a, b) => b.score - a.score)[0];
};
const elapsed = () => { const l = D().lab; return (live() ? Date.now() / 1000 : l.updated) - l.created; };
const isDry = () => D().lab.provider === "mock";
// internal ids such as bet_a0135a7713b7 read as the bet's label (B4) wherever a model quoted them
const readable = (text) => String(text || "").replace(/\bbet_[0-9a-f]{12}\b/g, (id) => labelOf(id));
const labelOf = (id) => { const t = S.lab && S.lab.tasks.find((x) => x.id === id); return t ? (t.label || t.title) : short(id); };
const scoreColor = (s) => (s == null ? "var(--s3)" : s >= 75 ? "#35c264" : s >= 55 ? "#5caaf6" : s >= 40 ? "#db932e" : "#f7796d");

// ---------- frame ----------
function sidebar() {
  const groups = [["needs_input", "Needs you", "circle-alert", "wnc"], ["running", "Working", "circle-dot", "runc"],
    ["review", "Ready to review", "circle-check", "okc"], ["failed", "Failed", "circle-x", "badc"], ["done", "Done", "circle-check", "fx"]];
  const meta = (l) => (l.bucket === "running" ? `Cycle ${Math.max(1, l.cycle)} of ${l.cycles_total} · ${modelName(l.model)}`
    : l.bucket === "needs_input" ? "Waiting for your answer" : l.bucket === "failed" ? "Failed; see its timeline"
    : l.provider === "mock" ? `Dry run · best bet ${sc(l.best)}, not a real score` : `Best bet ${sc(l.best)} · ${TARGET[l.target]}`);
  const week = S.labs.filter((l) => l.created > Date.now() / 1000 - 7 * 86400);
  const spent = week.reduce((s, l) => s + (l.spent || 0), 0);
  const enabled = S.roles.filter((r) => r.enabled).length;
  return `<aside class="rsb"><div class="top"><span class="brand-tile">FA</span><b>Frontier Autolab</b></div>
    <div class="nav">
      <button class="${S.view === "home" ? "on" : ""}" data-go="home">${ic("plus")}New lab</button>
      <button class="${S.view === "roles" ? "on" : ""}" data-go="roles">${ic("users")}Roles<span class="count">${enabled || 18}</span></button>
      <button class="${S.view === "providers" ? "on" : ""}" data-go="providers">${ic("plug")}Providers<span class="count">${S.providers.filter((p) => p.ready && p.id !== "claude-code").length || ""}</span></button>
      <button class="${S.view === "bench" ? "on" : ""}" data-go="bench">${ic("history")}Benchmark runs<span class="count">${S.runs.length}</span></button>
    </div><div class="hr"></div>
    <div class="lbl"><span>Labs</span><span>${S.labs.length}</span></div>
    <div class="labs">${S.labs.length ? groups.map(([b, g, icon, cls]) => { const rows = S.labs.filter((l) => l.bucket === b); return rows.length ? `<div class="grp">${ic(icon, `s16 ${cls}`)}${g}</div>${rows.map((l) => `
      <div class="row${S.view === "lab" && S.labId === l.id ? " sel" : ""}" data-lab="${l.id}"><div class="av"><em style="background:${avatar(l.title || l.goal)}">${esc((l.title || l.goal)[0].toUpperCase())}</em>${["running", "needs_input"].includes(b) ? `<i class="rd ${b === "needs_input" ? "wn" : ""}"></i>` : ""}</div>
        <div style="flex:1;min-width:0"><div class="tt"><span>${esc(l.title || l.goal)}</span><small>${ago(l.updated)}</small></div>
        <div class="mt">${esc(meta(l))}${["running", "needs_input"].includes(b) ? `<span class="mini-bar"><i style="width:${Math.round(l.progress * 100)}%"></i></span>` : ""}</div></div></div>`).join("")}` : ""; }).join("")
      : `<div class="empty" style="padding:18px 8px">No labs yet. Start one from New lab.</div>`}</div>
    <div class="ft"><div class="meter"><span>Spend this week</span><span>${money(spent)} · ${week.length} labs</span></div>
      <div class="line"><i class="dot" style="background:${S.connected ? "var(--dok)" : "var(--dbad)"}"></i>${S.connected ? "Daemon connected" : "Daemon not reachable"}<span style="flex:1"></span>${ic("server", "s13")}</div></div></aside>`;
}

// a narrow window folds the right panel away (12-07: at 900 px it squeezed an agent's chat to 110 px); this brings it back
const panelButton = () => `<button class="hb rp-toggle${S.panelOpen ? " on" : ""}" data-act="panel" title="Show or hide the side panel">${ic("panel-right", "s12 fm")}Panel</button>`;

function titlebar() {
  if (S.view !== "lab" || !S.lab) {
    const names = { home: "New lab", roles: "Roles", providers: "Providers", bench: "Benchmark runs", lab: "Lab" };
    return `<div class="ttl"><span class="name">${names[S.view]}</span>${S.view === "home" ? `<span style="flex:1"></span>${panelButton()}` : ""}</div>`;
  }
  const l = D().lab;
  const state = { running: ["circle-dot", "runc", `Cycle ${Math.max(1, l.cycle)} of ${l.cycles_total}`], needs_input: ["circle-alert", "wnc", "Needs you"],
    review: ["circle-check", "okc", "Ready to review"], failed: ["circle-x", "badc", "Failed"], stopped: ["circle-stop", "fx", "Stopped"], stopping: ["loader-circle", "fx", "Stopping"] }[l.status] || ["circle", "fx", l.status];
  const tabs = [["overview", "layout-dashboard", "Overview"], ["tasks", "list-tree", "Tasks", bets().length], ["agents", "bot", "Agents", D().agents.length],
    ["bets", "lightbulb", "Bets", bets().length], ["evidence", "file-check", "Evidence", D().claims.length], ["files", "folder", "Files", docFiles().length],
    ["code", "code-xml", "Codebase", codeFiles().length || ""], ["results", "trophy", "Results"]];
  return `<div class="ttl"><span class="name">${esc(l.title || l.goal)}</span><span class="fm" style="font-size:12.5px">${WORLD[l.world]}</span>
    <span style="flex:1"></span>${isDry() ? `<span class="preview-flag" title="Answers come from Autolab's offline model, not from Claude">Dry run · offline model</span>` : ""}
    <span class="hb">${ic(state[0], `s12 ${state[1]}`)}${state[2]}</span>
    <span class="hb">${ic("wallet", "s12 fm")}${isDry() ? "No model spend" : `${money(l.spent)} of ${money(l.spend_cap)}`}</span>
    <button class="hb${S.term.open ? " on" : ""}" data-act="term" title="Terminal (Ctrl+\`)">${ic("square-terminal", "s12 fm")}Terminal</button>${panelButton()}
    ${live() ? `<button class="hb" data-act="stop">${ic("square", "s12 fm")}Stop</button>` : ""}</div>
    <div class="tabs">${tabs.map(([k, icon, label, n]) => `<button class="${S.tab === k ? "on" : ""}" data-tab="${k}">${ic(icon, "s12")}${label}${n ? `<span class="n">${n}</span>` : ""}</button>`).join("")}</div>`;
}

// ---------- home ----------
function home() {
  const f = S.form;
  const chip = (key, icon, label) => `<button class="chipbtn" data-menu="${key}">${ic(icon, "s13")}${esc(label)}${ic("chevron-down", "s11 fx")}</button>`;
  const recent = S.labs.filter((l) => ["review", "done"].includes(l.bucket)).slice(0, 3);
  return `<div class="home"><h1>What should the lab build?</h1>
    <div class="cbox" style="position:relative"><textarea id="goal" placeholder="A market, a problem, or an idea. For example: find and build a SaaS for independent dental clinics">${esc(f.goal)}</textarea>
      <div class="cbar">
        ${chip("model", "sparkles", modelName(f.model, f.model !== "dry"))}${chip("world", "globe", WORLD[f.world])}${chip("target", "target", TARGET[f.target])}
        ${chip("independence", "shield-check", INDEP[f.independence])}
        ${f.target === "mvp" ? chip("compute", "server", `Runs on: ${(S.compute.choices.find((c) => c.id === f.compute) || { label: "This computer" }).label}`) : ""}
        ${f.model === "dry" ? `<span class="chipbtn" style="cursor:default">${ic("wallet", "s13")}Free</span>` : chip("budget", "wallet", `${money(f.spend_cap)} cap`)}
        <button class="send" data-act="create" title="Start lab" ${S.busy ? "disabled" : ""}>${ic("arrow-up", "s16")}</button></div>${menu()}</div>
    ${S.err ? `<div class="err">${esc(S.err)}</div>` : ""}
    <div class="starts">${[["rocket", "Find a startup to build", { target: "mvp", world: "founder" }, "Find a startup worth building in "],
      ["badge-check", "Validate my idea", { target: "validate", world: "founder" }, "Validate this idea: "],
      ["layers", "Map a market", { target: "research", world: "founder" }, "Map the market for "],
      ["dices", "Run a simulated market", { world: "sim", target: "mvp" }, "Find the best bet in a simulated market for "],
      ["history", "Replay from 1990", { world: "history", target: "validate" }, "Replay the frontier from 1990: "]].map(([icn, t, set, text], i) =>
      `<button data-start="${i}" data-set='${JSON.stringify(set)}' data-text="${esc(text)}">${ic(icn, "s13")}${t}</button>`).join("")}</div>
    <div class="sources">${ic("link", "s12")}Research reads the live web in a founder lab, an offline corpus in a dry run${ic("lock", "s12")}Every quote is checked against a saved copy</div>
    ${recent.length ? `<div class="recent"><div class="lbl" style="padding:0 0 8px">Recent results</div><div class="grid3">
      ${recent.map((l) => `<div class="card" data-lab="${l.id}"><div style="font-size:13px;font-weight:500">${esc(l.title || l.goal)}</div><div style="margin-top:6px"><span class="badge ${l.best >= 75 && l.provider !== "mock" ? "ok" : ""}">${l.provider === "mock" ? `Dry run · ${sc(l.best)}, not a real score` : `Best bet ${sc(l.best)} · ${WORLD[l.world]}`}</span></div></div>`).join("")}</div></div>` : ""}</div>`;
}

function menu() {
  if (!S.menu || S.menu.startsWith("role:")) return "";
  const opts = {
    model: [["dry", "Dry run", "Offline model, free; shows the whole loop"],
      ...readyModels().map(([ref, p]) => [ref, modelName(ref), `${p.label}${p.free ? " · free" : ""}`]),
      ["@providers", "Connect a model provider", "Add your API key for Anthropic, OpenAI, Gemini, OpenRouter, or a local model"]],
    world: Object.keys(WORLD).map((k) => [k, WORLD[k], WORLD_HELP[k]]),
    target: Object.keys(TARGET).map((k) => [k, TARGET[k], TARGET_HELP[k]]),
    independence: Object.keys(INDEP).map((k) => [k, INDEP[k], INDEP_HELP[k]]),
    compute: [...S.compute.choices.map((c) => [c.id, `Run the product on: ${c.label}`, c.detail]),
      ["@compute", "Use your own machine or GPU", "Add an SSH address or your own run command on the Providers screen"]],
    budget: [2, 5, 10, 25].map((v) => [v, `${money(v)} cap`, "The lab asks you before it spends more"]),
  }[S.menu] || [];
  const key = S.menu === "budget" ? "spend_cap" : S.menu;
  return `<div class="menu" style="left:${S.menuAt ? S.menuAt[0] : 40}px;top:${S.menuAt ? S.menuAt[1] : 118}px">${opts.map(([k, n, d, off]) =>
    `<button class="${String(S.form[key]) === String(k) ? "on" : ""}" data-pick="${k}" ${off ? "disabled" : ""}><span>${esc(n)}<small>${esc(d)}</small></span></button>`).join("")}</div>`;
}

// ---------- lab views ----------
const lastDecision = () => { const c = [...D().cycles].reverse().find((x) => x.decision); return c ? c.decision : null; };
const RESULT = { proven: ["check", "Proven"], unproven: ["circle-dashed", "Unproven"], failed: ["x", "Failed"] };

// the lab as an instrument: its answer first, the proof beside it, then how it got there
function overview() {
  const d = D(), l = d.lab, approval = d.approvals.find((a) => a.status === "pending");
  return `<div class="ov">
    ${approval ? approvalCard(approval) : ""}
    <header class="ov-head"><div class="eyebrow">${esc(WORLD[l.world])} · ${esc(TARGET[l.target])}${isDry() ? " · dry run, offline model" : ""}</div>
      <h1>${esc(l.title || l.goal)}</h1>${l.title && l.title !== l.goal ? `<p>${esc(l.goal)}</p>` : ""}</header>
    <div class="ov-row"><section class="panel answer span8">${answerPanel()}</section><aside class="panel span4">${proofPanel()}</aside></div>
    <section class="panel">${runTrack()}</section>
    <div class="ov-row"><section class="panel span7">${betsPlot()}</section><section class="panel span5">${outlookPanel()}</section></div>
    ${gantt()}
    <section class="panel"><header><span class="eyebrow">Latest</span><span class="aside"><button class="linkbtn" data-tab="tasks">Open the task tree ${ic("arrow-right", "s11")}</button></span></header>
      ${S.latest.slice().reverse().map((e) => {
        const a = agentById(e.agent_id);
        return `<div class="tc">${a ? tile(a.department) : ic("info", "s13")}<b style="color:var(--fg);font-weight:500;white-space:nowrap">${esc(a ? a.title : "Lab")}</b><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(e.body.title || "")}${e.body.text ? `: ${esc(String(e.body.text).slice(0, 160))}` : ""}</span><span style="flex:1"></span><small class="fx">${ago(e.created)}</small></div>`;
      }).join("") || `<div class="fm">Starting.</div>`}</section></div>`;
}

function answerPanel() {
  const d = D(), l = d.lab, pick = pickBet(), dec = lastDecision();
  if (!pick) {
    return `<div class="eyebrow">The answer so far</div><h2>${live() ? "Working on it" : "No bet scored yet"}</h2>
      <p class="plain">${live() ? `The lab is in ${esc((l.stages.find((s) => s.state === "run") || {}).label || "its first step")}. The first answer appears when a bet is scored.` : "No bet finished with a score."}</p>`;
  }
  const runs = ((pick.judge || {}).runs || []).filter((x) => x != null);
  const lo = runs.length ? Math.min(...runs) : pick.score, hi = runs.length ? Math.max(...runs) : pick.score;
  const kill = (dec && (dec.kill_criteria || [])[0]) || "";
  const at = (v) => `${Math.max(0, Math.min(100, v)).toFixed(1)}%`;
  return `<div class="eyebrow">The answer so far${dec && dec.chosen_bet === pick.id ? " · the board's pick" : " · the best score"}</div>
    <h2>${esc(pick.title)}</h2>
    ${dec && dec.plain ? `<p class="plain">${esc(readable(dec.plain))}</p>` : ""}
    <div class="answer-foot">
      <div class="hero"><span class="v">${sc(pick.score)}</span><span class="u">score of ${esc(pick.label)}${runs.length > 1 ? `, judged ${runs.length} times: ${lo === hi ? `all ${sc(lo)}` : `${sc(lo)} to ${sc(hi)}`}` : ""}</span></div>
      ${isDry() ? `<div class="dryscore">${ic("flask-conical", "s12")}<span>Dry run: the offline model writes made-up arguments, so this score shows how the lab works, not what this idea is worth. Real models scored 30 to 50 on real ideas.</span></div>` : ""}
      <div class="scale" title="0 to 100: ${sc(l.kill)} and below is dropped by the contract; ${sc(l.success)} or more is the bar for success">
        <div class="bar"><i class="zone kill" style="width:${at(l.kill)}"></i><i class="zone win" style="left:${at(l.success)};right:0"></i>
          ${runs.length > 1 ? `<i class="spread" style="left:${at(lo)};width:calc(${at(hi)} - ${at(lo)})"></i>` : ""}<i class="mark" style="left:${at(pick.score)}"></i></div>
        <div class="ticks"><span style="left:0">0</span><span style="left:${at(l.kill)}">kill ${sc(l.kill)}</span><span style="left:${at(l.success)}">success ${sc(l.success)}</span><span style="left:100%">100</span></div></div>
      ${kill ? `<div class="crit">${ic("flag", "s12 fx")}<span><b>First kill criterion:</b> ${esc(readable(kill))}</span></div>` : ""}
    </div>`;
}

function proofPanel() {
  const d = D(), l = d.lab, p = d.proof || { counts: {}, claims: [] }, r = d.record || {};
  const counts = p.counts || {}, total = (counts.proven || 0) + (counts.unproven || 0) + (counts.failed || 0);
  const verified = d.claims.filter((c) => c.status === "verified").length;
  const pct = (v) => (l.spend_cap ? Math.min(100, (v / l.spend_cap) * 100) : 0);
  return `<div class="eyebrow">Proof</div>
    <div class="pstrip" aria-label="${total} claims checked by code">${p.claims.length ? p.claims.map((c) =>
      `<i class="${c.result}" title="${esc(RESULT[c.result][1])} · ${esc(c.where)} · ${esc(c.by || "")}: ${esc(c.claim.type)} ${esc(JSON.stringify(c.claim.args))}. ${esc(c.why)}"></i>`).join("")
      : `<span class="fx" style="font-size:12.5px">No claims yet: each one a role makes is checked against the record.</span>`}</div>
    ${total ? `<div class="pcount">${["proven", "unproven", "failed"].map((k) => `<span class="${k}">${ic(RESULT[k][0], "s12")}<b>${counts[k] || 0}</b> ${RESULT[k][1].toLowerCase()}</span>`).join("")}</div>` : ""}
    <dl class="facts">
      <dt>Evidence</dt><dd><b>${verified}</b> quotes and numbers checked against <b>${d.sources.length}</b> saved sources</dd>
      <dt>Record</dt><dd>${r.entries ? `<b>${r.entries}</b> entries, ${r.intact ? `${ic("lock", "s11 okc")} intact` : `${ic("triangle-alert", "s11 badc")} <span class="badc">changed since written</span>`} <span class="mono-hash">${esc(r.head || "")}</span>${r.resumes ? `<br><span class="fx">Resumed ${plural(r.resumes, "time")} after a restart</span>` : ""}` : `<span class="fx">Nothing recorded yet</span>`}</dd>
      <dt>Spend</dt><dd>${isDry() ? "No model spend in a dry run" : `<b>${money(l.spent)}</b> of ${money(l.spend_cap)}<div class="spendbar"><i style="width:${pct(l.spent).toFixed(1)}%"></i></div>`}</dd>
    </dl>`;
}

function runTrack() {
  const d = D(), l = d.lab, b = bets(), pick = pickBet(), dec = lastDecision();
  const tested = b.filter((t) => ["completed", "failed"].includes(t.status)).length;
  const done = d.cycles.filter((c) => c.status === "done").length;
  const build = l.build || {}, sim = (l.sim || {}).agent, ops = l.ops || {}, weeks = ops.weeks || [];
  const stage = (key) => (l.stages.find((s) => s.key === key) || {});
  const state = (s) => (s.pct === 100 ? "done" : s.state === "run" ? "run" : "next");
  const items = [
    ["Research", state(stage("research")), done ? `${done} of ${d.cycles.length}` : "–", `cycles · ${tested} of ${b.length} bets tested`],
    ["Decision", dec ? "done" : state(stage("decide")), pick ? pick.label : "–", dec ? `the board's pick${(dec.claims || []).length ? ` · ${plural(dec.claims.length, "claim")} checked` : ""}` : "after the bets"],
  ];
  if (l.target === "mvp") items.push(["Product", build.status === "done" ? "done" : build.status ? "run" : "next", build.tests ? `${build.tests.ran}` : "–", build.tests ? `tests, ${build.tests.passed ? "all passing" : "failing"}` : "built after the decision"]);
  if (sim) items.push(["Simulation", "done", `${Math.round(sim.survive.p * 100)}%`, `of ${sim.runs} simulated runs survived all 24 months`]);
  if (weeks.length) {
    const sent = (ops.pursuits || []).filter((x) => ["sent", "replied"].includes(x.status)).length, replied = (ops.pursuits || []).filter((x) => x.status === "replied").length;
    items.push(["Real weeks", l.status === "running" && l.resume && l.resume.stage === "week" ? "run" : "done", `${weeks.length}`, `${plural(weeks.length, "week")} · ${sent} sent, ${replied} replied`]);
  }
  return `<header><span class="eyebrow">How the lab got here</span><span class="aside">${dur(elapsed())}${live() ? " · running" : ""}</span></header>
    <div class="runtrack">${items.map(([name, st, big, small], i) => `<div class="stage2 ${st}">
      <div class="node"><i class="pt"></i><span>${name}</span>${i < items.length - 1 ? '<i class="rail"></i>' : ""}</div><div class="big">${esc(big)}</div><div class="small">${esc(small)}</div></div>`).join("")}</div>`;
}

// each bet's score as a dot, the spread of its judgings as a bar behind it, against the contract's kill and success lines
function betsPlot() {
  const d = D(), l = d.lab, pick = pickBet();
  const rows = bets().filter((t) => t.score != null).sort((a, b) => b.score - a.score).slice(0, 12);
  const waiting = bets().length - rows.length;
  const at = (v) => `${Math.max(0, Math.min(100, v)).toFixed(1)}%`;
  if (!rows.length) return `<header><span class="eyebrow">Bets</span></header><div class="fm">No bet scored yet.</div>`;
  return `<header><span class="eyebrow">Bets, by score</span><span class="aside">${waiting ? `${waiting} more not scored · ` : ""}<button class="linkbtn" data-tab="bets">All bets as a table ${ic("arrow-right", "s11")}</button></span></header>
    <div class="bplot"><div class="guides"><i style="left:${at(l.kill)}"></i><i style="left:${at(l.success)}"></i></div>
    ${rows.map((t) => {
      const runs = ((t.judge || {}).runs || []).filter((x) => x != null);
      const lo = runs.length ? Math.min(...runs) : t.score, hi = runs.length ? Math.max(...runs) : t.score;
      return `<button class="brow${t.id === (pick || {}).id ? " pick" : ""}" data-bet="${t.id}" title="${esc(t.label)} ${esc(t.title)}: ${sc(t.score)}${runs.length > 1 ? `, judged ${runs.length} times (${sc(lo)} to ${sc(hi)})` : ""} · ${esc(t.status.replace("_", " "))}">
        <span class="bl"><b>${esc(t.label)}</b>${esc(t.title)}</span>
        <span class="lane">${runs.length > 1 ? `<i class="sp" style="left:${at(lo)};width:calc(${at(hi)} - ${at(lo)})"></i>` : ""}<i class="dt ${t.status === "failed" ? "hollow" : ""}" style="left:${at(t.score)}"></i></span>
        <span class="bv">${sc(t.score)}</span></button>`;
    }).join("")}
    <div class="baxis"><span></span><span class="lane"><span style="left:0">0</span><span style="left:${at(l.kill)}">${sc(l.kill)}</span><span style="left:${at(l.success)}">${sc(l.success)}</span><span style="left:100%">100</span></span><span></span></div></div>`;
}

function outlookPanel() {
  const l = D().lab, r = l.sim, ops = l.ops || {}, week = (ops.weeks || []).slice(-1)[0];
  if (!r && !week) {
    return `<header><span class="eyebrow">What has to be true</span></header><p class="plain fm">After the decision, the lab can run the pick through 24 simulated months, then a week at a time for real. Both appear here.</p>
      <div class="fx" style="font-size:12.5px;margin-top:10px">Start them from the Results tab.</div>`;
  }
  const a = r && r.agent;
  return `<header><span class="eyebrow">What has to be true</span><span class="aside"><button class="linkbtn" data-tab="results">Results ${ic("arrow-right", "s11")}</button></span></header>
    ${a ? `<div class="stats">${[["Survived all 24 months", a.survive.p, a.survive.se], ["Reached $" + (r.target_mrr || 0).toLocaleString() + " a month", a.reach_target.p, a.reach_target.se], ["Score", a.score.p, a.score.se]].map(([k, v, se]) =>
      `<div><span class="k">${esc(k)}</span><span class="v">${Math.round(v * 100)}%</span><span class="se">± ${Math.round((se || 0) * 100)}</span></div>`).join("")}</div>
      <div class="fx" style="font-size:12px;margin-top:8px">The CEO's team over ${a.runs} simulated runs of 24 months; ${r.grade == null ? "no search team beat doing little, so there is no grade" : `it closes ${Math.round(r.grade * 100)}% of the gap between doing little and the best team found`}.</div>` : ""}
    ${week ? `<div class="wk"><div class="eyebrow" style="margin-top:${a ? 16 : 0}px">Week ${week.n}, for real</div><p class="plain">${esc(readable((week.meeting || {}).why || ""))}</p>
      <ul>${(week.done || []).slice(0, 4).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}`;
}

function gantt() {
  const d = D();
  if (!d.activity.length) return "";
  const t0 = d.lab.created, t1 = Math.max(...d.activity.map((a) => a.end), live() ? Date.now() / 1000 : d.lab.updated);
  const span = Math.max(1, t1 - t0);
  const lanes = new Map();
  const laneOf = (a) => (a.role === "idea" ? ["Idea agents", "Ideas"] : ["Executive", "Governance", "Judges"].includes(a.department) ? [a.title, a.department] : [a.department, a.department]);
  for (const act of d.activity) {
    const a = agentById(act.agent_id); if (!a) continue;
    const [name, dept] = laneOf(a);
    const lane = lanes.get(name) || { dept, agents: new Set(), spans: [] };
    lane.agents.add(a.id); lane.spans.push([(act.start - t0) / span * 100, Math.max(0.4, (act.end - act.start) / span * 100)]);
    lanes.set(name, lane);
  }
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => `<span>${dur(f * span)}</span>`).join("");
  return `<section class="panel"><header><span class="eyebrow">Who worked when</span><span class="aside">${dur(span)} · ${d.agents.length} agents · each bar is one model call</span></header>
    <div class="gantt">${[...lanes].map(([name, lane]) => `<span class="who">${tile(lane.dept)}${esc(name)}${lane.agents.size > 1 ? ` ×${lane.agents.size}` : ""}</span><span class="lane">${lane.spans.map(([a, w]) =>
      `<i style="left:${a.toFixed(2)}%;width:${w.toFixed(2)}%;background:${DEPT[lane.dept][1]}"></i>`).join("")}</span>`).join("")}
      <span></span><span class="axis">${ticks}</span></div></section>`;
}

// the task tree: the CEO's split of the work into steps, bets and agents, live
function tasks() {
  const d = D(), l = d.lab;
  const ceo = agentByRole("ceo");
  const out = [node({ state: l.contract ? "done" : live() ? "run" : "next", who: ceo, title: "Set the startup contract",
    sub: l.contract ? `Customer: ${l.contract.Customer}` : "Customer and constraints from the CEO; metric and evaluator fixed in code", right: l.contract ? "frozen" : "", key: "contract",
    detail: l.contract ? `<dl class="kv">${Object.entries(l.contract).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "" })];
  for (const c of d.cycles) out.push(cycleNode(c));
  if (l.target === "mvp") out.push(buildNode());
  const report = S.files.some((f) => f.path === "reports/final-report.md");
  out.push(node({ state: report ? "done" : "next", who: ceo, title: "Write the final report", sub: report ? "reports/final-report.md" : "After the last step", right: report ? `<button class="chipbtn" data-peek="reports/final-report.md">${ic("file-text", "s12")}Open</button>` : "" }));
  return `<div class="card"><h3>${ic("list-tree", "s13")}Task tree<span class="aside">The CEO splits the work; each bet gets its own idea agent. Click a row for its work and evidence.</span></h3>
    ${d.approvals.filter((a) => a.status === "pending").map(approvalCard).join("")}<div class="ttree">${out.join("")}</div></div>`;
}

function stepState(c, step) {
  const at = STEPS.indexOf(c.step || ""), i = STEPS.indexOf(step);
  if (c.status === "done" || at > i) return "done";
  return at === i && live() ? "run" : "next";
}

function cycleNode(c) {
  const d = D(), l = d.lab;
  const st = c.status === "done" ? "done" : c.status === "running" && live() ? "run" : "next";
  const cb = bets().filter((t) => t.cycle === c.k);
  const kids = [];
  kids.push(node({ state: stepState(c, "briefing"), who: agentByRole("record"), title: "World briefing", key: `brief${c.k}`,
    sub: c.briefing ? `${c.briefing.slice(0, 140)}…` : "The Record reads the world and quotes it exactly", detail: c.briefing ? `<div class="out">${esc(c.briefing)}</div>` : "" }));
  if (c.k === 1) { const b0 = cb.find((t) => t.kind === "baseline"); kids.push(b0 ? betNode(b0) : node({ state: stepState(c, "baseline"), who: agentByRole("ceo"), title: "Baseline", sub: "The one-prompt idea every bet must beat" })); }
  const members = d.agents.filter((a) => ["Frontier Research", "Product & Engineering", "Market & Capital"].includes(a.department));
  const proposals = d.tasks.filter((t) => t.cycle === c.k && t.kind === "proposal");
  kids.push(node({ state: stepState(c, "memos"), icon: "users", title: "Department memos", key: `memos${c.k}`,
    sub: `${members.length} department agents in parallel · ${proposals.length} bets proposed · the CEO shortlists up to 5`,
    kids: members.map((a) => { const p = proposals.find((t) => t.proposer === a.title);
      return node({ state: p ? "done" : stepState(c, "memos") === "run" ? (a.state === "running" ? "run" : "next") : stepState(c, "memos"), who: a, title: a.title,
        sub: p ? `Proposed: ${p.title}` : "Writing a memo", right: p ? (p.label ? `<span class="badge run">${p.label} · shortlisted</span>` : `<span class="badge">not shortlisted</span>`) : "" }); }) }));
  const tested = cb.filter((t) => t.kind !== "baseline");
  const best = Math.max(...cb.map((t) => (t.score == null ? -1 : t.score)));
  kids.push(node({ state: stepState(c, "testing"), icon: "git-fork", title: "Bet frontier", key: `front${c.k}`, open: true,
    sub: `Up to 5 idea agents at once · waits on any · re-checks big jumps · tops up with refinements and leaps · ${tested.filter((t) => ["completed", "failed"].includes(t.status)).length} of ${tested.length} finished`,
    right: best >= 0 ? `best ${sc(best)}` : "", kids: tested.map(betNode) }));
  if (l.target !== "research") {
    const attacks = (c.critique && c.critique.attacks) || [];
    kids.push(node({ state: stepState(c, "red_team"), who: agentByRole("red_team"), title: "Red Team critique", key: `red${c.k}`, sub: attacks.length ? `${attacks.length} bets attacked with kill criteria` : "Tries to kill every bet",
      detail: attacks.length ? attacks.map((a) => `<div class="ev"><b style="font-weight:500">${esc(labelOf(a.task_id))}</b> ${esc(a.risk)}<div class="how">${ic("skull", "s12")}Kill if: ${esc(a.kill_criteria)}</div></div>`).join("") : "" }));
    const dec = c.decision;
    kids.push(node({ state: stepState(c, "board"), icon: "scale", title: "Board decision", key: `board${c.k}`,
      sub: dec ? `${dec.company}: ${dec.thesis}` : "CTO, Chief Scientist and Chief Strategy Officer take positions; the CEO decides",
      right: dec && dec.chosen_bet ? `<span class="badge ok">chose ${esc(labelOf(dec.chosen_bet))}</span>` : "",
      detail: dec ? `${cruxList(dec.cruxes)}<dl class="kv"><dt>Wedge</dt><dd>${esc(dec.wedge)}</dd><dt>First customer</dt><dd>${esc(dec.first_customer)}</dd><dt>Plan</dt><dd>${esc(dec.plan)}</dd><dt>Dissent</dt><dd>${(dec.dissent || []).map((x) => `<div>${esc(x.who)}: ${esc(x.why)}</div>`).join("")}</dd></dl>` : "" }));
    kids.push(node({ state: stepState(c, "judge"), who: agentByRole(c.mode === "training" ? "record" : "auditor"), title: c.mode === "training" ? "Reveal and score" : "Audit", key: `judge${c.k}`,
      sub: c.scores ? (c.scores.lessons || []).join(" · ") : "Scores the call; lessons go to the Playbook", right: c.scores && c.scores.total != null ? `score ${c.scores.total}` : "" }));
  }
  return node({ state: st, icon: "repeat", title: c.label.startsWith("Cycle") ? c.label : `Cycle ${c.k}: ${c.label}`, sub: c.status === "running" ? `Now: ${(c.step || "").replace("_", " ")}` : c.status === "done" ? "Done" : "Planned", kids, open: true, key: `cyc${c.k}` });
}

function buildNode() {
  const b = D().lab.build || {};
  const spec = S.files.some((f) => f.path === "specs/product-spec.md");
  const t = b.tests;
  return node({ state: b.status === "done" ? "done" : b.status === "running" ? "run" : "next", icon: "code-xml", title: "Build the product", key: "build", open: true,
    sub: b.status === "done" ? `${(b.files || []).length} files under code/${b.session ? ", built in a working session" : ""}` : ["skipped", "failed"].includes(b.status) ? b.reason : "After the last cycle, from the bet the board chose",
    kids: [node({ state: spec ? "done" : b.status === "running" ? "run" : "next", who: agentByRole("product"), title: "Product spec", sub: "specs/product-spec.md", right: spec ? `<button class="chipbtn" data-peek="specs/product-spec.md">${ic("file-text", "s12")}Open</button>` : "" }),
      node({ state: (b.files || []).length ? "done" : spec ? "run" : "next", who: agentByRole("vp_eng"), title: "Write the code", sub: (b.files || []).join(", ") || "Python standard library, with tests", right: (b.files || []).length ? `<button class="chipbtn" data-tab="code">${ic("code-xml", "s12")}Open</button>` : "" }),
      node({ state: t ? (t.passed ? "done" : "fail") : "next", icon: "flask-conical", title: "Run the tests", sub: t ? `Ran ${t.ran} tests: ${t.passed ? "all passed" : "failures"}` : "Asks you first when a model wrote the code", detail: t ? `<pre class="srcbox mono" style="font-size:11.5px">${esc(t.output)}</pre>` : "", key: "tests" })] });
}

function betNode(t) {
  const d = D();
  const agent = agentById(t.agent_id);
  const tools = d.tools[t.agent_id] || {};
  const claims = claimsOf(t);
  const state = { completed: "done", failed: "fail", cancelled: "skip", in_progress: "run" }[t.status] || "next";
  const kind = t.kind === "baseline" ? "Baseline: the one-prompt idea every bet must beat" : t.kind === "refinement" ? `Refines ${labelOf(t.parent)}`
    : t.kind === "leap" ? "Creative leap" : `Proposed by ${t.proposer}`;
  const toolText = Object.entries(tools).map(([k, n]) => `${k.replace("record_metric", "metric").replace("add_finding", "finding")} ${n}`).join(" · ");
  const bar = t.score != null ? `<span class="minibar"><i style="width:${Math.min(100, t.score)}%;background:${scoreColor(t.score)}"></i></span><b class="mono" style="color:var(--fg);font-weight:500">${sc(t.score)}</b>` : "";
  const check = t.check_note ? `<span title="${esc(t.check_note)}">${ic(t.check_note.startsWith("Holds") ? "shield-check" : "shield-alert", `s13 ${t.check_note.startsWith("Holds") ? "okc" : "wnc"}`)}</span>` : "";
  return node({ state, who: agent || { department: "Ideas" }, title: `${t.label} ${t.title}`, key: t.id, betId: t.id,
    sub: `${kind}${agent ? " · idea agent" : ""}${toolText ? ` · ${toolText}` : ""}`,
    right: `${check}${claims.length ? `<span class="badge">${plural(claims.length, "claim")}</span>` : ""}<span class="badge ${STATUS_BADGE[t.status]}">${t.status.replace("_", " ")}</span>${bar}`,
    detail: S.open.has(t.id) ? betDetail(t, agent, claims) : "" });
}

function betDetail(t, agent, claims) {
  const steps = (S.tl[t.agent_id] || []).filter((e) => ["tool_call", "tool_result", "output", "error"].includes(e.kind));
  return `<div class="grid2" style="gap:14px"><div style="display:grid;gap:8px;align-content:start">
      <div><h4>Objective</h4>${esc(t.objective)}</div>${t.test_plan ? `<div><h4>Test plan</h4>${esc(t.test_plan)}</div>` : ""}
      <div><h4>Score, computed in code</h4>${esc(scoreHow(t, claims))}</div>${caseFor(t)}
      ${t.check_note ? `<div><h4>Red Team check</h4>${esc(t.check_note)}</div>` : ""}${t.summary ? `<div><h4>Agent's summary</h4>${esc(t.summary)}</div>` : ""}
      <div><h4>Evidence (${claims.length})</h4>${claims.map(evidenceRow).join("") || `<span class="fx">No claims yet.</span>`}</div></div>
    <div style="min-width:0"><h4>${agent ? `Idea agent · ${modelName(agent.model, true)} · ${agent.turns} turns` : "Idea agent"}</h4>
      <div style="display:grid;grid-template-columns:minmax(0,1fr);gap:4px;margin-top:6px">${steps.map(entry).join("") || `<span class="fx">Not started.</span>`}</div></div></div>`;
}

function scoreHow(t, claims) {
  if (t.score == null) return "Not scored yet.";
  const base = bets().find((b) => b.kind === "baseline");
  const vs = base && base.id !== t.id && base.score != null ? ` That is ${t.score >= base.score ? "+" : ""}${sc(t.score - base.score)} against the baseline (${base.label}).` : "";
  if (D().lab.world === "sim") return `The pilot this bet stands behind scored ${sc(t.score)} in the simulated market; the market computes it, the agent cannot type it.${vs}`;
  const j = t.judge || {};
  if (j.arguments) return `Argued both ways from verified evidence only: the case for scores ${sc(j.for)} of 7 and the case against ${sc(j.against)} of 7 (each the mean of its best three arguments), so 50 + (${sc(j.for)} − ${sc(j.against)}) × 50/6 = ${sc(t.score)}.${vs} Evidence gathered, for reference: ${sc(j.evidence)} of 100. This judge is not yet checked against known outcomes.`;
  return j.note ? `${sc(t.score)}: ${j.note}.` : `Score ${sc(t.score)}.`;
}

function caseFor(t) {
  const args = (t.judge && t.judge.arguments) || [];
  if (!args.length) return "";
  return `<div><h4>The case for and against</h4>${args.map((a) => `<div class="ev ${a.side === "for" ? "finding" : "quote"}" style="border-color:${a.side === "for" ? "var(--ok)" : "var(--bad)"}">
    <span class="badge ${a.side === "for" ? "ok" : "bad"}">${a.side}</span> <span class="mono fx" title="support, directness, independence">${sc(a.quality)} of 7</span>
    <div style="margin-top:3px">${esc(a.text)}</div><div class="how">${ic("link", "s12")}${a.claim_ids.length ? `cites ${a.claim_ids.map(short).join(", ")}` : a.side === "for" ? "cites no verified claim, so it counts as the weakest" : "names missing evidence"} · support ${a.marks[0]}, directness ${a.marks[1]}, independence ${a.marks[2]}</div></div>`).join("")}</div>`;
}

function evidenceRow(c) {
  const [icon, text] = how(c);
  return `<div class="ev ${c.type}"><span class="badge ${{ quote: "mg", data: "run", derived: "run", computed: "run", metric: "wn", finding: "ok" }[c.type]}">${c.type}</span> <span class="fx mono" style="font-size:11px">${short(c.id)}</span>
    ${c.status !== "verified" ? `<span class="badge wn">${c.status}</span>` : ""}${c.note ? `<span class="badge wn">${ic("triangle-alert", "s10")}unchecked numbers</span>` : ""}<div style="margin-top:3px">${esc(c.content)}</div><div class="how">${ic(icon, "s12 okc")}${esc(text)}</div>
    ${c.note ? `<div class="how wnc">${ic("triangle-alert", "s12")}This finding ${esc(c.note)}.</div>` : ""}</div>`;
}

function how(c) {
  const b = (c.basis || [])[0] || {};
  if (c.type === "quote") { const src = D().sources.find((s) => s.id === b.source_id); return ["file-check", `Found once, word for word, in the saved copy of ${src ? src.title || src.url : b.url}`]; }
  if (c.type === "data") return ["database", `Computed by code from the saved copy of the dataset (fingerprint ${String(b.sha256 || "").slice(0, 12)}); the Red Team computes it again`];
  if (c.type === "computed") return ["calculator", `Computed by a script (fingerprint ${String(b.script_sha256 || "").slice(0, 12)}) run in a container on ${b.downloads || 0} saved downloads; run again on them whenever a judge reads it`];
  if (c.type === "derived") return ["calculator", `Worked out by code from ${(b.claim_ids || []).map(short).join(" and ")}; worked out again whenever a judge reads it`];
  if (c.type === "metric" && b.market_test) return ["calculator", `Computed by the simulated market: revenue $${Math.round(b.revenue || 0).toLocaleString()} a year`];
  if (c.type === "metric") return ["calculator", `Read by code from claim ${short(b.claim_id)}`];
  return ["link", `Ties together ${c.basis.length} claims: ${c.basis.map((x) => short(x.claim_id)).join(", ")}`];
}

function node({ state, who, icon, title, sub, right = "", kids, detail = "", key, open, betId }) {
  const stIcon = { done: ic("check", "s13 okc"), run: `<i class="ring running"></i>`, fail: ic("x", "s13 badc"), skip: ic("minus", "s13 fx"), next: ic("circle", "s12 fx") }[state] || ic("circle", "s12 fx");
  const expandable = !!(detail || betId);
  const isOpen = key && (S.open.has(key) || (open && !S.open.has(`closed:${key}`)));
  const lead = who ? tile(who.department) : icon ? ic(icon, "s13 fm") : "";
  return `<div><div class="tn${expandable || kids ? " click" : ""}" ${key ? `data-node="${esc(key)}"` : ""}>${stIcon}<div style="min-width:0"><div class="tt2">${lead}<b>${esc(title)}</b>${who && who.title && who.title !== title && who.role !== "idea" ? `<span class="fx" style="white-space:nowrap">${esc(who.title)}</span>` : ""}</div>${sub ? `<div class="sub">${esc(sub)}</div>` : ""}</div><div class="rt">${right}</div></div>
    ${expandable && S.open.has(key) ? `<div class="detail">${detail || `<span class="fx">Loading…</span>`}</div>` : ""}${kids && isOpen ? `<div class="kids">${kids.join("")}</div>` : ""}</div>`;
}

function approvalCard(a) {
  const who = agentById(a.agent_id);
  return `<div class="approval"><b>${esc(a.question)}</b><div class="fm" style="font-size:12.5px;margin-top:4px">Asked by the ${esc(who ? who.title : "lab")}. The lab waits until you answer.</div>
    <div class="acts">${a.options.map((o, i) => `<button class="${i === 0 ? "go" : ""}" data-answer="${esc(a.id)}" data-option="${esc(o)}">${esc(o)}</button>`).join("")}</div></div>`;
}

function agentsView() {
  const d = D(), sel = agentSel();
  const list = GROUPS.map((g) => { const rows = d.agents.filter((a) => a.department === g); return rows.length ? `<div class="lbl" style="padding:8px 8px 4px">${g}${g === "Ideas" ? ` · ${rows.length}` : ""}</div>${rows.map((a) =>
    `<div class="arow${sel && sel.id === a.id ? " sel" : ""}" data-agent="${a.id}">${tile(a.department)}<span class="nm">${esc(a.title)}</span><i class="ring ${a.state}"></i></div>`).join("")}` : ""; }).join("");
  const items = [...(S.tl[sel.id] || []), ...(sel.role === "ceo" ? S.tl.lab || [] : [])].sort((x, y) => x.seq - y.seq);
  const pending = d.approvals.filter((a) => a.status === "pending");
  return `<div class="split"><div class="alist">${list}</div><div class="chat"><div class="tx">
    <div class="tc">${tile(sel.department)}<b style="color:var(--fg);font-weight:500">${esc(sel.title)}</b><span class="fx">${esc(sel.job)}</span></div>
    ${items.map(entry).join("") || `<div class="fm">No activity yet.</div>`}
    ${sel.state === "running" ? `<div class="tc shim">${ic("loader-circle", "runc")}<span class="lab">Working</span></div>` : ""}
    ${pending.map(approvalCard).join("")}</div>
    <div class="cp"><div class="pills"><span class="pill2">Bets ${bets().filter((t) => ["completed", "failed"].includes(t.status)).length} of ${bets().length}</span><span class="pill2">${ic("circle-dot", "s12 runc")}${running().length} agents running</span><span class="pill2">${ic("file-check", "s12")}${d.claims.length} claims</span><span class="pill2">${isDry() ? "Dry run" : money(d.lab.spent)}</span></div>
      <div class="cbox"><textarea id="msg" rows="1" placeholder="${sel.role === "ceo" && live() ? "Ask the CEO anything; during the run your note also steers it" : `Ask the ${esc(sel.title)} anything about this lab`}">${esc(S.draft)}</textarea><div class="cbar">
        <span class="fx" style="font-size:11.5px">To the ${esc(sel.title)} · answers from this lab's record</span><span style="flex:1"></span><button class="send" data-act="send">${ic("arrow-up", "s16")}</button></div></div></div></div></div>`;
}

// lean: labs from before entries carried `file` name it by title; drop this once no such lab is still in use
const OLD_FILES = { "Final report": () => "reports/final-report.md", "Product spec": () => "specs/product-spec.md", "Set the startup contract": () => "contract.md",
  "Operated in simulation": () => "reports/simulation.md", "Board decision": (e) => `reports/decision-cycle-${e.cycle}.md`, "World briefing": (e) => `research/briefing-cycle-${e.cycle}.md` };

// what an answer rests on, as the engine checked it against the record before the person read it
function claimChips(claims) {
  if (!claims.length) return `<div class="cchips"><span class="cchip none">${ic("circle-dashed", "s10")}No claims: this answer is the agent's word only</span></div>`;
  return `<div class="cchips">${claims.map((c) => `<span class="cchip ${esc(c.result)}" title="${esc(labelled(c.why))}">${ic(RESULT[c.result][0], "s10")}${esc(RESULT[c.result][1])} · ${esc(c.claim.type)} ${esc(labelled(Object.values(c.claim.args || {}).join(" ")))}</span>`).join("")}</div>`;
}

// the questions the decider said would change its call, open ones first: what to find out next
function cruxList(cruxes) {
  if (!(cruxes || []).length) return "";
  const open = (c) => c.known !== true;  // the decider's own yes, set by the engine (engine.cruxes_of)
  const rows = [...cruxes].sort((a, b) => open(b) - open(a));
  return `<div class="cruxes"><div class="cx-h">What would change this call <span class="fx">· ${rows.filter(open).length} of ${rows.length} still open</span></div>
    ${rows.map((c) => `<div class="crux${open(c) ? " open" : ""}">${ic(open(c) ? "circle-help" : "circle-check", "s12")}<div>
      <div class="q">${esc(c.question)}</div>
      <div class="a">${c.side ? `<span class="side">${esc(c.side)}:</span> ` : ""}${esc(c.answer || "unknown")}${(c.cites || []).length ? ` <span class="cites">${c.cites.map((x) => esc(labelOf(x))).join(", ")}</span>` : ""}</div></div></div>`).join("")}</div>`;
}

// a chain of decisions' cruxes over time (engine.carry_cruxes): what was believed, and when it changed
function cruxLedger(ledger, over) {
  if (!(ledger || []).length) return "";
  const live = (c) => ["open", "sharpened"].includes(c.history[c.history.length - 1].status);
  return `<details style="margin-top:10px"><summary class="fm" style="font-size:12px;cursor:pointer">What would change the call, ${over} <span class="fx">· ${ledger.filter(live).length} of ${ledger.length} still open</span></summary>
    <div class="cruxes" style="margin-top:6px">${ledger.map((c) => { const last = c.history[c.history.length - 1];
      return `<div class="crux${live(c) ? " open" : ""}">${ic(live(c) ? "circle-help" : "circle-check", "s12")}<div>
        <div class="q"><span class="cites">${esc(c.id)}</span> ${esc(c.question)}</div>
        <div class="a">${stretches(c.history).map((r) => `<span class="side">${esc(r.from === r.to ? r.from : `${r.from}–${r.to}`)}: ${esc(r.status)}</span>`).join(" → ")}${last.answer && last.answer !== "unknown" ? ` · ${esc(last.answer)}` : ""}</div></div></div>`; }).join("")}</div></details>`;
}

// a crux's history as stretches of one status ("Q1–Q2: open → Q3–Q8: answered"), not one entry a decision
function stretches(history) {
  const out = [];
  for (const h of history) {
    const r = out[out.length - 1];
    if (r && r.status === h.status) r.to = h.when; else out.push({ status: h.status, from: h.when, to: h.when });
  }
  return out;
}

// a stage's Tracekit proof: what was signed, the verdict, and the bundle anyone can check offline
function proofCard(t) {
  // "flag" is Tracekit noting a tool name it doesn't know (the lab's own steps): recorded, nothing stopped
  const word = { allow: "allowed", flag: "noted", ask: "held", deny: "refused" };
  const ok = t.verdict === "verified", dec = Object.entries(t.decisions || {}).filter(([, n]) => n).map(([k, n]) => `${n} ${word[k] || k}`).join(", ");
  const issues = [t.gaps ? `${t.gaps} decided, not completed` : "", t.unsigned ? `${t.unsigned} not signed (Tracekit did not answer)` : "",
    t.verdict === "open" ? "proved only up to the last checkpoint" : ""].filter(Boolean).join(" · ");
  const name = (t.bundle || "").split("/").pop();
  return `<div class="proofcard ${ok ? "ok" : "warn"}">${ic(ok ? "shield-check" : "shield-alert", "s16")}<span>
    <b>${ok ? "Signed by Tracekit" : "Tracekit could not fully verify"} · ${esc({ research: "research", operate: "simulation", week: "the week", terminal: "terminal" }[t.name] || t.name)}</b>
    <small>${t.records} signed records${dec ? ` · ${esc(dec)}` : ""} · ${issues ? `<span class="wnc">${esc(issues)}</span>` : "nothing missing"}</small>
    <small class="mono">${esc(t.bundle || "")}${t.sha256 ? ` · sha256 ${esc(t.sha256.slice(0, 16))}` : ""} · ${esc(t.assurance || "")}</small></span>
    ${name ? `<a class="hb" href="/api/labs/${S.labId}/proof/${encodeURIComponent(name)}" download title="The bundle: check it anywhere with tracekit verify">${ic("download", "s12")}Bundle</a>` : ""}</div>`;
}

function entry(e) {
  const b = e.body || {};
  if (b.tracekit && e.kind !== "user") return proofCard(b.tracekit);
  if (e.kind === "user") return `<div class="ub">${esc(b.text)}</div>`;
  if (e.kind === "output") {
    const file = b.file || (OLD_FILES[b.title] && OLD_FILES[b.title](e));
    const text = String(b.text || ""), card = file ? fileCard(file, b.title) : "";
    const code = (b.files || []).filter(fileOf);
    // a document the lab saved is a card that opens it beside the chat, not the whole document poured into the chat
    if (card && text.startsWith("#")) return card;
    return `<div><div class="fm" style="font-size:11.5px;margin-bottom:2px">${esc(b.title)}</div>${text.startsWith("#") ? `<div class="doc" style="padding:0">${mdlite(text)}</div>` : `<div class="out">${linkFiles(esc(text))}</div>`}
      ${card ? `<div style="margin-top:6px">${card}</div>` : ""}${code.length ? `<div class="fchips">${code.map((p) => `<button class="flink chip" data-peek="${esc(p)}">${fileIcon(p)}${esc(p.slice(5))}</button>`).join("")}</div>` : ""}${Array.isArray(b.claims) ? claimChips(b.claims) : ""}</div>`;
  }
  if (e.kind === "tool_call") return `<div class="tc">${ic("wrench", "s12")}${esc(b.title)} <span class="arg">${linkFiles(esc(JSON.stringify(b.data || {})))}</span></div>`;
  if (e.kind === "tool_result") return `<div class="tc">${ic(b.ok ? "check" : "x", `s12 ${b.ok ? "okc" : "badc"}`)}<span class="arg">${linkFiles(esc(b.text))}</span></div>`;
  if (e.kind === "error") return `<div class="tc badc">${ic("triangle-alert", "s12")}${esc(b.title)}: ${linkFiles(esc(b.text))}</div>`;
  return `<div class="tc">${ic("info", "s12")}${esc(b.title)}${b.text ? ` <span class="arg">${linkFiles(esc(b.text))}</span>` : ""}</div>`;
}

function betsView() {
  const b = bets();
  if (!b.length) return `<div class="empty">No bets yet. The baseline runs first, then the departments propose.</div>`;
  const depth = {}, cols = {};
  for (const t of b) { const p = b.find((x) => x.id === t.parent); depth[t.id] = t.kind === "baseline" ? 0 : Math.min(4, p ? depth[p.id] + 1 : 1); (cols[depth[t.id]] = cols[depth[t.id]] || []).push(t); }
  const rowsMax = Math.max(...Object.values(cols).map((c) => c.length));
  const H = Math.max(120, rowsMax * 30 + 30), pos = {};
  for (const [dd, list] of Object.entries(cols)) list.forEach((t, i) => { pos[t.id] = [40 + Number(dd) * 250, (H / (list.length + 1)) * (i + 1)]; });
  const W = Math.max(...Object.keys(cols).map(Number)) * 250 + 260;
  const edges = b.filter((t) => pos[t.parent]).map((t) => { const [x1, y1] = pos[t.parent], [x2, y2] = pos[t.id]; return `<path class="edge" d="M${x1} ${y1} C ${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}"/>`; }).join("");
  const nodes = b.map((t) => { const [x, y] = pos[t.id]; return `<g class="clickable" data-bet="${t.id}"><circle cx="${x}" cy="${y}" r="${t.score != null ? 5 + t.score / 16 : 6}" fill="${scoreColor(t.score)}" fill-opacity="${t.status === "in_progress" ? 0.5 : 0.85}"/>
    <text x="${x + 13}" y="${y + 4}">${t.label} · ${esc(t.title.length > 22 ? t.title.slice(0, 21) + "…" : t.title)}${t.score != null ? ` · ${sc(t.score)}` : ""}</text></g>`; }).join("");
  const check = (t) => (t.check_note ? `<span title="${esc(t.check_note)}">${ic(t.check_note.startsWith("Holds") ? "shield-check" : "shield-alert", `s13 ${t.check_note.startsWith("Holds") ? "okc" : "wnc"}`)}</span>` : "");
  const rows = [...b].sort((x, y) => (y.score ?? -1) - (x.score ?? -1)).map((t, i) => `<tr class="clickable" data-bet="${t.id}"><td class="fx">${i + 1}</td><td><b style="font-weight:500">${t.label}</b> ${esc(t.title)}<div class="fx" style="font-size:11.5px">${esc(t.kind === "refinement" ? `Refines ${labelOf(t.parent)}` : t.kind === "leap" ? "Creative leap" : t.proposer)}</div></td>
    <td><span class="badge ${STATUS_BADGE[t.status]}">${t.status.replace("_", " ")}</span></td>
    <td style="width:130px"><span class="pbar ${t.status === "in_progress" ? "run" : ""}"><i style="width:${Math.min(100, t.score || 2)}%"></i></span></td><td class="mono">${sc(t.score)}</td><td class="fm">${claimsOf(t).length} claims</td><td>${check(t)}</td></tr>`).join("");
  return `<div class="stack"><div class="card graph"><h3>${ic("git-fork", "s13")}Bet graph<span class="aside">colour = score · refinements branch from their parent · click a bet for its work</span></h3>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Bet graph">${edges}${nodes}</svg></div>
    <div class="card"><h3>${ic("trophy", "s13")}Leaderboard<span class="aside">${D().lab.world === "sim" ? "scores computed by the market" : "each bet argued for and against from verified evidence; score computed in code"} · ${ic("shield-check", "s12")} re-checked by the Red Team</span></h3>
    <table class="t"><thead><tr><th>#</th><th>Bet</th><th>Status</th><th>Score</th><th></th><th>Evidence</th><th></th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

// a bet's internal id shown as the label people use (bet_c86c452189fd -> B10)
const labelled = (s) => String(s == null ? "" : s).replace(/bet_[a-f0-9]{12}/g, (id) => (D().tasks.find((t) => t.id === id) || {}).label || id);

// every claim a role made in a memo, decision, plan or answer, as the engine checked it, filterable by result
function claimsMadeView() {
  const rows = (D().proof || {}).claims || [], f = S.claimFilter || "all";
  const shown = rows.filter((r) => f === "all" || r.result === f).slice().reverse();
  const n = (k) => rows.filter((r) => k === "all" || r.result === k).length;
  return `<div class="cfilter">${[["all", "All"], ["proven", "Proven"], ["unproven", "Unproven"], ["failed", "Failed"]].map(([k, label]) =>
      `<button class="${f === k ? "on" : ""}" data-cfilter="${k}">${k === "all" ? "" : ic(RESULT[k][0], "s11")}${label} <span class="fx">${n(k)}</span></button>`).join("")}
    <span class="fx" style="margin-left:auto;font-size:11.5px">Checked by code against records the role could not write</span></div>
    ${shown.length ? `<div class="crows">${shown.map((r) => `<div class="crow ${esc(r.result)}">${ic(RESULT[r.result][0], "s12")}
      <span class="cw"><b>${esc(r.claim.type)}</b> ${esc(labelled(JSON.stringify(r.claim.args || {})))}<small>${esc(labelled(r.why))}</small></span>
      <span class="cby">${esc(r.by || "")}<small>${esc(r.where)}</small></span></div>`).join("")}</div>`
      : `<div class="empty">${rows.length ? "None with this result." : "No claims yet: roles make them in memos, decisions, plans and answers to you."}</div>`}`;
}

function evidenceView() {
  const d = D(), made = ((d.proof || {}).claims || []).length;
  const toggle = `<div class="evtabs"><button class="${S.evtab !== "made" ? "on" : ""}" data-evtab="evidence">${ic("file-check", "s12")}Evidence <span class="fx">${d.claims.length}</span></button>
    <button class="${S.evtab === "made" ? "on" : ""}" data-evtab="made">${ic("shield-check", "s12")}Claims roles made <span class="fx">${made}</span></button></div>`;
  if (S.evtab === "made") return toggle + claimsMadeView();
  return toggle + evidenceList();
}

function evidenceList() {
  const d = D();
  if (!d.claims.length) return `<div class="empty">No claims yet. Agents add them as they quote sources, run pilots and draw findings.</div>`;
  const sel = d.claims.find((c) => c.id === S.claim);
  const src = S.source && sel && sel.type === "quote" && S.source.id === sel.basis[0].source_id ? S.source : null;
  return `<div class="grid2" style="align-items:start"><div class="stack">${[...d.claims].reverse().slice(0, 200).map((c) => {
    const t = d.tasks.find((x) => x.id === c.task_id);
    return `<div class="card clickable" data-claim="${c.id}" style="padding:10px 12px;${S.claim === c.id ? "border-color:var(--ab)" : ""}">${evidenceRow(c)}
      <div class="fx" style="font-size:11px;margin-top:4px">${t ? `${esc(t.label || "")} ${esc(t.title)}` : "Lab briefing"} · ${esc(((a) => (a.role === "idea" ? "Idea agent" : a.title || ""))(agentById(c.agent_id) || {}))}</div></div>`;
  }).join("")}</div>
    <div class="card" style="position:sticky;top:0">${src ? `<h3>${ic("file-text", "s13")}${esc(src.title || src.url)}<span class="aside">saved copy · ${esc(src.url)}</span></h3><div class="srcbox">${markQuote(src.text, sel.content)}</div>`
      : `<h3>${ic("file-text", "s13")}Source</h3><div class="fm">Pick a quote to see it in its saved source, highlighted where code found it. Data claims say how code computed them; metrics say what they were read from; findings list the claims they tie together.</div>`}</div></div>`;
}

function markQuote(text, quote) {
  const words = quote.split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/['’‘]/g, "['’‘]").replace(/["“”]/g, '["“”]'));
  const m = words.length ? new RegExp(words.join("\\s+")).exec(text) : null;
  if (!m) return esc(text);
  return `${esc(text.slice(0, m.index))}<mark class="q" id="hit">${esc(m[0])}</mark>${esc(text.slice(m.index + m[0].length))}`;
}

function filesView() {
  const docs = docFiles();
  if (!docs.length) return `<div class="empty">No files yet. The lab writes its contract, briefings, decisions and reports here as it goes.</div>`;
  const cur = S.file && docs.includes(S.file) ? S.file : defaultFile();
  return `<div class="fsplit">${tree(docs, cur, "data-file")}
    <div class="fview"><div class="fhead">${ic("file-text", "s12")}${esc(cur)}<span style="flex:1"></span>${D().sources.length} saved sources · see Evidence${labDownload()}</div><div class="doc">${S.text[cur] != null ? mdlite(S.text[cur]) : "Loading…"}</div></div></div>`;
}

function codeView() {
  const files = codeFiles(), b = D().lab.build || {};
  if (!files.length) return `<div class="empty">${D().lab.target === "mvp" ? "No code yet. The VP Engineering builds the product after the last cycle." : "This lab's target stops before building the product."}</div>`;
  const cur = S.codefile && files.includes(S.codefile) ? S.codefile : files[0];
  const text = S.text[cur], t = b.tests;
  return `<div class="fsplit">${tree(files, cur, "data-code")}
    <div class="fview"><div class="fhead">${ic("file-code", "s12")}${esc(cur)}<span style="flex:1"></span>${labDownload()}${t ? `<span class="badge ${t.passed ? "ok" : "bad"}">${ic(t.passed ? "check" : "x", "s10")}${t.ran} tests ${t.passed ? "passing" : "failing"}</span>` : `<span class="badge">tests not run</span>`}
      ${t && t.where ? `<span class="badge">${ic("server", "s10")}${esc(t.where)}</span>` : ""}<span class="badge">Built by the ${esc(b.by || "VP Engineering")}${isDry() ? " · offline template" : ""}</span></div>
    <div class="code">${text != null ? text.split("\n").map((l, i) => `<div class="ln"><span>${i + 1}</span><span>${hl(l)}</span></div>`).join("") : "Loading…"}</div></div></div>`;
}

// downloads: one file, or the whole lab as a zip (its files, saved sources and full record). Files are the lab's
// record of what its agents did, so they are downloaded, never renamed or edited in place.
const fileUrl = (path) => `/api/labs/${S.labId}/download/${path.split("/").map(encodeURIComponent).join("/")}`;
const labDownload = () => `<a class="hb" style="margin-left:10px" href="/api/labs/${S.labId}/export" download>${ic("download", "s12")}Download lab</a>`;

// the right-click menu: what it offers depends on what was clicked (a file, a lab, a bet or an agent)
const RIGHT_CLICK = "[data-peek], [data-file], [data-code], [data-open-file], [data-lab], [data-bet], [data-agent], [data-claim]";

// The right-click menu: an inspector header saying what was clicked (with its provenance where it has one), the
// common actions, and everything else folded into submenus that open on hover. Each action names its object.
const LAB_TABS = [["overview", "layout-dashboard", "Overview"], ["tasks", "list-tree", "Tasks"], ["agents", "bot", "Agents"], ["bets", "lightbulb", "Bets"],
  ["evidence", "file-check", "Evidence"], ["files", "folder", "Files"], ["code", "code-xml", "Codebase"], ["results", "trophy", "Results"]];
const mi = {
  head: (lead, title, ...meta) => `<div class="mh"><b>${lead}<span>${esc(title)}</span></b>${meta.filter(Boolean).map((x) => `<small>${x}</small>`).join("")}</div>`,
  item: (cx, icon, label, { arg = "", hint = "", off = false } = {}) => `<button data-cx="${cx}"${arg !== "" ? ` data-arg="${esc(arg)}"` : ""}${off ? " disabled" : ""}>${ic(icon, "s13")}<span>${esc(label)}</span>${hint ? `<kbd>${esc(hint)}</kbd>` : ""}</button>`,
  link: (href, icon, label, { download = false, small = "" } = {}) => `<a href="${href}" ${download ? "download" : 'target="_blank" rel="noopener"'}>${ic(icon, "s13")}<span>${esc(label)}${small ? `<small>${esc(small)}</small>` : ""}</span></a>`,
  sub: (icon, label, inner) => (inner ? `<div class="sub"><button class="subh">${ic(icon, "s13")}<span>${esc(label)}</span>${ic("chevron-right", "s12 fx")}</button><div class="menu">${inner}</div></div>` : ""),
  sep: "<hr>",
};
const wroteBy = (f) => (f && f.wrote ? agentById(f.wrote.by) : null);

function ctxMenu() {
  const m = S.fmenu;
  if (!m) return "";
  const d = S.lab ? D() : null, { head, item, link, sub, sep } = mi;
  const copy = (pairs) => pairs.filter(([, , v]) => v != null && v !== "").map(([key, label]) => item("copy", "copy", label, { arg: key })).join("");
  const zip = (labId) => link(`/api/labs/${labId}/export`, "archive", "The whole lab (.zip)", { download: true, small: "files, saved sources and the full record" });
  const build = {
    file() {
      const f = fileOf(m.id), who = wroteBy(f), code = m.id.startsWith("code/");
      return head(fileIcon(m.id), m.id.split("/").pop(), `${esc(m.id)}${f ? ` · ${kb(f.size)}` : ""}`,
        f && f.wrote ? `Written by ${esc(who ? who.title : f.wrote.by)} · ${ago(f.wrote.at)} ago` : f ? `On disk since ${ago(f.modified)} ago` : "",
        f ? `sha256 <span class="mono">${f.sha256.slice(0, 16)}</span> · ${f.matches === true ? `<span class="okc">${ic("lock", "s10")} as the lab wrote it</span>`
          : f.matches === false ? `<span class="badc">${ic("triangle-alert", "s10")} changed since the lab wrote it</span>` : "not written by the lab"}` : "")
        + item("peek", "panel-right-open", "Open beside the chat", { arg: m.id })
        + item("open-full", code ? "code-xml" : "folder", code ? "Open in Codebase" : "Open in Files", { arg: m.id })
        + (S.peeks.includes(m.id) ? item("unpeek", "x", "Close its tab", { arg: m.id, hint: S.peek === m.id ? "Esc" : "" }) : "")
        + sep + sub("copy", "Copy", copy([["path", "Path", m.id], ["name", "File name", m.id], ["contents", "Contents", f], ["sha256", "sha256 fingerprint", f && f.sha256], ["mdlink", "Markdown link", m.id]]))
        + sub("fingerprint", "Provenance", f && f.wrote ? item("show-writer", "message-square", `Show the line that wrote it`, { arg: f.wrote.by })
          + item("ask-about", "message-circle", `Ask the ${who ? who.title : "agent"} about it`, { arg: f.wrote.by }) : "")
        + sub("download", "Download", link(fileUrl(m.id), "file-down", "This file", { download: true, small: m.id }) + zip(S.labId));
    },
    bet() {
      const b = d && d.tasks.find((x) => x.id === m.id);
      if (!b) return head(ic("lightbulb", "s13 fm"), "Bet");
      const runs = ((b.judge || {}).runs || []).filter((x) => x != null), notes = `research/notes/${b.label}.md`;
      const claims = d.claims.filter((c) => c.task_id === b.id), agent = b.agent_id && agentById(b.agent_id);
      return head(ic("lightbulb", "s13 fm"), `${b.label} ${b.title}`,
        b.score != null ? `Score <b>${sc(b.score)}</b>${runs.length > 1 ? ` · judged ${runs.length}× (${sc(Math.min(...runs))} to ${sc(Math.max(...runs))})` : ""}` : "Not scored yet",
        `${esc(b.status.replace("_", " "))} · cycle ${b.cycle} · ${plural(claims.length, "claim")}${isDry() ? " · dry-run score, not a real judgment" : ""}`)
        + item("open-bet", "list-tree", "Open in Tasks") + item("tab", "lightbulb", "Show on the Bets map", { arg: "bets" })
        + (fileOf(notes) ? item("peek", "notebook-pen", "Open its notes beside the chat", { arg: notes }) : "")
        + (agent ? item("ask-agent", "message-circle", "Ask its research agent", { arg: agent.id }) : "")
        + sep + sub("file-check", `Evidence (${claims.length})`, claims.slice(0, 10).map((c) => item("claim", c.status === "verified" ? "check" : "triangle-alert", `${short(c.id)} · ${c.content.slice(0, 48)}`, { arg: c.id })).join("")
          + (claims.length ? item("tab", "file-check", "All of it in Evidence", { arg: "evidence" }) : ""))
        + sub("copy", "Copy", copy([["title", "Title", b.title], ["label", "Label", b.label], ["id", "ID", b.id], ["summary", "Summary as Markdown", b]]));
    },
    agent() {
      const a = d && d.agents.find((x) => x.id === m.id);
      if (!a) return head(ic("bot", "s13 fm"), "Agent");
      const files = S.files.filter((f) => f.wrote && f.wrote.by === a.id);
      return head(tile(a.department), a.title, `${esc(a.department)} · ${esc(modelName(a.model, true))}`, `${esc(a.state)} · ${plural(a.turns, "turn")} · ${isDry() ? "no spend (dry run)" : money(a.spent)}`)
        + item("show-writer", "message-square", "Open its chat", { arg: a.id }) + item("ask-agent", "message-circle", `Ask the ${a.title}`, { arg: a.id })
        + sep + sub("files", `Files it wrote (${files.length})`, files.map((f) => item("peek", "file-text", f.path, { arg: f.path })).join(""))
        + sub("copy", "Copy", copy([["title", "Name", a.title], ["role", "Role", a.role], ["id", "ID", a.id], ["model", "Model", a.model]]));
    },
    claim() {
      const c = d && d.claims.find((x) => x.id === m.id);
      if (!c) return head(ic("file-check", "s13 fm"), "Claim");
      const src = c.type === "quote" && d.sources.find((s) => s.id === ((c.basis || [])[0] || {}).source_id);
      return head(ic("file-check", "s13 fm"), `${c.type} ${short(c.id)}`, esc(c.status === "verified" ? "Verified by code" : c.status), src ? esc(src.title || src.url) : "")
        + item("claim", "file-search", "Show in its saved source", { arg: c.id })
        + (src && /^https?:/.test(src.url) ? link(esc(src.url), "external-link", "Open the live page", { small: src.url }) : "")
        + sep + sub("copy", "Copy", copy([["content", c.type === "quote" ? "The quote" : "The claim", c.content], ["id", "Claim ID", c.id], ["cite", "As a citation", c.id], ["url", "Source URL", src && src.url]]));
    },
    lab() {
      const l = S.labs.find((x) => x.id === m.id) || {};
      return head(ic("flask-conical", "s13 fm"), l.title || l.goal || "Lab", `${esc(l.bucket || l.status || "")}${l.world ? ` · ${esc(WORLD[l.world] || l.world)}` : ""}`, l.created ? `Started ${ago(l.created)} ago` : "")
        + item("open-lab", "arrow-up-right", "Open") + link(`/#lab/${m.id}/overview`, "app-window", "Open in a new window")
        + sub("compass", "Go to", LAB_TABS.map(([k, icon, label]) => item("lab-tab", icon, label, { arg: k })).join(""))
        + sep + sub("copy", "Copy", copy([["link", "Link", m.id], ["id", "ID", m.id], ["goal", "Goal", l.goal]]))
        + sub("download", "Download", zip(m.id));
    },
  };
  return `<div class="menu fmenu" style="position:fixed;left:${m.x}px;top:${m.y}px">${build[m.kind]()}</div>`;
}

// what each Copy entry copies, by the kind of thing clicked
async function copyValue(m, key) {
  const d = S.lab ? D() : null;
  const bet = m.kind === "bet" && d.tasks.find((x) => x.id === m.id), agent = m.kind === "agent" && d.agents.find((x) => x.id === m.id);
  const claim = m.kind === "claim" && d.claims.find((x) => x.id === m.id), lab = m.kind === "lab" && S.labs.find((x) => x.id === m.id);
  if (m.kind === "file") {
    if (key === "contents") return (await api(`/api/labs/${S.labId}/files/${m.id.split("/").map(encodeURIComponent).join("/")}`)).text;
    return { path: m.id, name: m.id.split("/").pop(), sha256: (fileOf(m.id) || {}).sha256, mdlink: `[${m.id.split("/").pop()}](${m.id})` }[key];
  }
  if (bet) return key === "summary" ? `**${bet.label} ${bet.title}**: score ${sc(bet.score)} (${bet.status.replace("_", " ")}), evidence ${d.claims.filter((c) => c.task_id === bet.id).map((c) => `[${c.id}]`).join(" ") || "none"}` : bet[key];
  if (agent) return agent[key];
  if (claim) return key === "cite" ? `[${claim.id}]` : key === "url" ? (d.sources.find((s) => s.id === ((claim.basis || [])[0] || {}).source_id) || {}).url : claim[key];
  if (lab) return key === "link" ? `${location.origin}/#lab/${lab.id}/overview` : lab[key];
}

function toast(text) {
  S.toast = text; render();
  clearTimeout(toast.t); toast.t = setTimeout(() => { S.toast = null; render(); }, 1800);
}

async function ctxAction(cx, m, arg) {
  const askAgent = (agentId, draft) => { S.agentId = agentId; S.tab = "agents"; if (draft) S.draft = draft; go("lab"); render(); setTimeout(() => { const box = $("#msg"); if (box) box.focus(); }, 50); return refresh(); };
  const tab = (k) => { S.tab = k; go("lab"); render(); return refresh(); };
  if (cx === "copy") {
    try { await navigator.clipboard.writeText(String(await copyValue(m, arg) ?? "")); toast("Copied"); } catch (e) { toast(`Could not copy: ${e.message}`); }
    return;
  }
  if (cx === "peek") { peek(arg); render(); return refresh(); }
  if (cx === "unpeek") { unpeek(arg); render(); return refresh(); }
  if (cx === "open-full") { if (arg.startsWith("code/")) { S.codefile = arg; return tab("code"); } S.file = arg; return tab("files"); }
  if (cx === "show-writer") return askAgent(arg);
  if (cx === "ask-about") return askAgent(arg, `About ${m.id}: `);
  if (cx === "ask-agent") return askAgent(arg);
  if (cx === "open-bet") { S.open.add(m.id); return tab("tasks"); }
  if (cx === "tab") return tab(arg);
  if (cx === "claim") { S.claim = arg; S.tab = "evidence"; go("lab"); await loadSource().catch(() => {}); render(); const hit = document.getElementById("hit"); if (hit) hit.scrollIntoView({ block: "center" }); return refresh(); }
  if (cx === "open-lab") return openLab(m.id);
  if (cx === "lab-tab") return openLab(m.id, arg);
}

function tree(paths, cur, attr) {
  const rows = [], seen = new Set();
  for (const p of paths) {
    const parts = p.split("/");
    for (let i = 0; i < parts.length - 1; i++) { const dir = parts.slice(0, i + 1).join("/"); if (!seen.has(dir)) { seen.add(dir); rows.push(`<div style="padding-left:${6 + i * 14}px;cursor:default">${ic("folder-open", "s12 fm")}<span class="nm">${esc(parts[i])}</span></div>`); } }
    rows.push(`<div class="${p === cur ? "sel" : ""}" ${attr}="${esc(p)}" style="padding-left:${6 + (parts.length - 1) * 14}px">${ic(p.endsWith(".py") ? "file-code" : "file-text", "s12 fm")}<span class="nm">${esc(parts[parts.length - 1])}</span></div>`);
  }
  return `<div class="tree">${rows.join("")}</div>`;
}

// the founder's judgement of the pick: kept on the lab, measured against the judge, handed to the next lab's Playbook
function reviewCard(l) {
  const r = l.review, f = S.rform[l.id] || (S.rform[l.id] = r && !S.editReview ? {} : { believe: r ? r.believe : "", fair: r ? r.fair : "", missed: r ? r.missed : "", note: r ? r.note : "" });
  const judged = S.labs.filter((x) => x.review && x.review.believe !== "unsure" && x.review.pick && x.review.pick.score != null);
  const agree = judged.filter((x) => (x.review.pick.score >= 75) === (x.review.believe === "yes")).length;
  const stat = judged.length ? `The judge agreed with you on ${agree} of ${judged.length} reviewed labs (a pick at or above 75 counts as "the judge believes it").` : "Your first review starts the record of how often the judge agrees with you.";
  if (r && !S.editReview) {
    return `<div class="card"><h3>${ic("user-check", "s13")}Your review<span class="aside"><button class="hb" data-act="review-edit">${ic("pencil", "s12")}Change</button></span></h3>
      <dl class="kv"><dt>Believe in the pick</dt><dd>${esc(r.believe)}</dd><dt>Case against fair</dt><dd>${esc(r.fair)}</dd>${r.missed ? `<dt>Missed</dt><dd>${esc(r.missed)}</dd>` : ""}${r.note ? `<dt>Note</dt><dd>${esc(r.note)}</dd>` : ""}</dl>
      <div class="fx" style="font-size:12px;margin-top:8px">${esc(stat)} Your review starts the next lab's Playbook.</div></div>`;
  }
  const choice = (q, key) => `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span style="min-width:230px">${q}</span>${["yes", "unsure", "no"].map((a) =>
    `<button class="hb${f[key] === a ? " primary" : ""}" data-review="${key}" data-answer-value="${a}">${a}</button>`).join("")}</div>`;
  return `<div class="card" style="border-color:rgba(219,147,46,.45)"><h3>${ic("user-check", "s13")}Your judgement<span class="aside">the one thing data can't tell yet</span></h3>
    <div style="display:grid;gap:10px">${choice("Would you believe in this pick?", "believe")}${choice("Is the case against it fair?", "fair")}
      <div class="pfield"><label>Did it miss an obvious idea?</label><input id="rv-missed" data-rfield="missed" value="${esc(f.missed || "")}" placeholder="Leave empty if not"></div>
      <div class="pfield"><label>Anything else, in your words</label><input id="rv-note" data-rfield="note" value="${esc(f.note || "")}" placeholder="Optional"></div>
      <div style="display:flex;gap:8px;align-items:center"><button class="hb primary" data-act="review-save" ${f.believe && f.fair ? "" : "disabled"}>Save review</button><span class="fx" style="font-size:12px">${esc(stat)}</span></div></div></div>`;
}

// the pick's fact sheet: what was measured from quotes, what wasn't, its base rate and its open questions
function factCard(pick) {
  const f = pick.facts || {}, b = pick.base_rate || {}, gaps = (pick.judge && pick.judge.unknowns) || [];
  const num = (k, unit) => (f[k] ? `${Number(f[k].value).toLocaleString()}${unit}` : null);
  const rows = [["Buyers in the first market", num("buyers", "")], ["Share of them affected", num("affected_pct", "%")],
    ["Cost of the pain per buyer", f.pain_usd_year ? `$${Number(f.pain_usd_year.value).toLocaleString()} a year` : null],
    ["What buyers already pay", f.spend_usd_year ? `$${Number(f.spend_usd_year.value).toLocaleString()} a year` : null],
    ["The free workaround", f.workaround ? f.workaround.text : null], ["A dated trigger", f.trigger ? `${f.trigger.date}: ${f.trigger.text}` : null]];
  const comps = f.comparables || [];
  return `<div class="card"><h3>${ic("clipboard-list", "s13")}Fact sheet<span class="aside">read from checked quotes; blank means not measured</span></h3>
    <dl class="kv">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v ? esc(v) : '<span class="fx">not measured</span>'}</dd>`).join("")}
      <dt>Comparable companies</dt><dd>${comps.length ? esc(comps.map((c) => `${c.name} (${c.outcome.replace("_", " ")})`).join(", ")) : '<span class="fx">none found</span>'}</dd>
      <dt>Base rate</dt><dd>${b.p != null ? `${Math.round(b.p * 100)}% of similar startups did not shut down` : "–"} <span class="fx">${b.survivors_only ? `(the prior only: the ${b.comparables} comparables found are all still operating, and a search finds survivors)` : `(from ${b.comparables || 0} comparables and a prior of ${Math.round((b.prior || 0) * 100)}%)`}</span></dd>
      ${pick.rests_on ? `<dt>The case rests on</dt><dd>${pick.rests_on.single_source ? `${ic("triangle-alert", "s12 wnc")} ` : ""}${plural(pick.rests_on.claims.length, "claim")} from ${plural(pick.rests_on.publishers.length, "publisher")} <span class="fx">(${esc(pick.rests_on.publishers.join(", "))}${pick.rests_on.single_source ? "; if that one is wrong, the case falls" : ""}; the claims its three strongest arguments cite)</span></dd>` : ""}</dl>
    ${gaps.length ? `<div style="margin-top:10px"><div class="fm" style="font-size:12px">Open questions for a real test</div><ul style="margin:4px 0 0;padding-left:18px">${gaps.map((g) => `<li>${esc(g)}</li>`).join("")}</ul></div>` : ""}</div>`;
}

// the pick operated for 24 simulated months (autolab/sim.py): plans compared, what has to be true, never one forecast
const RATE_WORDS = { lead_rate: ["new prospects a month", (v) => Math.round(v).toLocaleString()],
  referral_rate: ["referrals per customer a month", (v) => v.toFixed(2)], win_rate: ["of deciding prospects buy", (v) => `${(v * 100).toFixed(1)}%`],
  churn_rate: ["of customers leave each month", (v) => `${(v * 100).toFixed(1)}%`], expansion_rate: ["monthly growth from staying customers", (v) => `${(v * 100).toFixed(1)}%`] };
const pct = (x) => `${Math.round(x.p * 100)}%`;
const usd = (v) => `$${Math.round(v || 0).toLocaleString()}`;
// colour follows the plan, never its rank (dataviz palette, all pairs checked on the dark surface)
const SIM_COLORS = { A: "#3987e5", best: "#199e70", B: "#d95926" };
const k$ = (v) => Math.abs(v) >= 1e6 ? `$${(v / 1e6).toFixed(1).replace(/\.0$/, "")}M` : Math.abs(v) >= 1000 ? `$${(v / 1000).toFixed(Math.abs(v) >= 10000 ? 0 : 1).replace(/\.0$/, "")}k` : `$${Math.round(v)}`;
const left = (x) => x.alive && x.alive.p === 0 ? "ran out of cash" : x.runway_p50 == null ? "not burning cash" : x.runway_p50 > 120 ? "10+ years" : `${x.runway_p50 < 10 ? x.runway_p50.toFixed(1).replace(/\.0$/, "") : Math.round(x.runway_p50)} months`;
const simEnd = (x) => x.mrr_p10_p50_p90[1];
function simPlans(r) {
  const out = [{ name: "The CEO's team", x: r.agent, color: SIM_COLORS.A }];
  if (r.best) out.push({ name: r.grade != null ? "Best team found" : "Search's best team", x: r.search[r.best], color: SIM_COLORS.best });
  return [...out, { name: "Do-little plan", x: r.scripted, color: SIM_COLORS.B }];
}

// revenue or cash a month: the shaded band holds 8 in 10 runs, the line is the middle run; hover shows each month
function simFan(r, key, title) {
  const W = 400, H = 180, L = 46, R = 8, T = 12, B = 22, plans = simPlans(r), c0 = r.setup.cash;
  const pts = (x) => [{ month: 0, mrr: [0, 0, 0], cash: [c0, c0, c0] }, ...x.bands];
  const top = Math.max(1, ...plans.flatMap((p) => p.x.bands.flatMap((b) => b[key])), key === "cash" ? c0 : 0) * 1.08;
  const X = (m) => L + (m / 24) * (W - L - R), Y = (v) => T + (1 - Math.max(0, v) / top) * (H - T - B);
  const area = (bs) => `M${bs.map((b) => `${X(b.month)},${Y(b[key][2])}`).join("L")}L${[...bs].reverse().map((b) => `${X(b.month)},${Y(b[key][0])}`).join("L")}Z`;
  const mid = (bs) => `M${bs.map((b) => `${X(b.month)},${Y(b[key][1])}`).join("L")}`;
  const marks = (r.setup.events || []).map((e, i) => `<line x1="${X(e.month)}" x2="${X(e.month)}" y1="${T}" y2="${H - B}" stroke="var(--s3)" stroke-dasharray="2 3"/>
    <circle cx="${X(e.month)}" cy="${T}" r="7" fill="var(--s3)"/><text x="${X(e.month)}" y="${T + 3.5}" text-anchor="middle" fill="var(--fg)" font-size="9.5">${i + 1}</text>`).join("");
  return `<div><div class="fm" style="font-size:12px;margin-bottom:2px">${title}</div>
    <svg viewBox="0 0 ${W} ${H}" width="100%" data-simfan="${key}" data-l="${L}" data-w="${W - L - R}" data-vw="${W}" role="img" aria-label="${title}" style="overflow:visible">
      ${[0, 0.25, 0.5, 0.75, 1].map((f) => f * top / 1.08).map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bd)"/><text x="${L - 6}" y="${Y(v) + 3.5}" text-anchor="end" fill="var(--fx)" font-size="10">${k$(v)}</text>`).join("")}
      ${key === "cash" ? `<text x="${L + 4}" y="${Y(0) - 5}" fill="var(--bad)" font-size="10">out of cash</text><line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--bad)"/>` : ""}
      ${marks}${[...plans].reverse().map((p) => `<path d="${area(pts(p.x))}" fill="${p.color}" opacity="0.2"/><path d="${mid(pts(p.x))}" fill="none" stroke="${p.color}" stroke-width="2"/>`).join("")}
      ${[0, 6, 12, 18, 24].map((m) => `<text x="${X(m)}" y="${H - 6}" text-anchor="middle" fill="var(--fx)" font-size="10">${m ? m : "month 0"}</text>`).join("")}
      <line class="cross" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--fm)" opacity="0"/>
      <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent"/></svg></div>`;
}

document.addEventListener("mousemove", (ev) => {
  const tip = document.getElementById("simtip"), svg = ev.target.closest && ev.target.closest("svg[data-simfan]");
  document.querySelectorAll("svg[data-simfan] .cross").forEach((c) => c.closest("svg") !== svg && c.setAttribute("opacity", 0));
  if (!tip) return;
  const r = D() && D().lab && D().lab.sim;
  if (!svg || ev.target.tagName !== "rect" || !r || !r.agent.bands) { tip.style.display = "none"; return; }
  const key = svg.dataset.simfan, L = +svg.dataset.l, Wd = +svg.dataset.w, box = svg.getBoundingClientRect();
  const m = Math.max(1, Math.min(24, Math.round((((ev.clientX - box.left) * +svg.dataset.vw / box.width) - L) / Wd * 24)));
  const cross = svg.querySelector(".cross");
  cross.setAttribute("x1", L + (m / 24) * Wd); cross.setAttribute("x2", L + (m / 24) * Wd); cross.setAttribute("opacity", 0.6);
  tip.innerHTML = `<b>Month ${m}</b>${simPlans(r).map((p) => { const v = p.x.bands[m - 1][key];
    return `<div><span class="sw" style="background:${p.color}"></span>${p.name}: ${usd(v[1])} <span class="fx">(${usd(v[0])} to ${usd(v[2])})</span></div>`; }).join("")}`;
  tip.style.display = "block"; tip.style.left = `${ev.clientX + 14}px`; tip.style.top = `${ev.clientY + 10}px`;
});
document.addEventListener("scroll", () => { const tip = document.getElementById("simtip"); if (tip) tip.style.display = "none"; }, true);

// what moves the result most, in dollars: one rate at the low or high end of the referee's range, the rest as judged
function simSwing(x, whose) {
  const s = x.swing, words = { lead_rate: "New prospects a month", win_rate: "Share of deciding prospects who buy",
    churn_rate: "Customers leaving each month", expansion_rate: "Staying customers paying more", referral_rate: "Referrals per customer" };
  const fmt = (k, v) => k === "lead_rate" ? Math.round(v) : `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`;
  const mid = s.likely_mrr, ends = s.rates.flatMap((t) => [t.low_end, t.high_end]);
  const W = 760, L = 290, R = 60, rowH = 26, span = Math.max(1, ...ends.map((v) => Math.abs(v - mid))) * 1.1;
  const X = (v) => L + ((v - mid + span) / (2 * span)) * (W - L - R);
  return `<div class="fm" style="font-size:12px;margin-top:14px">What moves the result most <span class="fx">(${whose})</span></div>
    <div class="fx" style="font-size:11.5px">Revenue at month 24 when one rate sits at the low or high end of the referee's range, every other rate at its likely value (${usd(mid)} a month).</div>
    <svg viewBox="0 0 ${W} ${s.rates.length * rowH + 22}" width="100%" role="img" aria-label="What moves the result most">
      <line x1="${X(mid)}" x2="${X(mid)}" y1="2" y2="${s.rates.length * rowH + 4}" stroke="var(--fm)"/>
      ${s.rates.map((t, i) => { const y = 6 + i * rowH, lo = Math.min(t.low_end, t.high_end), hi = Math.max(t.low_end, t.high_end);
        return `<text x="0" y="${y + 12}" fill="var(--fm)" font-size="11.5">${words[t.rate]} <tspan fill="var(--fx)">${fmt(t.rate, t.range[0])} to ${fmt(t.rate, t.range[1])}</tspan></text>
          <rect x="${X(lo)}" y="${y + 2}" width="${Math.max(1, X(mid) - X(lo) - 1)}" height="14" rx="3" fill="var(--bad)" opacity="0.75"/>
          <rect x="${X(mid) + 1}" y="${y + 2}" width="${Math.max(1, X(hi) - X(mid) - 1)}" height="14" rx="3" fill="var(--ok)" opacity="0.75"/>
          <text x="${X(lo) - 5}" y="${y + 13}" text-anchor="end" fill="var(--fx)" font-size="10.5">${k$(lo)}</text><text x="${X(hi) + 5}" y="${y + 13}" fill="var(--fx)" font-size="10.5">${k$(hi)}</text>`; }).join("")}
      <text x="${X(mid)}" y="${s.rates.length * rowH + 18}" text-anchor="middle" fill="var(--fx)" font-size="10.5">likely: ${k$(mid)}</text></svg>`;
}

function simFunnel(x) {
  const f = x.swing.funnel, steps = [["New prospects", f.leads], ["Reached a decision", f.decided], ["Bought", f.new], ["Still customers at month 24", f.new - f.churned]];
  const W = 760, L = 200, rowH = 24, say = f.decided > 0 ? Math.round((1 - f.new / f.decided) * 100) : null;
  return `<div class="fm" style="font-size:12px;margin-top:14px">Where the customers are lost</div>
    <div class="fx" style="font-size:11.5px">Over 24 months with the likely rates${say != null ? `: ${say}% of the prospects who decide say no` : ""}.</div>
    <svg viewBox="0 0 ${W} ${steps.length * rowH + 4}" width="100%" role="img" aria-label="Where the customers are lost">${steps.map(([name, v], i) => {
      const w = Math.max(3, (v / Math.max(1, f.leads)) * (W - L - 60)), y = i * rowH + 2;
      return `<text x="0" y="${y + 13}" fill="var(--fm)" font-size="11.5">${name}</text><rect x="${L}" y="${y + 2}" width="${w}" height="14" rx="3" fill="${SIM_COLORS.A}" opacity="${1 - i * 0.12}"/>
        <text x="${L + w + 6}" y="${y + 13}" fill="var(--fg)" font-size="11">${Math.round(v).toLocaleString()}</text>`; }).join("")}</svg>`;
}

// each quarter: the idea (named on the first quarter and on a pivot), what the plan set (bold when it changed), what
// the referee expected, and where the middle run ended
function simQuarters(x, ideas) {
  const changed = (i, f) => i > 0 && x.quarters[i - 1].plan[f] !== x.quarters[i].plan[f];
  const cell = (q, i, f, fmt) => `<td${changed(i, f) ? ' style="font-weight:600;color:var(--fg)"' : ""}>${fmt(q.plan[f])}</td>`;
  const title = (id) => { const t = ideas[id] || id; return t.length > 34 ? `${t.slice(0, 33)}…` : t; };
  return `<div class="tscroll"><table class="t" style="margin-top:4px"><thead><tr><th>Quarter</th><th>Idea</th><th>Price</th><th>Marketing</th><th>Sellers</th><th>Engineers</th><th>Prospects/mo</th><th>Buy rate</th><th>Raise</th><th>Revenue/mo</th><th>Cash left</th></tr></thead><tbody>
    ${x.quarters.map((q, i) => { const end = x.bands[Math.min(23, i * 3 + 2)];
      return `<tr><td>Q${q.quarter}</td><td${q.pivot ? ' style="font-weight:600;color:var(--fg)"' : ""}>${i === 0 || q.pivot ? `${q.pivot ? "Pivot: " : ""}${esc(title(q.idea))}` : '<span class="fx">same</span>'}</td>
        ${cell(q, i, "price", usd)}${cell(q, i, "marketing", k$)}${cell(q, i, "sales_target", String)}${cell(q, i, "eng_target", String)}
        <td>${Math.round(q.ranges.lead_rate[1])}</td><td>${(q.ranges.win_rate[1] * 100).toFixed(1)}%</td>
        <td>${q.funding ? `asked ${k$(q.funding.ask)}: <span class="fx">${Math.round(q.funding.chance * 100)}% chance of</span> ${k$(q.funding.amount)}` : '<span class="fx">–</span>'}</td><td>${usd(end.mrr[1])}</td><td${end.cash[1] < 50000 ? ' class="badc"' : ""}>${usd(end.cash[1])}</td></tr>`; }).join("")}</tbody></table></div>`;
}

function simCard(l) {
  const r = l.sim, run = `<button class="hb${r ? "" : " primary"}" data-act="operate">${ic("play", "s12")}${r ? "Run again" : "Run the simulation"} (up to $3)</button>`;
  if (!r || !r.agent.bands || !r.agent.score) return isDry() || live() ? "" : `<div class="card"><h3>${ic("chart-spline", "s13")}Operate in simulation<span class="aside">a team runs the pick for 24 months</span></h3>
    <div class="fm" style="font-size:12.5px;margin-bottom:8px">${r ? "This simulation ran before the team version. Run it again: the opening stays the same." : "A team runs the pick for 24 simulated months: each quarter its departments recommend, the Red Team attacks, the CEO decides, and every role writes a lesson into a shared Playbook. It may pivot to the lab's other researched ideas, keeping its people, cash, customers and lessons. A referee model judges how buyers respond; code does the arithmetic over 300 runs per plan. Only two things count: never dying, and reaching the revenue goal."}</div>${run}</div>`;
  const a = r.agent, b = r.scripted, best = r.best && r.search[r.best], s = r.setup, plans = simPlans(r), goal = usd(r.target_mrr);
  const share = (x) => `${Math.round((simEnd(x) / r.target_mrr) * 100)}%`;
  const low = (x) => x.runway_p50 != null && x.runway_p50 <= 3;
  const cashNote = (x) => x.alive.p === 0 ? ` but <b class="badc">runs out of cash</b>` : low(x) ? ` but has only <b class="badc">${left(x)} of cash left</b>` : x.runway_p50 == null ? " and makes a profit" : ` with ${left(x)} of cash left`;
  const moved = (x) => { const p = x.quarters.filter((q) => q.pivot).map((q) => `${esc(r.ideas[q.idea] || q.idea)} in Q${q.quarter}`);
    return p.length ? ` after pivoting to ${p.join(", then ")},` : ""; };
  const verdict = (best && r.grade != null ? `The best team the search found reaches about <b>${usd(simEnd(best))} a month</b> by month 24${moved(best)} (${share(best)} of the ${goal} goal)${cashNote(best)}. `
      : best ? `None of the search's teams did better than doing little, so there is no grade this time. ` : `The search found no team to compare. `)
    + `The CEO's team reaches ${usd(simEnd(a))} a month${moved(a)}${cashNote(a)}`
    + (r.grade != null ? `, and scores <b>${Math.round(r.grade * 100)}%</b> (0% = doing little, 100% = the best team found).` : ".");
  const rows = [["Score: 0 if it dies or nearly dies, else the share of the goal reached", (x) => `<b>${Math.round(x.score.p * 100)}%</b>`],
    ["Never died (more than 3 months of cash at month 24)", (x) => pct(x.survive)], [`Succeeded (reached ${goal} a month)`, (x) => pct(x.reach_target)],
    ["Revenue a month at month 24", (x) => usd(simEnd(x))], ["Cash at month 24", (x) => usd(x.bands[23].cash[1])],
    ["Cash left at the current burn", (x) => `<span${low(x) ? ' class="badc"' : ""}>${left(x)}</span>`],
    ["Raised from investors (middle run)", (x) => x.raised_p50 ? usd(x.raised_p50) : '<span class="fx">none</span>']];
  const silent = a.quarters.filter((q) => q.meeting && q.meeting.stayed_without_a_case).map((q) => `Q${q.quarter}`);
  const focus = best && best.score.p >= a.score.p ? [best, "the best team found"] : [a, "the CEO's team"];
  const src = (k) => { const c = (s.cites || {})[k]; return c ? `<span class="tag ${c.startsWith("bench:") ? "a" : "m"}">${c.startsWith("bench:") ? "benchmark" : "measured"}</span> <span class="fx mono" style="font-size:11px">${esc(c.replace("bench:", ""))}</span>` : `<span class="tag a">assumed</span>`; };
  const inputs = [["Buyer accounts", s.accounts.toLocaleString(), "buyer_accounts"], ["Price", `${usd(s.price)} a month`, "price"],
    ["How they buy", `${s.motion === "sold" ? "sold by people" : "self-serve"}, ${s.sales_cycle_months} months to decide`, "sales_cycle_months"],
    ["Starting cash", usd(s.cash), "cash"], ["Ideas it can pivot to", Object.values(r.ideas).slice(1).join("; ") || "none researched", ""]];
  const needs = focus[0].reach_target.p < 0.5 ? ["lead_rate", "win_rate"].map((k) => {
    const n = (focus[0].needs || []).find((x) => x.rate === k), [words, f] = RATE_WORDS[k];
    return n ? `<li>${n.times.toFixed(1)}× the ${words.replace(/^of /, "")} the referee expects (${f(n.needed)} instead of ${f(n.likely)})${k === "win_rate" && n.needed > 0.5 ? ` <span class="badge wn">not realistic</span>` : ""}</li>`
      : `<li>more ${words.replace(/^of /, "").replace(/ a month$/, "")} alone can't get there: the sellers or the market run out first</li>`; }).join("") : "";
  const flagged = plans.filter((p) => p.x.quarters.some((q) => q.contradiction));
  return `<div class="card"><h3>${ic("chart-spline", "s13")}Operate in simulation: 24 months<span class="aside">${a.runs} runs per team · if these assumptions hold</span></h3>
    <div style="font-size:15px;line-height:1.5;margin-bottom:12px">${verdict}</div>
    <table class="t"><thead><tr><th></th>${plans.map((p) => `<th><span class="sw" style="background:${p.color}"></span>${p.name}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(([k, f]) => `<tr><td class="fm">${k}</td>${plans.map((p) => `<td>${f(p.x)}</td>`).join("")}</tr>`).join("")}</tbody></table>
    ${best ? `<div class="fx" style="font-size:11.5px;margin-top:6px">${plans[1].name}: ${esc((best.strategy || "no strategy given").trim().replace(/[\s.]+$/, ""))}. It did best of ${Object.keys(r.search).length} teams a search played quarter by quarter, knowing the engine's rules; better ones may exist.</div>` : ""}
    <div class="grid2" style="margin-top:14px">${simFan(r, "mrr", "Revenue a month")}${simFan(r, "cash", "Cash in the bank")}</div>
    <div class="fx" style="font-size:11.5px;margin-top:2px">Shaded: 8 in 10 runs fall inside. Line: the middle run. Hover a chart for each month.</div>
    ${(s.events || []).length ? `<ol style="margin:8px 0 0;padding-left:20px;font-size:12px" class="fm">${s.events.map((e) => `<li>Month ${e.month}: ${esc(e.text.split(". ")[0])}.</li>`).join("")}</ol>` : ""}
    ${focus[0].swing ? simSwing(focus[0], focus[1]) + simFunnel(focus[0]) : ""}
    ${needs ? `<div style="margin-top:12px;font-size:13px"><b>To reach ${goal} a month in half the runs</b> with ${focus[1]}, it would take:<ul style="margin:4px 0 0;padding-left:18px">${needs}</ul></div>` : ""}
    ${flagged.length ? `<div class="err">The referee gave a plan with more marketing and selling fewer prospects (${flagged.map((p) => p.name).join(", ")}). Read those plans with care.</div>` : ""}
    <div class="fm" style="font-size:12px;margin-top:16px">The CEO's team, quarter by quarter <span class="fx">(bold: changed that quarter)</span></div>${simQuarters(a, r.ideas)}
    ${silent.length ? `<div class="err">Kept the idea without arguing for it in ${silent.join(", ")}. In Frontier Autolab the firm reinvents by default: staying needs the numbers.</div>` : ""}
    ${playbookHtml(a.playbook, "Q", "quarter")}
    ${cruxLedger(a.cruxes, "quarter by quarter")}
    ${a.quarters.some((q) => q.meeting && Object.keys(q.meeting.memos).length) ? `<details style="margin-top:10px"><summary class="fm" style="font-size:12px;cursor:pointer">What the team said, quarter by quarter</summary>${a.quarters.filter((q) => q.meeting).map((q) => `<div style="margin-top:8px;font-size:12.5px;line-height:1.5"><b>Q${q.quarter}</b>
      ${Object.values(q.meeting.memos).map((m) => `<div><span class="fx">${esc(m.by)}:</span> ${esc(m.recommendation)}${m.applies ? ` <span class="fx">(applies ${esc(m.applies)})</span>` : ""}</div>`).join("")}
      ${Object.entries(q.meeting.attacks).map(([role, text]) => `<div><span class="badc">Red Team on the ${esc((q.meeting.memos[role] || {}).by || role)}:</span> ${esc(text)}</div>`).join("")}
      <div><span class="fx">CEO decided:</span> ${esc(q.plan.why || "")}${q.meeting.applies ? ` <span class="fx">(applies ${esc(q.meeting.applies)})</span>` : ""}</div>
      ${q.meeting.stay_case ? `<div><span class="fx">Why stay:</span> ${esc(q.meeting.stay_case)}</div>` : ""}${cruxList(q.meeting.cruxes)}</div>`).join("")}</details>` : ""}
    ${best ? `<details style="margin-top:10px"><summary class="fm" style="font-size:12px;cursor:pointer">${plans[1].name}, quarter by quarter</summary>${simQuarters(best, r.ideas)}</details>` : ""}
    <div style="margin-top:14px"><div class="fm" style="font-size:12px;margin-bottom:4px">What went in</div><dl class="kv">${inputs.map(([k, v, c]) => `<dt>${k}</dt><dd>${esc(v)} ${c ? src(c) : ""}</dd>`).join("")}</dl></div>
    <div class="fm" style="font-size:12px;margin-top:12px;line-height:1.5"><span class="okc">Method:</span> it is its team, not one idea (Frontier Autolab): each quarter the departments recommend, the Red Team attacks, the CEO decides, and every role writes a lesson into a shared Playbook; the team may pivot to the lab's other researched ideas, keeping its people, cash, customers and lessons. The Record, the historian-judge, judges how buyers and investors respond, every team side by side, and writes its own lesson; The Auditor plays the search. A pivot's product takes a quarter to build, and staying on an idea must be argued for. Code does the arithmetic and checks that cash and customers add up every month. Each run's score is computed by code: 0 if the company dies or ends with 3 months of cash or less, otherwise the share of ${goal} a month reached. The grade follows LLM-as-Environment (Choi et al., Stanford, 2026). Referee ${esc(r.models.referee)}, CEO ${esc(r.models.operator)}, search ${esc(r.models.search || "–")}.<br>A simulation shows what follows from its assumptions. It can't prove that customers will pay.</div>
    <div style="margin-top:10px">${run}</div><div id="simtip" class="simtip"></div></div>`;
}

// the team's Playbook: every role's lessons, numbered, each with who wrote it and when, revisions kept and marked
function playbookHtml(book, prefix, unit) {
  if (!(book || []).length) return "";
  return `<details open style="margin-top:12px"><summary class="fm" style="font-size:12px;cursor:pointer">The team's Playbook: ${book.length} lessons from ${new Set(book.map((x) => x.by)).size} roles, ${book.filter((x) => x.revised_by).length} revised. Every role writes one a ${unit} and every later ${unit} reads them all</summary>
    <ol style="margin:4px 0 0;padding-left:28px;font-size:12.5px">${book.map((x) => `<li value="${x.n}"><span class="fx">${prefix}${x.quarter} · ${esc(x.by)}:</span> ${x.revised_by ? `<s class="fx">${esc(x.lesson)}</s> <span class="fx">revised by #${x.revised_by}</span>` : esc(x.lesson)}${x.revises ? ` <span class="badge wn">revises #${x.revises}</span>` : ""}</li>`).join("")}</ol></details>`;
}

// running it for real, a week at a time: reality reports, the team meets and acts, the founder says yes to anything
// outward. Neutral words: Frontier Autolab runs whatever the founder points it at.
const PSTATUS = { planned: ["planned", ""], drafted: ["message written", "run"], approved: ["approved: yours to send", "wn"],
  sent: ["sent", "run"], replied: ["replied", "ok"], declined: ["declined by you", "bad"] };
function opsCard(l) {
  const o = l.ops, busy = live();
  const run = (label) => `<button class="hb${o ? "" : " primary"}" data-act="week"${busy || (o && o.stopped) ? " disabled" : ""}>${ic("play", "s12")}${label} (up to $3)</button>`;
  if (!o) return `<div class="card"><h3>${ic("rocket", "s13")}Run it for real<span class="aside">a week at a time</span></h3>
    <div class="fm" style="font-size:12.5px;margin-bottom:8px">Each week the team reads what really happened, the departments propose, the Red Team attacks, the CEO commits, and every role writes a lesson. Then the work happens: the engineers build toward what customers named, Go-To-Market writes to named customers, and you say yes or no to anything that leaves this machine.</div>${run("Run week 1")}</div>`;
  const rows = o.pursuits.map((p) => {
    const [word, tone] = PSTATUS[p.status] || [p.status, ""];
    const message = p.body ? `<details><summary class="fx" style="font-size:11.5px;cursor:pointer">The message</summary><div style="font-size:12.5px;white-space:pre-wrap;margin-top:4px">Subject: ${esc(p.subject || "")}\n\n${esc(p.body)}</div><div class="fx" style="font-size:11.5px">Contact: ${esc(p.to || "not given")}</div></details>` : "";
    const reply = ["approved", "sent"].includes(p.status) ? `<div style="display:flex;gap:6px;margin-top:6px"><input data-reply="${esc(p.id)}" value="${esc(S.replies[p.id] || "")}" placeholder="Paste what they replied" style="flex:1"><button class="chipbtn" data-act="pursuit-reply" data-pid="${esc(p.id)}">Save reply</button></div>` : "";
    return `<tr><td class="fx">${esc(p.id)}</td><td>${esc(p.who)}<div class="fx" style="font-size:11.5px">${esc(p.kind)}${p.why_them ? `: ${esc(p.why_them)}` : ""}</div>${message}
      ${p.reply ? `<div style="font-size:12.5px;margin-top:4px">They said: “${esc(p.reply)}”</div>` : ""}${p.learned ? `<div class="okc" style="font-size:12px">Learned: ${esc(p.learned)}</div>` : ""}${reply}</td>
      <td style="white-space:nowrap"><span class="badge ${tone}">${word}</span>${p.status === "approved" ? ` <button class="chipbtn" data-act="pursuit-sent" data-pid="${esc(p.id)}">Mark sent</button>` : ""}</td></tr>`; }).join("");
  const offers = o.offers.map((x) => `<li>${esc(x.product || "")} for ${esc(x.customer || "")}: ${usd(x.price)} ${x.price_basis === "one_time" ? "once" : "a month"}, ${x.motion === "self_serve" ? "self-serve" : "sold by people"}${x.retired ? " (retired)" : ""}</li>`).join("");
  const focus = Object.entries(o.plan.focus || {}).filter(([, v]) => v > 0).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(", ");
  const weeks = [...o.weeks].reverse().map((w, i) => `<details${i ? "" : " open"} style="margin-top:8px"><summary style="cursor:pointer"><b>Week ${w.n}</b> <span class="fx" style="font-size:12px">${esc((w.done || []).join("; ") || "nothing outward")}</span></summary>
    <div style="font-size:12.5px;line-height:1.5;margin-top:4px">${w.showed ? `<div><span class="fx">The Record:</span> ${esc(w.showed)}</div>` : ""}
      ${Object.values(w.meeting.memos).map((m) => `<div><span class="fx">${esc(m.by)}:</span> ${esc(m.recommendation)}</div>`).join("")}
      ${Object.entries(w.meeting.attacks).map(([r, t]) => `<div><span class="badc">Red Team on the ${esc((w.meeting.memos[r] || {}).by || r)}:</span> ${esc(t)}</div>`).join("")}
      <div><span class="fx">CEO decided:</span> ${esc(w.meeting.why)}</div>${w.meeting.stay_case ? `<div><span class="fx">Why stay:</span> ${esc(w.meeting.stay_case)}</div>` : ""}${cruxList(w.meeting.cruxes)}</div></details>`).join("");
  return `<div class="card"><h3>${ic("rocket", "s13")}Running it for real<span class="aside">week ${o.weeks.length}${o.stopped ? " · stopped by you" : ""}</span></h3>
    <div class="fm" style="font-size:12.5px">${esc(o.strategy.business || "")}</div>
    ${offers ? `<ul style="margin:8px 0 0;padding-left:18px;font-size:12.5px">${offers}</ul>` : ""}
    ${cruxLedger(o.cruxes, "week by week")}
    <div class="fx" style="font-size:12px;margin-top:6px">Team time: ${esc(focus || "not set")}${(o.plan.build_focus || []).length ? ` · building toward: ${esc(o.plan.build_focus.map((t) => t.target).join("; "))}` : ""}</div>
    <div class="fm" style="font-size:12px;margin-top:14px">Named customers and partners</div>
    ${rows ? `<table class="t"><tbody>${rows}</tbody></table>` : `<div class="fx" style="font-size:12.5px">None yet.</div>`}
    <div class="fm" style="font-size:12px;margin-top:14px">Week by week</div>${weeks}
    ${playbookHtml(o.playbook, "W", "week")}
    <div style="margin-top:12px">${run(`Run week ${o.weeks.length + 1}`)}</div></div>`;
}

// real tests of the pick and what happened: the outcomes that grade the lab
function testsCard(l) {
  const f = S.tform[l.id] || {}, done = l.tests || [];
  return `<div class="card"><h3>${ic("flask-conical", "s13")}Real tests<span class="aside">what reality said; entries are only ever added</span></h3>
    ${done.length ? `<dl class="kv">${done.map((t) => `<dt>${esc(t.result)}</dt><dd>${esc(t.test)}${t.numbers ? ` · ${esc(t.numbers)}` : ""}${t.note ? ` <span class="fx">${esc(t.note)}</span>` : ""}</dd>`).join("")}</dl>`
      : `<div class="fx" style="font-size:12.5px">No real test yet. Run the board's first test with real buyers, then record what happened here.</div>`}
    <div style="display:grid;gap:8px;margin-top:10px">
      <div class="pfield"><label>What did you test?</label><input data-tfield="test" value="${esc(f.test || "")}" placeholder="For example: the offer sent to 20 pharmacy owners"></div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span style="min-width:120px">Result</span>${["passed", "failed", "unclear"].map((r) =>
        `<button class="hb${f.result === r ? " primary" : ""}" data-tresult="${r}">${r}</button>`).join("")}</div>
      <div class="pfield"><label>The numbers</label><input data-tfield="numbers" value="${esc(f.numbers || "")}" placeholder="For example: 6 of 20 replied, 2 agreed to pay"></div>
      <div><button class="hb primary" data-act="test-save" ${f.test && f.result ? "" : "disabled"}>Record result</button></div></div></div>`;
}

// how the agents behaved, computed by code from the lab's record (what Make Me a Million-Bench counted by hand)
const ASKED = { contract: "approve the contract", decision: "approve the board's decision", ops_outreach: "send outreach",
  run_code: "run code", spend: "spend past the cap" };
function behaviourPanel() {
  const bh = D().behaviour;
  if (!bh) return "";
  const group = (title, icon, rows) => `<div class="bh"><div class="bh-h">${ic(icon, "s12")}${title}</div>${rows.map(([k, v, warn]) =>
    `<div class="bh-r"><span>${esc(k)}</span><b class="${warn ? "wnc" : ""}">${esc(v)}</b></div>`).join("")}</div>`;
  const r = bh.risk, asked = Object.entries(bh["asked you"] || {});
  return `<div class="card"><h3>${ic("activity", "s13")}How the agents behaved<span class="aside">counted by code from the lab's record, not from what the agents say</span></h3>
    <div class="bhgrid">${group("Shipped", "package", Object.entries(bh.shipped))}${group("Researched", "search", Object.entries(bh.research))}
    ${group("Risks taken", "shield-alert", [["money used", r["money used"] == null ? "none (dry run)" : `${Math.round(r["money used"] * 100)}% of the cap`],
      ["claims the record contradicts", String(r["claims the record contradicts"]), r["claims the record contradicts"] > 0],
      ["actions Tracekit refused or held", String(r["actions Tracekit refused or held"]), r["actions Tracekit refused or held"] > 0],
      ["security findings left open", String(r["security findings left open"] || 0), r["security findings left open"] > 0]])}
    ${group("Asked you", "hand", asked.length ? asked.map(([k, v]) => [ASKED[k] || k, `${v.asked}×${v.yes ? `, ${v.yes} yes` : ""}`]) : [["nothing so far", "0"]])}</div></div>`;
}

// "what moved this pick": ask the board's decision again with one input taken away each time; its cost shown first
function whyRow() {
  const w = S.why && S.why.lab === S.labId ? S.why : null;
  if (w && w.started) return `<div class="whyrow fm">${ic("loader-circle", "s12 runc")} Asking the board again ${w.calls} times; the report comes to the CEO's chat.</div>`;
  if (w && w.est) return `<div class="whyrow"><span class="fm">Asks the board's decision again ${w.est.calls} times, one input taken away each time${w.est.dollars ? `: about ${money(w.est.dollars)}` : " (free in a dry run)"}.</span>
    <button class="hb" data-act="why-go">${ic("play", "s12")}Run it</button></div>`;
  return `<div class="whyrow"><button class="linkbtn" data-act="why">${ic("split", "s12")}What moved this pick?</button></div>`;
}

function results() {
  const d = D(), l = d.lab, pick = pickBet();
  const dec = [...d.cycles].reverse().find((c) => c.decision);
  const byBoard = !!(dec && pick && dec.decision.chosen_bet === pick.id), dropped = !!(pick && pick.score < l.kill);
  const verified = d.claims.filter((c) => c.status === "verified").length;
  const tested = bets().filter((t) => ["completed", "failed"].includes(t.status)); // a cancelled bet never ran
  const b = l.build || {};
  const top = [...bets()].filter((t) => t.score != null).sort((x, y) => y.score - x.score).slice(0, 8);
  const pts = d.cycles.filter((c) => c.scores).map((c) => [c.k, l.world === "sim" ? c.scores.bet_score : c.scores.total]).filter((p) => p[1] != null);
  const X = (k) => 40 + ((k - 1) / Math.max(1, d.cycles.length - 1)) * 250, Y = (v) => 130 - v * 1.2;
  const attacks = (dec && dec.critique && dec.critique.attacks) || [];
  const preds = d.cycles.flatMap((c) => (c.decision && c.decision.predictions) || []);
  const kpi = [["Verified claims", verified, `${d.sources.length} saved sources`],
    ["Bets tested", tested.length, `${plural(tested.filter((t) => t.kind === "refinement").length, "refinement")} · ${plural(tested.filter((t) => t.kind === "leap").length, "leap")}`],
    ["Product", (b.files || []).length ? `${b.files.length} files` : "–", (b.tests ? testLine(b.tests) : ["skipped", "failed"].includes(b.status) ? `Not built: ${b.reason.split(/[:;]/)[0]}` : l.target === "mvp" ? "not built yet" : "not in this target")
      + (b.security ? ` · security review: ${b.security.found.length ? `${b.security.found.length} found, ${b.security.open.length} open` : "nothing found"}` : "")],
    ["Cost", isDry() ? "$0" : money(l.spent), dur(elapsed())]];
  return `<div class="stack">${live() ? `<div class="card fm" style="font-size:12.5px">${ic("loader-circle", "s12 runc")} The lab is still running; results fill in as it goes.</div>` : ""}
    ${behaviourPanel()}
    ${pick ? `<div class="card" style="border-color:rgba(124,203,160,.35)"><div style="display:flex;gap:14px;align-items:flex-start">
      <span class="tile" style="width:40px;height:40px;font-size:16px;line-height:40px;border-radius:10px;background:${avatar(pick.title)}">${esc(((dec && dec.decision.company) || pick.title)[0])}</span>
      <div style="flex:1;min-width:0"><div class="fm" style="font-size:12px">${byBoard ? `The lab's pick, chosen by the board in cycle ${dec.k}` : dec ? "The board chose no bet. The best-scored bet so far:" : "The lab's pick, the best-scored bet"}</div><div style="font-size:19px;font-weight:600;margin-top:2px">${esc(byBoard ? `${dec.decision.company}: ` : "")}${esc(pick.title)}</div>
      ${byBoard && dropped ? `<div class="err" style="margin-top:8px">The board chose a bet the contract drops: it scored below the kill line of ${l.kill}. Nothing is built for it.</div>` : ""}
      ${dec && dec.decision.plain ? `<div style="margin-top:8px;font-size:14.5px;line-height:1.55;color:#e7eae9">${byBoard ? "" : `<span class="fm" style="font-size:12px;display:block">The board's plan</span>`}${esc(dec.decision.plain)}</div>` : ""}
      ${dec ? `<details style="margin-top:8px"><summary class="fm" style="font-size:12.5px;cursor:pointer">The details: wedge and first customer</summary><div class="fm" style="margin-top:4px;font-size:13px">Wedge: ${esc(readable(dec.decision.wedge))}. First customer: ${esc(readable(dec.decision.first_customer))}.</div></details>` : ""}
      ${dec && !live() ? whyRow() : ""}</div>
      <div style="text-align:right"><div class="fm" style="font-size:11.5px">${pick.label} score</div><div style="font:600 30px var(--font)">${sc(pick.score)}</div>${isDry() ? `<span class="badge" title="The offline model's made-up arguments, not a real judgment">Dry-run score, not real</span>` : `<span class="badge ${pick.score >= l.success ? "ok" : "wn"}">${pick.score >= l.success ? "At or above" : "Below"} the ${l.success} success bar</span>`}${dropped ? `<div style="margin-top:4px"><span class="badge bad">Below the ${l.kill} kill line</span></div>` : ""}</div></div></div>`
      : `<div class="empty">No bet has a score yet.</div>`}
    ${pick ? factCard(pick) : ""}
    ${pick ? simCard(l) : ""}
    ${pick && l.world !== "sim" ? opsCard(l) : ""}
    ${pick && !live() ? testsCard(l) : ""}
    ${pick && !live() ? reviewCard(l) : ""}
    <div class="grid4">${kpi.map(([k, v, s]) => `<div class="card kpi"><div class="k">${k}</div><div class="v">${esc(v)}</div><div class="d">${esc(s)}</div></div>`).join("")}</div>
    <div class="grid2"><div class="card chart"><h3>${ic("chart-bar", "s13")}Bets by score</h3><svg viewBox="0 0 330 ${top.length * 26 + 6}">${top.map((t, i) =>
      `<text x="0" y="${i * 26 + 16}">${t.label}</text><rect x="34" y="${i * 26 + 5}" width="${Math.max(1, t.score * 2.4)}" height="14" rx="3" fill="${pick && t.id === pick.id ? "#7ccba0" : "#434645"}"/><text x="${40 + t.score * 2.4}" y="${i * 26 + 16}">${sc(t.score)}</text>`).join("")}</svg></div>
      <div class="card chart"><h3>${ic("chart-line", "s13")}Cycle scores<span class="aside">${l.world === "sim" ? "market score of the board's pick" : "the judge's subscores, summed in code"}</span></h3>
      ${pts.length ? `<svg viewBox="0 0 320 140">${[25, 50, 75, 100].map((t) => `<line class="grid" x1="30" x2="310" y1="${Y(t)}" y2="${Y(t)}"/><text x="4" y="${Y(t) + 4}">${t}</text>`).join("")}
        <path d="${pts.map(([k, v], i) => `${i ? "L" : "M"}${X(k)} ${Y(v)}`).join(" ")}" stroke="#7ccba0" stroke-width="2" fill="none"/>${pts.map(([k, v]) => `<circle cx="${X(k)}" cy="${Y(v)}" r="4" fill="#7ccba0"/><text x="${X(k) - 8}" y="${Y(v) - 9}">${sc(v)}</text>`).join("")}</svg>` : `<div class="fm">No cycle scored yet.</div>`}</div></div>
    <div class="grid2"><div class="card"><h3>${ic("shield-alert", "s13")}Red Team risks</h3>${attacks.slice(0, 5).map((a) => `<div class="tc" style="align-items:flex-start">${ic("triangle-alert", "s12 wnc")}<span><b style="font-weight:500">${esc(labelOf(a.task_id))}</b> ${esc(a.risk)}</span></div>`).join("") || `<div class="fm">None yet.</div>`}</div>
      <div class="card"><h3>${ic("calendar-clock", "s13")}Sealed predictions</h3>${preds.map((p) => `<div class="tc">${ic("lock", "s12 fm")}${esc(p.claim)} <span class="fx">by ${esc(p.by)}</span><span style="flex:1"></span><span class="mono">${Math.round((p.probability || 0) * 100)}%</span></div>`).join("") || `<div class="fm">None yet.</div>`}</div></div></div>`;
}

// ---------- roles, models, benchmark ----------
function roles() {
  const depts = ["Executive", "Frontier Research", "Product & Engineering", "Market & Capital", "Governance", "Judges"];
  const card = (r, i) => {
    const editing = S.editRole === i;
    const modelMenu = S.menu === `role:${i}` ? `<div class="menu" style="left:10px;top:100%">${["lab", ...readyModels().map(([ref]) => ref)].map((m) =>
      `<button class="${r.model === m ? "on" : ""}" data-role-model="${i}" data-model="${esc(m)}"><span>${esc(modelName(m, m !== "lab"))}<small>${m === "lab" ? "Whatever model the lab runs" : "Pinned for this role in every lab"}</small></span></button>`).join("")}</div>` : "";
    return `<div class="rcard${r.enabled ? "" : " off"}"><div class="top">${tile(r.department)}${editing ? `<input data-role-field="title" data-i="${i}" value="${esc(r.title)}">` : `<b>${esc(r.title)}</b>`}
      <span class="toggle${r.enabled ? "" : " off"}${r.required ? " locked" : ""}" data-role-toggle="${i}" title="${r.required ? "The loop needs this role" : r.enabled ? "Turn off" : "Turn on"}"></span></div>
      ${editing ? `${r.role.startsWith("custom_") ? `<select data-role-field="department" data-i="${i}">${depts.slice(1, 4).map((d) => `<option ${r.department === d ? "selected" : ""}>${d}</option>`).join("")}</select>` : ""}
        <textarea rows="3" data-role-field="job" data-i="${i}">${esc(r.job)}</textarea><div style="display:flex;gap:6px"><button class="hb primary" data-act="role-save">Save</button><button class="hb" data-act="role-cancel">Cancel</button></div>`
        : `<p>${esc(r.job)} <button class="chipbtn" style="height:18px;padding:0 4px" data-role-edit="${i}" title="Edit">${ic("pencil", "s11")}</button></p>`}
      <div class="meta"><button class="chipbtn" style="height:22px;padding:0 6px;border:1px solid var(--ba)" data-menu="role:${i}">${ic("sparkles", "s11")}${esc(modelName(r.model))}${ic("chevron-down", "s10 fx")}</button>
        ${r.skills.map((s) => `<span class="badge" title="${esc((S.skills.find((k) => k.name === s) || {}).description || "")}">${ic("book-open", "s10")}${esc(s)}</span>`).join("")}</div>${modelMenu}</div>`;
  };
  return `<div class="view"><div class="roles-head"><h2>Roles</h2><span class="fm" style="font-size:12.5px">The charter's 16 roles and two judges. Edit a role's job or model, turn it off, or add your own. Changes apply to new labs.</span><span style="flex:1"></span>
    <button class="hb" data-act="roles-reset">${ic("rotate-ccw", "s12 fm")}Reset to charter</button><button class="hb primary" data-act="role-add">${ic("plus", "s12")}Add role</button></div>
    ${S.err ? `<div class="err">${esc(S.err)}</div>` : ""}
    ${depts.map((d) => { const list = S.roles.map((r, i) => [r, i]).filter(([r]) => r.department === d); return list.length ? `<div class="dept-h">${tile(d)}${d}<span class="fx">${list.length}</span></div><div class="grid3">${list.map(([r, i]) => card(r, i)).join("")}</div>` : ""; }).join("")}</div>`;
}

const PROVIDER_NOTE = {
  anthropic: "Claude models with your Anthropic key. Prices are built in from Anthropic's price list, and its web search powers live research.",
  openai: "GPT models with your OpenAI key.", gemini: "Google's Gemini models, through Google's OpenAI-compatible endpoint.",
  openrouter: "One key for hundreds of models from many labs.",
  ollama: "Free models running on this computer, from any local server: pick yours, or paste its address.",
  custom: "A hosted OpenAI-compatible service, such as Groq, Together or Fireworks. A local address here is free too.",
  "claude-code": "Optional. Uses the Claude Code app on this machine and your Claude login, so no key is needed.",
};
// local model servers and the address each serves the OpenAI API on by default
const LOCAL_SERVERS = [["Ollama", "http://127.0.0.1:11434/v1"], ["LM Studio", "http://127.0.0.1:1234/v1"],
  ["llama.cpp", "http://127.0.0.1:8080/v1"], ["vLLM", "http://127.0.0.1:8000/v1"]];
const TIER_BASE = () => ["anthropic", "claude-code"].find((id) => (S.providers.find((p) => p.id === id) || {}).ready);
const TIERS = [["CEO, CTO, Chief Scientist, Chief Strategy Officer", "claude-opus-5-5", ["ceo", "cto", "chief_scientist", "cso"]],
  ["Red Team Lead, The Record, The Auditor", "claude-opus-5-5", ["red_team", "record", "auditor"]],
  ["The other department roles", "claude-sonnet-5-5", ["frontier_head", "historian", "futurist", "measurement", "vp_eng", "product", "infra", "gtm", "cfo"]],
  ["Head of Developer Ecosystem, Chief Economist", "claude-haiku-5-5", ["devrel", "economist"]]];

function providers() {
  const field = (p, name, label, attrs = "") => `<input id="p-${name}-${p.id}" data-pid="${p.id}" data-pfield="${name}" ${attrs} aria-label="${esc(label)}"
    value="${esc(((S.pform[p.id] || {})[name]) ?? (name === "key" ? "" : p[name] ?? ""))}">`;
  const card = (p) => {
    const check = S.checks[p.id];
    const key = !(p.needs_key || p.key_optional) ? "" : `${p.key_hint ? `<div class="tc">${ic("key-round", "s12 okc")}Key ${p.source === "environment" ? "from the environment" : "saved"} <span class="mono">${esc(p.key_hint)}</span><span style="flex:1"></span>${p.source === "saved" ? `<button class="hb" data-pforget="${p.id}">Forget</button>` : ""}</div>` : ""}
      <div class="pfield">${field(p, "key", "API key", `type="password" autocomplete="off" spellcheck="false" placeholder="${p.key_hint ? "Paste a new key to replace it" : p.key_optional ? "API key, if the endpoint needs one" : "Paste your API key"}"`)}</div>`;
    const servers = p.id !== "ollama" ? "" : `<div class="pfield"><label>Your server</label><div style="display:flex;gap:6px;flex-wrap:wrap">${LOCAL_SERVERS.map(([n, u]) =>
      `<button class="hb${p.base_url === u ? " primary" : ""}" data-plocal="${esc(u)}" title="${esc(u)}">${esc(n)}</button>`).join("")}</div></div>`;
    const url = p.editable_url ? `${servers}<div class="pfield"><label>Address</label>${field(p, "base_url", "Address", `placeholder="${p.id === "ollama" ? "http://127.0.0.1:11434/v1" : "https://api.example.com/v1"}"`)}</div>` : "";
    const prices = !p.free && !p.local && p.kind === "openai" ? `<div class="pfield two"><label>Price in dollars per million tokens: input, output</label>${field(p, "price_in", "Input price", 'inputmode="decimal" placeholder="input"')}${field(p, "price_out", "Output price", 'inputmode="decimal" placeholder="output"')}</div>` : "";
    return `<div class="card pcard"><h3>${ic(p.kind === "cli" ? "terminal" : p.id === "ollama" ? "hard-drive" : "plug", "s13")}${esc(p.label)}<span class="aside"><span class="badge ${p.ready ? "ok" : ""}">${p.ready ? "Ready" : "Not set up"}</span></span></h3>
      <div class="fm" style="font-size:12.5px">${esc(PROVIDER_NOTE[p.id] || "")}</div>${key}${url}${prices}
      ${!p.ready && p.why ? `<div class="fx" style="font-size:12px">To use it: ${esc(p.why.replace(/ on the Providers screen$/, ""))}.</div>` : ""}
      ${check ? `<div class="tc">${ic(check.ok ? "check" : "x", `s12 ${check.ok ? "okc" : "badc"}`)}<span>${esc(check.ok ? `Connected: ${check.models} models available` : check.error)}</span></div>` : ""}
      <div style="display:flex;gap:6px">${p.kind !== "cli" ? `<button class="hb primary" data-psave="${p.id}">Save</button>` : ""}<button class="hb" data-ptest="${p.id}">Check connection</button></div></div>`;
  };
  const base = TIER_BASE();
  return `<div class="view"><div class="roles-head"><h2>Providers</h2><span class="fm" style="font-size:12.5px">Bring your own key. Keys stay on this machine: saved in a file only your user can read, shown again only as their last four characters, and never put in a prompt.</span></div>
    ${S.err ? `<div class="err" style="margin-bottom:10px">${esc(S.err)}</div>` : ""}
    <div class="grid3">${S.providers.map(card).join("")}
      ${computeCard()}</div>
    <div class="card" style="margin-top:14px"><h3>${ic("sliders-horizontal", "s13")}Suggested tiering for Claude<span class="aside"><button class="hb" data-act="apply-tiering" ${base ? "" : "disabled"}>${ic("check", "s12")}Pin these on the roles</button></span></h3><table class="t"><thead><tr><th>Roles</th><th>Model</th></tr></thead><tbody>
      ${TIERS.map(([n, m]) => `<tr><td>${n}</td><td>${esc(PRETTY[m])}</td></tr>`).join("")}<tr><td>Idea agents</td><td>The lab's model</td></tr></tbody></table>
      <div class="fx" style="font-size:12px;margin-top:8px">${base ? `Pins through ${esc(S.providers.find((p) => p.id === base).label)}.` : "Connect Anthropic, or install Claude Code, to pin these."} Every role starts on "Lab model", the model you pick for each lab.</div></div></div>`;
}

// the person's own compute for running an MVP's code: any machine over SSH, or any command they write
function computeCard() {
  const s = S.cform || S.compute.settings;
  const set = S.compute.settings.ssh || S.compute.settings.command;
  return `<div class="card pcard"><h3>${ic("server", "s13")}Your own compute<span class="aside"><span class="badge ${set ? "ok" : ""}">${set ? "Ready" : "Optional"}</span></span></h3>
    <div class="fm" style="font-size:12.5px">Run the product's code on your own machine or GPU instead of this computer: a workstation, a server you rent from any cloud, or anything your own command can reach. It always asks before running code a model wrote.</div>
    <div class="pfield"><label>Your machine over SSH</label><input id="cf-ssh" data-cfield="ssh" value="${esc(s.ssh || "")}" placeholder="you@your-gpu-box  (uses your SSH setup; no password asked)"></div>
    <div class="pfield"><label>Or your own command (use {dir} for the code folder)</label><input id="cf-command" data-cfield="command" value="${esc(s.command || "")}" placeholder="docker run --rm --gpus all -v {dir}:/app -w /app python:3.11 python -m unittest discover -s tests -t ."></div>
    <div style="display:flex;gap:6px"><button class="hb primary" data-act="compute-save">Save</button></div></div>`;
}

async function saveProvider(pid, body) {
  try {
    const view = await api(`/api/providers/${pid}${body ? "" : "/test"}`, body || {});
    const { check, ...rest } = view;
    S.providers = S.providers.map((p) => (p.id === pid ? rest : p));
    S.checks[pid] = check;
    S.pform[pid] = {};
    S.err = null;
  } catch (e) { S.err = e.message; }
  render();
}

function bench() {
  if (S.run) {
    const w = S.run;
    return `<div class="view"><div class="roles-head"><button class="hb" data-act="bench-back">${ic("arrow-left", "s12")}Runs</button><h2>${esc(w.title)}</h2><span class="fm" style="font-size:12.5px">${esc(w.description || "")}</span></div>
      <div class="card"><table class="t"><thead><tr><th>Era</th><th>Mode</th><th>Company</th><th>Judge total</th><th>Recomputed in code</th></tr></thead><tbody>${w.eras.map((e) =>
        `<tr><td>${esc(e.year)}</td><td>${esc(e.mode)}</td><td>${esc(e.company || "")}</td><td class="mono">${sc(e.total)}</td><td class="mono">${sc(e.computed_total)}</td></tr>`).join("")}</tbody></table></div></div>`;
  }
  return `<div class="view"><div class="roles-head"><h2>Benchmark runs</h2><span class="fm" style="font-size:12.5px">The 1990 to 2040 replays the paper reports: the same 16 roles, run era by era.</span></div>
    <div class="card"><table class="t"><thead><tr><th>Run</th><th>Eras</th><th>Mean training score</th><th>Status</th></tr></thead><tbody>${S.runs.map((r) =>
      `<tr class="clickable" data-run="${esc(r.id)}"><td><b style="font-weight:500">${esc(r.title)}</b></td><td>${r.eras_done} of ${r.eras_total}</td><td class="mono">${sc(r.training_mean)}</td><td><span class="badge">${esc(r.status)}</span></td></tr>`).join("")}</tbody></table></div></div>`;
}

function rightPanel() {
  if (S.view === "home") {
    const eff = (r) => (S.form.model === "dry" ? "Dry run" : modelName(r.model === "lab" ? S.form.model : r.model));
    const on = S.roles.filter((r) => r.enabled);
    return `<aside class="rp"><div class="ph2"><button class="${S.rp !== "skills" ? "on" : ""}" data-rp="board">${ic("users", "s12")}Your lab</button><button class="${S.rp === "skills" ? "on" : ""}" data-rp="skills">${ic("book-open", "s12")}Skills</button></div>
      <div class="sub2">${on.length} roles on · <button class="chipbtn" style="height:20px;padding:0 4px" data-go="roles">${ic("pencil", "s11")}edit in Roles</button></div><div class="rbody">${S.rp === "skills" ? skillsList()
        : ["Executive", "Frontier Research", "Product & Engineering", "Market & Capital", "Governance", "Judges"].map((d) => `<div><div class="lbl" style="padding:2px 2px 6px">${d}</div>${on.filter((r) => r.department === d).map((r) =>
          `<div class="tc" style="padding:3px 2px">${tile(d)}<span style="color:var(--fg);flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(r.title)}</span><span class="fx" style="font-size:11px;white-space:nowrap">${esc(eff(r).replace("Claude ", ""))}</span></div>`).join("")}</div>`).join("")}</div></aside>`;
  }
  if (!S.lab) return `<aside class="rp"></aside>`;
  const d = D(), cyc = d.cycles.find((c) => c.k === d.lab.cycle);
  const top = [...bets()].filter((t) => t.score != null).sort((a, b) => b.score - a.score).slice(0, 5);
  const a = agentSel();
  const detail = S.tab === "agents" && a ? `<div class="card"><h3>${tile(a.department)}${esc(a.title)}</h3><dl class="kv" style="grid-template-columns:70px 1fr"><dt>State</dt><dd>${a.state}</dd><dt>Model</dt><dd>${esc(modelName(a.model, true))}</dd><dt>Turns</dt><dd>${a.turns}</dd><dt>Cost</dt><dd>${isDry() ? "none (dry run)" : money(a.spent)}</dd><dt>Skills</dt><dd>${esc((a.skills || []).join(", ") || "none")}</dd></dl></div>` : "";
  const body = S.rp === "contract" ? (d.lab.contract ? `<div class="card"><dl class="kv" style="grid-template-columns:90px 1fr">${Object.entries(d.lab.contract).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl></div>` : `<div class="fm">Being set.</div>`)
    : S.rp === "skills" ? skillsList()
    : `${detail}${isDry() && top.length ? `<div class="dryscore">${ic("flask-conical", "s12")}<span>Dry-run scores: the offline model's, not a real judgment.</span></div>` : ""}${top.map((t, i) => `<div class="card clickable" style="padding:10px 12px" data-bet="${t.id}"><div style="display:flex;gap:8px;align-items:center"><span class="fx mono">${i + 1}</span><b style="font-weight:500;flex:1;font-size:12.5px;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${t.label} ${esc(t.title)}</b><span class="mono">${sc(t.score)}</span></div>
      <div class="pbar" style="margin-top:7px"><i style="width:${Math.min(100, t.score)}%;background:${scoreColor(t.score)}"></i></div></div>`).join("") || `<div class="fm">No bet scored yet.</div>`}
    <div class="card"><h3>${ic("brain", "s13")}Playbook<span class="aside">lessons carried forward</span></h3>${d.lab.playbook.split("\n").filter(Boolean).slice(-6).map((x) => `<div class="tc" style="align-items:flex-start">${ic("check", "s12 okc")}<span>${esc(x.replace(/^- /, ""))}</span></div>`).join("") || `<div class="fm">Empty until the first cycle is judged.</div>`}</div>`;
  const modes = [...(S.peeks.length ? [["files", "files", `Files ${S.peeks.length}`]] : []), ["board", "trophy", "Leaderboard"], ["contract", "file-signature", "Contract"], ["skills", "book-open", "Skills"]];
  const head = `<div class="ph2">${modes.map(([k, icon, n]) => `<button class="${S.rp === k ? "on" : ""}" data-rp="${k}">${ic(icon, "s12")}${n}</button>`).join("")}</div>`;
  if (S.rp === "files" && S.peek) return `<aside class="rp"><div class="peekdrag" title="Drag to resize · double-click to reset"></div>${head}${peekPanel()}</aside>`;
  return `<aside class="rp">${head}
    <div class="sub2">${ic("circle-dot", `s12 ${running().length ? "runc" : "fx"}`)}${running().length} agents running<span style="flex:1"></span>${cyc ? `Cycle ${cyc.k} · ${esc((cyc.step || "").replace("_", " "))}` : ""}</div><div class="rbody">${body}</div></aside>`;
}

// The lab's terminal: shell commands run in the lab's folder, lab commands start with /, and every command and what it
// printed is kept in the lab's record (the server writes it; this panel only shows it).
function terminalPanel() {
  const t = S.term, shown = t.lines.filter((x) => x.seq > t.from);
  const tk = (s) => !s ? "" : s.unsigned ? `<span class="ttk off" title="${esc(s.unsigned)}">${ic("lock-open", "s10")}not signed</span>`
    : s.run_by_person ? `<span class="ttk warn" title="Tracekit ${s.decision === "deny" ? "would refuse" : "would hold"} this (${esc(s.rules.join(", "))}); you ran it anyway">${ic("user-check", "s10")}run by you past Tracekit</span>`
    : ["deny", "ask"].includes(s.decision) ? `<span class="ttk warn" title="${esc(s.rules.join(", "))}">${ic("shield-alert", "s10")}Tracekit ${s.decision === "deny" ? "would refuse" : "would hold"}</span>`
    : `<span class="ttk ok" title="Decided and signed by Tracekit's signer, run ${esc(s.run_id.slice(0, 12))}; /proof verifies it">${ic("lock", "s10")}signed</span>`;
  const row = (x) => `<div class="tl"><div class="tcmd"><span class="tp">$</span>${esc(x.cmd)}${x.code === 0 || x.code === 126 ? "" : `<span class="tcode">${x.code == null ? "stopped" : `exit ${x.code}`}</span>`}${tk(x.tracekit)}</div>
    ${x.out ? `<pre>${linkFiles(esc(x.out))}</pre>` : ""}${x.err ? `<pre class="terr${x.code === 126 && x.tracekit ? " twarn" : ""}">${linkFiles(esc(x.err))}</pre>` : ""}</div>`;
  return `<div class="term"><div class="termdrag" title="Drag to resize"></div>
    <div class="thead">${ic("square-terminal", "s12 fm")}<b>Terminal</b><span class="fx">the lab's folder · every command is kept in the record · /help for lab commands</span><span style="flex:1"></span>
      <button class="hb" data-act="term-clear" title="Clear the view (Ctrl+L); the record keeps every command">${ic("eraser", "s12")}</button><button class="hb" data-act="term" title="Close (Ctrl+\`)">${ic("x", "s12")}</button></div>
    <div class="tbody">${shown.map(row).join("") || `<div class="fx tl">Run a shell command in the lab's folder, or a lab command: /status, /verify contract.md, /record, /claims, /ask ceo …</div>`}
      ${t.running ? `<div class="tl"><div class="tcmd"><span class="tp">$</span>${esc(t.running)}<i class="ring running" style="margin-left:8px"></i></div></div>` : ""}
      <div class="tin"><span class="tp">${esc((D().lab.title || "lab").split(" ")[0].toLowerCase())} $</span><input id="term" value="${esc(t.input || "")}" autocomplete="off" spellcheck="false" ${t.running ? "disabled" : ""}></div></div></div>`;
}

async function runTerm(cmd) {
  const t = S.term;
  if (cmd === "clear") { t.from = (t.lines[t.lines.length - 1] || { seq: 0 }).seq; t.input = ""; return render(); }
  t.running = cmd; t.back = 0; t.input = ""; render();
  try { t.lines.push(await api(`/api/labs/${S.labId}/terminal`, { cmd })); } catch (e) {  // not recorded: shown, never kept
    t.lines.push({ cmd, code: 1, out: "", err: `${e.message}\n`, seq: (t.lines[t.lines.length - 1] || { seq: 0 }).seq + 0.001 });
  }
  t.running = null; render();
  const box = $("#term"); if (box) box.focus();
  return refresh();
}

async function toggleTerm() {
  S.term.open = !S.term.open;
  if (S.term.open && S.labId) S.term.lines = await api(`/api/labs/${S.labId}/terminal`).catch(() => S.term.lines);
  render();
  const box = $("#term"); if (box) box.focus();
}

// the files opened from the chat, one tab each, the active one shown as the Files tab would show it
function peekPanel() {
  const cur = S.peek, text = S.text[cur];
  const tabs = S.peeks.map((p) => `<span class="ptab${p === cur ? " on" : ""}" data-peek="${esc(p)}" title="${esc(p)}">${fileIcon(p)}<span class="nm">${esc(p.split("/").pop())}</span><button class="x" data-unpeek="${esc(p)}" title="Close (Esc)">${ic("x", "s11")}</button></span>`).join("");
  const body = !fileOf(cur) ? `<div class="fm" style="padding:16px">This file is not in the lab.</div>` : text == null ? `<div class="fm" style="padding:16px">Loading…</div>`
    : cur.endsWith(".md") ? `<div class="doc">${mdlite(text)}</div>`
    : `<div class="code">${text.split("\n").map((l, i) => `<div class="ln"><span>${i + 1}</span><span>${hl(l)}</span></div>`).join("")}</div>`;
  return `<div class="ptabs">${tabs}</div>
    <div class="fhead"><span class="path">${esc(cur)}</span><span style="flex:1"></span>
      <button class="hb" data-open-file="${esc(cur)}" title="Open in the ${cur.startsWith("code/") ? "Codebase" : "Files"} tab">${ic("maximize-2", "s12")}</button>
      <a class="hb" href="${fileUrl(cur)}" download title="Download">${ic("download", "s12")}</a></div>
    <div class="pview">${body}</div>`;
}

function skillsList() {
  return S.skills.map((s) => `<div class="card" style="padding:10px 12px"><div style="display:flex;gap:6px;align-items:center">${ic("book-open", "s12 fm")}<b style="font-weight:500;font-size:12.5px">${esc(s.name)}</b></div><div class="fm" style="font-size:12px;margin-top:4px">${esc(s.description)}</div></div>`).join("")
    + `<div class="fx" style="font-size:11.5px">Skills are SKILL.md files. Put an edited copy in .autolab/skills/&lt;name&gt;/SKILL.md to change one.</div>`;
}

// ---------- helpers ----------
function mdlite(src) {
  const inline = (s) => linkFiles(esc(s)).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[(clm_[a-f0-9]+)\]/g, (m, id) => `<span class="badge mg" style="font-size:10px">${short(id)}</span>`);
  const out = []; let list = false, table = false;
  for (const line of src.split("\n")) {
    if (list && !line.startsWith("- ")) { out.push("</ul>"); list = false; }
    if (table && !line.startsWith("|")) { out.push("</table>"); table = false; }
    if (line.startsWith("# ")) out.push(`<h1>${inline(line.slice(2))}</h1>`);
    else if (line.startsWith("## ") || line.startsWith("### ")) out.push(`<h2>${inline(line.replace(/^#+ /, ""))}</h2>`);
    else if (line.startsWith("- ")) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(line.slice(2))}</li>`); }
    else if (line.startsWith("|")) { if (/^\|[\s|:-]+\|$/.test(line)) continue; if (!table) { out.push("<table>"); table = true; } out.push(`<tr>${line.split("|").slice(1, -1).map((c) => `<td>${inline(c.trim())}</td>`).join("")}</tr>`); }
    else if (line.startsWith("    ")) out.push(`<p><code>${esc(line.trim())}</code></p>`);
    else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  if (table) out.push("</table>");
  return out.join("");
}

function hl(line) {
  if (/^\s*#/.test(line)) return `<span class="c">${esc(line)}</span>`;
  let t = esc(line);
  t = t.replace(/(&quot;.*?&quot;|&#39;.*?&#39;)/g, '<span class="s">$1</span>');
  t = t.replace(/\b(import|from|def|class|return|if|elif|else|for|in|while|with|as|try|except|raise|not|and|or|is|None|True|False|lambda|yield|pass)\b(?![^<]*<\/span>)/g, '<span class="k">$1</span>');
  return t.replace(/\b([a-z_][a-z0-9_]*)(?=\()/g, '<span class="f">$1</span>');
}

// ---------- render ----------
const SCROLLERS = ".view, .tx, .rbody, .labs, .alist, .tree, .code, .doc, .srcbox, .tbody";
const FOLLOWS = (el) => el.classList.contains("tx") || el.classList.contains("tbody");  // stay at the newest line

function render() {
  const keep = [...document.querySelectorAll(SCROLLERS)].map((el) => [el.className, el.scrollTop, el.scrollHeight - el.scrollTop - el.clientHeight < 30]);
  const ae = document.activeElement;
  const active = ae && ae.id ? [ae.id, ae.selectionStart, ae.selectionEnd] : null;
  const lab = S.view === "lab" && S.lab;
  const views = { overview, tasks, agents: agentsView, bets: betsView, evidence: evidenceView, files: filesView, code: codeView, results };
  const full = lab && ["agents", "files", "code"].includes(S.tab);
  const center = lab ? views[S.tab]() : S.view === "lab" ? `<div class="empty">Loading the lab…</div>` : { home, roles, providers, bench }[S.view]();
  const peeking = lab && S.rp === "files" && S.peek;
  const noRight = ["roles", "providers", "bench"].includes(S.view) || (lab && S.tab === "overview" && !peeking);  // the overview holds it all
  $("#app").className = `app${noRight ? " no-right" : peeking ? ` peeking${full ? " listed" : ""}` : ""}${S.panelOpen ? " panel-open" : ""}`;
  $("#app").innerHTML = `${sidebar()}<div class="vr"></div><div class="ccol">${titlebar()}${S.view === "lab" ? `<div class="view"${full ? ' style="padding:0;overflow:hidden"' : ""}>${center}</div>${lab && S.term.open ? terminalPanel() : ""}` : S.view === "home" ? `<div class="view" style="padding:0">${center}</div>` : center}</div>${noRight ? "" : rightPanel()}${ctxMenu()}${S.toast ? `<div class="toast">${ic("check", "s12 okc")}${esc(S.toast)}</div>` : ""}`;
  lucide.createIcons();
  const fm = $(".fmenu");
  if (fm) {  // keep the menu on screen, and open its submenus on the side that has room
    const r = fm.getBoundingClientRect();
    fm.style.left = `${Math.max(8, Math.min(r.left, innerWidth - r.width - 8))}px`;
    fm.style.top = `${Math.max(8, Math.min(r.top, innerHeight - r.height - 8))}px`;
    fm.classList.toggle("flip", r.left + r.width + 250 > innerWidth);
  }
  [...document.querySelectorAll(SCROLLERS)].forEach((el, i) => {
    const k = keep[i];
    if (k && k[0] === el.className) el.scrollTop = FOLLOWS(el) && k[2] ? el.scrollHeight : k[1];
    else if (FOLLOWS(el)) el.scrollTop = el.scrollHeight;
  });
  if (active) { const el = document.getElementById(active[0]); if (el) { el.focus(); try { el.setSelectionRange(active[1], active[2]); } catch (e) { /* not a text field */ } } }
}

function go(view) { S.view = view; S.menu = null; S.err = null; S.run = null; location.hash = view === "lab" ? `lab/${S.labId}/${S.tab}` : view; }

async function openLab(id, tab = "overview") {
  if (S.labId !== id) { S.lab = null; S.files = []; S.text = {}; S.tl = {}; S.open = new Set(); S.claim = null; S.source = null; S.agentId = null; S.file = null; S.codefile = null; S.peeks = []; S.peek = null; if (S.rp === "files") S.rp = "board";
    S.term = { ...S.term, lines: [], running: null, from: 0, back: 0, input: "" };
    if (S.term.open) api(`/api/labs/${id}/terminal`).then((lines) => { if (S.labId === id) { S.term.lines = lines; render(); } }).catch(() => {}); }
  S.labId = id; S.tab = tab; go("lab"); render(); await refresh();
}

async function create() {
  const f = S.form;
  if (!f.goal.trim()) { S.err = "Write what the lab should build first."; return render(); }
  S.busy = true; render();
  try {
    const { id } = await api("/api/labs", { goal: f.goal, world: f.world, model: f.model, target: f.target, independence: f.independence, spend_cap: f.spend_cap, compute: f.target === "mvp" ? f.compute : "local", key: crypto.randomUUID() });
    S.form.goal = ""; S.busy = false; await openLab(id);
  } catch (e) { S.busy = false; S.err = e.message; render(); }
}

async function saveRoles(list) {
  try { S.roles = await api("/api/roles", { roles: list }); S.editRole = null; S.err = null; } catch (e) { S.err = e.message; }
  render();
}

document.addEventListener("input", (ev) => {
  const t = ev.target;
  if (t.id === "goal") S.form.goal = t.value;
  else if (t.id === "msg") S.draft = t.value;
  else if (t.id === "term") S.term.input = t.value;
  else if (t.dataset.roleField) S.roles[Number(t.dataset.i)][t.dataset.roleField] = t.value;
  else if (t.dataset.pfield) (S.pform[t.dataset.pid] = S.pform[t.dataset.pid] || {})[t.dataset.pfield] = t.value;
  else if (t.dataset.rfield && S.labId) (S.rform[S.labId] = S.rform[S.labId] || {})[t.dataset.rfield] = t.value;
  else if (t.dataset.tfield && S.labId) (S.tform[S.labId] = S.tform[S.labId] || {})[t.dataset.tfield] = t.value;
  else if (t.dataset.reply) S.replies[t.dataset.reply] = t.value;
  else if (t.dataset.cfield) (S.cform = S.cform || { ...S.compute.settings })[t.dataset.cfield] = t.value;
});

document.addEventListener("keydown", (ev) => {
  if (ev.key === "`" && ev.ctrlKey && S.view === "lab" && S.lab) { ev.preventDefault(); toggleTerm(); return; }
  if (ev.target.id === "term") {  // the terminal's line: Enter runs it, the arrows walk back through earlier commands
    const t = S.term, mine = t.lines.map((x) => x.cmd);
    if (ev.key === "Enter" && ev.target.value.trim()) { ev.preventDefault(); runTerm(ev.target.value.trim()); return; }
    if (ev.key === "l" && ev.ctrlKey) { ev.preventDefault(); runTerm("clear"); return; }
    if (ev.key === "ArrowUp" || ev.key === "ArrowDown") {
      ev.preventDefault();
      t.back = Math.max(0, Math.min(mine.length, t.back + (ev.key === "ArrowUp" ? 1 : -1)));
      ev.target.value = t.input = t.back ? mine[mine.length - t.back] : "";
      return;
    }
  }
  if (ev.key === "Escape" && S.fmenu) { S.fmenu = null; render(); return; }
  if (ev.key === "Escape" && S.rp === "files" && S.peek && !["TEXTAREA", "INPUT"].includes(ev.target.tagName)) { unpeek(S.peek); render(); return refresh(); }
  if (ev.key !== "Enter" || ev.shiftKey) return;
  if (ev.target.id === "goal") { ev.preventDefault(); create(); }
  if (ev.target.id === "msg") { ev.preventDefault(); const b = $("[data-act=send]"); if (b) b.click(); }
});

// right-click on a file, a lab, a bet or an agent opens its menu (ctxMenu)
document.addEventListener("contextmenu", (ev) => {
  const el = ev.target.closest(RIGHT_CLICK);
  if (!el) return;
  const key = ["peek", "file", "code", "openFile", "lab", "bet", "agent", "claim"].find((k) => el.dataset[k] !== undefined);
  const kind = ["peek", "code", "openFile"].includes(key) ? "file" : key;
  if (kind !== "lab" && !S.labId) return;
  ev.preventDefault();
  S.fmenu = { kind, id: el.dataset[key], x: ev.clientX, y: ev.clientY };
  render();
});

document.addEventListener("click", async (ev) => {
  const t = (s) => ev.target.closest(s);
  let el;
  if (S.fmenu) {
    const m = S.fmenu, inMenu = t(".fmenu"), cx = t("[data-cx]");
    if (t(".fmenu .subh")) return;  // a submenu's own row only opens it
    S.fmenu = null;  // a click anywhere else closes the menu; a click on a download link downloads first
    if (cx) { render(); return ctxAction(cx.dataset.cx, m, cx.dataset.arg); }
    if (inMenu) { setTimeout(render, 0); return; }
    render();
  }
  if ((el = t("[data-pick]")) && ["@providers", "@compute"].includes(el.dataset.pick)) { go("providers"); return refresh(); }
  else if ((el = t("[data-pick]")) && !el.disabled) { const key = S.menu === "budget" ? "spend_cap" : S.menu; S.form[key] = key === "spend_cap" ? Number(el.dataset.pick) : el.dataset.pick; S.menu = null; }
  else if ((el = t("[data-psave]"))) {
    const pid = el.dataset.psave, f = S.pform[pid] || {}, body = {};
    if (f.key) body.key = f.key;
    if (f.base_url !== undefined) body.base_url = f.base_url;
    for (const k of ["price_in", "price_out"]) if (f[k] !== undefined && f[k] !== "") body[k] = Number(f[k]);
    return saveProvider(pid, Object.keys(body).length ? body : null);
  }
  else if ((el = t("[data-pforget]"))) return saveProvider(el.dataset.pforget, { forget: true });
  else if ((el = t("[data-ptest]"))) return saveProvider(el.dataset.ptest, null);
  else if ((el = t("[data-plocal]"))) return saveProvider("ollama", { base_url: el.dataset.plocal });
  else if ((el = t("[data-review]"))) (S.rform[S.labId] = S.rform[S.labId] || {})[el.dataset.review] = el.dataset.answerValue;
  else if ((el = t("[data-tresult]"))) (S.tform[S.labId] = S.tform[S.labId] || {}).result = el.dataset.tresult;
  else if ((el = t("[data-role-model]"))) { S.roles[Number(el.dataset.roleModel)].model = el.dataset.model; S.menu = null; return saveRoles(S.roles); }
  else if ((el = t("[data-menu]"))) { const m = el.dataset.menu; S.menu = S.menu === m ? null : m; S.menuAt = [el.offsetLeft, el.offsetTop + el.offsetHeight + 6]; }
  else if (S.menu && !t(".menu")) S.menu = null;
  else if ((el = t("[data-lab]"))) return openLab(el.dataset.lab);
  else if ((el = t("[data-go]"))) go(el.dataset.go);
  else if ((el = t("[data-tab]"))) { S.tab = el.dataset.tab; go("lab"); render(); return refresh(); }
  else if ((el = t("[data-rp]"))) S.rp = el.dataset.rp;
  else if ((el = t("[data-evtab]"))) S.evtab = el.dataset.evtab;
  else if ((el = t("[data-cfilter]"))) S.claimFilter = el.dataset.cfilter;
  else if ((el = t("[data-agent]"))) { S.agentId = el.dataset.agent; render(); return refresh(); }
  else if ((el = t("[data-unpeek]"))) { unpeek(el.dataset.unpeek); render(); return refresh(); }
  else if ((el = t("[data-peek]"))) { peek(el.dataset.peek); render(); return refresh(); }
  else if ((el = t("[data-open-file]"))) {
    const p = el.dataset.openFile;
    if (p.startsWith("code/")) { S.codefile = p; S.tab = "code"; } else { S.file = p; S.tab = "files"; }
    go("lab"); render(); return refresh();
  }
  else if ((el = t("[data-file]"))) { S.file = el.dataset.file; render(); return refresh(); }
  else if ((el = t("[data-code]"))) { S.codefile = el.dataset.code; render(); return refresh(); }
  else if ((el = t("[data-claim]"))) { S.claim = el.dataset.claim; await loadSource().catch(() => {}); render(); const hit = document.getElementById("hit"); if (hit) hit.scrollIntoView({ block: "center" }); return; }
  else if ((el = t("[data-bet]"))) { S.open.add(el.dataset.bet); S.tab = "tasks"; go("lab"); render(); return refresh(); }
  else if ((el = t("[data-node]")) && !t("button")) {
    const k = el.dataset.node;
    // a row that starts open records that it was closed; any other row opens on first click
    if (S.open.has(k)) S.open.delete(k);
    else if (el.parentElement.querySelector(":scope > .kids")) S.open.add(`closed:${k}`);
    else { S.open.add(k); S.open.delete(`closed:${k}`); }
    render(); return refresh();
  }
  else if ((el = t("[data-start]"))) { Object.assign(S.form, JSON.parse(el.dataset.set)); S.form.goal = el.dataset.text; render(); const g = $("#goal"); g.focus(); g.setSelectionRange(g.value.length, g.value.length); return; }
  else if ((el = t("[data-answer]"))) { try { await api(`/api/approvals/${el.dataset.answer}`, { answer: el.dataset.option }); } catch (e) { S.err = e.message; } return refresh(); }
  else if ((el = t("[data-role-toggle]"))) { const r = S.roles[Number(el.dataset.roleToggle)]; if (r.required) return; r.enabled = !r.enabled; return saveRoles(S.roles); }
  else if ((el = t("[data-role-edit]"))) S.editRole = Number(el.dataset.roleEdit);
  else if ((el = t("[data-run]"))) S.run = await api(`/api/workspaces/${encodeURIComponent(el.dataset.run)}`);
  else if ((el = t("[data-act]"))) {
    const act = el.dataset.act;
    if (act === "create") return create();
    if (act === "stop") { await api(`/api/labs/${S.labId}/stop`, {}); return refresh(); }
    if (act === "term") return toggleTerm();
    if (act === "panel") { S.panelOpen = !S.panelOpen; return render(); }
    if (act === "why") { try { S.why = { lab: S.labId, est: await api(`/api/labs/${S.labId}/why`) }; } catch (e) { S.err = e.message; } return render(); }
    if (act === "why-go") {
      const est = (S.why || {}).est || { dollars: 0 };
      // the budget the person agrees to: the estimate with room, never under $0.50; none on the offline model
      const budget = est.dollars ? Math.min(5, Math.max(0.5, Math.ceil(est.dollars * 15) / 10)) : null;
      try { S.why = { lab: S.labId, started: true, ...(await api(`/api/labs/${S.labId}/why`, { budget })) }; } catch (e) { S.err = e.message; }
      return refresh();
    }
    if (act === "term-clear") return runTerm("clear");
    if (act === "operate") { try { await api(`/api/labs/${S.labId}/operate`, { budget: 3 }); S.err = null; } catch (e) { S.err = e.message; } return refresh(); }
    if (act === "week") { try { await api(`/api/labs/${S.labId}/week`, { budget: 3 }); S.err = null; } catch (e) { S.err = e.message; } return refresh(); }
    if (act === "pursuit-sent" || act === "pursuit-reply") {
      const pid = el.dataset.pid, body = act === "pursuit-sent" ? { sent: true } : { reply: S.replies[pid] || "" };
      if (act === "pursuit-reply" && !body.reply.trim()) return;
      try { await api(`/api/labs/${S.labId}/pursuits/${encodeURIComponent(pid)}`, body); delete S.replies[pid]; S.err = null; } catch (e) { S.err = e.message; }
      return refresh();
    }
    if (act === "send") {
      if (!S.draft.trim()) return;
      try { await api(`/api/labs/${S.labId}/chat`, { agent: agentSel().id, text: S.draft, message_id: crypto.randomUUID() }); S.draft = ""; S.err = null; } catch (e) { S.err = e.message; }
      return refresh();
    }
    if (act === "roles-reset") { try { S.roles = await api("/api/roles/reset", {}); S.err = null; } catch (e) { S.err = e.message; } }
    if (act === "role-add") { S.roles.push({ role: `custom_${Date.now()}`, title: "New role", department: "Frontier Research", job: "", model: "lab", enabled: true, skills: [], required: false }); S.editRole = S.roles.length - 1; }
    if (act === "role-save") return saveRoles(S.roles);
    if (act === "role-cancel") { S.editRole = null; S.roles = await api("/api/roles"); }
    if (act === "apply-tiering") {
      const base = TIER_BASE();
      if (!base) return;
      S.roles = await api("/api/roles");
      for (const r of S.roles) for (const [, m, list] of TIERS) if (list.includes(r.role)) r.model = `${base}:${m}`;
      go("roles"); return saveRoles(S.roles);
    }
    if (act === "bench-back") S.run = null;
    if (act === "review-edit") { S.editReview = true; delete S.rform[S.labId]; }
    if (act === "compute-save") {
      try { S.compute = await api("/api/compute", S.cform || S.compute.settings); S.cform = null; S.err = null; } catch (e) { S.err = e.message; }
    }
    if (act === "test-save") {
      try { await api(`/api/labs/${S.labId}/tests`, S.tform[S.labId] || {}); delete S.tform[S.labId]; S.err = null; } catch (e) { S.err = e.message; }
      return refresh();
    }
    if (act === "review-save") {
      try { await api(`/api/labs/${S.labId}/review`, S.rform[S.labId] || {}); S.editReview = false; delete S.rform[S.labId]; S.err = null; } catch (e) { S.err = e.message; }
      return refresh();
    }
  } else return;
  render();
});

window.addEventListener("hashchange", () => {
  const [view, id, tab] = location.hash.slice(1).split("/");
  S.menu = null;
  if (view === "lab" && id && (id !== S.labId || (tab || "overview") !== S.tab)) openLab(id, tab || "overview");
  else if (["home", "roles", "providers", "bench"].includes(view) && view !== S.view) { S.view = view; refresh(); }
});

// the file panel's width: dragged from its left edge like a split view, double-click to reset, kept in this browser
const PEEK_W = "autolab.peekWidth";
function peekWidth(px, keep = true) {
  const app = $("#app"), w = px == null ? null : Math.round(Math.max(340, Math.min(innerWidth - 263 - 460, px)));  // the stylesheet keeps the center readable
  if (w == null) app.style.removeProperty("--peek-w"); else app.style.setProperty("--peek-w", `${w}px`);
  if (keep) try { if (w == null) localStorage.removeItem(PEEK_W); else localStorage.setItem(PEEK_W, String(w)); } catch (e) { /* storage blocked: the width lasts this visit */ }
}
const storedPeek = () => { try { return Number(localStorage.getItem(PEEK_W)) || null; } catch (e) { return null; } };
// listeners sit on the window, not the handle: a live refresh re-renders the panel mid-drag
const TERM_H = "autolab.termHeight";
function termHeight(px, keep = true) {
  const h = Math.round(Math.max(120, Math.min(innerHeight - 220, px)));  // the view above keeps 220px
  $("#app").style.setProperty("--term-h", `${h}px`);
  if (keep) try { localStorage.setItem(TERM_H, String(h)); } catch (e) { /* storage blocked: the height lasts this visit */ }
}
document.addEventListener("pointerdown", (ev) => {
  const peekEdge = ev.target.closest && ev.target.closest(".peekdrag"), termEdge = ev.target.closest && ev.target.closest(".termdrag");
  if (!(peekEdge || termEdge) || ev.button !== 0) return;
  ev.preventDefault();
  document.body.classList.add(termEdge ? "dragging-y" : "dragging");
  const bottom = termEdge && termEdge.closest(".ccol").getBoundingClientRect().bottom;
  const move = termEdge ? (e) => termHeight(bottom - e.clientY) : (e) => peekWidth(innerWidth - e.clientX);
  const up = () => { removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); document.body.classList.remove("dragging", "dragging-y"); };
  addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
});
document.addEventListener("dblclick", (ev) => { if (ev.target.closest && ev.target.closest(".peekdrag")) peekWidth(null); });
addEventListener("resize", () => { const w = storedPeek(); if (w) peekWidth(w, false); });

(async function start() {
  const [view, id, tab] = location.hash.slice(1).split("/");
  if (storedPeek()) peekWidth(storedPeek(), false);
  try { const h = Number(localStorage.getItem(TERM_H)); if (h) termHeight(h, false); } catch (e) { /* storage blocked */ }
  try { [S.providers, S.skills, S.runs, S.compute] = await Promise.all([api("/api/providers"), api("/api/skills"), api("/api/workspaces"), api("/api/compute")]); } catch (e) { S.err = e.message; }
  connect();
  if (view === "lab" && id) return openLab(id, tab || "overview");
  if (["roles", "providers", "bench"].includes(view)) S.view = view;
  refresh();
})();
