import { MILLI_TILE, type EntityId } from '@empire/contracts';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { SelectionRings } from './selection-rings.js';
import type { TerrainRig } from './terrain-builder.js';

/** Resolve the wall after its foundation and model are known, regardless of snapshot order. */
export class WallTopArchers {
  private readonly mounted: EntityVisualNode[] = [];
  private readonly firstOnWall = new Map<EntityId, EntityVisualNode>();

  constructor(private readonly terrain: TerrainRig, private readonly rings: SelectionRings) {}

  observe(node: EntityVisualNode): void {
    const wall = node.entity.mountedOnWallId;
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
    node.wallOffset = 0;
    const first = this.firstOnWall.get(wall);
    // A one-tile wall holds two archers. Separate coincident simulation anchors
    // along its long axis, and preserve distinct positions supplied by the sim.
    if (first && first.entity.x === node.entity.x && first.entity.y === node.entity.y) {
      first.wallOffset = first.entity.id < node.entity.id ? -.24 : .24;
      node.wallOffset = -first.wallOffset;
    } else this.firstOnWall.set(wall, node);
    this.mounted.push(node);
  }

  place(nodes: ReadonlyMap<EntityId, EntityVisualNode>): void {
    if (!this.mounted.length) return;
    for (const node of this.mounted) {
      const wall = nodes.get(node.entity.mountedOnWallId!);
      const x = node.entity.x / MILLI_TILE, z = node.entity.y / MILLI_TILE;
      const y = wall ? wall.root.position.y + wall.modelHeight : this.terrain.getHeightAtWorld(x, z) + 1.55;
      const yaw = wall?.model.rotation.y ?? 0, offset = node.wallOffset!;
      node.targetPos.set(x + offset * Math.cos(yaw), y, z - offset * Math.sin(yaw));
      node.prevPos.copy(node.targetPos);
      if (!node.root.position.equals(node.targetPos)) {
        node.root.position.copy(node.targetPos);
        node.root.invalidateMatrix();
      }
    }
    this.mounted.length = 0;
    this.firstOnWall.clear();
  }

  private setMarks(node: EntityVisualNode, elevated: boolean): void {
    if (node.contactShadow) node.contactShadow.visible = !elevated;
    this.rings.setElevated(node.selectionRing, elevated);
    this.rings.setElevated(node.hoverRing, elevated);
    if (elevated) {
      node.onIce = false;
      node.normal.copy(node.root.up);
      node.groundMarks.quaternion.identity();
      node.groundMarks.position.set(0, .034, 0);
    }
    node.root.invalidateMatrix();
  }
}
