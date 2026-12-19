import { existsSync } from 'node:fs';
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, join, posix } from 'node:path';
import { crateOwners } from './status.js';

const index = 'docs/ARCHIVE_INDEX.md';
const board = 'docs/PROJECT_BOARD.md';
const architecture = 'docs/ARCHITECTURE.md';
const toolkit = 'docs/DEV_TOOLKIT.md';
const md = (name: string) => name.endsWith('.md');
const ticket = (name: string) => /^TASK-\d+.*\.md$/.test(name);

// Only these bounded regions belong to the generator. Keep line endings and hand-written prose.
export function replaceCatalog(source: string, key: string, rows: string[]): string {
  const start = `<!-- auto:${key} -->`;
  const end = `<!-- /auto:${key} -->`;
  const a = source.indexOf(start), b = source.indexOf(end);
  if (a < 0 || b <= a || a !== source.lastIndexOf(start) || b !== source.lastIndexOf(end)) {
    throw new Error(`无法唯一定位 ${key} 区块，未覆盖正文`);
  }
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  return source.slice(0, a) + [start, ...rows, end].join(newline) + source.slice(b + end.length);
}

function commandRows(scripts: string[]): string[] {
  const groups = new Map<string, string[]>();
  for (const script of scripts.sort()) {
    const domain = script.includes(':') ? script.split(':')[0]! : '根命令';
    const rows = groups.get(domain) ?? [];
    rows.push('`' + script + '`');
    groups.set(domain, rows);
  }
  return ['| 命令组 | 根目录下用 `pnpm <命令>` 调用 |', '| --- | --- |',
    ...Array.from(groups, ([name, rows]) => `| ${name} | ${rows.join(' · ')} |`)];
}

function headingIds(source: string): Set<string> {
  const ids = new Set(Array.from(source.matchAll(/<a id="([^"]+)"/g), m => m[1]!));
  for (const match of source.matchAll(/^#{1,6} +(.+)$/gm)) {
    const base = match[1]!.trim().toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, '').replaceAll(' ', '-');
    let id = base;
    for (let i = 1; ids.has(id); i++) id = base + '-' + i;
    ids.add(id);
  }
  return ids;
}

// Historical briefs keep their original commands. Their relative links should still be navigable.
export function auditLinks(root: string, documents: Map<string, string>, scripts: string[]) {
  const issues: string[] = [];
  const headings = new Map(Array.from(documents, ([file, text]) => [file, headingIds(text)]));
  for (const [file, text] of documents) {
    const current = !file.startsWith('docs/tasks/archive/') && !file.startsWith('docs/art/');
    let code = false;
    for (const [i, line] of text.split(/\r?\n/).entries()) {
      const report = (message: string) => issues.push(`${file}:${i + 1} · ${message}`);
      if (/^\s*```/.test(line)) { code = !code; continue; }
      if (current) for (const [, script] of line.matchAll(/\bpnpm\s+([\w-]+:[\w:-]+)/g)) {
        if (!scripts.includes(script!)) report(`未注册命令 pnpm ${script}`);
      }
      if (code) continue;
      if (current) for (const [, source] of line.matchAll(/\x60(crates\/empire-[\w-]+\/src\/[\w./-]+)\x60/g)) {
        if (!existsSync(join(root, source!))) report(`失效源码入口 ${source}`);
      }
      for (const [, url] of line.matchAll(/(?:\]\(|<img\s+src=")([^\s)"]+)/g)) {
        if (/^(?:[a-z]+:|\/\/)/i.test(url!)) continue;
        const [name, anchor] = decodeURIComponent(url!).split('#');
        const target = name ? posix.join(dirname(file).replaceAll('\\', '/'), name) : file;
        if (!existsSync(join(root, target))) report(`失效路径 ${url}`);
        else if (anchor && headings.has(target) && !headings.get(target)!.has(anchor)) report(`失效标题 ${url}`);
      }
    }
  }
  return issues;
}

export async function auditDocs(root: string, sync = false, history = false) {
  const load = (file: string) => readFile(join(root, file), 'utf8');
  const list = (dir: string) => readdir(join(root, dir));
  const [guides, tickets, archive, directories, manifest] = await Promise.all([
    list('docs'), list('docs/tasks'), list('docs/tasks/archive'), list('crates'), load('package.json'),
  ]);
  const scripts = Object.keys(JSON.parse(manifest).scripts);
  const active = tickets.filter(ticket).sort();
  const archived = archive.filter(ticket).sort();
  const paths = ['README.md', 'AGENTS.md', ...guides.filter(md).map(f => 'docs/' + f),
    ...active.map(f => 'docs/tasks/' + f)];
  const docs = new Map(await Promise.all(paths.map(async f => [f, await load(f)] as const)));
  const issues: string[] = [], changed: string[] = [];
  const catalogs = new Map<string, string>();
  const update = (file: string, key: string, rows: string[]) => {
    const before = docs.get(file)!;
    const after = replaceCatalog(before, key, rows);
    if (after !== before) catalogs.set(file, after);
  };
  const crates = directories.filter(name => existsSync(join(root, 'crates', name, 'Cargo.toml'))).sort();
  const modules = await Promise.all(crates.map(async name => {
    const file = `crates/${name}/Cargo.toml`;
    const source = await load(file);
    const deps = Array.from(source.matchAll(/^(empire-[\w-]+)\s*=\s*\{[^}\n]*\bpath\s*=/gm), m => m[1]!);
    if (!crateOwners[name]) issues.push(`${file} · 尚无默认分工`);
    for (const dep of deps) if (!crates.includes(dep)) issues.push(`${file} · 未找到 ${dep}`);
    return `| [${name}](../${file}) | ${crateOwners[name] ?? '待分配'} | ${deps.sort().join('、') || '—'} |`;
  }));
  for (const name of Object.keys(crateOwners)) if (!crates.includes(name)) issues.push(`已失效分工 ${name}`);
  update(architecture, 'crates', ['| 模块（清单） | 默认分工 | 直接依赖的本仓 crate |', '| --- | --- | --- |', ...modules]);
  update(toolkit, 'commands', commandRows(scripts));

  // Keep the original curated summaries in place. Only read ticket bodies for the supplemental table.
  const human = replaceCatalog(docs.get(index)!, 'archive', []);
  const extra = archived.filter(f => !human.includes(`](./tasks/archive/${f})`));
  const table = await Promise.all(extra.map(async f => {
    const title = (await load('docs/tasks/archive/' + f)).split(/\r?\n/, 1)[0]!
      .replace(/^#\s*TASK-\d+\s*[·—:：-]?\s*/, '').replaceAll('|', '\\|');
    return `| [${f.match(/^TASK-\d+/)![0]}](./tasks/archive/${f}) | ${title} |`;
  }));
  update(index, 'archive', ['| 工单 | 主题（取自归档标题） |', '| --- | --- |', ...table]);
  const ids = new Set<string>();
  for (const name of active.concat(archived)) {
    const id = name.match(/^TASK-\d+/)![0];
    if (ids.has(id)) issues.push(`工单编号重复 ${id}`);
    ids.add(id);
  }
  for (const f of active) if (!docs.get(board)!.includes(`](./tasks/${f})`)) issues.push(`看板未链接 ${f}`);
  for (const [file, content] of catalogs) {
    if (!sync) { issues.push(`${file} · 清单过期，运行 pnpm squad:status --sync-docs`); continue; }
    if (await load(file) !== docs.get(file)) throw new Error(`${file} 已变化，请重试`);
    await writeFile(join(root, file), content);
    docs.set(file, content);
    changed.push(file);
  }
  if (history) {
    const art = (await readdir(join(root, 'docs/art'), { recursive: true }))
      .filter(md).map(f => 'docs/art/' + f.replaceAll('\\', '/'));
    const extraPaths = [...art, ...archived.map(f => 'docs/tasks/archive/' + f)];
    for (let i = 0; i < extraPaths.length; i += 32) {
      await Promise.all(extraPaths.slice(i, i + 32).map(async f => { docs.set(f, await load(f)); }));
    }
  }
  issues.push(...auditLinks(root, docs, scripts));
  return { guides: docs.size, crates: crates.length, commands: scripts.length,
    active: active.length, archived: archived.length, changed, issues };
}
