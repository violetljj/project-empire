import fs, { type FileHandle } from 'node:fs/promises';

const MAX_JSON_BYTES = 64 * 1024 * 1024;

async function readExactly(file: FileHandle, length: number, position: number): Promise<Buffer> {
  const buffer = Buffer.allocUnsafe(length);
  for (let offset = 0; offset < length;) {
    const { bytesRead } = await file.read(buffer, offset, length - offset, position + offset);
    if (bytesRead === 0) throw new Error('Truncated GLB header or chunk');
    offset += bytesRead;
  }
  return buffer;
}

export async function readGlbHeader(file: FileHandle) {
  const [header, stat] = await Promise.all([readExactly(file, 20, 0), file.stat()]);
  if (header.readUInt32LE(0) !== 0x46546c67) throw new Error('Invalid GLB magic header (expected glTF)');
  const version = header.readUInt32LE(4);
  if (version !== 2) throw new Error(`Unsupported glTF version: ${version}`);
  if (header.readUInt32LE(16) !== 0x4e4f534a) throw new Error('First GLB chunk is not JSON');
  const totalLength = header.readUInt32LE(8);
  if (totalLength !== stat.size) throw new Error(`GLB declared length ${totalLength} differs from file size ${stat.size}`);
  const jsonLength = header.readUInt32LE(12);
  if (!jsonLength || jsonLength % 4 || jsonLength > MAX_JSON_BYTES || 20 + jsonLength > totalLength) {
    throw new Error(`Invalid GLB JSON chunk length: ${jsonLength}`);
  }
  const json = await readExactly(file, jsonLength, 20);
  return { doc: JSON.parse(json.toString('utf8')) as unknown, totalLength, binOffset: 20 + jsonLength };
}

interface Atlas {
  bufferViews: { buffer: number; byteOffset?: number; byteLength: number }[];
  images: { bufferView: number }[];
}

// Building QA only reads PNG signatures and dimensions. Read the geometry
// prefix and 24 bytes per map instead of copying every embedded image.
export async function readBuildingAtlas(path: string | URL) {
  const file = await fs.open(path, 'r');
  try {
    const { doc, totalLength, binOffset } = await readGlbHeader(file);
    const { images, bufferViews } = doc as Atlas;
    const bin = await readExactly(file, 8, binOffset);
    const base = binOffset + 8;
    const length = bin.readUInt32LE(0);
    if (bin.readUInt32LE(4) !== 0x004e4942 || base + length !== totalLength) throw new Error('Invalid building GLB BIN');
    if (!Array.isArray(bufferViews) || !Array.isArray(images) || (images.length !== 3 && images.length !== 4)) {
      throw new Error('Invalid building atlas views or map count');
    }
    const maps = new Set(images.map(image => image.bufferView));
    let size = 0;
    for (const [index, view] of bufferViews.entries()) {
      const start = view.byteOffset ?? 0;
      const end = start + view.byteLength;
      if (view.buffer !== 0 || !Number.isSafeInteger(start) || start < 0 ||
          !Number.isSafeInteger(view.byteLength) || view.byteLength <= 0 || end > length) {
        throw new Error('Building buffer view outside BIN chunk');
      }
      if (!maps.has(index)) size = Math.max(size, end);
    }
    const offsets = images.map(image => {
      const view = bufferViews[image.bufferView];
      if (!Number.isSafeInteger(image.bufferView) || !view || view.byteLength < 24) throw new Error('Invalid atlas PNG view');
      return base + (view.byteOffset ?? 0);
    });
    const [bytes, headers] = await Promise.all([
      readExactly(file, size, base),
      Promise.all(offsets.map(offset => readExactly(file, 24, offset))),
    ]);
    return { doc, bytes, headers, totalLength, readBytes: base + size + 24 * headers.length };
  } finally {
    await file.close();
  }
}
