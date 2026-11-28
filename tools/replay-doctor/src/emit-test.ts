import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, isAbsolute, relative, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';
import type { ReplayDocument } from '../../../packages/contracts/dist/index.js';

/** Embed the recording so the regression uses the same bootstrap and checks as the CLI. */
export async function emitTest(replay: ReplayDocument, path: string): Promise<void> {
  const output = resolve(path);
  const playback = fileURLToPath(new URL('./playback.js', import.meta.url));
  const modulePath = relative(dirname(output), playback).split(sep).join('/');
  const specifier = isAbsolute(modulePath) ? pathToFileURL(playback).href
    : modulePath.startsWith('.') ? modulePath : './' + modulePath;
  const payload = gzipSync(JSON.stringify(replay)).toString('base64');
  const source = `import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import { prepareCompatible, verify } from ${JSON.stringify(specifier)};

const recording = '${payload}';

it('reproduces every recorded state checksum', async () => {
  const replay = await prepareCompatible(JSON.parse(gunzipSync(Buffer.from(recording, 'base64')).toString('utf8')));
  const { checked, first, mismatches } = verify(replay);
  expect(checked, 'recorded checksums').toBeGreaterThan(0);
  expect(first, 'first divergent checkpoint').toBeUndefined();
  expect(mismatches).toBe(0);
});
`;
  await mkdir(dirname(output), { recursive: true });
  await writeFile(output, source, { encoding: 'utf8', flag: 'wx' });
}
