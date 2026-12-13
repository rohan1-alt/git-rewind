import { parseRepoUrl, getRepo, listBranches, listCommits, rewind, undoLastRewind, ago } from "./api.js";

const app = document.getElementById("app");
const $ = (id) => document.getElementById(id);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
let toastTimer;
function toast(msg, ok = true) { const t = $("toast"); t.textContent = (ok ? "\u2713  " : "\u2715  ") + msg; t.className = ok ? "" : "err"; t.style.display = "block"; clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.style.display = "none"), 7000); }
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const S = { ctx: null, info: null, def: null, branches: [], branch: null, commits: [], sel: 1, ask: false };

function skeleton() { app.replaceChildren(); for (let i = 0; i < 5; i++) { const s = el("div", "sk"); s.style.animationDelay = i * 120 + "ms"; app.append(s); } }

async function init() {
  const { token } = await chrome.storage.local.get("token");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  S.info = parseRepoUrl((tab && tab.url) || "");
  if (S.info) $("repo").textContent = S.info.owner + "/" + S.info.repo;
  if (!token) return setup();
  S.ctx = { token, fetchFn: (u, o) => fetch(u, o) };
  if (!S.info) return message("Open a GitHub repository page, then click this icon again.");
  skeleton();
  try {
    const r = await getRepo(S.ctx, S.info.owner, S.info.repo);
    S.def = r.default_branch;
    S.branches = await listBranches(S.ctx, S.info.owner, S.info.repo);
    const hint = S.info.branchHint;
    const match = hint && S.branches.filter((b) => hint === b || hint.startsWith(b + "/")).sort((a, b) => b.length - a.length)[0];
    S.branch = match || S.def;
    await loadCommits();
  } catch (e) { message(e.message, true); }
}

async function loadCommits() {
  S.commits = await listCommits(S.ctx, S.info.owner, S.info.repo, S.branch);
  S.sel = Math.min(1, S.commits.length - 1); S.ask = false; main();
}

function message(text, withToken) {
  app.replaceChildren(); const c = el("div", "card"); c.append(el("div", null, text)); app.append(c);
  if (withToken) { const b = el("button", null, "Change token"); b.onclick = setup; app.append(b); }
}

function setup() {
  app.replaceChildren();
  const c = el("div", "card"); c.append(el("h2", null, "One-time setup"));
  const steps = ["Click the button below to open GitHub's token page.",
    "Name it \"git rewind\" and choose the repos to protect.",
    "Set Contents to \"Read and write\", then click Generate token.",
    "Paste the token here. It never leaves this computer."];
  steps.forEach((t, i) => { const r = el("div", "stp"); r.append(el("div", "n", String(i + 1)), el("div", null, t)); c.append(r); });
  app.append(c);
  const open = el("button", null, "Open GitHub token page \u2197"); open.style.width = "100%";
  open.onclick = () => chrome.tabs.create({ url: "https://github.com/settings/personal-access-tokens/new" });
  const input = el("input", "mono"); input.type = "password"; input.placeholder = "github_pat_..."; input.style.margin = "10px 0";
  const save = el("button", "primary", "Save token"); save.style.width = "100%";
  save.onclick = async () => { const v = input.value.trim(); if (!v) return; await chrome.storage.local.set({ token: v }); $("toast").style.display = "none"; init(); };
  app.append(open, input, save);
}

function main() {
  app.replaceChildren();
  const bs = el("select"); S.branches.forEach((b) => { const o = el("option", null, b); o.value = b; if (b === S.branch) o.selected = true; bs.append(o); });
  bs.onchange = async () => { S.branch = bs.value; skeleton(); try { await loadCommits(); } catch (e) { toast(e.message, false); main(); } };
  app.append(el("h2", null, "Branch"), bs, el("h2", null, "Where do you want to go back to?"));
  const list = el("div"); list.id = "list"; const rail = el("div", "rail"); list.append(rail);
  S.commits.forEach((c, i) => {
    const d = el("div", "c" + (i < S.sel ? " gone" : "") + (i === S.sel ? " sel" : "")); d.style.setProperty("--i", i);
    const m = el("div", "m"); m.append(el("div", "t", c.message));
    const s = el("div", "s"); const h = el("i", "mono", c.sha.slice(0, 7)); s.append(h, document.createTextNode("  \u00b7  " + c.author + "  \u00b7  " + (c.date ? ago(c.date) : "")));
    m.append(s); d.append(m);
    if (i === 0) d.append(el("span", "tag", "now")); else if (i === S.sel) d.append(el("span", "tag", "go back here"));
    d.onclick = () => { S.sel = i; S.ask = false; main(); }; rail.append(d);
  });
  app.append(list);
  const n = S.sel; const c = S.commits[S.sel];
  if (!c || n < 1) { app.append(el("div", "warn", "Pick an older commit to rewind to.")); }
  else {
    const sum = el("div", "sum"); const b = el("b", null, String(n));
    sum.append(b, document.createTextNode(" commit" + (n === 1 ? "" : "s") + " will vanish from " + S.branch), el("small", null, "A backup branch is saved first, so nothing is lost."));
    app.append(sum);
    if (S.branch === S.def) app.append(el("div", "warn", "This is your main branch. Anyone who pulled it will need to resync."));
    const row = el("div", "row");
    if (!S.ask) { const g = el("button", "primary", "\u23ea  Rewind " + S.branch); g.onclick = () => { S.ask = true; main(); }; row.append(g); }
    else {
      const go = el("button", "danger", "Yes, rewind");
      const protect = S.branch === S.def;
      const typed = el("input", "mono"); typed.placeholder = "Type \"" + S.branch + "\" to confirm"; typed.style.display = protect ? "block" : "none"; typed.style.marginTop = "9px";
      go.disabled = protect; typed.oninput = () => { go.disabled = typed.value !== S.branch; };
      go.onclick = async () => {
        go.disabled = true;
        try {
          const r = await rewind(S.ctx, S.info.owner, S.info.repo, S.branch, c.sha);
          document.querySelectorAll(".c.gone").forEach((x) => x.classList.add("out"));
          await wait(500); await loadCommits(); toast("Rewound. Backup saved as " + r.backup);
        } catch (e) { toast(e.message, false); S.ask = false; main(); }
      };
      const cancel = el("button", null, "Cancel"); cancel.onclick = () => { S.ask = false; main(); };
      app.append(typed); row.append(go, cancel);
    }
    app.append(row);
  }
  const foot = el("div", "row"); const undo = el("button", null, "\u21ba  Undo last rewind");
  undo.onclick = async () => { try { const r = await undoLastRewind(S.ctx, S.info.owner, S.info.repo, S.branch); await loadCommits(); toast("Restored from " + r.name); } catch (e) { toast(e.message, false); } };
  const tok = el("button", null, "Token"); tok.onclick = setup; tok.style.flex = "0 0 76px"; foot.append(undo, tok); app.append(foot);
}

init();
