import { readFile } from 'node:fs/promises';
import { parseArgs } from 'node:util';
import { errorMessages } from './errors.js';

async function readManifest() {
  const { AssetManifestSchema } = await import('../../../packages/contracts/src/assets.js');
  const file = new URL('../../../packages/client/public/assets/manifest.json', import.meta.url);
  try {
    const manifest = AssetManifestSchema.parse(JSON.parse(await readFile(file, 'utf8')));
    return { manifest, errors: [], missing: false };
  } catch (error) {
    const missing = error instanceof Error && 'code' in error && error.code === 'ENOENT';
    const errors = missing ? [] : errorMessages(error).map(message => `assets/manifest.json — ${message}`);
    return { manifest: undefined, errors, missing };
  }
}

async function main(): Promise<void> {
  const { values } = parseArgs({ options: { desktop: { type: 'boolean' }, strict: { type: 'boolean' }, help: { type: 'boolean', short: 'h' } } });
  if (values.help) {
    console.log('tsx tools/data-lint/src/cli.ts [--desktop] [--strict]\n--desktop 检查桌面资产与文明内容；默认遇到 Error 失败；--strict 同时将 Warning 计为失败。');
    return;
  }
  if (values.desktop) {
    const { lintDesktop } = await import('./desktop.js');
    await lintDesktop(values.strict ?? false);
    return;
  }
  const { lintContent } = await import('./lint.js');
  // Read @empire/data directly from its workspace entry so unbuilt edits are linted.
  // Dynamic loading also routes base-pack initialization errors through the reporter.
  const [{ BASE_CONTENT_PACK }, { manifest, errors: manifestErrors, missing: missingManifest }] = await Promise.all([
    import('../../../packages/data/src/index.js'),
    readManifest(),
  ]);
  const report = lintContent(BASE_CONTENT_PACK, manifest);
  report.errors.push(...manifestErrors);
  if (missingManifest) report.warnings.push('缺少 assets/manifest.json，模型与图标覆盖率待核验');
  const { counts, coverage } = report;
  console.log(`[data-lint] ${BASE_CONTENT_PACK.id} | ${counts.entities} 实体 · ${counts.techs} 科技 · ${counts.civilizations} 文明`);
  if (coverage) {
    const fraction = (n: number) => coverage.total > 0
      ? `${n}/${coverage.total} (${(100 * n / coverage.total).toFixed(1)}%)` : '0/0 (N/A)';
    console.log(`非资源实体 manifest 覆盖率 | 模型 ${fraction(coverage.models)} · 图标 ${fraction(coverage.icons)}`);
  } else console.log('非资源实体 manifest 覆盖率 | N/A');
  for (const error of report.errors) console.log(`  Error   ${error}`);
  for (const warning of report.warnings) console.log(`  Warning ${warning}`);
  console.log(`[data-lint] Node 进程耗时 ${Math.round(performance.now())} ms`);
  console.log(`[data-lint] ${report.errors.length} Error · ${report.warnings.length} Warning${values.strict ? ' (--strict)' : ''}`);
  if (report.errors.length || (values.strict && report.warnings.length)) process.exitCode = 1;
}

main().catch(error => {
  const messages = errorMessages(error);
  for (const message of messages) console.error(`[data-lint] Error   ${message}`);
  process.exitCode = 1;
});
