import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { ASSET_TRI_BUDGETS, TEAM_COLOR_MATERIAL_NAME } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { inspectGlbHeader, parseGlbJsonHeader, runValidator } from '../src/cli.js';
import { readBuildingAtlas } from '../src/glb.js';
import type { Node } from '../src/placement.js';

function triangleGlb({ triangles = 1, minY = 0, material = TEAM_COLOR_MATERIAL_NAME, padding = 0,
  nodes = [{ mesh: 0 }] as Node[], uv = false } = {}) {
  const indexCount = 3 * triangles;
  const bin = Buffer.alloc(36 + Math.ceil(indexCount * 2 / 4) * 4 + padding);
  const positions = [0, minY, 0, 1, minY, 0, 0, 1, 1];
  positions.forEach((value, i) => bin.writeFloatLE(value, i * 4));
  for (let i = 0; i < indexCount; i++) bin.writeUInt16LE(i % 3, 36 + i * 2);
  const json = Buffer.from(JSON.stringify({
    asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes,
    meshes: [{ primitives: [{ attributes: { POSITION: 0, TEXCOORD_0: uv ? 2 : undefined }, indices: 1, material: 0 }] }],
    buffers: [{ byteLength: bin.length }],
    bufferViews: [{ buffer: 0, byteLength: 36 }, { buffer: 0, byteOffset: 36, byteLength: indexCount * 2 }],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, minY, 0], max: [1, 1, 1] },
      { bufferView: 1, componentType: 5123, count: indexCount, type: 'SCALAR' },
      ...(uv ? [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC2' }] : []),
    ],
    materials: [{ name: material }],
  }));
  const paddedJson = Buffer.alloc(Math.ceil(json.length / 4) * 4, 0x20);
  json.copy(paddedJson);
  const header = Buffer.alloc(20);
  header.write('glTF');
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(20 + paddedJson.length + 8 + bin.length, 8);
  header.writeUInt32LE(paddedJson.length, 12);
  header.write('JSON', 16);
  const binHeader = Buffer.alloc(8);
  binHeader.writeUInt32LE(bin.length);
  binHeader.write('BIN', 4);
  return Buffer.concat([header, paddedJson, binHeader, bin]);
}

type Model = { id: string; bytes: Buffer; expectedAnimations?: string[] };

async function withModels(models: Model[], test: (root: string) => Promise<void>) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'empire-validator-'));
  try {
    const assets = path.join(root, 'assets');
    await fs.mkdir(assets);
    const entries = [];
    for (const { id, bytes, expectedAnimations } of models) {
      await fs.writeFile(path.join(assets, id + '.glb'), bytes);
      entries.push({ id, logicalKey: id, url: '/assets/' + id + '.glb', category: 'resource',
        footprintTiles: [1, 1], expectsTeamColor: true, expectedAnimations });
    }
    await fs.writeFile(path.join(assets, 'manifest.json'), JSON.stringify({
      formatVersion: 1, generatedAt: '2026-01-01T00:00:00Z', models: entries,
    }));
    await test(root);
  } finally {
    await fs.rm(root, { recursive: true });
  }
}

async function checkCli(root: string, args: string[]) {
  const lines: string[] = [];
  const capture = (...values: unknown[]) => { lines.push(values.join(' ')); };
  const stdout = vi.spyOn(console, 'log').mockImplementation(capture);
  const stderr = vi.spyOn(console, 'error').mockImplementation(capture);
  try {
    const code = await runValidator(args, root);
    return { code, output: lines.join('\n') };
  } finally {
    stdout.mockRestore();
    stderr.mockRestore();
  }
}

it('inspects a valid model while reading only the GLB header and JSON', async () => {
  const bytes = triangleGlb({ padding: 1024 * 1024 });
  await withModels([{ id: 'triangle', bytes }], async (root) => {
    const file = path.join(root, 'assets', 'triangle.glb');
    const handle = await fs.open(file, 'r');
    const prototype = Object.getPrototypeOf(handle) as typeof handle;
    await handle.close();
    const read = vi.spyOn(prototype, 'read');
    try {
      expect(await inspectGlbHeader(file)).toMatchObject({ triangles: 1, bounds: { minY: 0, sizeX: 1, sizeZ: 1 } });
      const reads = await Promise.all(read.mock.results.map(result => result.value));
      expect(reads.reduce((sum, result) => sum + result.bytesRead, 0)).toBe(20 + bytes.readUInt32LE(12));
    } finally {
      read.mockRestore();
    }
  });
});

it('checks the full mounted envelope without forgiving displaced or repeated meshes', async () => {
  const hub = triangleGlb({ minY: -1, nodes: [
    { translation: [0, 0.5, 0], children: [1] }, { mesh: 0, translation: [0, 0.5, 0] },
  ] });
  const raised = triangleGlb({ nodes: [{ mesh: 0, translation: [0, 0.6, 0] }] });
  const pair = triangleGlb({ nodes: [{ mesh: 0, children: [1] },
    { mesh: 0, rotation: [0, 1, 0, 0], scale: [2, 1, 1] }] });
  await withModels([{ id: 'hub', bytes: hub }, { id: 'raised', bytes: raised },
    { id: 'pair', bytes: pair }], async root => {
    expect((await checkCli(root, ['--only', 'hub'])).code).toBe(0);
    expect((await checkCli(root, ['--only', 'raised'])).output).toContain('Pivot not grounded');
    expect(await inspectGlbHeader(path.join(root, 'assets', 'pair.glb'))).toMatchObject({
      triangles: 2, bounds: { sizeX: 3, sizeZ: 2, minY: 0 },
    });
  });
});

it.each([
  ['magic', 0, 0, /magic/i],
  ['glTF version', 4, 1, /version/i],
  ['first chunk type', 16, 0, /JSON/i],
  ['out-of-bounds JSON length', 12, 0xfffffffc, /JSON|length/i],
  ['declared length too small for JSON', 8, 20, /length|JSON/i],
] as const)('rejects invalid %s', async (_description, offset, value, diagnosis) => {
  const bytes = triangleGlb();
  bytes.writeUInt32LE(value, offset);
  await withModels([{ id: 'broken', bytes }], async (root) => {
    await expect(parseGlbJsonHeader(path.join(root, 'assets', 'broken.glb'))).rejects.toThrow(diagnosis);
  });
});

it('rejects a truncated BIN chunk even when the entire JSON chunk is present', async () => {
  await withModels([{ id: 'truncated', bytes: triangleGlb().subarray(0, -4) }], async (root) => {
    await expect(parseGlbJsonHeader(path.join(root, 'assets', 'truncated.glb'))).rejects.toThrow(/truncat|length|size/i);
  });
});

it('reads only geometry and the three PNG headers and rejects out-of-range atlas views', async () => {
  const mapSize = 1024 * 128;
  const geometrySize = 32;
  const binSize = geometrySize + mapSize * 3;
  const maps = [0, 1, 2].map(i => ({ buffer: 0, byteOffset: geometrySize + i * mapSize, byteLength: mapSize }));
  const doc = { images: maps.map((_, i) => ({ bufferView: i + 1 })),
    bufferViews: [{ buffer: 0, byteLength: geometrySize }, ...maps] };
  const json = JSON.stringify(doc);
  const size = Math.ceil(json.length / 4) * 4;
  const base = 28 + size;
  const bytes = Buffer.alloc(base + binSize);
  bytes.write('glTF');
  bytes.writeUInt32LE(2, 4);
  bytes.writeUInt32LE(bytes.length, 8);
  bytes.writeUInt32LE(size, 12);
  bytes.write('JSON' + json.padEnd(size), 16);
  bytes.writeUInt32LE(binSize, base - 8);
  bytes.write('BIN', base - 4);
  for (const [i, view] of maps.entries()) bytes.fill(i + 1, base + view.byteOffset, base + view.byteOffset + 24);
  await withModels([{ id: 'building', bytes }], async root => {
    const file = path.join(root, 'assets', 'building.glb');
    const handle = await fs.open(file, 'r');
    const prototype = Object.getPrototypeOf(handle) as typeof handle;
    await handle.close();
    const read = vi.spyOn(prototype, 'read');
    try {
      const result = await readBuildingAtlas(file);
      expect(result.bytes.length).toBe(geometrySize);
      expect(result.headers).toEqual([1, 2, 3].map(value => Buffer.alloc(24, value)));
      const reads = await Promise.all(read.mock.results.map(result => result.value));
      expect(reads.reduce((sum, result) => sum + result.bytesRead, 0)).toBe(base + geometrySize + 3 * 24);
    } finally { read.mockRestore(); }
    maps[2]!.byteOffset++;
    bytes.write(JSON.stringify(doc), 20);
    await fs.writeFile(file, bytes);
    await expect(readBuildingAtlas(file)).rejects.toThrow(/outside BIN/);
  });
});

it('reuses no model verdict and observes equal-length manifest replacements', async () => {
  const original = triangleGlb();
  await withModels([{ id: 'changed', bytes: original }], async root => {
    const args = ['--only', 'changed', '-q'];
    const dir = path.join(root, 'assets');
    const file = path.join(dir, 'changed.glb');
    const manifest = path.join(dir, 'manifest.json');
    const text = await fs.readFile(manifest, 'utf8');
    expect((await checkCli(root, args)).code).toBe(0);
    await fs.writeFile(file, Buffer.alloc(original.length));
    expect((await checkCli(root, args)).output).toContain('Invalid GLB magic');
    await fs.writeFile(file, original);
    await fs.writeFile(manifest, text.replace('changed', 'renamed'));
    expect((await checkCli(root, args)).output).toContain('Unknown asset IDs');
    await fs.writeFile(manifest, text);
    expect((await checkCli(root, args)).code).toBe(0);
  });
});

it('reports desktop density without rejecting a valid mesh or waiving UV checks', async () => {
  await withModels([{ id: 'dense', bytes: triangleGlb() }], async root => {
    const file = path.join(root, 'assets', 'models', 'v2', 'dense.glb');
    const manifest = path.join(root, 'assets', 'manifest.json');
    await fs.mkdir(path.dirname(file), { recursive: true });
    const text = await fs.readFile(manifest, 'utf8');
    await fs.writeFile(manifest, text.replace('/assets/dense.glb', '/assets/models/v2/dense.glb'));
    const warning = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      await fs.writeFile(file, triangleGlb({ triangles: 4501, uv: true }));
      expect((await checkCli(root, ['-q'])).code).toBe(0);
      expect(warning).toHaveBeenCalledWith(expect.stringContaining('4501 triangles vs 4500'));
      await fs.writeFile(file, triangleGlb({ triangles: 4501 }));
      expect((await checkCli(root, ['-q'])).output).toContain('contiguous UV sets');
    } finally {
      warning.mockRestore();
    }
  });
});

it('reports budget, grounding, team material and animation errors in quiet mode', async () => {
  const limit = ASSET_TRI_BUDGETS.resource.hardLimit;
  await withModels([
    { id: 'valid', bytes: triangleGlb() },
    { id: 'invalid', bytes: triangleGlb({ triangles: limit + 1, minY: 0.25, material: 'Plain' }), expectedAnimations: ['idle'] },
  ], async (root) => {
    const { code, output } = await checkCli(root, ['-q']);
    expect(code).toBe(1);
    expect(output).toContain('FAIL invalid');
    expect(output).toContain(`Triangles ${limit + 1} exceed hard limit ${limit}`);
    expect(output).toContain('minY=0.250');
    expect(output).toContain(TEAM_COLOR_MATERIAL_NAME);
    expect(output).toContain('Missing expected animation clip "idle"');
    expect(output).not.toContain('PASS valid');
    expect(output).toMatch(/\d\s*ms/i);
  });
});

it('limits inspection to the requested IDs in manifest order and rejects unknown IDs', async () => {
  const bytes = triangleGlb();
  await withModels([{ id: 'first', bytes }, { id: 'broken', bytes: Buffer.alloc(12) }, { id: 'last', bytes }], async (root) => {
    const all = await checkCli(root, []);
    expect(all.code).toBe(1);
    expect(all.output).toMatch(/PASS first[\s\S]+FAIL broken[\s\S]+PASS last/);
    const selected = await checkCli(root, ['--only', 'last,first']);
    expect(selected.code).toBe(0);
    expect(selected.output).toMatch(/PASS first[\s\S]+PASS last/);
    expect(selected.output).not.toContain('broken');
    const quiet = await checkCli(root, ['--quiet', '--only', 'first']);
    expect(quiet.code).toBe(0);
    expect(quiet.output.split('\n')).toHaveLength(1);
    expect(quiet.output).toMatch(/\d\s*ms/i);
    const unknown = await checkCli(root, ['--only', 'first,absent']);
    expect(unknown.code).toBe(1);
    expect(unknown.output).toContain('absent');
  });
});
