import * as THREE from 'three';
import { FogState, type EntityId, type EntityRenderState } from '@empire/contracts';
import { roleName } from '../app/entity-presentation.js';
import { getGamePreferences } from '../app/game-preferences.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { drawCaptureProgress, drawGoldBadge } from './building-lifecycle-fx.js';
import { drawVeteranBadge } from './ability-fx.js';
import type { FogSubject } from './scenery-fog.js';
import { drawCombatHealthBar, shouldShowCombatHealthBar } from './combat-health-overlay.js';

export interface HoverBadgeInfo {
  entityId: EntityId;
  title: string;
  subtitle: string;
  accentColor: string;
}

export interface OverlayNode {
  root: THREE.Group;
  entity: EntityRenderState;
  modelHeight: number;
  cullRadius: number;
  fog: FogSubject;
  factionColorIndex: number | undefined;
}

export type LabelKind = 'tactical' | 'deposit' | 'civBonus';

export class BattlefieldOverlay {
  private readonly labels: Array<{ x: number; y: number; z: number; text: string; color: string; age: number; kind: LabelKind }> = [];
  private readonly overlayPoint = new THREE.Vector3();
  private readonly overlayScreen = { x: 0, y: 0 };

  constructor(private readonly isVisible: (x: number, z: number) => boolean) {}

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string, kind: LabelKind = 'tactical'): void {
    if (kind === 'tactical' && !getGamePreferences().tacticalCallouts) return;
    this.labels.push({ x, y, z, text, color, age: 0, kind });
  }

  update(dtSec: number, realDt: number): void {
    for (let i = this.labels.length - 1; i >= 0; i--) {
      const label = this.labels[i]!;
      label.age += label.kind === 'civBonus' ? dtSec : realDt;
      if (label.age >= 1.35) this.labels.splice(i, 1);
    }
  }

  drawOverlay(ctx: CanvasRenderingContext2D, viewportRect: DOMRect, cameraRig: IsometricCameraRig,
    nodes: Iterable<OverlayNode>, selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null, hoveredId?: EntityId | null, hovered?: OverlayNode | null): void {
    const { width, height, left, top } = viewportRect;
    const dpr = ctx.canvas.width / Math.max(1, width);
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.scale(dpr, dpr);
    const tmp = this.overlayPoint;
    const { healthBars, tacticalCallouts } = getGamePreferences();
    const groundDepthPixels = Math.sin(cameraRig.pitch) * height / cameraRig.frustumHeight;

    for (const node of nodes) {
      const { entity } = node;
      if (!node.root.visible || node.fog.state !== FogState.VISIBLE || entity.kind === 'resource') continue;
      const id = entity.id, isSelected = selectedIds.has(id);

      const progress = entity.constructionProgress ?? 1;
      const underBuild = entity.kind === 'building' && progress < 1;
      const showBar = shouldShowCombatHealthBar(entity, healthBars, isSelected);
      const rank = entity.kind === 'unit' ? entity.veteranRank ?? 0 : 0;
      const bonus = entity.kind === 'building' && (isSelected || hoveredId === id) ? entity.influenceBonusPct ?? 0 : 0;
      const capture = entity.defId === 'sacred_site' ? entity.sacredCaptureProgress ?? 0 : 0;
      const capturing = capture > 0 && capture < 1;
      const crew = entity.garrisonCount ?? 0;
      if (!showBar && !rank && !bonus && !capturing && !crew) continue;

      tmp.copy(node.root.position);
      // Keep the building gauge just outside its ground silhouette at any zoom or camera yaw.
      // Its roof remains clear for hover text, flags and the sacred-site capture message.
      const atFoundation = entity.kind === 'building' && showBar && !capturing;
      if (crew && entity.kind === 'building') {
        tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
        const roof = cameraRig.projectWorldToScreen(tmp, viewportRect, this.overlayScreen);
        drawGoldBadge(ctx, Math.round(roof.x - left) - 25, Math.round(roof.y - top), 50, false, `驻军 ${crew}`);
        if (!showBar && !bonus && !capturing) continue;
        tmp.copy(node.root.position);
      }
      if (!atFoundation) tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect, this.overlayScreen);
      const w = entity.kind === 'building' ? 51 : 27;
      const h = entity.kind === 'building' ? 4 : 3;
      const x = Math.round(sp.x - left - w * 0.5);
      const y = Math.round(sp.y - top + (atFoundation ? node.cullRadius * groundDepthPixels + 6 : 0));
      if (x < -w || x > width || y < 0 || y > height) continue;

      if (capturing) {
        drawCaptureProgress(ctx, Math.round(sp.x - left), y, capture);
        continue;
      }
      if (bonus || (crew && entity.kind === 'unit')) {
        drawGoldBadge(ctx, x, y, w, showBar, bonus ? `+${bonus}%` : `载员 ${crew}`);
      }
      if (rank) drawVeteranBadge(ctx, x + w / 2, y - (showBar ? 5 : 0), rank);
      if (!showBar) continue;
      drawCombatHealthBar(ctx, x, y, w, h, entity, underBuild ? progress : undefined, node.factionColorIndex);
    }

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 13px Georgia, "Microsoft YaHei", sans-serif';
    for (const lbl of this.labels) {
      if (lbl.kind === 'tactical' && !tacticalCallouts || !this.isVisible(lbl.x, lbl.z)) continue;
      const t = lbl.age / 1.35;
      tmp.set(lbl.x, lbl.y + t * 1.15, lbl.z);
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect, this.overlayScreen);
      ctx.globalAlpha = Math.max(0, 1 - t * t);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = '#273027';
      ctx.strokeText(lbl.text, sp.x - left, sp.y - top);
      ctx.fillStyle = lbl.color;
      ctx.fillText(lbl.text, sp.x - left, sp.y - top);
    }
    ctx.globalAlpha = 1;

    if (hoverBadge && hovered?.root.visible) {
      tmp.copy(hovered.root.position);
      tmp.y += hovered.modelHeight * Math.max(0.18, hovered.entity.constructionProgress ?? 1) + 0.18;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect, this.overlayScreen);
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      const titleWidth = ctx.measureText(hoverBadge.title).width;
      const subtitle = hovered.entity.defId === 'villager' && hovered.entity.ownerId > 0
        ? `${roleName(undefined, hovered.entity)} · ${hoverBadge.subtitle}`
        : hoverBadge.subtitle;
      ctx.font = '11px "Microsoft YaHei", sans-serif';
      const detailWidth = subtitle ? ctx.measureText(subtitle).width + 9 : 0;
      const w = Math.ceil(titleWidth + detailWidth + 25);
      const x = Math.round(Math.max(6, Math.min(width - w - 6, sp.x - left - w / 2)));
      const y = Math.round(Math.max(42, Math.min(height - 32, sp.y - top - 32)));
      ctx.fillStyle = 'rgba(19, 34, 30, 0.96)';
      ctx.fillRect(x, y, w, 23);
      ctx.strokeStyle = '#8f805e';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, 22);
      ctx.fillStyle = hoverBadge.accentColor;
      ctx.fillRect(x + 3, y + 4, 2, 15);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#f7eac5';
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      ctx.fillText(hoverBadge.title, x + 11, y + 12);
      if (subtitle) {
        ctx.font = '11px "Microsoft YaHei", sans-serif';
        ctx.fillStyle = '#c8cbb6';
        ctx.fillText(subtitle, x + 20 + titleWidth, y + 12);
      }
    }
    ctx.restore();
  }

  clear(): void { this.labels.length = 0; }
}
