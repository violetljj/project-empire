import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';

interface Port { x: number; y: number; z: number; dx: number; dy: number; dz: number }
interface Battery { frame: THREE.Object3D; ports: Port[] }
type Emit = (x: number, y: number, z: number, dx: number, dy: number, dz: number) => void;

const geometryPorts = new WeakMap<THREE.BufferGeometry, Port[]>();
const batteries = new WeakMap<THREE.Group, Battery[]>();
const point = new THREE.Vector3(), axis = new THREE.Vector3();

// The authored guns are rigid meshes. Each barrel has a small, flat polygonal
// end face. Recover its rim once in mesh space, including fanned or elevated tubes.
function readPorts(geometry: THREE.BufferGeometry, ship: boolean): Port[] {
  const cached = geometryPorts.get(geometry);
  if (cached) return cached;
  const position = geometry.getAttribute('position'), index = geometry.index;
  geometry.computeBoundingBox();
  const box = geometry.boundingBox!;
  const length = box.max.z - box.min.z, width = box.max.x - box.min.x;
  const faces = new Map<string, { rim: THREE.Box3; normal: THREE.Vector3; faces: number }>();
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const normal = new THREE.Vector3(), edge = new THREE.Vector3();
  const vertex = (v: THREE.Vector3, i: number) => v.fromBufferAttribute(position, index ? index.getX(i) : i);
  for (let i = 0; i < (index?.count ?? position.count); i += 3) {
    vertex(a, i); vertex(b, i + 1); vertex(c, i + 2);
    normal.subVectors(b, a).cross(edge.subVectors(c, a)).normalize();
    if (ship) {
      if (normal.x * Math.sign(a.x) < .997 || Math.abs(a.x) < width * .23 ||
          Math.abs(a.z - (box.min.z + box.max.z) / 2) > length * .34) continue;
    } else {
      if (Math.abs(normal.z) < .75 || a.z < box.max.z - length * .24) continue;
      if (normal.z < 0) normal.negate();
    }
    const key = [normal.x, normal.y, normal.z].map(n => Math.round(n * 100)).join('/') + '/' + Math.round(normal.dot(a) * 2000);
    let face = faces.get(key);
    if (!face) { face = { rim: new THREE.Box3(), normal: normal.clone(), faces: 0 }; faces.set(key, face); }
    face.faces++;
    face.rim.expandByPoint(a).expandByPoint(b).expandByPoint(c);
  }
  const ports: Port[] = [];
  for (const face of faces.values()) {
    const size = face.rim.getSize(a), diameter = ship ? size.z : size.x;
    if (face.faces < 4 || diameter < .025 || diameter > .5 || size.y < diameter * .6 || size.y > diameter * 1.5) continue;
    const center = face.rim.getCenter(b), { x, y, z } = center;
    const lane = ports.findIndex(p => ship ? p.dx * face.normal.x > 0 && Math.abs(p.z - z) < .09 : Math.abs(p.x - x) < .10);
    const old = ports[lane];
    if (old && (ship ? Math.abs(old.x) >= Math.abs(x) : old.z >= z)) continue;
    const port = { x, y, z, dx: face.normal.x, dy: face.normal.y, dz: face.normal.z };
    if (lane < 0) ports.push(port); else ports[lane] = port;
  }
  ports.sort((a, b) => ship ? a.z - b.z : a.x - b.x);
  geometryPorts.set(geometry, ports);
  return ports;
}

function bind(model: THREE.Group, ship: boolean): Battery[] {
  const result: Battery[] = [];
  const assembly = ship ? 'Hull' : 'Fan';
  const mount = model.getObjectByName(assembly) ?? (!ship && model.getObjectByName('Tube'));
  function inspect(node: THREE.Object3D): void {
    // Sail and wheel bones can be children of the firing assembly.
    if (node !== mount && node.type === 'Bone') return;
    if (isModelMesh(node)) {
      const ports = readPorts(node.geometry, ship);
      if (ports.length) result.push({ frame: node, ports });
    }
    for (const child of node.children) inspect(child);
  }
  if (mount) inspect(mount);
  if (!result.length) model.traverse(node => {
    if (node.userData.muzzlePorts?.length) result.push({ frame: node, ports: node.userData.muzzlePorts });
  });
  batteries.set(model, result);
  return result;
}

export function fireModelPorts(model: THREE.Group, ship: boolean, yaw: number, rounds: number, emit: Emit): boolean {
  const battery = batteries.get(model) ?? bind(model, ship);
  for (const { frame, ports } of battery) {
    frame.updateWorldMatrix(true, false);
    let side = ports;
    if (ship) {
      const starboard = axis.set(1, 0, 0).transformDirection(frame.matrixWorld);
      const sign = Math.sin(yaw) * starboard.x + Math.cos(yaw) * starboard.z < 0 ? -1 : 1;
      side = ports.filter(p => p.dx * sign > .7);
    }
    if (!side.length) continue;
    const n = Math.min(rounds, side.length);
    for (let i = 0; i < n; i++) {
      const port = side[Math.floor((i + .5) * side.length / n)]!;
      point.set(port.x, port.y, port.z).applyMatrix4(frame.matrixWorld);
      axis.set(port.dx, port.dy, port.dz).transformDirection(frame.matrixWorld);
      emit(point.x, point.y, point.z, axis.x, axis.y, axis.z);
    }
    return true;
  }
  return false;
}
