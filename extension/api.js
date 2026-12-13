// Core logic for the extension. No browser APIs here, so it can be unit-tested with Node.
const API = "https://api.github.com";
const RESERVED = new Set(["settings", "orgs", "marketplace", "notifications", "explore", "topics",
  "pulls", "issues", "sponsors", "login", "new", "features", "search", "codespaces", "dashboard"]);

export function parseRepoUrl(url) {
  let u;
  try { u = new URL(url); } catch { return null; }
  if (u.hostname !== "github.com") return null;
  const p = u.pathname.split("/").filter(Boolean);
  if (p.length < 2 || RESERVED.has(p[0])) return null;
  const hint = p[2] === "tree" && p.length >= 4 ? decodeURIComponent(p.slice(3).join("/")) : null;
  return { owner: p[0], repo: p[1].replace(/\.git$/, ""), branchHint: hint };
}

const refPath = (branch) => branch.split("/").map(encodeURIComponent).join("/");
const safeName = (branch) => branch.replace(/[^A-Za-z0-9._-]+/g, "-");
const backupPrefix = (branch) => "rewind-backup-" + safeName(branch) + "-";
const stamp = () => new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);

export async function gh(ctx, path, method = "GET", body) {
  const res = await ctx.fetchFn(API + path, {
    method,
    headers: { Accept: "application/vnd.github+json", Authorization: "Bearer " + ctx.token,
               "X-GitHub-Api-Version": "2022-11-28", ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const hint = res.status === 404 || res.status === 403
      ? " (does your token have access to this repo, with Contents: Read and write?)" : "";
    throw new Error((data.message || "GitHub error " + res.status) + hint);
  }
  return data;
}

export const getRepo = (c, o, r) => gh(c, `/repos/${o}/${r}`);
export async function listBranches(c, o, r) {
  return (await gh(c, `/repos/${o}/${r}/branches?per_page=100`)).map((b) => b.name);
}
export async function listCommits(c, o, r, branch, n = 20) {
  const data = await gh(c, `/repos/${o}/${r}/commits?sha=${encodeURIComponent(branch)}&per_page=${n}`);
  return data.map((x) => ({ sha: x.sha, message: x.commit.message.split("\n")[0],
    author: (x.commit.author && x.commit.author.name) || "unknown", date: x.commit.author && x.commit.author.date }));
}

// Moves `branch` back to `sha`. ALWAYS saves a backup branch first.
export async function rewind(c, o, r, branch, sha) {
  const cur = (await gh(c, `/repos/${o}/${r}/git/ref/heads/${refPath(branch)}`)).object.sha;
  if (cur === sha) throw new Error("The branch is already at that commit.");
  const backup = backupPrefix(branch) + stamp();
  await gh(c, `/repos/${o}/${r}/git/refs`, "POST", { ref: "refs/heads/" + backup, sha: cur });
  await gh(c, `/repos/${o}/${r}/git/refs/heads/${refPath(branch)}`, "PATCH", { sha, force: true });
  return { backup, from: cur };
}

export async function listBackups(c, o, r, branch) {
  const refs = await gh(c, `/repos/${o}/${r}/git/matching-refs/heads/${backupPrefix(branch)}`).catch(() => []);
  return refs.map((x) => ({ name: x.ref.replace("refs/heads/", ""), sha: x.object.sha })).sort((a, b) => (a.name < b.name ? 1 : -1));
}

export async function undoLastRewind(c, o, r, branch) {
  const [latest] = await listBackups(c, o, r, branch);
  if (!latest) throw new Error("No rewind to undo for this branch.");
  await gh(c, `/repos/${o}/${r}/git/refs/heads/${refPath(branch)}`, "PATCH", { sha: latest.sha, force: true });
  return latest;
}

export function ago(iso, now = Date.now()) {
  const d = Math.max(0, Math.floor((now - Date.parse(iso)) / 1000));
  for (const [s, u] of [[86400, "day"], [3600, "hour"], [60, "minute"]])
    if (d >= s) { const n = Math.floor(d / s); return `${n} ${u}${n === 1 ? "" : "s"} ago`; }
  return "just now";
}
