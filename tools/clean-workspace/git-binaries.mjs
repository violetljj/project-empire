// Read-only. Measure Git's actual blob inventory, not file sizes multiplied by commits.
import { execFileSync } from 'node:child_process';
import { posix, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const help = [
  'git-binaries.mjs [--top 12] [--json]          Audit HEAD vs the rest of all reachable refs.',
  'git-binaries.mjs --staged [--allow PATH]     Check new blobs in the index, not unstaged files.',
  'git-binaries.mjs --range BASE..TIP [--allow PATH]  Check every commit, including transient files.',
  'New generated/non-art files >1 MB are blocked. Art >50 MB and raw media >1 MB need an explicit',
  '--allow per project-relative art path. No globbing, no history edits. MB = 1,000,000 bytes.',
].join('\n');

function git(args, input) {
  return execFileSync('git', ['--no-optional-locks', '--no-replace-objects', '-c', 'core.quotePath=false', ...args],
    { input, encoding: 'utf8', windowsHide: true, stdio: 'pipe', maxBuffer: 128 * 1024 * 1024 });
}

function metadata(ids) {
  if (!ids.size) return [];
  const text = git(['cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize) %(objectsize:disk)'],
    [...ids].join('\n') + '\n');
  const rows = text.trimEnd().split('\n');
  if (rows.length !== ids.size) throw new Error('Incomplete Git object inventory');
  return rows.map(row => {
    const [oid, type, bytes, stored] = row.split(' ');
    if (!Number.isSafeInteger(+bytes) || !Number.isSafeInteger(+stored)) throw new Error('Unreadable object: ' + row);
    return { oid, type, bytes: +bytes, stored: +stored };
  }).filter(row => row.type === 'blob');
}

function area(path) {
  return path.match(/^(?:packages\/assets-gen\/blender\/v2\/authoring\/[^/]+|packages\/client\/public\/assets\/[^/]+|crates\/empire-client\/assets\/[^/]+|(?:tools|packages|crates)\/[^/]+|[^/]+)/)?.[0] ?? '(unknown)';
}

function counters() {
  return { head: { count: 0, bytes: 0, stored: 0 }, history: { count: 0, bytes: 0, stored: 0 } };
}

function count(row, slot, blob) {
  row[slot].count++;
  row[slot].bytes += blob.bytes;
  row[slot].stored += blob.stored;
}

export function summarize(blobs, current, paths, top) {
  const totals = counters();
  const groups = { byType: new Map(), byArea: new Map(), byPath: new Map() };
  for (const blob of blobs) {
    // HEAD wins for shared content. A rename or multiple identical copies must never
    // inflate the total; path counts describe distinct versions attributed to that path.
    const slot = current.has(blob.oid) ? 'head' : 'history';
    const path = current.get(blob.oid) ?? paths.get(blob.oid) ?? '(unknown)';
    count(totals, slot, blob);
    const keys = { byType: posix.extname(path).toLowerCase() || '(none)', byArea: area(path), byPath: path };
    for (const [key, name] of Object.entries(keys)) {
      const group = groups[key];
      if (!group.has(name)) group.set(name, { name, ...counters() });
      count(group.get(name), slot, blob);
    }
  }
  const ranked = {};
  for (const [key, group] of Object.entries(groups)) {
    const size = row => row.history.stored + (key === 'byPath' ? 0 : row.head.stored);
    ranked[key] = [...group.values()].sort((a, b) => size(b) - size(a) || a.name.localeCompare(b.name))
      .slice(0, top).map(row => ({ ...row, versions: row.head.count + row.history.count }));
  }
  return { totals, ...ranked };
}

function audit(top) {
  const head = git(['rev-parse', '--verify', 'HEAD^{commit}']).trim();
  const current = new Map();
  for (const row of git(['ls-tree', '-r', '-z', '--full-tree', head]).split('\0')) {
    if (!row) continue;
    const tab = row.indexOf('\t');
    const [, type, oid] = row.slice(0, tab).split(' ');
    if (type === 'blob' && !current.has(oid)) current.set(oid, row.slice(tab + 1));
  }
  // rev-list also includes refs which point directly at trees, not just commit logs.
  const paths = new Map();
  for (const row of git(['rev-list', '--objects', '--all', head]).split('\n')) {
    if (!row) continue;
    const [oid] = row.split(' ', 1);
    paths.set(oid, row.slice(oid.length + 1) || '(unknown)');
  }
  const shallow = git(['rev-parse', '--is-shallow-repository']).trim() === 'true';
  return { head, shallow, ...summarize(metadata(new Set(paths.keys())), current, paths, top) };
}

const MB = 1_000_000;
const generated = /(?:^|\/)(?:tmp|target|dist|dist-types|node_modules|\.desktop-dist|\.desktop-cache|\.cache)\/|^tools\/[^/]+\/out\/|^crates\/empire-client\/assets\/(?:models|textures|materials|vat)\/|^packages\/assets-gen\/previews\/|\.(?:exe|dll|lib|pdb|rlib|rmeta|blend\d+|empire-lab|zip|7z|gz)$/i;
const raw = /\.(?:wav|flac|aiff?|mp4|mov|mkv|avi|webm|psd|exr)$/i;
const art = /\.(?:glb|gltf|blend|png|jpe?g|webp|tga|tiff?|ktx2|ogg|mp3|opus|ttf|otf|woff2?)$/i;

export function reason(path, bytes, allowed) {
  if (bytes <= MB) return;
  if (generated.test(path)) return 'generated output / archive';
  if (!raw.test(path) && !art.test(path)) return 'non-art file >1 MB';
  if (allowed.has(path)) return;
  if (raw.test(path)) return 'raw media >1 MB; review or --allow this art path';
  if (bytes > 50 * MB) return 'art >50 MB; review or --allow this art path';
}

export function changes(rawDiff) {
  // --no-renames gives one NUL-delimited path per added/modified blob, including
  // paths containing spaces/tabs. Do not check out files or read working copies.
  const rows = rawDiff.split('\0');
  const result = new Map();
  for (let i = 0; i < rows.length - 1; i += 2) {
    const fields = rows[i].trimStart().split(' ');
    const [, mode, , oid, status] = fields;
    if (status === 'U') throw new Error('Resolve the unmerged index before checking staged assets');
    if (fields.length !== 5 || !rows[i + 1] || !/^[AMT]$/.test(status)) throw new Error('Malformed raw Git change');
    if (mode === '160000') continue; // submodule
    if (!result.has(oid)) result.set(oid, new Set());
    result.get(oid).add(rows[i + 1]);
  }
  return result;
}

function candidates(range) {
  const flags = ['--raw', '-z', '--no-abbrev', '--no-renames', '--no-ext-diff', '--no-relative', '--diff-filter=AMTU'];
  if (range === undefined) {
    let base;
    try {
      base = git(['rev-parse', '--quiet', '--verify', 'HEAD^{commit}']).trim();
    } catch (error) {
      if (error.status !== 1) throw error; // first commit
    }
    return { base, paths: changes(git(['diff', '--cached', ...flags, ...(base ? [base] : []), '--'])) };
  }
  const pair = range.split('..');
  if (pair.length !== 2 || pair.some(ref => !ref || ref.startsWith('.'))) throw new Error('Expected BASE..TIP');
  const [base, tip] = pair.map(ref => git(['rev-parse', '--verify', '--end-of-options', ref + '^{commit}']).trim());
  const history = git(['log', '--format=', '--root', '--full-history', '--diff-merges=first-parent',
    ...flags, base + '..' + tip, '--']);
  return { base, paths: changes(history) };
}

export function check(paths, blobs, allowed, previous) {
  const issues = [];
  for (const { oid, bytes } of blobs) {
    for (const path of paths.get(oid)) {
      const why = reason(path, bytes, allowed);
      if (why) issues.push({ oid, path, bytes, reason: why });
    }
  }
  if (!issues.length) return [];
  // A revert or rename introducing no new object costs no new blob bytes.
  const existing = previous();
  return issues.filter(item => !existing.has(item.oid));
}

function auditText(report) {
  const mb = bytes => (bytes / MB).toFixed(2);
  const row = ({ name, head, history }) => [mb(head.stored), mb(history.stored),
    head.count + history.count, name].join('\t');
  console.log('Reachable blobs across local refs (incl. snapshots), HEAD ' + report.head + (report.shallow ? ' [shallow]' : ''));
  console.log('Git objectsize:disk MB; one path per blob, HEAD preferred. Historical size is not reclaimable space.');
  console.log('HEAD MB\tOther MB\tVersions\tName');
  console.log(row({ name: 'TOTAL', ...report.totals }));
  for (const key of ['byType', 'byArea', 'byPath']) {
    console.log('\n' + key + (key === 'byPath' ? ' (ranked by other MB)' : ''));
    for (const item of report[key]) console.log(row(item));
  }
}

function main() {
  const { values } = parseArgs({ options: {
    help: { type: 'boolean' }, json: { type: 'boolean' }, top: { type: 'string' }, staged: { type: 'boolean' },
    range: { type: 'string' }, allow: { type: 'string', multiple: true },
  } });
  if (values.help) return console.log(help);
  if (values.staged && values.range !== undefined) throw new Error('Choose --staged or --range');
  if (!values.staged && values.range === undefined) {
    const top = Number(values.top ?? 12);
    if (values.allow || !Number.isSafeInteger(top) || top < 1) throw new Error(help);
    const report = audit(top);
    return values.json ? console.log(JSON.stringify(report)) : auditText(report);
  }
  if (values.top !== undefined) throw new Error('--top only applies to the audit');
  const allowed = new Set(values.allow?.map(path => path.replaceAll('\\', '/')));
  const { base, paths } = candidates(values.range);
  const issues = check(paths, metadata(new Set(paths.keys())), allowed,
    () => new Set(base ? git(['rev-list', '--objects', '--no-object-names', base]).split('\n') : []));
  if (values.json) console.log(JSON.stringify({ candidates: paths.size, issues }));
  else {
    console.log('Git assets: ' + paths.size + ' changed blobs, ' + issues.length + ' blocked paths');
    for (const item of issues) console.error(item.bytes + ' bytes\t' + item.path + '\t' + item.reason);
  }
  if (issues.length) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(); }
  catch (error) { console.error(error.message); process.exitCode = 2; }
}
