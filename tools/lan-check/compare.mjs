import { readFile } from 'node:fs/promises';
import { compareReports } from './checkpoints.mjs';
import { ComparisonIssue, describeMatch } from './field-flow.mjs';

async function run() {
  const files = process.argv.slice(2);
  if (files.length !== 2) throw new ComparisonIssue('node tools/lan-check/compare.mjs <房主报告.json> <访客报告.json>');
  const records = await Promise.all(files.map(async name => {
    try {
      const result = JSON.parse(await readFile(name, 'utf8'));
      if (result.runMode === 'fresh' && result.checkpoints?.length === 1) return result;
    } catch { /* Do not echo arbitrary input paths or report contents. */ }
    throw new ComparisonIssue('请使用两端分别实跑生成的单席报告。');
  }));
  const match = compareReports(records);
  console.log(describeMatch(match));
  console.log('只核对本场已记录的回合，不证明两机所在网络、直连或画面延迟。');
}

run().catch(error => {
  console.error(error instanceof ComparisonIssue ? error.message : '报告格式不正确，请用复核包重新生成。');
  process.exitCode = 1;
});
