import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, GAIA_PLAYER_ID, TEAM_COLORS, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';
import { MeadowDrawList } from '../src/render/meadow-draw-list.js';
import { createMeadowGrass } from '../src/render/meadow-grass.js';
import { MinimapRenderer } from '../src/render/minimap.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';
import { VfxSystem } from '../src/render/vfx-system.js';
import { createWallBastion } from '../src/render/wall-bastions.js';

function field(width: number): MapDocument {
  return { id: 'meadow', name: 'Meadow', templateId: 'open_plains', seed: 12, width, height: width,
    terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1), placements: [], playerStarts: [] };
}

it('saturates smoke, footprints and impact rings in three draws and reuses the same GPU allocations after expiry', () => {
  const fog = new THREE.DataTexture(), scene = new THREE.Scene(), fx = new VfxSystem(scene, fog);
  const saturate = () => {
    // Fill the shared projectile/debris pool with smoke first, then stress the two independent decal pools.
    for (let i = 0; i < 256; i++) fx.spawnSmokePuff(1, 0, 1, 'soot');
    for (let i = 0; i < 80; i++) {
      fx.spawnFootstep(1, 0, 1, false, 0);
      fx.spawnPetardBlast(1, 0, 1);
    }
    fx.update(.02);
  };
  const live = () => scene.children.filter((o): o is THREE.InstancedMesh =>
    o instanceof THREE.InstancedMesh && o.visible && o.count > 0);
  let disposed = false;
  try {
    saturate();
    const meshes = live();
    expect(meshes.map(m => [m.name, m.count]).sort()).toEqual([
      ['VFX footstep', 48], ['VFX ring', 64], ['VFX soot', 199],
    ]);
    const totalNodes = scene.children.length;
    const buffers = meshes.map(m => m.instanceMatrix);
    const releases = meshes.map(m => vi.spyOn(m.geometry, 'dispose'));
    fx.update(4);
    expect(live()).toHaveLength(0);
    saturate();
    expect(scene.children).toHaveLength(totalNodes);
    expect(live().every((m, i) => m === meshes[i] && m.instanceMatrix === buffers[i])).toBe(true);
    fx.dispose(); disposed = true;
    expect(releases.every(spy => spy.mock.calls.length === 1)).toBe(true);
    expect(meshes.every(m => m.parent === null)).toBe(true);
  } finally { if (!disposed) fx.dispose(); fog.dispose(); }
});

it('keeps each tuft inside the single-pass 15-triangle budget and uploads only a changed grass slot', () => {
  const map = field(24), rig = buildTerrainRig(map), grass = createMeadowGrass(map, rig, { value: 0 });
  const geometry = new THREE.PlaneGeometry(1, 1), mat = new THREE.MeshBasicMaterial();
  const xs = [2, 3, 9, 10, 17, 18], mesh = new THREE.InstancedMesh(geometry, mat, xs.length);
  try {
    expect(grass.count).toBeGreaterThan(0);
    const triangles = grass.geometry.index!.count / 3;
    expect(triangles).toBeGreaterThanOrEqual(9);
    expect(triangles).toBeLessThanOrEqual(15);
    expect(grass.material.forceSinglePass).toBe(true);
    xs.forEach((x, i) => mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, 0, 0)));
    geometry.setAttribute('aTint', new THREE.InstancedBufferAttribute(new Float32Array(xs.length * 4), 4));
    const attribute = () => new THREE.InstancedBufferAttribute(new Float32Array(xs.length).fill(1), 1);
    const list = new MeadowDrawList(mesh, 24, attribute(), attribute());
    const fog = new Uint8Array(24).fill(1), view = new THREE.Frustum();
    list.update(view, true, fog, 1);
    expect(mesh.count).toBe(xs.length);
    mesh.instanceMatrix.clearUpdateRanges();
    fog[3] = 0;
    list.update(view, false, fog, 2);
    expect(mesh.count).toBe(xs.length - 1);
    expect(mesh.instanceMatrix.updateRanges).toEqual([{ start: 16, count: 16 }]);
    const version = mesh.instanceMatrix.version;
    list.update(view, true, fog, 3);
    expect(mesh.instanceMatrix.version).toBe(version);
  } finally {
    mesh.dispose(); geometry.dispose(); mat.dispose();
    grass.geometry.dispose(); grass.material.dispose(); grass.dispose(); rig.dispose();
  }
});

it.each(['stone_wall', 'palisade_wall'])('keeps textured %s bastions below 300 triangles and uploads a single swapped slot', id => {
  const scene = new THREE.Scene(), map = new THREE.Texture(), borrowed = vi.spyOn(map, 'dispose');
  const place = (x: number) => {
    const root = new THREE.Group(), model = new THREE.Group();
    scene.add(root); root.position.set(x, 0, 2);
    const bastion = createWallBastion(id, root, model, 1.1, { getTexture: () => map })!;
    bastion.sync({ id: x, ownerId: 1, hp: 100, action: 'idle' } as EntityRenderState, true);
    return bastion;
  };
  const left = place(2), right = place(8);
  try {
    const batch = scene.children.find(o => o instanceof THREE.InstancedMesh) as THREE.InstancedMesh;
    const mat = batch.material as THREE.MeshStandardMaterial;
    const triangles = batch.geometry.index!.count / 3;
    expect(triangles).toBeGreaterThanOrEqual(150);
    expect(triangles).toBeLessThanOrEqual(300);
    expect(mat.map).toBeInstanceOf(THREE.Texture);
    const releases = [vi.spyOn(batch, 'dispose'), vi.spyOn(mat, 'dispose'), vi.spyOn(batch.geometry, 'dispose')];
    if (mat.map !== map) releases.push(vi.spyOn(mat.map!, 'dispose'));
    batch.instanceMatrix.clearUpdateRanges();
    const version = batch.instanceMatrix.version;
    left.frame(.1); right.frame(.1);
    expect(batch.instanceMatrix.version).toBe(version);
    left.dispose();
    expect(batch.count).toBe(1);
    expect(batch.instanceMatrix.updateRanges).toEqual([{ start: 0, count: 16 }]);
    right.dispose();
    expect(batch.parent).toBe(null);
    expect(releases.every(spy => spy.mock.calls.length === 1)).toBe(true);
    expect(borrowed).not.toHaveBeenCalled();
  } finally { left.dispose(); right.dispose(); map.dispose(); }
});

// The real renderer operates in CSS pixels. Record device-pixel blits as well as vector ink.
class ChartCanvas extends EventTarget {
  width = 96; height = 96; clientWidth = 96; clientHeight = 96;
  readonly blits: number[][] = [];
  readonly colors: string[] = [];
  readonly ctx = {
    canvas: this, fillStyle: '', globalAlpha: 1,
    fillRect: () => this.colors.push(this.ctx.fillStyle), fill: () => this.colors.push(this.ctx.fillStyle),
    drawImage: (_source: ChartCanvas, ...rect: number[]) => this.blits.push(rect),
    createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    putImageData() {}, setTransform() {}, translate() {}, beginPath() {}, moveTo() {}, lineTo() {}, arc() {},
    closePath() {}, stroke() {}, rect() {}, clip() {}, restore() {}, save() {},
  };
  getContext() { return this.ctx; }
}

it('updates moving units at 10 Hz and erases camera/pulse ink with local DPR-aware copies, with a unit first in the list', () => {
  const front = new ChartCanvas(), layers = [front];
  vi.stubGlobal('document', { createElement: () => { const layer = new ChartCanvas(); layers.push(layer); return layer; } });
  vi.stubGlobal('window', { devicePixelRatio: 2 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  let time = 0;
  const clock = vi.spyOn(performance, 'now').mockImplementation(() => time);
  const map = field(24), atlas = new MinimapRenderer(front as unknown as HTMLCanvasElement, map, () => {});
  const bounds = (x: number) => [new THREE.Vector3(x,0,1), new THREE.Vector3(x+3,0,1),
    new THREE.Vector3(x+3,0,4), new THREE.Vector3(x,0,4)];
  let corners = bounds(1);
  const camera = { getVisibleWorldBounds: () => corners } as unknown as IsometricCameraRig;
  const unit = { id: 1, defId: 'archer', ownerId: 0, kind: 'unit', x: 2000, y: 4000 };
  const gold = { id: 2, defId: 'gold_mine', ownerId: GAIA_PLAYER_ID, kind: 'resource', x: 20000, y: 18000 };
  const snapshot = (x: number) => ({ entities: [{ ...unit, x }, gold], players: [{ playerId: 0, colorIndex: 0 }],
    fogGrid: new Uint8Array(24 * 24).fill(FogState.VISIBLE) }) as RenderSnapshot;
  const render = (snap: RenderSnapshot) => atlas.render(snap, camera, {} as DOMRect);
  const clear = () => { for (const c of layers) c.colors.length = c.blits.length = 0; };
  const localOnly = () => expect(front.blits.every(b => b.length === 8 && b[2]! * b[3]! < front.width * front.height / 2)).toBe(true);
  try {
    render(snapshot(2000));
    const next = snapshot(4000);
    clear(); time = 50; render(next);
    expect(front.blits).toHaveLength(0);
    time = 101; render(next); // The pending sample must paint even if no further snapshot arrives.
    expect(front.blits.length).toBeGreaterThan(0);
    localOnly();
    const colors = layers.flatMap(c => c.colors);
    expect(colors).toContain(TEAM_COLORS[0]);
    expect(colors).not.toContain('#f4cb66');
    clear(); corners = bounds(3); atlas.addFlare(4, 3); render(next);
    time += 16; render(next);
    expect(front.blits.length).toBeGreaterThan(0);
    localOnly();
    expect(layers.slice(1).every(c => !c.colors.length && !c.blits.length)).toBe(true);
  } finally { atlas.dispose(); clock.mockRestore(); vi.unstubAllGlobals(); }
});
