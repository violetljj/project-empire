// Accessor extrema describe a mesh relative to its own bearing, not the
// building's foundation. Test rigid attachments in the authored rest pose.
type Point = [number, number, number];
type Place = (point: Point) => Point;
export interface Node {
  mesh?: number;
  children?: number[];
  skin?: number;
  translation?: Point;
  rotation?: [number, number, number, number];
  scale?: Point;
  matrix?: number[];
}

function place(node: Node, parent: Place): Place {
  const m = node.matrix;
  if (m) return ([x, y, z]) => parent([
    m[0]! * x + m[4]! * y + m[8]! * z + m[12]!,
    m[1]! * x + m[5]! * y + m[9]! * z + m[13]!,
    m[2]! * x + m[6]! * y + m[10]! * z + m[14]!,
  ]);
  if (!node.translation && !node.rotation && !node.scale) return parent;
  const [dx, dy, dz] = node.translation ?? [0, 0, 0];
  const [sx, sy, sz] = node.scale ?? [1, 1, 1];
  const [a, b, c, w] = node.rotation ?? [0, 0, 0, 1];
  return ([px, py, pz]) => {
    const x = px * sx, y = py * sy, z = pz * sz;
    const u = 2 * (b * z - c * y), v = 2 * (c * x - a * z), t = 2 * (a * y - b * x);
    return parent([dx + x + w * u + b * t - c * v,
      dy + y + w * v + c * u - a * t, dz + z + w * t + a * v - b * u]);
  };
}

const identity: Place = point => point;

export function placements(nodes: Node[] = []) {
  const byMesh = new Map<number, Place[]>();
  const childIds = new Set(nodes.flatMap(node => node.children ?? []));
  const visited = new Set<number>();
  function visit(id: number, parent: Place) {
    const node = nodes[id];
    if (!node || visited.has(id)) throw new Error('Invalid glTF node hierarchy');
    visited.add(id);
    const world = place(node, parent);
    if (node.mesh !== undefined) {
      const list = byMesh.get(node.mesh) ?? [];
      // Skinned vertex positions are already in bind space.
      list.push(node.skin === undefined ? world : identity);
      byMesh.set(node.mesh, list);
    }
    for (const child of node.children ?? []) visit(child, world);
  }
  for (const id of nodes.keys()) if (!childIds.has(id)) visit(id, identity);
  if (visited.size !== nodes.length) throw new Error('Cycle in glTF node hierarchy');
  // Also inspect unreferenced mesh data rather than silently excluding it.
  return (id: number) => byMesh.get(id) ?? [identity];
}
