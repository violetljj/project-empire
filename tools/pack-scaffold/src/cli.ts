import { mkdir, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { basename, dirname, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { AgeIdSchema } from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { renderScaffold } from './scaffold.js';

const help = [
  'pnpm pack:scaffold --kind unit|building|tech|landmark --id <snake_id> --name <显示名>',
  '  [--age dark|feudal|castle|imperial] [--civ <civId>] [--out <filePath>]',
  '默认时代为 dark。省略 --out 时输出 TypeScript。新建 *.test.ts 会生成可直接运行的 Vitest 用例。',
].join('\n');

function checkId(value: string | undefined, flag: string): string {
  if (!value || !/^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$/.test(value)) {
    throw new Error(flag + ' 需要小写 snake_case ID');
  }
  return value;
}

function contractImport(out: string): string {
  // Content packages can use their regular dependency. A standalone draft in
  // the pnpm workspace can reach the same public entry without installing it.
  try {
    createRequire(out).resolve('@empire/contracts');
    return '@empire/contracts';
  } catch {
    const entry = fileURLToPath(new URL('../../../packages/contracts/src/index.js', import.meta.url));
    const path = relative(dirname(out), entry).split(sep).join('/');
    return path.startsWith('.') || /^[A-Za-z]:\//.test(path) ? path : './' + path;
  }
}

async function main() {
  const { values } = parseArgs({ options: {
    kind: { type: 'string' }, id: { type: 'string' }, name: { type: 'string' },
    age: { type: 'string', default: 'dark' }, civ: { type: 'string' }, out: { type: 'string' },
    help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) { console.log(help); return; }
  const kind = values.kind;
  if (kind !== 'unit' && kind !== 'building' && kind !== 'tech' && kind !== 'landmark') throw new Error('--kind 需要 unit、building、tech 或 landmark');
  const id = checkId(values.id, '--id');
  const name = values.name?.trim();
  if (!name) throw new Error('--name 需要非空显示名');
  const age = AgeIdSchema.safeParse(values.age);
  if (!age.success) throw new Error('--age 需要 ' + AgeIdSchema.options.join('、'));
  const civ = values.civ === undefined ? undefined : checkId(values.civ, '--civ');
  if (values.out === '') throw new Error('--out 需要文件路径');
  const registered = BASE_CONTENT_PACK.civilizations.find(item => item.id === civ);
  if (civ && !registered) {
    console.error(`[pack:scaffold] 基础包未注册文明 "${civ}"。应用生成的禁限规则后，所有现有文明都会禁用此内容。请核对 ID，或在扩展包中注册该文明；实体模型草稿使用 generic 风格。`);
  }
  const out = values.out && resolve(values.out);
  const moduleName = './' + (out ? basename(out).replace(/\.ts$/i, '.js') : id + '.js');
  const source = renderScaffold({ id, name, age: age.data, kind, civ, archStyle: registered?.archStyle ?? 'generic' },
    out ? contractImport(out) : '@empire/contracts', moduleName, Boolean(out?.endsWith('.test.ts')));
  if (!out) { process.stdout.write(source); return; }
  await mkdir(dirname(out), { recursive: true });
  await writeFile(out, source, { encoding: 'utf8', flag: 'wx' });
  console.error('[pack:scaffold] 已写入 ' + out);
}

main().catch((error: unknown) => {
  console.error('[pack:scaffold] ' + (error instanceof Error ? error.message : String(error)));
  process.exitCode = 1;
});
