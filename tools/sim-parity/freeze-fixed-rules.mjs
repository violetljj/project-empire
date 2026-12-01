import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { gzipSync } from 'node:zlib';
import { fixedCases, fixtureDirectory, formatVersion, registrySource, sha256, traceSummary } from './fixed-rules-fixtures.mjs';

const { values } = parseArgs({ options: {
  from: { type: 'string', default: 'tools/sim-parity/out' },
  out: { type: 'string', default: fixtureDirectory },
} });
const source = resolve(values.from);
const output = resolve(values.out);

// Validate and assemble every recording before updating the fixture directory.
const registry = pack('registry.json.gz', readFileSync(join(source, registrySource)));
JSON.parse(registry.bytes.toString('utf8'));
const cases = fixedCases.map(spec => {
  const original = readFileSync(join(source, spec.source));
  const { config, hashes, commandLog, auditEndgame, gameOver } = JSON.parse(original.toString('utf8'));
  const trace = { config, hashes, commandLog, auditEndgame, gameOver };
  const summary = traceSummary(spec, trace);
  const packed = pack(`${spec.id}.json.gz`, Buffer.from(JSON.stringify(trace) + '\n'));
  return { ...packed, entry: { ...spec, ...summary, sourceSha256: sha256(original), ...packed.entry } };
});
const manifest = { version: formatVersion,
  registry: { source: registrySource, ...registry.entry }, cases: cases.map(item => item.entry) };

mkdirSync(output, { recursive: true });
for (const item of [registry, ...cases]) writeFileSync(join(output, item.entry.file), item.gzip);
writeFileSync(join(output, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
const ticks = fixedCases.reduce((total, entry) => total + entry.ticks, 0);
const compressed = [registry, ...cases].reduce((total, item) => total + item.gzip.length, 0);
console.log(`Froze ${cases.length} traces, ${ticks} ticks, ${ticks + cases.length} boundaries, ${compressed} compressed bytes in ${output}`);
console.log(`Registry SHA-256 ${registry.entry.sha256}`);

function pack(file, bytes) {
  const gzip = gzipSync(bytes, { level: 9 });
  return { bytes, gzip, entry: { file, bytes: bytes.length, sha256: sha256(bytes),
    gzipBytes: gzip.length, gzipSha256: sha256(gzip) } };
}
