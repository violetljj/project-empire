import { MILLI_TILE, type EntityId } from '@empire/contracts';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { SelectionRings } from './selection-rings.js';
import type { TerrainRig } from './terrain-builder.js';

/** Resolve the wall after its foundation and model are known, regardless of snapshot order. */
export class WallTopArchers {
  private readonly occupants = new Map<EntityId, Map<EntityId, EntityVisualNode>>();
  private readonly hosts = new Map<EntityId, EntityId>();
  private readonly ordered: EntityVisualNode[] = [];

  constructor(private readonly terrain: TerrainRig, private readonly rings: SelectionRings) {}

  observe(node: EntityVisualNode): void {
    const wall = node.entity.mountedOnWallId;
    const id = node.entity.id, old = this.hosts.get(id);
    if (old !== undefined && old !== wall) {
      const members = this.occupants.get(old)!;
      members.delete(id);
      if (!members.size) this.occupants.delete(old);
      this.hosts.delete(id);
    }
    if (wall === undefined) {
      if (node.wallOffset === undefined) return;
      node.wallOffset = undefined;
      this.setMarks(node, false);
      const { x, z } = node.targetPos;
      this.terrain.getNormalAtWorld(x, z, node.normal);
      node.groundMarks.quaternion.setFromUnitVectors(node.root.up, node.normal);
      node.groundMarks.position.copy(node.normal).multiplyScalar(.034);
      node.prevPos.copy(node.targetPos);
      node.root.position.copy(node.targetPos);
      node.root.invalidateMatrix();
      return;
    }
    if (node.wallOffset === undefined) this.setMarks(node, true);
    node.wallOffset ??= 0;
    let members = this.occupants.get(wall);
    if (!members) this.occupants.set(wall, members = new Map());
    members.set(id, node);
    this.hosts.set(id, wall);
  }

  place(nodes: ReadonlyMap<EntityId, EntityVisualNode>): void {
    for (const [hostId, members] of this.occupants) {
      const wall = nodes.get(hostId);
      this.ordered.length = 0;
      for (const [id, node] of members) {
        if (nodes.get(id) !== node) { members.delete(id); this.hosts.delete(id); }
        else this.ordered.push(node);
      }
      if (!members.size) { this.occupants.delete(hostId); continue; }
      this.ordered.sort((a, b) => a.entity.id - b.entity.id);
      const w = wall?.entity.footprintTilesX ?? 1, d = wall?.entity.footprintTilesY ?? 1;
      const span = Math.max(w, d), yaw = w === d ? wall?.model.rotation.y ?? 0 : d > w ? Math.PI / 2 : 0;
      const dx = Math.cos(yaw), dz = -Math.sin(yaw);
      for (let i = 0; i < this.ordered.length; i++) {
        const node = this.ordered[i]!;
        const x = wall?.root.position.x ?? node.entity.x / MILLI_TILE;
        const z = wall?.root.position.z ?? node.entity.y / MILLI_TILE;
        const y = wall ? wall.root.position.y + wall.modelHeight * .72 : this.terrain.getHeightAtWorld(x, z) + .68;
        const offset = ((i + .5) / this.ordered.length - .5) * span * .9;
        node.wallOffset = offset;
        node.targetPos.set(x + dx * offset - dz * .05, y, z + dz * offset + dx * .05);
        node.prevPos.copy(node.targetPos);
        if (!node.root.position.equals(node.targetPos)) {
          node.root.position.copy(node.targetPos);
          node.root.invalidateMatrix();
        }
      }
    }
    this.ordered.length = 0;
  }

  private setMarks(node: EntityVisualNode, elevated: boolean): void {
    if (node.contactShadow) node.contactShadow.visible = !elevated;
    this.rings.setElevated(node.selectionRing, elevated);
    this.rings.setElevated(node.hoverRing, elevated);
    const factor = elevated ? .6 : 1 / .6;
    node.selectionRing.scale.multiplyScalar(factor);
    node.hoverRing.scale.multiplyScalar(factor);
    if (elevated) {
      node.onIce = false;
      node.normal.copy(node.root.up);
      node.groundMarks.quaternion.identity();
      node.groundMarks.position.set(0, .034, 0);
    }
    node.root.invalidateMatrix();
  }
}
