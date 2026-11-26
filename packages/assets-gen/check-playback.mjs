/**
 * node packages/assets-gen/check-playback.mjs [manifest model id ...]
 * Exercise the shipped GLBs with the client's installed Three.js, including skinning.
 */
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { AnimationMixer, Box3, LoopOnce, Vector3 } from '../client/node_modules/three/build/three.module.js';
import { GLTFLoader } from '../client/node_modules/three/examples/jsm/loaders/GLTFLoader.js';

const publicDir = new URL('../client/public/', import.meta.url);
const manifest = JSON.parse(await readFile(new URL('assets/manifest.json', publicDir), 'utf8'));
const requested = new Set(process.argv.slice(2));
const loader = new GLTFLoader();
const tolerance = 0.001; // 1 mm at one metre per tile

function collectMeshes(root) {
  const result = [];
  root.traverse((node) => { if (node.isMesh) result.push(node); });
  return result;
}

function worldVertices(scene, meshes) {
  scene.updateMatrixWorld(true);
  const points = [];
  for (const mesh of meshes) {
    const count = mesh.geometry.getAttribute('position').count;
    for (let i = 0; i < count; i++) {
      points.push(mesh.getVertexPosition(i, new Vector3()).applyMatrix4(mesh.matrixWorld));
    }
  }
  return points;
}

function checkClientClones(scene, original) {
  // Match AssetManager.createEntityVisual's clone(true), then place two entities.
  // A copied SkinnedMesh sharing the original skeleton would stay at the map origin.
  for (const offset of [new Vector3(2, 0, 3), new Vector3(-4, 0, 7)]) {
    const clone = scene.clone(true);
    clone.position.add(offset);
    const moved = worldVertices(clone, collectMeshes(clone));
    for (let i = 0; i < original.length; i++) {
      assert(moved[i].sub(offset).distanceTo(original[i]) < tolerance, 'two-instance clone placement failed');
    }
  }
}

function maxDisplacement(first, other) {
  return first.reduce((peak, point, i) => Math.max(peak, point.distanceTo(other[i])), 0);
}

function teamFaces(mesh) {
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  const { groups, index, attributes } = mesh.geometry;
  const draws = groups.length ? groups : [{ materialIndex: 0, count: index?.count ?? attributes.position.count }];
  return draws.reduce((sum, draw) => sum + (materials[draw.materialIndex]?.name === 'MAT_TEAM_COLOR' ? draw.count / 3 : 0), 0);
}

// Find heel/hoof geometry from the actual low vertices. Remove common body motion
// before measuring each foot so a rigid body bob cannot masquerade as a gait.
function checkFourFeet(frames, height) {
  const low = frames[0].map((point, i) => ({ point, i })).filter(({ point }) => point.y < height * 0.10);
  const mid = new Box3().setFromPoints(low.map((v) => v.point)).getCenter(new Vector3());
  const feet = Array.from({ length: 4 }, () => []);
  for (const { point, i } of low) {
    feet[2 * Number(point.x > mid.x) + Number(point.z > mid.z)].push(i);
  }
  assert(feet.every((indices) => indices.length), 'missing one or more hooves at walk start');
  const peaks = [0, 0, 0, 0];
  for (const frame of frames.slice(1)) {
    const shifts = feet.map((indices) => {
      const sum = new Vector3();
      for (const i of indices) sum.add(frame[i]).sub(frames[0][i]);
      return sum.divideScalar(indices.length);
    });
    const bodyShift = shifts.reduce((a, p) => a.add(p), new Vector3()).divideScalar(4);
    shifts.forEach((shift, i) => { peaks[i] = Math.max(peaks[i], shift.distanceTo(bodyShift)); });
  }
  assert(Math.min(...peaks) > 0.005, 'all four hooves must move relative to the average foot displacement');
  return 'hoof travel ' + peaks.map((value) => value.toFixed(3)).join('/') + 'm';
}

// The four sails rotate in glTF XY around a Z axle. Track a single real sail
// vertex through the turn; a static rotor, reversing motion or wandering hub fails.
function checkMill(frames) {
  const first = frames[0];
  const opposite = frames[(frames.length - 1) / 2];
  let tip = 0;
  for (let i = 1; i < first.length; i++) {
    if (first[i].distanceToSquared(opposite[i]) > first[tip].distanceToSquared(opposite[tip])) tip = i;
  }
  const center = first[tip].clone().lerp(opposite[tip], 0.5);
  const radius = first[tip].distanceTo(center);
  assert(radius > 0.15, 'no moving sail tip');
  let turn = 0;
  let previous;
  for (const frame of frames) {
    const offset = frame[tip].clone().sub(center);
    assert(Math.abs(offset.z) < tolerance && Math.abs(offset.length() - radius) < tolerance, 'sail tip left its circle');
    if (previous) turn += Math.atan2(previous.x * offset.y - previous.y * offset.x, previous.dot(offset));
    previous = offset;
  }
  assert(Math.abs(Math.abs(turn) - 2 * Math.PI) < 0.002, 'sails did not complete a full revolution');
  return 'sail radius ' + radius.toFixed(3) + 'm, turn ' + (turn * 180 / Math.PI).toFixed(1) + '°';
}

function checkClip(scene, meshes, clip, entry, restHeight) {
  assert(clip.validate() && clip.tracks.length && clip.duration > 0, clip.name + ' has invalid tracks or duration');
  const mixer = new AnimationMixer(scene);
  const action = mixer.clipAction(clip).setLoop(LoopOnce, 1);
  action.clampWhenFinished = true;
  action.play();
  const frames = [];
  for (let step = 0; step <= 16; step++) {
    mixer.setTime(clip.duration * step / 16);
    frames.push(worldVertices(scene, meshes));
  }
  mixer.stopAllAction();
  mixer.uncacheRoot(scene);
  const first = frames[0];
  const last = frames.at(-1);
  const travel = Math.max(...frames.map((frame) => maxDisplacement(first, frame)));
  assert(travel > 0.0002, clip.name + ' does not move visible geometry');
  if (clip.name === 'idle' || clip.name === 'walk') {
    assert(maxDisplacement(first, last) < tolerance, clip.name + ' has a visible loop seam');
  }
  if (clip.name === 'death') {
    const ground = new Box3().setFromPoints(last).min.y;
    const meanHeight = (points) => points.reduce((sum, point) => sum + point.y, 0) / points.length;
    const drop = meanHeight(first) - meanHeight(last);
    assert(ground >= -0.08 && ground <= 0.05, 'death end ground y=' + ground.toFixed(3));
    assert(drop > 0.15 * restHeight, 'death pose did not lower the visible body');
    return 'death drop ' + drop.toFixed(3) + 'm';
  }
  if (clip.name === 'walk' && (entry.category === 'cavalry_siege' || entry.id === 'sheep')) {
    return checkFourFeet(frames, restHeight);
  }
  if (entry.logicalKey === 'mill' && clip.name === 'idle') return checkMill(frames);
}

async function checkModel(entry) {
  const bytes = await readFile(new URL(entry.url.slice(1), publicDir));
  const { scene, animations } = await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
  const meshes = collectMeshes(scene);
  const original = worldVertices(scene, meshes);
  checkClientClones(scene, original);
  const box = new Box3().setFromPoints(original);
  const size = box.getSize(new Vector3());
  const center = box.getCenter(new Vector3());
  assert(!box.isEmpty() && Math.max(Math.abs(box.min.y), Math.abs(center.x), Math.abs(center.z)) < tolerance,
    'world bottom center ' + [center.x, box.min.y, center.z].map((v) => v.toFixed(5)).join('/'));
  const [w, d] = entry.footprintTiles;
  assert(size.x <= w + tolerance && size.z <= d + tolerance, 'world footprint exceeds tile budget');
  const details = [];
  if (entry.category === 'building_standard') {
    const margins = [(w - size.x) / 2, (d - size.z) / 2];
    assert(margins.every((v) => v >= 0.06 - tolerance && v <= 0.12 + tolerance), 'edge insets ' + margins.join('/'));
    details.push('insets ' + margins.map((v) => v.toFixed(3)).join('/') + 'm');
  }
  if (entry.expectsTeamColor) {
    const faces = meshes.reduce((sum, mesh) => sum + teamFaces(mesh), 0);
    assert(faces > 0, 'zero drawable team-color faces');
    details.push(faces + ' team tris');
  }
  let required = [];
  if (entry.category === 'infantry' || entry.category === 'cavalry_siege') {
    required = ['idle', 'walk', 'attack', 'death'];
    if (entry.id === 'villager') required.push('gather', 'build');
  } else if (entry.id === 'sheep') {
    required = ['idle', 'walk'];
  } else if (entry.logicalKey === 'mill') {
    required = ['idle'];
  }
  for (const name of required) assert(entry.expectedAnimations.includes(name), 'unregistered clip ' + name);
  for (const name of new Set([...required, ...entry.expectedAnimations])) {
    assert(animations.some((clip) => clip.name === name), 'missing animation ' + name);
  }
  if (animations.length) {
    const instance = scene.clone(true);
    const instanceMeshes = collectMeshes(instance);
    for (const clip of animations) {
      const result = checkClip(instance, instanceMeshes, clip, entry, size.y);
      if (result) details.push(result);
    }
    details.push(animations.map((clip) => clip.name).join('/'));
  }
  console.log('PASS', entry.id, details.join(' | '));
}

const models = manifest.models.filter((entry) => requested.size ? requested.has(entry.id) :
  ['building_standard', 'infantry', 'cavalry_siege'].includes(entry.category) || entry.id === 'sheep');
for (const id of requested) assert(models.some((entry) => entry.id === id), 'unknown manifest id: ' + id);
for (const entry of models) {
  try { await checkModel(entry); }
  catch (error) {
    process.exitCode = 1;
    console.error('FAIL', entry.id, error.message);
  }
}
