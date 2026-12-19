import { fixtureDirectory, readManifest, readPayload } from '../../sim-parity/fixed-rules-fixtures.mjs';

// Fast integrity pass only; actual replay belongs to smart and the gates.
const files = new Set(process.argv.slice(2));
const manifest = readManifest();
const all = files.delete('manifest.json');
for (const entry of [manifest.registry, ...manifest.cases]) {
  if (files.delete(entry.file) || all) readPayload(fixtureDirectory, entry);
}
if (files.size) throw new Error('未登记的冻结夹具：' + [...files].join(', '));
