import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { tryLinkExport } from './share.js';

export async function optionalRead(path: string): Promise<Buffer | undefined> {
  try {
    return await readFile(path);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return undefined;
    throw error;
  }
}

export function sha(bytes: Uint8Array): string {
  return createHash('sha256').update(bytes).digest('hex');
}

export async function publish(path: string, data: Uint8Array | string) {
  await mkdir(dirname(path), { recursive: true });
  const stage = path + '.' + randomUUID() + '.tmp';
  try {
    if (!await tryLinkExport(path, data, stage)) await writeFile(stage, data, { flag: 'wx' });
    await rename(stage, path);
  } finally {
    try {
      await unlink(stage);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    }
  }
}
