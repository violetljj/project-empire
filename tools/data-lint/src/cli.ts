import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { AssetManifestSchema, type AssetManifest } from '../../../packages/contracts/src/assets.js';
import { errorMessages, lintContent } from './lint.js';

async function main(): Promise<void> {
  const { values } = parseArgs({ options: { strict: { type: 'boolean' }, help: { type: 'boolean', short: 'h' } } });
  if (values.help) {
    console.log('tsx tools/data-lint/src/cli.ts [--strict]\n默认遇到 Error 失败；--strict 同时将 Warning 计为失败。');
    return;
  }
  // Read @empire/data directly from its workspace entry so unbuilt edits are linted.
  // Dynamic loading also routes base-pack initialization errors through the reporter.
  const { BASE_CONTENT_PACK } = await import('../../../packages/data/src/index.js');
  const file = new URL('../../../packages/client/public/assets/manifest.json', import.meta.url);
  let manifest: AssetManifest | undefined;
  let missingManifest = false;
  let manifestErrors: string[] = [];
  try {
    manifest = AssetManifestSchema.parse(JSON.parse(readFileSync(file, 'utf8')));
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') missingManifest = true;
    else manifestErrors = errorMessages(error).map(message => `assets/manifest.json — ${message}`);
  }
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
  console.log(`[data-lint] ${report.errors.length} Error · ${report.warnings.length} Warning${values.strict ? ' (--strict)' : ''}`);
  if (report.errors.length || (values.strict && report.warnings.length)) process.exitCode = 1;
}

main().catch(error => {
  const messages = errorMessages(error);
  for (const message of messages) console.error(`[data-lint] Error   ${message}`);
  process.exitCode = 1;
});
