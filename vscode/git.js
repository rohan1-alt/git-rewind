'use strict';
const { execFile } = require('node:child_process');
const { promisify, TextDecoder } = require('node:util');
const run = promisify(execFile);
const oid = /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/;

async function git(cwd, ...args) {
  const {stdout} = await run('git', ['--no-pager', ...args], {
    cwd, windowsHide: true, timeout: 30000, maxBuffer: 4 * 1024 * 1024,
    env: {...process.env, GIT_TERMINAL_PROMPT:'0', GIT_OPTIONAL_LOCKS:'0', GIT_LITERAL_PATHSPECS:'1'}
  });
  return stdout.replace(/\r?\n$/, '');
}

async function history(root, file) {
  const format = '--format=%H%x00%ct%x00%s';
  const args = file ? ['log', '-50', format, '--', file] :
    ['reflog', 'show', '-50', '--format=%H%x00%ct%x00%gs', 'HEAD'];
  const rows = await git(root, ...args);
  return rows.split('\n').filter(Boolean).map(line => {
    const [sha, time, text] = line.split('\0');
    return {sha, time:Number(time), text};
  }).filter(entry => oid.test(entry.sha));
}

async function snapshots(root) {
  const data = await git(root, 'for-each-ref', '--sort=-refname', '--count=100',
    '--format=%(objectname)%00%(committerdate:unix)%00%(contents:body)%00', 'refs/rewind/');
  const values = data.split('\0'), points = [];
  for (let i=0; i+2<values.length; i+=3) {
    const sha = values[i].trim(), body = values[i+2];
    if (oid.test(sha)) points.push({
      sha, time:Number(values[i+1]), branch:body.match(/^branch: (.*)$/m)?.[1],
      text:body.match(/^reason: (.*)$/m)?.[1] || 'Snapshot'
    });
  }
  return points;
}

// Use Git's raw IDs, never parse quoted filenames or interpolate paths into a shell.
async function changes(root, revision, head) {
  if (!oid.test(revision) || !oid.test(head)) throw Error('Refresh the timeline.');
  const raw = await git(root, 'diff', '--raw', '--no-abbrev', '-z', '--no-renames',
    '--no-ext-diff', revision, head, '--');
  const parts = raw.split('\0'), files = [];
  for (let i=0; i+1<parts.length; i+=2) {
    const [a,b,oldId,newId,status] = parts[i].split(' ');
    if (a === ':160000' || b === '160000') continue;
    files.push({file:parts[i+1], status, oldId:status==='A'?null:oldId, newId:status==='D'?null:newId});
  }
  return files;
}

async function readBlob(root, id) {
  if (id === null) return '';
  if (!oid.test(id)) throw Error('Invalid file revision.');
  if (Number(await git(root, 'cat-file', '-s', id)) > 2*1024*1024)
    throw Error('Choose a text file up to 2 MiB.');
  const {stdout} = await run('git', ['cat-file','blob',id], {
    cwd:root, windowsHide:true, encoding:'buffer', timeout:15000, maxBuffer:2*1024*1024
  });
  if (stdout.includes(0)) throw Error('Binary files cannot be opened as text.');
  try { return new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(stdout); }
  catch { throw Error('This file is not UTF-8 text.'); }
}

module.exports = {git,history,snapshots,changes,readBlob};
