import {
  FogState,
  GAIA_PLAYER_ID,
  MILLI_TILE,
  TEAM_COLORS,
  type MapDocument,
  type RenderSnapshot,
} from '@empire/contracts';
import type { IsometricCameraRig } from './camera-rig.js';

function terrainHex(t: string): string {
  switch (t) {
    case 'deep_water':
      return '#1d4d6b';
    case 'shallow_water':
      return '#3c7a89';
    case 'sand':
      return '#bfa972';
    case 'dirt':
      return '#7c6546';
    case 'rock':
      return '#68645d';
    case 'meadow':
      return '#4d7c36';
    default:
      return '#3c682c';
  }
}

export class MinimapRenderer {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;
  private readonly map: MapDocument;
  private readonly baseLayer: HTMLCanvasElement;
  private dragging = false;

  constructor(
    canvas: HTMLCanvasElement,
    map: MapDocument,
    private readonly onJumpTile: (tx: number, ty: number) => void,
  ) {
    this.canvas = canvas;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Failed to get minimap 2D context');
    this.ctx = ctx;
    this.map = map;

    // Pre-render static terrain bitmap
    this.baseLayer = document.createElement('canvas');
    this.baseLayer.width = map.width;
    this.baseLayer.height = map.height;
    const bCtx = this.baseLayer.getContext('2d')!;
    for (let y = 0; y < map.height; y++) {
      for (let x = 0; x < map.width; x++) {
        bCtx.fillStyle = terrainHex(map.terrain[y * map.width + x] ?? 'grass');
        bCtx.fillRect(x, y, 1, 1);
      }
    }

    const handlePointer = (ev: PointerEvent) => {
      const rect = this.canvas.getBoundingClientRect();
      const nx = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height));
      this.onJumpTile(nx * this.map.width, ny * this.map.height);
    };

    this.canvas.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0) return;
      this.dragging = true;
      handlePointer(ev);
    });
    window.addEventListener('pointermove', (ev) => {
      if (this.dragging) handlePointer(ev);
    });
    window.addEventListener('pointerup', () => {
      this.dragging = false;
    });
  }

  render(snapshot: RenderSnapshot, cameraRig: IsometricCameraRig, viewportRect: DOMRect): void {
    const cw = this.canvas.width;
    const ch = this.canvas.height;
    const sx = cw / this.map.width;
    const sy = ch / this.map.height;

    this.ctx.imageSmoothingEnabled = false;
    this.ctx.drawImage(this.baseLayer, 0, 0, cw, ch);

    // Draw Fog of War overlay
    const fog = snapshot.fogGrid;
    for (let y = 0; y < this.map.height; y++) {
      for (let x = 0; x < this.map.width; x++) {
        const f = fog[y * this.map.width + x] ?? 0;
        if (f === FogState.UNEXPLORED) {
          this.ctx.fillStyle = 'rgba(8, 10, 14, 0.94)';
          this.ctx.fillRect(x * sx, y * sy, Math.ceil(sx), Math.ceil(sy));
        } else if (f === FogState.EXPLORED) {
          this.ctx.fillStyle = 'rgba(10, 12, 16, 0.45)';
          this.ctx.fillRect(x * sx, y * sy, Math.ceil(sx), Math.ceil(sy));
        }
      }
    }

    // Draw entities
    const colorByPlayer = new Map<number, string>();
    for (const p of snapshot.players) {
      colorByPlayer.set(p.playerId, TEAM_COLORS[p.colorIndex] ?? '#ffffff');
    }

    for (const e of snapshot.entities) {
      const px = (e.x / MILLI_TILE) * sx;
      const py = (e.y / MILLI_TILE) * sy;
      if (e.ownerId === GAIA_PLAYER_ID) {
        this.ctx.fillStyle =
          e.defId === 'gold_mine'
            ? '#facc15'
            : e.defId === 'stone_mine'
              ? '#cbd5e1'
              : e.defId === 'berry_bush'
                ? '#f43f5e'
                : '#14532d';
        this.ctx.fillRect(px - 1, py - 1, 2.5, 2.5);
      } else {
        this.ctx.fillStyle = colorByPlayer.get(e.ownerId) ?? '#ffffff';
        const size = e.kind === 'building' ? 5 : 3;
        this.ctx.fillRect(px - size / 2, py - size / 2, size, size);
      }
    }

    // Draw camera frustum trapezoid
    const corners = cameraRig.getVisibleWorldBounds(viewportRect);
    if (corners) {
      this.ctx.strokeStyle = '#f8fafc';
      this.ctx.lineWidth = 1.5;
      this.ctx.beginPath();
      this.ctx.moveTo(corners[0].x * sx, corners[0].z * sy);
      this.ctx.lineTo(corners[1].x * sx, corners[1].z * sy);
      this.ctx.lineTo(corners[2].x * sx, corners[2].z * sy);
      this.ctx.lineTo(corners[3].x * sx, corners[3].z * sy);
      this.ctx.closePath();
      this.ctx.stroke();
    }
  }
}
