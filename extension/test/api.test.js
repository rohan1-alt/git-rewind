import test from "node:test";
import assert from "node:assert/strict";
import { parseRepoUrl, rewind, undoLastRewind, listCommits, gh, ago } from "../api.js";

function mock(routes) {
  const calls = [];
  const fetchFn = async (url, opts) => {
    const key = `${opts.method} ${url.replace("https://api.github.com", "")}`;
    calls.push({ key, body: opts.body && JSON.parse(opts.body), auth: opts.headers.Authorization });
    const hit = routes[key];
    if (!hit) return { ok: false, status: 404, json: async () => ({ message: "Not Found" }) };
    return { ok: true, status: 200, json: async () => hit };
  };
  return { ctx: { token: "t0k", fetchFn }, calls };
}

test("parses repo urls and ignores other pages", () => {
  assert.deepEqual(parseRepoUrl("https://github.com/rohan1-alt/git-rewind"), { owner: "rohan1-alt", repo: "git-rewind", branchHint: null });
  assert.equal(parseRepoUrl("https://github.com/rohan1-alt/git-rewind/tree/feature/x").branchHint, "feature/x");
  assert.equal(parseRepoUrl("https://github.com/settings/profile"), null);
  assert.equal(parseRepoUrl("https://example.com/a/b"), null);
  assert.equal(parseRepoUrl("not a url"), null);
});

test("rewind makes a backup branch BEFORE force-moving the branch", async () => {
  const { ctx, calls } = mock({
    "GET /repos/o/r/git/ref/heads/main": { object: { sha: "NEW" } },
    "POST /repos/o/r/git/refs": {},
    "PATCH /repos/o/r/git/refs/heads/main": {},
  });
  const out = await rewind(ctx, "o", "r", "main", "OLD");
  assert.deepEqual(calls.map((c) => c.key.split(" ")[0]), ["GET", "POST", "PATCH"]);
  assert.equal(calls[1].body.sha, "NEW");
  assert.match(calls[1].body.ref, /^refs\/heads\/rewind-backup-main-\d{14}$/);
  assert.deepEqual(calls[2].body, { sha: "OLD", force: true });
  assert.equal(calls[0].auth, "Bearer t0k");
  assert.match(out.backup, /^rewind-backup-main-/);
});

test("rewind refuses when already at that commit and changes nothing", async () => {
  const { ctx, calls } = mock({ "GET /repos/o/r/git/ref/heads/main": { object: { sha: "SAME" } } });
  await assert.rejects(() => rewind(ctx, "o", "r", "main", "SAME"), /already at that commit/);
  assert.equal(calls.length, 1);
});

test("branch names with slashes keep their slash", async () => {
  const { ctx, calls } = mock({ "GET /repos/o/r/git/ref/heads/feature/x": { object: { sha: "A" } }, "POST /repos/o/r/git/refs": {}, "PATCH /repos/o/r/git/refs/heads/feature/x": {} });
  await rewind(ctx, "o", "r", "feature/x", "B");
  assert.match(calls[1].body.ref, /^refs\/heads\/rewind-backup-feature-x-/);
});

test("undo picks the newest backup", async () => {
  const { ctx, calls } = mock({
    "GET /repos/o/r/git/matching-refs/heads/rewind-backup-main-": [
      { ref: "refs/heads/rewind-backup-main-20260101000000", object: { sha: "OLDER" } },
      { ref: "refs/heads/rewind-backup-main-20261104120000", object: { sha: "NEWER" } }],
    "PATCH /repos/o/r/git/refs/heads/main": {},
  });
  await undoLastRewind(ctx, "o", "r", "main");
  assert.deepEqual(calls[1].body, { sha: "NEWER", force: true });
});

test("undo with no backup explains itself", async () => {
  const { ctx } = mock({ "GET /repos/o/r/git/matching-refs/heads/rewind-backup-main-": [] });
  await assert.rejects(() => undoLastRewind(ctx, "o", "r", "main"), /No rewind to undo/);
});

test("errors carry GitHub's message and a token hint", async () => {
  const { ctx } = mock({});
  await assert.rejects(() => gh(ctx, "/repos/o/r"), /Not Found.*Contents: Read and write/);
});

test("commits are shortened to the first line", async () => {
  const { ctx } = mock({ "GET /repos/o/r/commits?sha=main&per_page=20": [{ sha: "abc", commit: { message: "title\n\nbody", author: { name: "Ro", date: "2026-01-01T00:00:00Z" } } }] });
  const [c] = await listCommits(ctx, "o", "r", "main");
  assert.equal(c.message, "title");
});

test("ago", () => assert.equal(ago("2026-01-01T00:00:00Z", Date.parse("2026-01-01T02:00:00Z")), "2 hours ago"));
