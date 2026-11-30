import * as THREE from 'three';
import { FogState, MILLI_TILE, type CampaignDirective, type EntityId, type EntityRenderState,
  type HistoricalLandmark, type RenderSnapshot } from '@empire/contracts';
import { campaignDirectiveLabels, getCampaignDirectivePreview } from '../ui/campaign-directive-bar.js';
import { roleName } from '../app/entity-presentation.js';
import { getGamePreferences } from '../app/game-preferences.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { drawCaptureProgress, drawGoldBadge } from './building-lifecycle-fx.js';
import { drawVeteranBadge } from './ability-fx.js';
import type { FogSubject } from './scenery-fog.js';
import { drawCombatHealthBar, shouldShowCombatHealthBar } from './combat-health-overlay.js';
import type { BuildingGhost } from './build-ghost.js';
import { drawEconomyOverlay } from './living-economy-visuals.js';

const economyPoint = new THREE.Vector3();
const economyScreen = { x: 0, y: 0 };

export function drawPlanningOverlay(ctx: CanvasRenderingContext2D, rect: DOMRect, camera: IsometricCameraRig,
  ghost: BuildingGhost, pendingId: string | null, selected: ReadonlySet<EntityId>,
  entities: ReadonlyMap<EntityId, EntityRenderState>, heightAt: (x: number, z: number) => number): void {
  const marks = ghost.planning.marks(selected, ghost.placementPreview(pendingId), ghost.wallPreview(pendingId), entities);
  drawEconomyOverlay(ctx, marks, (x, z) => {
    camera.projectWorldToScreen(economyPoint.set(x, heightAt(x, z), z), rect, economyScreen);
    economyScreen.x -= rect.left;
    economyScreen.y -= rect.top;
    return economyScreen;
  }, ghost.planning.explored, ctx.canvas.width / Math.max(1, rect.width));
}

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

let mapSnapshot: RenderSnapshot | null = null;
let localDirective: CampaignDirective | undefined;
let groundHeight: ((x: number, z: number) => number) | undefined;

export function setCampaignMapOverlay(snapshot: RenderSnapshot | null, localPlayerId: number,
  heightAt?: (x: number, z: number) => number): void {
  mapSnapshot = snapshot;
  groundHeight = heightAt;
  localDirective = snapshot?.viewerPlayerId === localPlayerId
    ? snapshot.players.find(player => player.playerId === localPlayerId)?.campaignDirective : undefined;
}

// Small line engravings keep the four kinds distinct even without a CJK symbol font.
function drawEngraving(ctx: CanvasRenderingContext2D, kind: HistoricalLandmark['kind'], x: number, y: number): void {
  ctx.save();
  ctx.translate(x, y);
  ctx.beginPath();
  if (kind === 'fallen_citadel') {
    ctx.moveTo(-5, 4); ctx.lineTo(-5, -4); ctx.lineTo(-2, -4); ctx.lineTo(-2, -1);
    ctx.lineTo(1, -1); ctx.lineTo(1, -4); ctx.lineTo(5, -4); ctx.lineTo(5, 4); ctx.closePath();
  } else if (kind === 'winter_crossing') {
    ctx.moveTo(-5, 2); ctx.quadraticCurveTo(0, -8, 5, 2);
    ctx.moveTo(-6, 4); ctx.lineTo(-2, 3); ctx.lineTo(2, 5); ctx.lineTo(6, 3);
  } else if (kind === 'trade_crossroad') {
    ctx.moveTo(-5, 4); ctx.lineTo(4, -5); ctx.moveTo(-4, -4); ctx.lineTo(5, 5);
    ctx.moveTo(-1, -4); ctx.lineTo(4, -5); ctx.lineTo(3, 0);
  } else {
    ctx.moveTo(-5, 5); ctx.lineTo(5, -5); ctx.moveTo(5, 5); ctx.lineTo(-5, -5);
    ctx.moveTo(-5, 1); ctx.lineTo(-1, 5); ctx.moveTo(5, 1); ctx.lineTo(1, 5);
  }
  ctx.stroke();
  ctx.restore();
}

export class BattlefieldOverlay {
  private readonly labels: Array<{ x: number; y: number; z: number; text: string; color: string; age: number; kind: LabelKind }> = [];
  private readonly overlayPoint = new THREE.Vector3();
  private readonly overlayScreen = { x: 0, y: 0 };
  private readonly occupied: number[] = [];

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
    const hasLandmarks = !!mapSnapshot?.historicalLandmarks?.length;
    this.occupied.length = 0;

    for (const node of nodes) {
      const { entity } = node;
      if (!node.root.visible || node.fog.state !== FogState.VISIBLE || entity.kind === 'resource') continue;
      const id = entity.id, isSelected = selectedIds.has(id);

      const progress = entity.constructionProgress ?? 1;
      const underBuild = entity.kind === 'building' && progress < 1;
      const showBar = shouldShowCombatHealthBar(entity, healthBars, isSelected);
      const rank = entity.kind === 'unit' ? entity.veteranRank ?? 0 : 0;
      const focusedBuilding = entity.kind === 'building' && (isSelected || hoveredId === id);
      const bonus = focusedBuilding ? entity.influenceBonusPct ?? 0 : 0;
      const capture = entity.defId === 'sacred_site' ? entity.sacredCaptureProgress ?? 0 : 0;
      const capturing = capture > 0 && capture < 1;
      const crew = focusedBuilding || entity.kind === 'unit' ? entity.garrisonCount ?? 0 : 0;
      if (!showBar && !rank && !bonus && !capturing && !crew) continue;

      tmp.copy(node.root.position);
      // Keep the building gauge just outside its ground silhouette at any zoom or camera yaw.
      // Its roof remains clear for hover text, flags and the sacred-site capture message.
      const atFoundation = entity.kind === 'building' && showBar && !capturing;
      if (crew && entity.kind === 'building') {
        tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
        const roof = cameraRig.projectWorldToScreen(tmp, viewportRect, this.overlayScreen);
        if (hasLandmarks) this.occupied.push(roof.x - left - 29, roof.y - top - 19, 58, 23);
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
      if (hasLandmarks) this.occupied.push(x - 4, y - 16, w + 8, h + 22);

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
      // Same language as the HUD chips: warm smoked glass, a tone dot, the name in the display serif.
      const titleFont = '500 14px "Empire Serif", "Noto Serif SC", serif';
      const detailFont = '12px "Noto Sans SC", "Microsoft YaHei UI", sans-serif';
      ctx.font = titleFont;
      const titleWidth = ctx.measureText(hoverBadge.title).width;
      const subtitle = hovered.entity.defId === 'villager' && hovered.entity.ownerId > 0
        ? `${roleName(undefined, hovered.entity)} · ${hoverBadge.subtitle}`
        : hoverBadge.subtitle;
      ctx.font = detailFont;
      const detailWidth = subtitle ? ctx.measureText(subtitle).width + 10 : 0;
      const h = 28;
      const w = Math.ceil(titleWidth + detailWidth + 34);
      const x = Math.round(Math.max(6, Math.min(width - w - 6, sp.x - left - w / 2)));
      const y = Math.round(Math.max(42, Math.min(height - 36, sp.y - top - 36)));
      if (hasLandmarks) this.occupied.push(x, y, w, h);
      ctx.save();
      ctx.shadowColor = 'rgba(0, 0, 0, 0.45)';
      ctx.shadowBlur = 16;
      ctx.shadowOffsetY = 6;
      ctx.fillStyle = 'rgba(24, 21, 18, 0.86)';
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, h / 2);
      ctx.fill();
      ctx.restore();
      ctx.fillStyle = hoverBadge.accentColor;
      ctx.beginPath();
      ctx.arc(x + 13, y + h / 2, 3, 0, Math.PI * 2);
      ctx.fill();
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = '#efe7d6';
      ctx.font = titleFont;
      ctx.fillText(hoverBadge.title, x + 23, y + h / 2 + 1);
      if (subtitle) {
        ctx.font = detailFont;
        ctx.fillStyle = 'rgba(239, 231, 214, 0.7)';
        ctx.fillText(subtitle, x + 33 + titleWidth, y + h / 2 + 1);
      }
    }
    if (mapSnapshot) this.drawMapMarks(ctx, viewportRect, cameraRig, mapSnapshot);
    ctx.restore();
  }

  private groundPoint(camera: IsometricCameraRig, rect: DOMRect, x: number, z: number) {
    this.overlayPoint.set(x, groundHeight?.(x, z) ?? 0, z);
    const point = camera.projectWorldToScreen(this.overlayPoint, rect, this.overlayScreen);
    point.x -= rect.left;
    point.y -= rect.top;
    return point;
  }

  private drawMapMarks(ctx: CanvasRenderingContext2D, rect: DOMRect, camera: IsometricCameraRig, snapshot: RenderSnapshot): void {
    const preview = getCampaignDirectivePreview();
    if (!snapshot.historicalLandmarks?.length && !localDirective && !preview) return;
    ctx.save();
    // Existing health bars and hover text stay on top. Paint each map symbol's ink before its backing.
    ctx.globalCompositeOperation = 'destination-over';
    if (preview) this.drawZone(ctx, rect, camera, preview, true);
    if (localDirective) this.drawZone(ctx, rect, camera, localDirective, false);
    const fade = 0.84 - 0.57 * THREE.MathUtils.clamp((camera.frustumHeight - 15) / 9, 0, 1);
    ctx.globalAlpha = fade;
    ctx.font = '600 12px "Songti SC", SimSun, serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    for (const mark of snapshot.historicalLandmarks ?? []) {
      const x = mark.x / MILLI_TILE, z = mark.y / MILLI_TILE;
      const fog = snapshot.fogGrid[Math.floor(z) * snapshot.mapWidth + Math.floor(x)];
      if (snapshot.viewerPlayerId >= 0 && (fog ?? FogState.UNEXPLORED) === FogState.UNEXPLORED) continue;
      const anchor = this.groundPoint(camera, rect, x, z);
      if (anchor.x < 0 || anchor.x > rect.width || anchor.y < 0 || anchor.y > rect.height) continue;
      const w = Math.ceil(ctx.measureText(mark.name).width) + 28;
      const left = Math.round(anchor.x - w / 2);
      if (left < 2 || left + w > rect.width - 2) continue;
      for (const dy of [10, -29, 31]) {
        const top = Math.round(anchor.y + dy);
        if (top < 2 || top + 19 > rect.height - 2 || this.overlaps(left, top, w, 19)) continue;
        ctx.fillStyle = '#49351e';
        ctx.fillText(mark.name, left + 21, top + 10);
        ctx.strokeStyle = '#715839';
        ctx.lineWidth = 1.2;
        drawEngraving(ctx, mark.kind, left + 11, top + 9);
        ctx.strokeStyle = '#8a7048';
        ctx.lineWidth = 1;
        ctx.strokeRect(left + .5, top + .5, w - 1, 18);
        ctx.fillStyle = '#f2deb1';
        ctx.fillRect(left, top, w, 19);
        this.occupied.push(left - 2, top - 2, w + 4, 23);
        break;
      }
    }
    ctx.restore();
  }

  private overlaps(x: number, y: number, width: number, height: number): boolean {
    const boxes = this.occupied;
    for (let i = 0; i < boxes.length; i += 4) {
      if (x < boxes[i]! + boxes[i + 2]! && x + width > boxes[i]! &&
          y < boxes[i + 1]! + boxes[i + 3]! && y + height > boxes[i + 1]!) return true;
    }
    return false;
  }

  private drawZone(ctx: CanvasRenderingContext2D, rect: DOMRect, camera: IsometricCameraRig,
    directive: Pick<CampaignDirective, 'x' | 'y' | 'kind' | 'radiusTiles' | 'retreatLossPct'>, preview: boolean): void {
    const x = directive.x / MILLI_TILE, z = directive.y / MILLI_TILE;
    const center = this.groundPoint(camera, rect, x, z);
    const cx = Math.round(center.x), cy = Math.round(center.y);
    const projectedRadius = directive.radiusTiles * rect.height / camera.frustumHeight;
    if (cx + projectedRadius < 0 || cx - projectedRadius > rect.width ||
        cy + projectedRadius < 0 || cy - projectedRadius > rect.height) return;
    ctx.save();
    const ink = preview ? '#e9d5a4' : '#9acace';
    const label = campaignDirectiveLabels[directive.kind] + ' · 损失 ' + directive.retreatLossPct + '% 撤退';
    ctx.font = '600 11px "Microsoft YaHei", sans-serif';
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    const w = Math.ceil(ctx.measureText(label).width) + 15;
    const top = cy - 26;
    ctx.fillStyle = ink;
    ctx.fillText(label, cx + 5, top + 8);
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(cx, cy); ctx.lineTo(cx, top); ctx.lineTo(cx + w, top);
    ctx.stroke();
    ctx.fillStyle = 'rgba(27,38,32,.78)';
    ctx.beginPath();
    ctx.moveTo(cx, top); ctx.lineTo(cx + w, top); ctx.lineTo(cx + w - 5, top + 8);
    ctx.lineTo(cx + w, top + 16); ctx.lineTo(cx, top + 16); ctx.closePath();
    ctx.fill();
    this.occupied.push(cx - 2, top - 2, w + 4, 28);
    ctx.setLineDash(preview ? [4, 5] : [8, 6]);
    ctx.globalAlpha = preview ? .83 : .64;
    ctx.beginPath();
    for (let i = 0; i < 48; i++) {
      const a = 2 * Math.PI * i / 48;
      const p = this.groundPoint(camera, rect, x + directive.radiusTiles * Math.cos(a), z + directive.radiusTiles * Math.sin(a));
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    }
    ctx.closePath();
    ctx.stroke();
    ctx.fillStyle = preview ? 'rgba(223,186,109,.07)' : 'rgba(112,179,183,.06)';
    ctx.fill();
    ctx.restore();
  }

  clear(): void { this.labels.length = 0; }
}
