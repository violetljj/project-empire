import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, readdir, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { availableParallelism } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { checkGuardRanks, guardActions, guardFrames } from './guard-frames.mjs';
import { checkGuardTravel } from './guard-footing.mjs';
import vanguardIds from '../src/v2/vanguard.json' with { type: 'json' };
import { Worker } from 'node:worker_threads';
import { checkWorkerFrames } from './worker-frames.mjs';

// New direct bakes must ship their own four LODs and pose receipts.
// Reuse the exact production IDs, never include an unreleased role by prefix.
const roster = JSON.parse(await readFile(new URL('./remake-plan.json', import.meta.url), 'utf8'));
const issued = new Set([...roster.flatMap(row => row.ids), ...vanguardIds]);
const founding = /^v2_(?:spearman|archer|shield_swordsman|militia|knight|templar_paladin|royal_longbowman|halberdier|pavise_warden|scout_cavalry|king|monk|hussar_raider|heavy_crossbowman|skirmisher)_west_europe$/u;
const isGuard = id => issued.has(id) || founding.test(id);
const root = fileURLToPath(new URL('../../../', import.meta.url));
const authoring = resolve(process.env.EMPIRE_AUTHORING_ROOT || join(root, 'packages/assets-gen/blender/v2/authoring'), 'desktop');
const legacy = join(root, 'packages/assets-gen/vat/results');
const sharp = createRequire(new URL('../../../tools/desktop-assets/package.json', import.meta.url))('sharp');

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
// The dispatch process and building-only sessions do not evaluate any poses.
// Load Three only in the lane that actually inspects a VAT.
let runtime;
function vatRuntime() {
  return runtime ??= Promise.all([
    import('../../client/node_modules/three/build/three.module.js'),
    import('../../client/node_modules/three/examples/jsm/loaders/GLTFLoader.js'),
    import('./vat-pose.mjs'),
  ]);
}

async function referenceBytes(path, expected, legacyId) {
  let cached;
  try { cached = await readFile(path); }
  catch (error) { if (error.code !== 'ENOENT' || !legacyId) throw error; }
  if (cached && sha256(cached) === expected) return cached;
  if (!legacyId) throw new Error('VAT sourceSha256 differs from the reference GLB');
  // These three archives were baked from the unpacked desktop conversion of the
  // tracked browser GLBs. Regenerate only the requested bytes in task scratch.
  const { tsImport } = await import('tsx/esm/api');
  const { browserAssets, convertModels } = await tsImport('../../../tools/desktop-assets/src/pipeline.ts', import.meta.url);
  const file = `models/units/${legacyId}.glb`;
  const tmp = join(root, 'tmp');
  await mkdir(tmp, { recursive: true });
  const target = await mkdtemp(join(tmp, 'vat-validation-'));
  try {
    const result = await convertModels({ source: browserAssets, target, files: [file], force: true });
    if (result.failures.length) throw new Error(result.failures.join('\n'));
    const source = await readFile(join(target, file));
    if (sha256(source) !== expected) throw new Error(`desktop conversion of ${file} differs from VAT sourceSha256 ${expected}`);
    return source;
  } finally {
    await rm(target, { recursive: true, force: false });
  }
}

export function checkSingleMesh(bytes, gltf, meta) {
  const prim = gltf.meshes[0]?.primitives[0];
  const desktop = meta.assetId.startsWith('v2_');
  if (!desktop) return; // The three historical VAT research archives are independent of the desktop roster.
  if (meta.primitives.length === 1 && prim?.extras?.empireTeamColorAttribute !== 'COLOR_0.r' &&
      !gltf.materials?.some(mat => mat.name === 'MAT_TEAM_COLOR' || mat.name === 'MAT_VAT_ATLAS')) return;
  const bind = meta.primitives[0];
  const node = gltf.nodes[bind?.node];
  const meshNodes = gltf.nodes.filter(entry => entry.mesh !== undefined);
  const material = gltf.materials?.[0];
  const guard = isGuard(meta.assetId);
  if (gltf.meshes.length !== (guard ? 4 : 1) || gltf.meshes[0].primitives.length !== 1 || gltf.materials.length !== 1 ||
      material?.name !== 'MAT_VAT_ATLAS' || material.doubleSided !== false ||
      meshNodes.length !== 1 || node !== meshNodes[0] || node?.mesh !== 0 || prim.material !== 0 ||
      meta.primitives.length !== 1 || bind.mesh !== 0 || bind.primitive !== 0 || bind.vertexOffset !== 0 ||
      bind.vertexCount !== meta.vertices || bind.positionAccessor !== prim.attributes.POSITION ||
      bind.isTeamColor !== false || bind.teamColorAttribute !== 'COLOR_0.r' ||
      prim.extras?.empireTeamColorAttribute !== 'COLOR_0.r') {
    throw new Error('Expected one mesh, one material and one VAT binding with a COLOR_0.r team mask');
  }
  function accessor(index, type) {
    const acc = gltf.accessors[index];
    const view = gltf.bufferViews[acc?.bufferView];
    if (acc?.type !== type || !view || view.buffer !== 0 || acc.sparse || view.byteStride ||
        ![view.byteOffset ?? 0, acc.byteOffset ?? 0].every(n => Number.isSafeInteger(n) && n >= 0)) {
      throw new Error('Expected a packed atlas mesh accessor');
    }
    return { acc, offset: 28 + bytes.readUInt32LE(12) + (view.byteOffset ?? 0) + (acc.byteOffset ?? 0) };
  }
  const color = accessor(prim.attributes.COLOR_0, 'VEC4');
  if (!Number.isSafeInteger(meta.vertices) || meta.vertices <= 0 || color.offset + 4 * meta.vertices > bytes.length ||
      color.acc.count !== meta.vertices || color.acc.componentType !== 5121 || color.acc.normalized !== true) {
    throw new Error('Expected one normalized RGBA8 mask value per vertex');
  }
  const mask = new Uint8Array(meta.vertices);
  for (let i = 0; i < mask.length; i++) {
    const value = bytes.readUInt32LE(color.offset + 4 * i);
    if (value !== 0xffffff00 && value !== 0xffffffff) throw new Error('Expected COLOR_0.r to be 0 or 1');
    mask[i] = value & 255;
  }
  if (!mask.includes(0) || !mask.includes(255)) throw new Error('Expected both team and ordinary vertices');
  if (guard) checkGuardRanks(bytes, gltf, prim, accessor, mask);
  const indices = accessor(prim.indices, 'SCALAR');
  const indexType = indices.acc.componentType;
  if (![5123, 5125].includes(indexType) || (prim.mode ?? 4) !== 4 ||
      !Number.isSafeInteger(indices.acc.count) || indices.acc.count % 3 !== 0) {
    throw new Error('Expected indexed triangles on the atlas mesh');
  }
  const at = i => indexType === 5123 ? bytes.readUInt16LE(indices.offset + 2 * i) : bytes.readUInt32LE(indices.offset + 4 * i);
  const { empireFrontVertices: frontVertices, empireFrontTriangles: frontTriangles } = prim.extras;
  if (!Number.isInteger(frontVertices) || frontVertices <= 0 || frontVertices > meta.vertices ||
      !Number.isInteger(frontTriangles) || frontTriangles <= 0 || frontTriangles * 3 > indices.acc.count) {
    throw new Error('Invalid original vertex or triangle count for the single-sided atlas');
  }
  const format = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
  const stable = ['POSITION', 'JOINTS_0', 'WEIGHTS_0', 'TEXCOORD_0', 'TEXCOORD_1', 'COLOR_0']
    .filter(name => prim.attributes[name] !== undefined)
    .map(name => {
      const index = prim.attributes[name];
      const type = gltf.accessors[index].type;
      const { acc, offset } = accessor(index, type);
      return { offset, stride: format[type] * ({ 5121: 1, 5123: 2, 5126: 4 }[acc.componentType]) };
    });
  const n = accessor(prim.attributes.NORMAL, 'VEC3').offset;
  const t = accessor(prim.attributes.TANGENT, 'VEC4').offset;
  if (n + 12 * meta.vertices > bytes.length || t + 16 * meta.vertices > bytes.length ||
      stable.some(({ offset, stride }) => !stride || offset + stride * meta.vertices > bytes.length)) {
    throw new Error('Truncated vertex stream');
  }
  const vertexKey = (i, back) => {
    const attributes = stable.map(({ offset, stride }) => bytes.toString('hex', offset + i * stride, offset + (i + 1) * stride));
    const sign = back ? -1 : 1;
    for (let axis = 0; axis < 3; axis++) {
      attributes.push(sign * bytes.readFloatLE(n + 12 * i + 4 * axis), bytes.readFloatLE(t + 16 * i + 4 * axis));
    }
    attributes.push(sign * bytes.readFloatLE(t + 16 * i + 12));
    return attributes.join('/');
  };
  // Most meshes have no back triangles at all. Always validate every index
  // and mask, but only build the exact mirror multiset if it will be queried.
  const hasBacks = frontTriangles * 3 < indices.acc.count;
  const vertexKeys = hasBacks ? Array.from({ length: meta.vertices }, (_, i) => vertexKey(i, i >= frontVertices)) : [];
  const fronts = new Map();
  for (let i = 0; i < indices.acc.count; i += 3) {
    const a = at(i), b = at(i + 1), c = at(i + 2);
    if (mask[a] === undefined || mask[a] !== mask[b] || mask[a] !== mask[c]) throw new Error('A triangle mixes team and ordinary vertices');
    const back = i >= frontTriangles * 3;
    if ((a >= frontVertices) !== back || (b >= frontVertices) !== back || (c >= frontVertices) !== back) {
      throw new Error('Front and back vertices must be disjoint');
    }
    if (!hasBacks) continue;
    const key = [vertexKeys[a], vertexKeys[back ? c : b], vertexKeys[back ? b : c]].join('|');
    const count = fronts.get(key) ?? 0;
    if (back && count === 0) throw new Error('Back triangle has no matching reversed, normal-flipped front');
    fronts.set(key, count + (back ? -1 : 1));
  }
}

function checkWildHorse(gltf, meta) {
  if (!/^v2_wild_horse(?:_chestnut|_gray)?$/u.test(meta.assetId)) return;
  const [mesh] = gltf.meshes;
  const primitive = mesh?.primitives[0];
  const binding = meta.primitives[0];
  if (gltf.meshes.length !== 1 || mesh.primitives.length !== 1 || gltf.materials.length !== 1 ||
      gltf.materials[0].doubleSided === true || Object.keys(primitive.attributes).some(key => key.startsWith('COLOR_')) ||
      meta.primitives.length !== 1 || binding.mesh !== 0 || binding.primitive !== 0 ||
      binding.vertexOffset !== 0 || binding.vertexCount !== meta.vertices || binding.isTeamColor ||
      meta.fps !== 30 || meta.atlas.vertexLanes !== 1) throw new Error('Invalid neutral wild horse mesh or VAT layout');
  const faces = gltf.accessors[primitive.indices].count / 3;
  if (!Number.isSafeInteger(faces) || faces <= 0) throw new Error('Invalid wild horse triangle count');
  if (faces > 2800) console.warn(`[art-review] ${meta.assetId}: ${faces} triangles vs 2800 reference`);
  const clips = ['idle', 'walk', 'run', 'death'];
  if (meta.clips.length !== clips.length || gltf.animations.length !== clips.length ||
      !meta.clips.every((clip, i) => clip.name === clips[i] && clip.loopByDefault === (clip.name !== 'death'))) {
    throw new Error('Wild horse must have looping idle, walk and run, and a one-shot death');
  }
}

async function animatedGeometry(bytes, meta, GLTFLoader) {
  // Keep the original geometry, skins, transforms and samplers. Images and materials
  // are irrelevant to skinning, and GLTFLoader can then evaluate this GLB in Node.
  const end = 20 + bytes.readUInt32LE(12);
  const json = JSON.parse(bytes.toString('utf8', 20, end));
  checkSingleMesh(bytes, json, meta);
  checkWildHorse(json, meta);
  for (const mesh of json.meshes) for (const primitive of mesh.primitives) delete primitive.material;
  for (const key of ['materials', 'images', 'textures', 'samplers']) delete json[key];
  bytes.fill(0x20, 20, end);
  bytes.write(JSON.stringify(json), 20, end - 20);
  const buffer = bytes.byteLength === bytes.buffer.byteLength ? bytes.buffer
    : bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  return new GLTFLoader().parseAsync(buffer, '');
}

function validateLayout(meta, info) {
  const { frames, vertices, fps, atlas, bounds } = meta;
  if (![frames, vertices, fps, atlas.width].every(n => Number.isSafeInteger(n) && n > 0) ||
      atlas.vertexLanes !== Math.ceil(vertices / atlas.width) || atlas.height !== frames * atlas.vertexLanes ||
      info.width !== atlas.width || info.height !== atlas.height || info.channels !== 3 ||
      ![bounds.min, bounds.max].every(v => v.length === 3 && v.every(Number.isFinite)) ||
      bounds.min.some((v, i) => v > bounds.max[i])) throw new Error('Invalid VAT dimensions or position bounds');
  let cursor = 0;
  for (const clip of meta.clips) {
    if (clip.firstFrame !== cursor || !Number.isInteger(clip.frameCount) || clip.frameCount < 1 ||
        !Number.isFinite(clip.durationSeconds) || clip.durationSeconds <= 0) throw new Error(`Invalid clip range for ${clip.name}`);
    cursor += clip.frameCount;
  }
  if (cursor !== frames) throw new Error('VAT clips do not cover the atlas frames');
}

function validateRegimentClips(meta, actions, positions, scale) {
  const mounted = isGuard(meta.assetId) && actions.includes('charge');
  const spearman = isGuard(meta.assetId) && actions.includes('brace');
  if (!mounted && !spearman) return;
  const { atlas, frames, vertices, primitives } = meta;
  const clips = new Map(meta.clips.map(clip => [clip.name, clip]));
  if (clips.size > 8 || clips.size !== meta.clips.length || clips.size !== actions.length ||
      primitives.length !== 1 || primitives[0].teamColorAttribute !== 'COLOR_0.r') {
    throw new Error('Expected at most eight distinct GLB/VAT clips on the regiment atlas mesh');
  }
  function requireClip(name, loop, minDuration, maxDuration) {
    const clip = clips.get(name);
    if (!clip || clip.loopByDefault !== loop || clip.durationSeconds < minDuration - 1e-6 ||
        clip.durationSeconds > maxDuration + 1e-6) throw new Error(`Invalid duration or loop mode for ${name}`);
    return clip;
  }
  function seam(from, to, limitMm) {
    const a = from.firstFrame + from.frameCount - 1;
    const b = to.firstFrame;
    for (let vertex = 0; vertex < vertices; vertex++) {
      const lane = Math.floor(vertex / atlas.width) * frames;
      const x = vertex % atlas.width;
      const first = ((lane + a) * atlas.width + x) * 3;
      const last = ((lane + b) * atlas.width + x) * 3;
      const delta = scale.map((s, axis) => (positions[first + axis] - positions[last + axis]) * s);
      if (Math.hypot(...delta) * 1000 > limitMm) throw new Error(`VAT seam exceeds ${limitMm} mm from ${from.name} to ${to.name}`);
    }
  }
  if (spearman) {
    const brace = requireClip('brace', true, 1.5, 2);
    seam(brace, brace, 0);
  } else {
    const run = clips.get('run');
    const idle = clips.get('idle');
    if (!run || !idle) throw new Error('Cavalry requires the original idle and run');
    const charge = requireClip('charge', true, run.durationSeconds, run.durationSeconds);
    if (charge.frameCount !== run.frameCount) throw new Error('Charge frame count differs from run');
    seam(charge, charge, 0);
    seam(requireClip('recoil', false, .8, 1.2), idle, .08);
  }
}

export async function checkVat(model, folder, legacyId) {
  const [text, modules] = await Promise.all([readFile(join(folder, 'vat.json'), 'utf8'), vatRuntime()]);
  const [{ AnimationMixer, Box3, LoopOnce }, { GLTFLoader }, { poseBounds }] = modules;
  const meta = JSON.parse(text);
  const { scene, animations, parser } = await animatedGeometry(await referenceBytes(model, meta.sourceSha256, legacyId), meta, GLTFLoader);
  let sourceVertices = 0;
  scene.traverse(node => { if (node.isMesh) sourceVertices += node.geometry.getAttribute('position').count; });
  if (sourceVertices !== meta.vertices) throw new Error(`VAT declares ${meta.vertices} vertices; the GLB has ${sourceVertices}`);
  const input = sharp(join(folder, 'positions.png'));
  const header = await input.metadata();
  if (header.format !== 'png' || header.depth !== 'ushort' || header.channels !== 3) throw new Error('Expected a linear 16-bit RGB position PNG');
  const { data, info } = await input.toColourspace('rgb16').raw({ depth: 'ushort' }).toBuffer({ resolveWithObject: true });
  validateLayout(meta, info);
  const positions = new Uint16Array(data.buffer, data.byteOffset, data.byteLength / 2);
  const { vertices, frames, fps, bounds, atlas } = meta;
  const scale = bounds.max.map((value, axis) => (value - bounds.min[axis]) / 65535);
  if (!scale.every(Number.isFinite)) throw new Error('Nonfinite VAT decode scale');
  if (isGuard(meta.assetId)) {
    if (animations.length) throw new Error('Direct four-tier bakes must not declare a second animation source');
    validateRegimentClips(meta, guardActions(meta.assetId), positions, scale);
    checkGuardTravel(parser.json.nodes[meta.primitives[0].node].name, meta, positions, scale);
    return guardFrames({ folder, meta, text, positions, scale });
  }
  // Direct deformation has no joint animation to replay in Three. Validate
  // against the authoring tool's pre-atlas samples, never the decoded bake.
  if (/^v2_villager_west_europe_(?:wo)?man$/u.test(meta.assetId)) {
    if (animations.length) throw new Error('Field workers must have a single animation source');
    return checkWorkerFrames({ folder, meta, text, positions, scale });
  }
  validateRegimentClips(meta, animations, positions, scale);
  const mixer = new AnimationMixer(scene);
  const box = new Box3();
  const sourceBounds = poseBounds(scene);
  const failures = [];
  for (const clip of meta.clips) {
    const source = animations.find(animation => animation.name === clip.name);
    if (!source || Math.abs(source.duration - clip.durationSeconds) > 1e-4) throw new Error(`Missing matching GLB animation ${clip.name}`);
    if (clip.frameCount !== Math.max(1, Math.ceil(source.duration * fps - 1e-5)) + 1) throw new Error(`Frame count differs from source animation ${clip.name}`);
    const action = mixer.clipAction(source);
    action.setLoop(LoopOnce, 1);
    action.clampWhenFinished = true;
    action.play();
    for (let frame = 0; frame < clip.frameCount; frame++) {
      const atlasFrame = clip.firstFrame + frame;
      const seconds = frame === clip.frameCount - 1 ? source.duration : frame / fps;
      mixer.setTime(seconds);
      scene.updateMatrixWorld(true);
      // Three's precise box evaluates skinned/morphed vertices, including weapons,
      // in asset-root coordinates. The 1 mm slack covers import and float rounding.
      sourceBounds(box).expandByScalar(0.001);
      const min = box.min.toArray(), max = box.max.toArray();
      if (![...min, ...max].every(Number.isFinite)) throw new Error(`Empty source pose for ${clip.name} frame ${frame}`);
      const outside = [];
      const ranges = [];
      const actualMin = [Infinity, Infinity, Infinity], actualMax = [-Infinity, -Infinity, -Infinity];
      let outsideCount = 0;
      for (let lane = 0; lane < atlas.vertexLanes; lane++) {
        let texel = (lane * frames + atlasFrame) * atlas.width * 3;
        const end = Math.min(vertices, (lane + 1) * atlas.width);
        for (let vertex = lane * atlas.width; vertex < end; vertex++, texel += 3) {
          const x = bounds.min[0] + positions[texel] * scale[0];
          const y = bounds.min[1] + positions[texel + 1] * scale[1];
          const z = bounds.min[2] + positions[texel + 2] * scale[2];
          if (x < min[0] || x > max[0] || y < min[1] || y > max[1] || z < min[2] || z > max[2]) {
            const position = [x, y, z];
            if (outsideCount++ < 8) outside.push({ vertex, position });
            const last = ranges.at(-1);
            if (last && vertex === last[1] + 1) last[1] = vertex;
            else ranges.push([vertex, vertex]);
            for (let i = 0; i < 3; i++) {
              actualMin[i] = Math.min(actualMin[i], position[i]);
              actualMax[i] = Math.max(actualMax[i], position[i]);
            }
          }
        }
      }
      if (outsideCount) failures.push({
        clip: clip.name, frame, atlasFrame, permitted: { min, max }, outsideCount,
        outsideVertexRanges: ranges.map(([a, b]) => a === b ? String(a) : `${a}-${b}`).join(','),
        outsideBounds: { min: actualMin, max: actualMax }, outside,
      });
    }
    action.stop();
  }
  return { asset: meta.assetId, frames, vertices, samples: frames * vertices, failures };
}

export async function inspectVat({ id, model, folder, legacyId }) {
  try {
    const result = await checkVat(model, folder, legacyId);
    if (result.failures.length) return { error: JSON.stringify(result) };
    return { pass: `[VAT] ${result.asset}: ${result.frames} frames, ${result.samples} vertex samples passed`,
      frames: result.frames, samples: result.samples };
  } catch (error) {
    return { error: `[VAT] ${id}: ${error.message}` };
  }
}

function runVatBatch(batch, reports) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./vat-worker.mjs', import.meta.url), {
      // Only a missing historical desktop GLB needs the TS conversion pipeline.
      workerData: batch, execArgv: [],
    });
    let received = 0;
    let failure;
    worker.on('message', report => {
      reports[batch[received++].index] = report;
    });
    worker.once('error', error => { failure = error; });
    worker.once('exit', code => {
      if (failure) reject(failure);
      else if (code || received !== batch.length) reject(new Error(
        `VAT worker exited ${code} after reporting ${received}/${batch.length} assets`,
      ));
      else resolve();
    });
  });
}

export async function validateVats(ids, quiet, stats) {
  const sets = [
    { vat: join(authoring, 'vat'), models: authoring },
    { vat: legacy, models: join(root, 'crates/empire-client/assets/models/units') },
  ];
  const jobs = [];
  for (const { vat, models } of sets) {
    for (const dir of await readdir(vat, { withFileTypes: true })) {
      if (!dir.isDirectory() || (ids.size && !ids.has(dir.name))) continue;
      jobs.push({ index: jobs.length, id: dir.name, model: join(models, dir.name + '.glb'),
        folder: join(vat, dir.name), legacyId: vat === legacy ? dir.name : undefined });
    }
  }
  const reports = new Array(jobs.length);
  // Each lane holds a decoded RGB16 atlas and a Three scene; avoid paying
  // for eight copies. Small --only runs still stay on the main thread.
  const workers = Math.min(4, Math.max(1, Math.floor(availableParallelism() / 2)), Math.ceil(jobs.length / 4));
  let failed = false;
  if (workers <= 1) {
    for (const job of jobs) reports[job.index] = await inspectVat(job);
  } else {
    const batches = Array.from({ length: workers }, () => []);
    for (const job of jobs) batches[job.index % workers].push(job);
    // libvips defaults to one pool the size of the entire machine *per PNG*.
    // Split work across models instead. This setting is process-wide.
    const previous = sharp.concurrency();
    let outcomes;
    try {
      sharp.concurrency(1);
      outcomes = await Promise.allSettled(batches.map(batch => runVatBatch(batch, reports)));
    } finally {
      sharp.concurrency(previous);
    }
    for (const [lane, outcome] of outcomes.entries()) {
      if (outcome.status === 'fulfilled') continue;
      const message = `VAT worker failed: ${outcome.reason.message}`;
      console.error(message);
      failed = true;
      for (const job of batches[lane]) reports[job.index] ??= { error: `[VAT] ${job.id}: ${message}` };
    }
  }
  // Keep the same ordered diagnostics even when assets finish on different threads.
  for (const report of reports) {
    if (report.error) { console.error(report.error); failed = true; }
    else if (!quiet) console.log(report.pass);
  }
  if (stats) {
    stats.models = jobs.length;
    stats.passedFrames = reports.reduce((sum, report) => sum + (report.frames ?? 0), 0);
    stats.passedVertexSamples = reports.reduce((sum, report) => sum + (report.samples ?? 0), 0);
  }
  return Number(failed);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const { values } = parseArgs({ options: { model: { type: 'string' }, vat: { type: 'string' } } });
    const result = await checkVat(values.model, values.vat);
    console.log(JSON.stringify(result));
    process.exitCode = Number(result.failures.length > 0);
  } catch (error) { console.error(error.message); process.exitCode = 1; }
}
