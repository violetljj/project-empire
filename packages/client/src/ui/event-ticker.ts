import { FogState, MILLI_TILE, type RenderSnapshot, type SimEvent, type VictoryCountdown } from '@empire/contracts';
import { game, registry, sound } from '../app/game-state.js';
import { RESOURCE_ZH } from '../app/entity-presentation.js';
import { signalLabels } from './flare-wheel.js';

export const victoryObjective: Record<VictoryCountdown['kind'], string> = {
  wonder: '帝国奇观', relics: '全圣物', sacred_sites: '圣地控制',
};

type Place = { x: number; y: number };
type Report = { text: string; place?: Place; locationLabel?: string };

function describe(event: SimEvent, snapshot: RenderSnapshot): Report | undefined {
  const realm = (id: number) => {
    const player = snapshot.players.find(p => p.playerId === id);
    return id === snapshot.viewerPlayerId ? '我方' : (player && registry.civilizations.get(player.civId)?.displayName) ?? `势力 ${id + 1}`;
  };
  const visible = ({ x, y }: Place) =>
    snapshot.fogGrid[Math.floor(y / MILLI_TILE) * snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
  switch (event.type) {
    case 'edict_enacted': {
      const point = event.x !== undefined && event.y !== undefined ? { x: event.x, y: event.y } : undefined;
      const place = point && (event.playerId === snapshot.viewerPlayerId || visible(point)) ? point : undefined;
      sound.playRoyalEdictHorn();
      return { text: `${realm(event.playerId)}颁布《${event.label}》`, place };
    }
    case 'civ_bonus_triggered': {
      const own = event.playerId === snapshot.viewerPlayerId;
      const place = event.x !== undefined && event.y !== undefined ? { x: event.x, y: event.y } : undefined;
      if (!own && (!place || !visible(place))) return;
      // Realm-wide awards such as an age-up can have no battlefield coordinates.
      const home = !place && own ? snapshot.entities.find(e =>
        e.ownerId === event.playerId && registry.entities.get(e.defId)?.tags.includes('town_center')) : undefined;
      sound.playTributeCoins();
      return { text: [realm(event.playerId) + ' · ' + event.title, event.detail].filter(Boolean).join(' · '),
        place: place ?? home, locationLabel: home ? '移至己方城镇中心' : undefined };
    }
    case 'sacred_site_captured':
      if (event.ownerId !== snapshot.viewerPlayerId && !visible(event)) return;
      sound.playMapFlare();
      return { text: `${realm(event.ownerId)}占领了神圣遗址`, place: event };
    case 'age_advanced':
      return { text: `${realm(event.playerId)}进入${registry.ages.get(event.newAge)?.displayName ?? event.newAge}` };
    case 'diplomacy_changed': {
      const stance = { ally: '同盟', neutral: '中立', enemy: '敌对' }[event.stance];
      return { text: `${realm(event.playerId)}对${realm(event.targetPlayerId)}的立场转为${stance}` };
    }
    case 'tribute_sent':
      return { text: `${realm(event.toPlayerId)}收到${realm(event.fromPlayerId)}进贡的 ${event.netAmount} ${RESOURCE_ZH[event.resource]}` };
    case 'unit_converted': {
      const involved = event.oldOwnerId === snapshot.viewerPlayerId || event.newOwnerId === snapshot.viewerPlayerId;
      if (!involved && !visible(event)) return;
      const name = registry.entities.get(event.defId)?.displayName ?? event.defId;
      sound.playDiplomacyHorn('ally');
      return { text: `${realm(event.newOwnerId)}僧侣成功招降${realm(event.oldOwnerId)}的${name}！`, place: event };
    }
    case 'victory_countdown_started': {
      const wonder = event.kind === 'wonder' && snapshot.entities.find(e =>
        e.ownerId === event.ownerPlayerId && registry.entities.get(e.defId)?.tags.includes('wonder'));
      return { text: `${realm(event.ownerPlayerId)}启动${victoryObjective[event.kind]}胜利倒计时`, place: wonder || undefined };
    }
    case 'building_completed': {
      const building = snapshot.entities.find(e => e.id === event.entityId);
      if (!building) return;
      const tile = Math.floor(building.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(building.x / MILLI_TILE);
      if (building.ownerId !== snapshot.viewerPlayerId && snapshot.fogGrid[tile] !== FogState.VISIBLE) return;
      return { text: `${realm(event.ownerId)}的${registry.entities.get(event.defId)?.displayName ?? event.defId}已建成`, place: building };
    }
    case 'map_flare': {
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      sound.playMapFlare();
      const [icon, label] = signalLabels[event.intent ?? 'ping'];
      return { text: `${icon} ${realm(event.playerId)} · ${event.note || label}（${Math.floor(x)}, ${Math.floor(z)}）`, place: event };
    }
  }
}

export class EventTicker {
  private previous?: RenderSnapshot;
  private rows: { element: HTMLElement; timeout: number }[] = [];
  private cameraFrame = 0;

  constructor(private readonly container: HTMLElement) {}

  update(snapshot: RenderSnapshot): void {
    if (snapshot === this.previous) return;
    this.previous = snapshot;
    for (const event of snapshot.events) {
      const report = describe(event, snapshot);
      if (!report) continue;
      const { text, place, locationLabel } = report;
      const element = document.createElement(place ? 'button' : 'div');
      element.className = 'battle-report';
      element.textContent = text;
      if (event.type === 'map_flare') {
        element.dataset.intent = event.intent ?? 'ping';
        const badge = document.createElement('b');
        badge.className = 'flare-badge';
        badge.textContent = snapshot.viewerPlayerId < 0 ? '通联' : event.playerId === snapshot.viewerPlayerId ? '我方' : '盟友';
        element.prepend(badge);
      }
      if (place) {
        const { x, y } = place;
        element.title = locationLabel ?? '移至事发地点';
        element.addEventListener('click', () => this.focus(x / MILLI_TILE, y / MILLI_TILE));
      }
      this.container.prepend(element);
      const timeout = window.setTimeout(() => {
        element.remove();
        this.rows = this.rows.filter(row => row.element !== element);
      }, 8000);
      this.rows.push({ element, timeout });
      if (this.rows.length > 4) {
        const oldest = this.rows.shift()!;
        window.clearTimeout(oldest.timeout);
        oldest.element.remove();
      }
    }
  }

  private focus(x: number, z: number): void {
    const rig = game.world?.cameraRig;
    if (!rig) return;
    cancelAnimationFrame(this.cameraFrame);
    if (document.documentElement.dataset.motion === 'reduced' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      rig.focusOnTile(x, z);
      return;
    }
    const fromX = rig.target.x, fromZ = rig.target.z;
    const started = performance.now();
    const pan = (now: number) => {
      const t = Math.min(1, (now - started) / 320);
      const blend = t * t * (3 - 2 * t);
      rig.focusOnTile(fromX + (x - fromX) * blend, fromZ + (z - fromZ) * blend);
      if (t < 1) this.cameraFrame = requestAnimationFrame(pan);
    };
    this.cameraFrame = requestAnimationFrame(pan);
  }

  reset(): void {
    cancelAnimationFrame(this.cameraFrame);
    for (const row of this.rows) window.clearTimeout(row.timeout);
    this.previous = undefined;
    this.rows = [];
    this.container.replaceChildren();
  }
}
