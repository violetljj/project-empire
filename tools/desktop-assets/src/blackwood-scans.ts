import { createHash } from 'node:crypto';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';

const base = 'https://dl.polyhaven.org/file/ph-assets/Models/';
const scans = {
  boulder_01: ['26e2eef4a1f68c9557c65cd375b21d6c', '27a19fa031d8b4c3a09261f19c444dc5',
    'd632159982cc3121ed3d69b89a122146', '25f8a843f13369d56d37f49db05ea8c3', '0c4da644d901144b53e4fe2446f3c389'],
  rock_face_02: ['f4c7eefa474143b14312409cad4fb4b8', 'add01c9b573fdddd688acb6378c78c3b',
    '9e59b31d77e404500effa446e790f8fb', '8f3731e5c8e4e5c7f5de983353cf3ee3', 'af2e17bb469b499dc14765dc13ad30ae'],
} as const;

const digest = (bytes: Uint8Array) => createHash('md5').update(bytes).digest('hex');

async function getScanFile(target: string, source: string, expected: string) {
  try {
    if (digest(await readFile(target)) === expected) return;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
  }
  const response = await fetch(base + source, { signal: AbortSignal.timeout(90_000) });
  if (!response.ok) throw new Error(`Poly Haven ${source} returned HTTP ${response.status}`);
  const data = new Uint8Array(await response.arrayBuffer());
  if (digest(data) !== expected) throw new Error(`Poly Haven ${source} differs from the recorded version`);
  await mkdir(dirname(target), { recursive: true });
  const temporary = `${target}.${process.pid}.tmp`;
  try {
    await writeFile(temporary, data, { flag: 'wx' });
    await rename(temporary, target);
  } finally {
    await rm(temporary, { force: true });
  }
}

export async function fetchBlackwoodScans(target: string, ids: readonly string[]) {
  const wanted = ids.length === 0 ? Object.keys(scans) : [
    ...(ids.includes('v2_rock') ? ['boulder_01'] : []),
    ...(ids.includes('v2_cliff_block') ? ['rock_face_02'] : []),
  ];
  await Promise.all(wanted.map(async name => {
    const checksums = scans[name as keyof typeof scans];
    const [gltf, binary, arm, diffuse, normal] = checksums;
    await Promise.all([
      getScanFile(resolve(target, name, `${name}_1k.gltf`), `gltf/1k/${name}/${name}_1k.gltf`, gltf),
      getScanFile(resolve(target, name, `${name}.bin`), `gltf/8k/${name}/${name}.bin`, binary),
      ...([['arm', arm], ['diff', diffuse], ['nor_gl', normal]] as const).map(([channel, checksum]) => {
        const image = `${name}_${channel}_1k.jpg`;
        return getScanFile(resolve(target, name, 'textures', image), `jpg/1k/${name}/${image}`, checksum);
      }),
    ]);
  }));
}
