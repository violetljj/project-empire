import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { createRequire } from 'node:module';
import { parseArgs } from 'node:util';
import { build } from 'esbuild';
import { blob, digest, history, persist, repo, revision } from '../../bench/blackwood-source.mjs';

const { values } = parseArgs({ options: {
  history: { type: 'string', default: history }, output: { type: 'string' },
} });
const input = resolve(values.history);
const output = resolve(values.output ?? join(input, 'terrain'));
const [states, fixtureBytes, protocolBytes] = await Promise.all(
  ['fog.bin', 'fixture.json', 'protocol.json'].map(name => readFile(join(input, name))),
);
const fixture = JSON.parse(fixtureBytes), protocol = JSON.parse(protocolBytes);
const { width, height, poseInterval: interval } = fixture;
const frames = Math.round(fixture.path.seconds / interval) + 1;
if (protocol.revision !== revision || protocol.fixtureSha256 !== digest(fixtureBytes) ||
    states.length !== frames * width * height || protocol.viewer !== 0 ||
    (frames - 1) * interval * 20 !== protocol.sampleTicks[1] - protocol.sampleTicks[0])
  throw Error('Replay, samples, and terrain dimensions must match the recorded PlayerView');
const path = 'packages/client/src/render/terrain-fog.ts';
const source = blob(path);
const client = createRequire(join(repo, 'packages/client/package.json'));
const compiled = await build({
  stdin: { contents: source.toString(), loader: 'ts', resolveDir: repo },
  bundle: true, write: false, format: 'esm', platform: 'node',
  alias: { three: client.resolve('three') },
});
const { createTerrainFog } = await import('data:text/javascript;base64,' +
  Buffer.from(compiled.outputFiles[0].contents).toString('base64'));
const fog = createTerrainFog(width, height);
const layers = [];
for (let index = 0; index < frames; index++) {
  const offset = index * width * height;
  const frame = states.subarray(offset, offset + width * height);
  if (frame.some(state => state > 2)) throw Error('Invalid tile visibility in frame ' + index);
  fog.updateFog(frame);
  fog.stepFog(interval);
  layers.push(Buffer.from(fog.fogTexture.image.data));
}
fog.fogTexture.dispose();
const rgba = Buffer.concat(layers);
const metadata = {
  width, height, frames, interval, viewer: protocol.viewer, sampleTicks: protocol.sampleTicks,
  revision, replaySha256: protocol.replaySha256, fieldSourceSha256: digest(source),
  gridSha256: digest(states), sha256: digest(rgba), layout: 'layer-major, x + z * width, RGBA8 linear',
};
await persist(join(output, 'fog.rgba'), rgba);
await persist(join(output, 'fog.json'), JSON.stringify(metadata, null, 2) + '\n');
console.log(JSON.stringify(metadata));
