import { readdir, readFile } from 'node:fs/promises';
import { dirname, join, relative } from 'node:path';
import { digest, persist } from './blackwood-source.mjs';

const [referenceFile, runRoot, reportFile, ...groups] = process.argv.slice(2);
if (!referenceFile || !runRoot || !reportFile || !groups.length) {
  throw Error('Usage: node bench/oracle-windows.mjs reference.ndjson runsDir result.json group[:expectedRounds] ...');
}
const bytes = await readFile(referenceFile);
const reference = bytes.toString('utf8').trimEnd().split(/\r?\n/).map(line => JSON.parse(line));
const protocol = JSON.parse(await readFile(join(dirname(referenceFile),'reference.json')));
if (protocol.seriesSha256 !== digest(bytes) || reference.some((r,i)=>r.tick!==i)) throw Error('Invalid reference trace');
const archiveEnd = protocol.archiveRange[1], target = reference.at(-1).tick;
const problems = [], runs = [];
for (const groupSpec of groups) {
  const [group, count] = groupSpec.split(':');
  const base = join(runRoot, group);
  const dirs = (await readdir(base,{withFileTypes:true}))
    .filter(entry => entry.isDirectory() && /^round-\d+$/.test(entry.name))
    .map(entry => entry.name).sort();
  if (!dirs.length || (count && dirs.length !== Number(count))) problems.push(group+' has unexpected round count '+dirs.length);
  for (const dir of dirs) {
    const path = join(base,dir,'run.json');
    const record = JSON.parse(await readFile(path,'utf8'));
    const host = JSON.parse(await readFile(join(base,dir,'host.json'),'utf8'));
    const sim = record.simulation;
    if (!sim || !Array.isArray(sim.ticks)) throw Error('Missing window tick trace at '+path);
    const start = sim.startTick;
    const rows = [{tick:start,stateHash:sim.startHash}, ...sim.ticks];
    let firstMismatch = null, matches = 0;
    for (let i = 0; i < rows.length; i++) {
      const tick = start+i, expected = reference[tick], actual = rows[i];
      if (!expected || tick !== actual.tick || expected.stateHash !== actual.stateHash) {
        firstMismatch ??= {tick, expected:expected?.stateHash??null, actualTick:actual.tick, actual:actual.stateHash};
      } else matches++;
    }
    const last = rows.at(-1);
    const decisionsAtStart = sim.aiDecisionsAtStart;
    const decisions = last.aiDecisions?.map((count, seat) => count - decisionsAtStart?.[seat]) ?? [];
    const displayed = record.frames?.map(frame => frame.simTick) ?? [];
    const validFrames = displayed.length > 1 && displayed[0] >= start && displayed.at(-1) > displayed[0] &&
      displayed.every((tick, i) => Number.isInteger(tick) && tick <= sim.finalTick && (i === 0 || tick >= displayed[i-1]));
    const requiredStart = group.includes('full') ? 0 : archiveEnd;
    const ok = !firstMismatch && validFrames && decisions.length === 6 && decisions.every(n => n > 0) &&
      start === requiredStart && sim.finalTick === target &&
      sim.targetTps === 20 && sim.revision === protocol.revision && sim.replaySha256 === protocol.recordingSha256 &&
      last.tick === sim.finalTick && last.stateHash === sim.finalHash && rows.length === target-start+1;
    const audit = {path:relative(runRoot,path).replaceAll('\\','/'), start, end:sim.finalTick, verifiedBoundaries:matches,
      expectedBoundaries:target-requiredStart+1, endHash:sim.finalHash, firstMismatch, decisionsBySeat:decisions,
      displayedTickRange:[displayed[0],displayed.at(-1)], displayedDistinctTicks:new Set(displayed).size,
      frames:displayed.length, ticksRemainingAtDeadline:sim.finalTick-sim.lastRenderedTickAtDeadline,
      executableSha256:host.executableSha256, sceneSha256:host.sceneSha256, passed:ok};
    runs.push(audit);
    if (!ok) problems.push('Window trace failed: '+audit.path);
  }
}
const distinct = key => new Set(runs.map(run => JSON.stringify(run[key]))).size;
const result = {passed:!problems.length, problems, referenceSha256:digest(bytes),
  executableBuilds:distinct('executableSha256'), sceneBuilds:distinct('sceneSha256'), runs};
await persist(reportFile,JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
if (!result.passed) process.exitCode=1;
