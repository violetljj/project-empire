/** Physical tests run on GLTFLoader output with images decoded by the browser. */
import {AnimationMixer, Box3, LoopOnce, Vector3} from '../../client/node_modules/three/build/three.module.js';
import {clone as cloneSkeleton} from '../../client/node_modules/three/examples/jsm/utils/SkeletonUtils.js';

function assert(pass, message) {
  if (!pass) throw new Error(message);
}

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
  // Match AssetManager.createEntityVisual's SkeletonUtils.clone, then place two entities.
  // A copied SkinnedMesh sharing the original skeleton would stay at the map origin.
  for (const offset of [new Vector3(2, 0, 3), new Vector3(-4, 0, 7)]) {
    const clone = cloneSkeleton(scene);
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
  return peaks;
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
  const siegeEngine = ['battering_ram', 'mangonel', 'trebuchet', 'springald', 'bombard_cannon']
    .some(id => entry.url.endsWith('/'+id+'.glb'));
  const wheels = [];
  if (siegeEngine && clip.name === 'walk') {
    for (const joint of ['WheelFrontL','WheelFrontR','WheelRearL','WheelRearR']) {
      const node = scene.getObjectByName(joint);
      assert(node && collectMeshes(node).length, 'missing visible wheel on ' + joint);
      wheels.push({node, previous: null, turn: 0});
    }
  }
  for (let step = 0; step <= 16; step++) {
    mixer.setTime(clip.duration * step / 16);
    frames.push(worldVertices(scene, meshes));
    for (const wheel of wheels) {
      const q = wheel.node.quaternion;
      if (wheel.previous) wheel.turn += q.angleTo(wheel.previous);
      wheel.previous = q.clone();
    }
  }
  mixer.stopAllAction();
  mixer.uncacheRoot(scene);
  const first = frames[0];
  const last = frames.at(-1);
  const travel = Math.max(...frames.map((frame) => maxDisplacement(first, frame)));
  assert(travel > 0.0002, clip.name + ' does not move visible geometry');
  const sample = {seconds: clip.duration, maxTravel: travel};
  if (clip.name === 'idle' || clip.name === 'walk') {
    sample.loopError = maxDisplacement(first, last);
    assert(sample.loopError < tolerance, clip.name + ' has a visible loop seam');
  }
  if (clip.name === 'death') {
    const ground = new Box3().setFromPoints(last).min.y;
    const meanHeight = (points) => points.reduce((sum, point) => sum + point.y, 0) / points.length;
    const drop = meanHeight(first) - meanHeight(last);
    assert(ground >= -0.08 && ground <= 0.05, 'death end ground y=' + ground.toFixed(3));
    assert(drop > 0.15 * restHeight, 'death pose did not lower the visible body');
    sample.deathDrop = drop;
  }
  if (wheels.length) {
    assert(wheels.every(w => Math.abs(w.turn - 2*Math.PI)<0.02), 'each carriage wheel must turn one full revolution');
    sample.wheelTurns = wheels.map(w => w.turn / (2*Math.PI));
  } else if (clip.name === 'walk' && (entry.category === 'cavalry_siege' || ['sheep','deer'].includes(entry.id))) {
    sample.hoofTravel = checkFourFeet(frames, restHeight);
  }
  if (entry.logicalKey === 'mill' && clip.name === 'idle') sample.rotation = checkMill(frames);
  return {sample, first, last};
}

export function checkPlayback(entry, scene, animations) {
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
  if (entry.id === 'farm') assert(size.y <= .45 + 1e-6, 'field and wheat height exceeds 0.45m');
  if (['building_standard','building_landmark'].includes(entry.category)) {
    const margins = [(w - size.x) / 2, (d - size.z) / 2];
    assert(margins.every((v) => v >= 0.06 - tolerance && v <= 0.12 + tolerance), 'edge insets ' + margins.join('/'));
  }
  let required = [];
  if (entry.category === 'infantry' || entry.category === 'cavalry_siege') {
    required = ['idle', 'walk', 'attack', 'death'];
    if (['villager','villager_female'].includes(entry.id)) required.push('gather', 'build');
    if (['mangonel', 'trebuchet'].includes(entry.id)) required.push('pack','unpack','fire');
  } else if (['sheep','deer'].includes(entry.id)) {
    required = ['idle', 'walk'];
  } else if (entry.logicalKey === 'mill') {
    required = ['idle'];
  }
  for (const name of required) assert(entry.expectedAnimations.includes(name), 'unregistered clip ' + name);
  for (const name of entry.expectedAnimations) assert(animations.some(clip => clip.name === name), 'missing animation ' + name);
  const sibling=cloneSkeleton(scene);
  const siblingMeshes=collectMeshes(sibling);
  const frozen=worldVertices(sibling,siblingMeshes);
  const samples={};
  const packedPoses = [];
  for (const clip of animations) {
    const {sample, first, last} = checkClip(scene, meshes, clip, entry, size.y);
    samples[clip.name] = sample;
    if (entry.id === 'trebuchet') {
      if (clip.name === 'pack' || clip.name === 'unpack') {
        const packing = clip.name === 'pack';
        assert(maxDisplacement(original, packing ? first : last) < tolerance, clip.name + ' misses the deployed pose');
        packedPoses.push(packing ? last : first);
      } else if (clip.name === 'walk') {
        packedPoses.push(first);
      }
    }
  }
  for (const pose of packedPoses.slice(1)) {
    assert(maxDisplacement(packedPoses[0], pose) < tolerance, 'pose jumps between pack, walk and unpack');
  }
  assert(maxDisplacement(frozen,worldVertices(sibling,siblingMeshes))<tolerance,'animating one clone altered a sibling');
  return samples;
}
