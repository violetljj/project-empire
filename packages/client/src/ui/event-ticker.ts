import { FogState, MILLI_TILE, SIM_TPS, type FlareIntent, type RenderSnapshot, type SimEvent, type VictoryCountdown } from '@empire/contracts';
import { game, registry, sound } from '../app/game-state.js';
import { RESOURCE_ZH } from '../app/entity-presentation.js';
import { endgameNews } from './endgame-terms.js';
import { signalLabels } from './flare-wheel.js';
import { hudIcon, type HudIconKey } from './svg-icons.js';

export const victoryObjective: Record<VictoryCountdown['kind'], string> = {
  wonder: '帝国奇观', relics: '全圣物', sacred_sites: '圣地控制',
};

type Place = { x: number; y: number };
type Report = {
  text: string;
  tone: 'combat' | 'milestone' | 'diplomacy' | 'economy';
  place?: Place;
  locationLabel?: string;
  flare?: { intent: FlareIntent; sender: string };
};
const flareTones: Record<FlareIntent, Report['tone']> = {
  attack: 'combat', defend: 'combat', resources: 'economy', ping: 'diplomacy',
};
const reportIcons: Record<Report['tone'], HudIconKey> = {
  combat: 'techWeapons', milestone: 'ageUp', diplomacy: 'diplomacy', economy: 'techEconomy',
};
type Tribute = Extract<SimEvent, { type: 'tribute_sent' }>;
const pairKey = (a: number, b: number) => `${Math.min(a, b)}/${Math.max(a, b)}`;

function realmName(id: number, snapshot: RenderSnapshot): string {
  const player = snapshot.players.find(p => p.playerId === id);
  return id === snapshot.viewerPlayerId ? '我方' : (player && registry.civilizations.get(player.civId)?.displayName) ?? `势力 ${id + 1}`;
}

function tributeText(event: Tribute, snapshot: RenderSnapshot, total: number): string {
  return `${realmName(event.fromPlayerId, snapshot)}向${realmName(event.toPlayerId, snapshot)}进贡 · 实收 ${total} ${RESOURCE_ZH[event.resource]}`;
}

function describe(event: SimEvent, snapshot: RenderSnapshot): Report | undefined {
  const realm = (id: number) => realmName(id, snapshot);
  const visible = ({ x, y }: Place) =>
    snapshot.fogGrid[Math.floor(y / MILLI_TILE) * snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
  switch (event.type) {
    case 'edict_enacted': {
      const point = event.x !== undefined && event.y !== undefined ? { x: event.x, y: event.y } : undefined;
      const place = point && (event.playerId === snapshot.viewerPlayerId || visible(point)) ? point : undefined;
      sound.playRoyalEdictHorn();
      return { tone: 'milestone', text: `${realm(event.playerId)}颁布《${event.label}》`, place };
    }
    case 'civ_bonus_triggered': {
      const own = event.playerId === snapshot.viewerPlayerId;
      const place = event.x !== undefined && event.y !== undefined ? { x: event.x, y: event.y } : undefined;
      if (!own && (!place || !visible(place))) return;
      // Realm-wide awards such as an age-up can have no battlefield coordinates.
      const home = !place && own ? snapshot.entities.find(e =>
        e.ownerId === event.playerId && registry.entities.get(e.defId)?.tags.includes('town_center')) : undefined;
      sound.playTributeCoins();
      return { tone: 'economy', text: [realm(event.playerId) + ' · ' + event.title, event.detail].filter(Boolean).join(' · '),
        place: place ?? home, locationLabel: home ? '移至己方城镇中心' : undefined };
    }
    case 'sacred_site_captured':
      if (event.ownerId !== snapshot.viewerPlayerId && !visible(event)) return;
      sound.playMapFlare();
      return { tone: 'milestone', text: `${realm(event.ownerId)}占领了神圣遗址`, place: event };
    case 'age_advanced':
      return { tone: 'milestone', text: `${realm(event.playerId)}进入${registry.ages.get(event.newAge)?.displayName ?? event.newAge}` };
    case 'diplomacy_changed': {
      const { playerId, targetPlayerId, stance } = event;
      const from = realm(playerId), to = realm(targetPlayerId);
      const reciprocal = snapshot.players.find(player => player.playerId === targetPlayerId)?.diplomacy?.[playerId] === stance;
      const text = stance === 'ally' ? (reciprocal ? `${from}与${to}缔结同盟` : `${from}向${to}提议结盟`) :
        stance === 'neutral' ? (reciprocal ? `${from}与${to}达成停战` : `${from}对${to}宣布停战`) :
          `${from}向${to}宣战`;
      return { tone: 'diplomacy', text };
    }
    case 'unit_converted': {
      const involved = event.oldOwnerId === snapshot.viewerPlayerId || event.newOwnerId === snapshot.viewerPlayerId;
      if (!involved && !visible(event)) return;
      const name = registry.entities.get(event.defId)?.displayName ?? event.defId;
      sound.playDiplomacyHorn('ally');
      return { tone: 'combat', text: `${realm(event.newOwnerId)}僧侣成功招降${realm(event.oldOwnerId)}的${name}！`, place: event };
    }
    case 'victory_countdown_started': {
      const wonder = event.kind === 'wonder' && snapshot.entities.find(e =>
        e.ownerId === event.ownerPlayerId && registry.entities.get(e.defId)?.tags.includes('wonder'));
      return { tone: 'milestone', text: `${realm(event.ownerPlayerId)}启动${victoryObjective[event.kind]}胜利倒计时`, place: wonder || undefined };
    }
    case 'building_completed': {
      const building = snapshot.entities.find(e => e.id === event.entityId);
      if (!building) return;
      const tile = Math.floor(building.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(building.x / MILLI_TILE);
      if (building.ownerId !== snapshot.viewerPlayerId && snapshot.fogGrid[tile] !== FogState.VISIBLE) return;
      return { tone: 'economy', text: `${realm(event.ownerId)}的${registry.entities.get(event.defId)?.displayName ?? event.defId}已建成`, place: building };
    }
    case 'map_flare': {
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      sound.playMapFlare();
      const intent = event.intent ?? 'ping';
      const [, label] = signalLabels[intent];
      const sender = snapshot.viewerPlayerId < 0 ? '通联' : event.playerId === snapshot.viewerPlayerId ? '我方' : '盟友';
      const realmLabel = event.playerId === snapshot.viewerPlayerId ? '' : `${realm(event.playerId)} · `;
      return { tone: flareTones[intent], flare: { intent, sender }, place: event,
        text: `${realmLabel}${event.note || label}（${Math.floor(x)}, ${Math.floor(z)}）` };
    }
  }
}

export class EventTicker {
  private previous?: RenderSnapshot;
  private rows: { element: HTMLElement; timeout: number }[] = [];
  private readonly diplomacyTicks = new Map<string, number>();
  private readonly tributeRows = new Map<string, { tick: number; total: number; copy: HTMLElement }>();
  private readonly offerSenders = new Map<number, number>();
  private cameraFrame = 0;
  private readonly list = document.createElement('div');
  private readonly toggle = document.createElement('button');
  private readonly count = document.createElement('span');

  constructor(private readonly container: HTMLElement) {
    this.list.id = 'battle-report-list';
    this.list.setAttribute('role', 'log');
    this.list.setAttribute('aria-live', 'polite');
    container.removeAttribute('role');
    container.removeAttribute('aria-live');
    this.toggle.type = 'button';
    this.toggle.className = 'battle-report-toggle';
    this.toggle.setAttribute('aria-controls', this.list.id);
    this.toggle.innerHTML = `${hudIcon('policy')}<span>战报</span>`;
    this.count.className = 'battle-report-count';
    this.count.setAttribute('aria-hidden', 'true');
    this.toggle.append(this.count);
    this.toggle.addEventListener('click', () => {
      container.classList.toggle('history-open');
      this.list.scrollTop = 0;
      this.updateToggle();
    });
    this.updateToggle();
    container.append(this.toggle, this.list);
  }

  private updateToggle(): void {
    const open = this.container.classList.contains('history-open');
    this.toggle.hidden = this.rows.length === 0;
    this.toggle.setAttribute('aria-expanded', String(open));
    this.toggle.setAttribute('aria-label', `${open ? '收起' : '展开'}战报历史，共 ${this.rows.length} 条`);
    this.count.textContent = String(this.rows.length);
  }

  update(snapshot: RenderSnapshot): void {
    if (snapshot === this.previous) return;
    if (this.previous && (this.previous.viewerPlayerId !== snapshot.viewerPlayerId || snapshot.tick < this.previous.tick)) this.reset();
    if (this.previous?.viewerPlayerId === snapshot.viewerPlayerId && this.previous.tick < snapshot.tick) {
      const ownTechs = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId)?.researchedTechIds;
      const prior = this.previous.players.find(p => p.playerId === snapshot.viewerPlayerId)?.researchedTechIds;
      if (ownTechs && prior && ownTechs.length > prior.length) {
        for (const id of ownTechs) {
          if (!prior.includes(id)) this.add({ tone: 'milestone', text: `我方完成研究 · ${registry.techs.get(id)?.displayName ?? id}` });
        }
      }
    }
    this.previous = snapshot;
    // Stance flips that a settlement or a rebellion caused are told by that news instead.
    const settled = new Set(snapshot.events.flatMap(e =>
      e.type === 'terms_resolved' && e.accepted ? [pairKey(e.subjectId, e.otherId)]
        : e.type === 'vassal_rebelled' ? [pairKey(e.vassalId, e.overlordId)] : []));
    for (const event of snapshot.events) {
      if (event.type === 'tribute_sent') {
        this.tribute(event, snapshot);
        continue;
      }
      if (event.type === 'terms_offered' || event.type === 'terms_resolved' || event.type === 'vassal_rebelled' || event.type === 'player_defeated') {
        if (event.type === 'terms_offered') this.offerSenders.set(event.offer.id, event.offer.fromPlayerId);
        // Only the recipient is told of an offer, so a settled offer of ours that we never received is one we sent.
        const ours = event.type === 'terms_resolved' && [event.subjectId, event.otherId].includes(snapshot.viewerPlayerId);
        const sentBy = event.type === 'terms_resolved'
          ? this.offerSenders.get(event.offerId) ?? (ours ? snapshot.viewerPlayerId : undefined) : undefined;
        if (event.type === 'terms_resolved') this.offerSenders.delete(event.offerId);
        const news = endgameNews(event, id => realmName(id, snapshot), snapshot.viewerPlayerId, sentBy);
        if (news?.horn) sound.playDiplomacyHorn(news.horn);
        if (news) this.add(news);
        continue;
      }
      if (event.type === 'diplomacy_changed') {
        const { playerId, targetPlayerId, tick, stance } = event;
        if (settled.has(pairKey(playerId, targetPlayerId))) continue;
        const reciprocal = stance !== 'enemy' &&
          snapshot.players.find(player => player.playerId === targetPlayerId)?.diplomacy?.[playerId] === stance;
        const pair = reciprocal ? [Math.min(playerId, targetPlayerId), Math.max(playerId, targetPlayerId)] : [playerId, targetPlayerId];
        const key = `${pair.join('/')}/${stance}`;
        if (this.diplomacyTicks.get(key) === tick) continue;
        this.diplomacyTicks.set(key, tick);
        if (this.audible(playerId, targetPlayerId, snapshot)) sound.playDiplomacyHorn(stance);
      }
      const report = describe(event, snapshot);
      if (report) this.add(report);
    }
  }

  private audible(from: number, to: number, snapshot: RenderSnapshot): boolean {
    const viewer = snapshot.viewerPlayerId;
    // Local diplomacy controls already acknowledge manually issued orders.
    return viewer < 0 || to === viewer || from === viewer &&
      snapshot.players.some(player => player.playerId === viewer && player.autopilotEnabled);
  }

  private tribute(event: Tribute, snapshot: RenderSnapshot): void {
    const key = `${event.fromPlayerId}/${event.toPlayerId}/${event.resource}`;
    const previous = this.tributeRows.get(key);
    if (previous?.copy.parentElement?.parentElement === this.list && event.tick - previous.tick < 5 * SIM_TPS) {
      previous.total += event.netAmount;
      previous.copy.textContent = tributeText(event, snapshot, previous.total);
      return;
    }
    if (this.audible(event.fromPlayerId, event.toPlayerId, snapshot)) sound.playTributeCoins();
    const copy = this.add({ tone: 'economy', text: tributeText(event, snapshot, event.netAmount) });
    this.tributeRows.set(key, { tick: event.tick, total: event.netAmount, copy });
  }

  private add({ tone, text, place, locationLabel, flare }: Report): HTMLElement {
    const element = document.createElement(place ? 'button' : 'div');
    element.className = 'battle-report live';
    element.dataset.tone = tone;
    element.innerHTML = hudIcon(flare ? signalLabels[flare.intent][0] : reportIcons[tone], 'hud-svg report-kind');
    const copy = document.createElement('span');
    copy.className = 'report-copy';
    copy.textContent = text;
    if (flare) {
      element.dataset.intent = flare.intent;
      const badge = document.createElement('b');
      badge.className = 'flare-badge';
      badge.textContent = flare.sender;
      element.append(badge);
    }
    element.append(copy);
    if (place) {
      const { x, y } = place;
      element.title = locationLabel ?? '移至事发地点';
      if (!flare) element.insertAdjacentHTML('beforeend', hudIcon('signalPin', 'hud-svg report-locate'));
      element.addEventListener('click', () => this.focus(x / MILLI_TILE, y / MILLI_TILE));
    }
    this.list.prepend(element);
    const timeout = window.setTimeout(() => element.classList.remove('live'), 8000);
    this.rows.push({ element, timeout });
    if (this.rows.length > 24) {
      const oldest = this.rows.shift()!;
      window.clearTimeout(oldest.timeout);
      oldest.element.remove();
    }
    this.updateToggle();
    return copy;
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
    let previousX = fromX, previousZ = fromZ;
    const started = performance.now();
    const pan = (now: number) => {
      // A new camera order, such as jumping to an attack, takes precedence over this pan.
      if (rig.target.x !== previousX || rig.target.z !== previousZ) return;
      const t = Math.min(1, (now - started) / 320);
      const blend = t * t * (3 - 2 * t);
      rig.focusOnTile(fromX + (x - fromX) * blend, fromZ + (z - fromZ) * blend);
      previousX = rig.target.x;
      previousZ = rig.target.z;
      if (t < 1) this.cameraFrame = requestAnimationFrame(pan);
    };
    this.cameraFrame = requestAnimationFrame(pan);
  }

  reset(): void {
    cancelAnimationFrame(this.cameraFrame);
    for (const row of this.rows) window.clearTimeout(row.timeout);
    this.previous = undefined;
    this.diplomacyTicks.clear();
    this.tributeRows.clear();
    this.offerSenders.clear();
    this.rows = [];
    this.list.replaceChildren();
    this.container.classList.remove('history-open');
    this.updateToggle();
  }
}
