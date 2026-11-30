import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { clone as cloneSkin } from 'three/addons/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const teamColors = [0x4d87c4, 0xbf534c, 0x77944a, 0xc09b38, 0x915f9c, 0x519c9d];
const groundColors = {
  grass: 0x87964d, meadow: 0xa2a063, forest: 0x626e43, dirt: 0xa08763, sand: 0xb4a176,
  rock: 0x858372, shallow_water: 0x578788, deep_water: 0x335f70, snow: 0xc6d1cc,
};
const sectorSize = 24;
const up = new THREE.Vector3(0, 1, 0);

function heightSampler(fixture) {
  const { width, height, elevation } = fixture;
  const tile = (x, z) => elevation[THREE.MathUtils.clamp(z, 0, height - 1) * width +
    THREE.MathUtils.clamp(x, 0, width - 1)] * 0.75;
  return (x, z) => {
    const tx = Math.floor(x - 0.5), tz = Math.floor(z - 0.5);
    const fx = x - 0.5 - tx, fz = z - 0.5 - tz;
    return THREE.MathUtils.lerp(THREE.MathUtils.lerp(tile(tx, tz), tile(tx + 1, tz), fx),
      THREE.MathUtils.lerp(tile(tx, tz + 1), tile(tx + 1, tz + 1), fx), fz);
  };
}

function groundMesh(fixture, heightAt) {
  const { width, height, terrain } = fixture;
  const positions = [], colors = [], indices = [];
  const ink = new THREE.Color();
  for (let z = 0; z <= height; z++) for (let x = 0; x <= width; x++) {
    positions.push(x, heightAt(x, z), z);
    const tile = Math.min(z, height - 1) * width + Math.min(x, width - 1);
    ink.setHex(groundColors[terrain[tile]] ?? groundColors.grass).toArray(colors, colors.length);
    if (x === width || z === height) continue;
    const i = z * (width + 1) + x;
    indices.push(i, i + width + 1, i + 1, i + 1, i + width + 1, i + width + 2);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 0.94 }));
  mesh.receiveShadow = true;
  mesh.castShadow = true;
  return mesh;
}

async function loadModels(entries) {
  const draco = new DRACOLoader().setDecoderPath('/assets/draco/').setWorkerLimit(2);
  const loader = new GLTFLoader().setDRACOLoader(draco);
  try {
    return new Map(await Promise.all(entries.map(async entry => {
      const gltf = await loader.loadAsync(entry.url);
      gltf.scene.updateMatrixWorld(true);
      const pieces = [];
      gltf.scene.traverse(object => { if (object.isMesh) pieces.push(object); });
      if (!pieces.length) throw new Error(`Empty asset ${entry.id}`);
      return [entry.id, { ...entry, ...gltf, pieces, rigid: pieces.every(piece => !piece.isSkinnedMesh && !piece.morphTargetInfluences) }];
    })));
  } finally {
    draco.dispose();
  }
}

const standardMaterials = new WeakMap();
function materialFor(material, color) {
  if (Array.isArray(material)) return material.map(item => materialFor(item, color));
  const team = material.name === 'MAT_TEAM_COLOR' && color >= 0;
  if (!standardMaterials.has(material)) standardMaterials.set(material, new Map());
  const variants = standardMaterials.get(material);
  const key = team ? color : -1;
  if (!variants.has(key)) {
    const ink = new THREE.MeshStandardNodeMaterial();
    // Keep the authored GLTF texture maps, alpha threshold and sidedness on both backends.
    for (const property of ['name', 'map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap',
      'opacity', 'alphaTest', 'transparent', 'side', 'depthWrite', 'roughness', 'metalness', 'emissiveIntensity',
      'vertexColors', 'flatShading']) {
      if (material[property] !== undefined) ink[property] = material[property];
    }
    if (material.normalScale) ink.normalScale.copy(material.normalScale);
    if (material.color) ink.color.copy(material.color);
    if (material.emissive) ink.emissive.copy(material.emissive);
    if (team) ink.color.setHex(teamColors[color % teamColors.length]);
    variants.set(key, ink);
  }
  return variants.get(key);
}

function place(root, actor, heightAt, scale) {
  root.position.set(actor.x, heightAt(actor.x, actor.z), actor.z);
  root.rotation.y = actor.yaw;
  root.scale.setScalar(scale);
}

function bestClip(clips, action, track) {
  const moves = track && track.some((value, i) => i % 3 !== 2 && value !== track[i % 3]);
  const wanted = moves ? 'walk' : { attacking: 'attack', gathering: 'gather', building: 'build' }[action] ?? 'idle';
  return clips.find(clip => clip.name.toLowerCase().includes(wanted)) ?? clips[0];
}

function makeActor(actor, model, heightAt) {
  const root = cloneSkin(model.scene);
  place(root, actor, heightAt, model.scale);
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    mesh.material = materialFor(mesh.material, actor.color);
    mesh.castShadow = mesh.receiveShadow = true;
  });
  const clip = bestClip(model.animations, actor.action, actor.track);
  const mixer = clip && new THREE.AnimationMixer(root);
  if (mixer) mixer.clipAction(clip).play();
  return { root, track: actor.track, mixer, phase: actor.id % 37 / 37, skinned: !model.rigid };
}

function rigidPieces(model) {
  if (model.baked) return model.baked;
  const materials = new Map();
  const pieces = [];
  for (const piece of model.pieces) {
    const geometry = piece.geometry.clone().applyMatrix4(piece.matrixWorld);
    const { material } = piece;
    if (Array.isArray(material) || material.transparent || geometry.drawRange.count !== Infinity) {
      pieces.push({ geometry, material });
      continue;
    }
    const signature = [Boolean(geometry.index), ...Object.keys(geometry.attributes).sort().map(name => {
      const a = geometry.getAttribute(name);
      return `${name}:${a.itemSize}:${a.normalized}:${a.array.constructor.name}`;
    })].join('|');
    if (!materials.has(material)) materials.set(material, new Map());
    const groups = materials.get(material);
    if (!groups.has(signature)) groups.set(signature, []);
    groups.get(signature).push(geometry);
  }
  for (const [material, groups] of materials) for (const geometries of groups.values()) {
    if (geometries.length === 1) pieces.push({ geometry: geometries[0], material });
    else {
      const geometry = mergeGeometries(geometries);
      if (!geometry) throw new Error(`Cannot merge ${model.id} / ${material.name}`);
      pieces.push({ geometry, material });
      for (const part of geometries) part.dispose();
    }
  }
  model.baked = pieces;
  return pieces;
}

function staticSectors(entities, models, heightAt, bundles) {
  const sectors = new Map();
  let resourceMeshes = 0;
  const position = new THREE.Vector3(), rotation = new THREE.Quaternion(), scale = new THREE.Vector3();
  const world = new THREE.Matrix4();
  for (const entity of entities) {
    const cx = Math.floor(entity.x / sectorSize), cz = Math.floor(entity.z / sectorSize);
    const key = `${cx},${cz}`;
    if (!sectors.has(key)) {
      const root = new THREE.Group();
      const opaque = bundles ? new THREE.BundleGroup() : new THREE.Group();
      root.add(opaque);
      sectors.set(key, { root, opaque, batches: new Map(), bounds: new THREE.Box3(), visible: false, casts: false });
    }
    const batches = sectors.get(key).batches;
    const batch = `${entity.model}:${entity.color}`;
    if (!batches.has(batch)) batches.set(batch, []);
    batches.get(batch).push(entity);
  }
  for (const sector of sectors.values()) for (const members of sector.batches.values()) {
    const [first] = members;
    const model = models.get(first.model);
    for (const piece of rigidPieces(model)) {
      const ink = materialFor(piece.material, first.color);
      const mesh = new THREE.InstancedMesh(piece.geometry, ink, members.length);
      // Bundles reuse commands for the whole visible sector. Culling remains at the same boundary for all variants.
      mesh.frustumCulled = false;
      mesh.castShadow = mesh.receiveShadow = true;
      for (const [index, actor] of members.entries()) {
        position.set(actor.x, heightAt(actor.x, actor.z), actor.z);
        rotation.setFromAxisAngle(up, actor.yaw);
        world.compose(position, rotation, scale.setScalar(model.scale));
        mesh.setMatrixAt(index, world);
      }
      mesh.computeBoundingBox();
      sector.bounds.union(mesh.boundingBox);
      const transparent = Array.isArray(ink) ? ink.some(mat => mat.transparent) : ink.transparent;
      (transparent ? sector.root : sector.opaque).add(mesh);
      if (first.kind === 'resource') resourceMeshes++;
    }
  }
  return { sectors: [...sectors.values()], resourceMeshes };
}

export async function createScene(fixture, aspect, bundles) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x9ba38b);
  const heightAt = heightSampler(fixture);
  scene.add(groundMesh(fixture, heightAt));
  scene.add(new THREE.HemisphereLight(0xffe5b9, 0x687b76, 1.35));
  const sun = new THREE.DirectionalLight(0xffe7be, 2.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.00015;
  sun.shadow.normalBias = 0.045;
  sun.shadow.autoUpdate = false;
  const shadowCamera = sun.shadow.camera;
  Object.assign(shadowCamera, { left: -36, right: 36, bottom: -27, top: 27, near: 0.5, far: 125 });
  shadowCamera.updateProjectionMatrix();
  const { origin, path } = fixture;
  sun.target.position.set(origin.x + path.x / 2, 0, origin.z + path.z / 2);
  sun.position.copy(sun.target.position).add(new THREE.Vector3(-32, 43, 22));
  scene.add(sun, sun.target);

  const half = path.height / 2;
  const camera = new THREE.OrthographicCamera(-half * aspect, half * aspect, half, -half, 0.1, 200);
  const destination = new THREE.Vector3();
  const cameraOffset = new THREE.Vector3(34, 37, 34);
  const models = await loadModels(fixture.models);
  const rigid = [], actors = [];
  for (const actor of fixture.entities) {
    const model = models.get(actor.model);
    if (actor.kind !== 'unit' && model.rigid) rigid.push(actor);
    else {
      const instance = makeActor(actor, model, heightAt);
      actors.push(instance);
      scene.add(instance.root);
    }
  }
  const { sectors, resourceMeshes } = staticSectors(rigid, models, heightAt, bundles);
  for (const sector of sectors) scene.add(sector.root);

  const matrix = new THREE.Matrix4(), cameraFrustum = new THREE.Frustum(), shadowFrustum = new THREE.Frustum();
  function selectSectors(shadow) {
    for (const sector of sectors) {
      sector.root.visible = shadow ? sector.casts : sector.visible;
      // r175 executes bundles at the end of the pass. Keep the main pass's
      // opaque/transparent draw order and reuse just the shadow commands.
      if (bundles) sector.opaque.isBundleGroup = shadow;
    }
  }
  function pose(seconds, coordinateSystem) {
    for (const view of [camera, shadowCamera]) {
      if (view.coordinateSystem !== coordinateSystem) {
        view.coordinateSystem = coordinateSystem;
        view.updateProjectionMatrix();
      }
    }
    const phase = seconds % path.seconds;
    const excursion = (1 - Math.cos(phase / path.seconds * Math.PI * 2)) / 2;
    const x = origin.x + excursion * path.x, z = origin.z + excursion * path.z;
    destination.set(x, heightAt(x, z), z);
    camera.position.copy(destination).add(cameraOffset);
    camera.lookAt(destination);
    camera.updateMatrixWorld();
    cameraFrustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), coordinateSystem);
    sun.updateMatrixWorld();
    sun.target.updateMatrixWorld();
    sun.shadow.updateMatrices(sun);
    shadowFrustum.setFromProjectionMatrix(matrix.multiplyMatrices(shadowCamera.projectionMatrix, shadowCamera.matrixWorldInverse), coordinateSystem);
    let visibleSectors = 0, shadowSectors = 0;
    for (const sector of sectors) {
      sector.visible = cameraFrustum.intersectsBox(sector.bounds);
      sector.casts = shadowFrustum.intersectsBox(sector.bounds);
      visibleSectors += Number(sector.visible);
      shadowSectors += Number(sector.casts);
    }
    selectSectors(false);
    for (const actor of actors) {
      if (actor.track) {
        const sample = phase / fixture.poseInterval;
        const current = Math.floor(sample) * 3, next = Math.min(current + 3, actor.track.length - 3);
        const alpha = sample % 1, data = actor.track;
        const ax = THREE.MathUtils.lerp(data[current], data[next], alpha);
        const az = THREE.MathUtils.lerp(data[current + 1], data[next + 1], alpha);
        actor.root.position.set(ax, heightAt(ax, az), az);
        const delta = data[next + 2] - data[current + 2];
        actor.root.rotation.y = data[current + 2] + Math.atan2(Math.sin(delta), Math.cos(delta)) * alpha;
      }
      actor.mixer?.setTime(seconds + actor.phase);
    }
    return { visibleSectors, shadowSectors };
  }

  return { scene, camera, sun, pose, selectSectors, counts: {
    rigid: rigid.length, actors: actors.length, animated: actors.filter(actor => actor.mixer).length,
    skinned: actors.filter(actor => actor.skinned).length, sectors: sectors.length, resourceMeshes,
    terrainTriangles: fixture.width * fixture.height * 2,
  } };
}
