import { AGE_ORDER, FogState, MILLI_TILE, SIM_TPS, type EntityRenderState, type PlayerHudState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { game } from '../app/game-state.js';
import { counterBadge, visibleEnemyForce } from '../app/selection-tactics.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import { hudIcon } from './svg-icons.js';
import './advisor-guide.css';

const preferenceKey = 'empire.advisor.dismissed';
type PreferenceStore = Pick<Storage, 'getItem' | 'setItem'>;

export class AdvisorProgress {
  private readonly marks = Array<boolean>(5).fill(false);
  private readonly openingBuildings = new Set<number>();
  private readonly rallies = new Map<number, { x?: number; y?: number; target?: number }>();
  private gathered = false;
  private built = false;
  private closed = false;

  constructor(private readonly registry: ContentRegistry, private readonly store: PreferenceStore | null) {
    try { this.closed = store?.getItem(preferenceKey) === '1'; } catch { /* Page-only preference. */ }
  }

  get completed(): readonly boolean[] { return this.marks; }
  get dismissed(): boolean { return this.closed; }
  dismiss(): void { this.setClosed(true); }
  reopen(): void { this.setClosed(false); }
  notePan(): void { this.marks[1] = true; }

  private setClosed(value: boolean): void {
    this.closed = value;
    try { this.store?.setItem(preferenceKey, value ? '1' : '0'); } catch { /* Keep it for this visit. */ }
  }

  reset(): void {
    this.marks.fill(false);
    this.openingBuildings.clear();
    this.rallies.clear();
    this.gathered = this.built = false;
  }

  private teachesBuilding(id: string): boolean {
    const tags = this.registry.entities.get(id)?.tags;
    return !!(tags?.includes('house') || tags?.includes('barracks'));
  }

  update(snapshot: RenderSnapshot, playerId: number, hasGroup = false): void {
    if (snapshot.viewerPlayerId !== playerId || this.closed || this.marks.every(Boolean)) return;
    const player = snapshot.players.find(p => p.playerId === playerId);
    if (!player || player.autopilotEnabled) return;
    const workers = player.gatherersByResource;
    this.gathered ||= !!workers && workers.food + workers.wood + workers.gold + workers.stone > 0;
    this.marks[1] ||= hasGroup;
    this.marks[2] ||= player.age !== 'dark';
    this.marks[4] ||= !!player.activeEdict;
    for (const event of snapshot.events) {
      if (event.type === 'building_completed' && event.ownerId === playerId && this.teachesBuilding(event.defId)) this.built = true;
      if ((event.type === 'edict_enacted' && event.playerId === playerId) ||
          (event.type === 'sacred_site_captured' && event.ownerId === playerId) ||
          (event.type === 'game_over' && event.winnerTeam === player.team)) this.marks[4] = true;
    }
    const formations = (snapshot as ClientBattleSnapshot).activeFormations;
    for (const unit of snapshot.entities) {
      if (!this.marks[4] && unit.sacredCaptureProgress !== undefined) {
        const cell = Math.floor(unit.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(unit.x / MILLI_TILE);
        this.marks[4] = unit.sacredOwnerId === playerId || snapshot.fogGrid[cell] === FogState.VISIBLE;
      }
      if (unit.ownerId !== playerId || unit.hp <= 0) continue;
      if (unit.kind === 'building') {
        if (!this.marks[1]) {
          const previous = this.rallies.get(unit.id);
          if (!previous) this.rallies.set(unit.id, { x: unit.rallyX, y: unit.rallyY, target: unit.rallyTargetEntityId });
          else if (unit.rallyX !== undefined && unit.rallyY !== undefined) {
            this.marks[1] = unit.rallyX !== previous.x || unit.rallyY !== previous.y || unit.rallyTargetEntityId !== previous.target;
          }
        }
        if (!this.built && unit.constructionProgress === 1 && this.teachesBuilding(unit.defId)) {
          if (snapshot.tick === 0) this.openingBuildings.add(unit.id);
          else if (!this.openingBuildings.has(unit.id)) this.built = true;
        }
      } else if (unit.kind === 'unit') {
        this.gathered ||= unit.action === 'gathering';
        if (!this.marks[3] && (unit.mountedOnWallId !== undefined || formations?.has(unit.id) ||
            (unit.stance && unit.stance !== 'aggressive') || (unit.formation && unit.formation !== 'box'))) {
          this.marks[3] = this.registry.entities.get(unit.defId)?.tags.includes('military') ?? false;
        }
      }
    }
    this.marks[0] = this.gathered && this.built;
  }
}

export const cityTiers = ['村落', '商镇', '重镇', '帝都'] as const;
export type AdvisorAction = 'shelter' | 'military' | 'economy';
type Advice = { kind: 'counter' | 'population' | 'wood' | 'idle' | 'border' | 'age' | 'explore' | 'prosperity' | 'peace'; text: string };

function readyAge(player: PlayerHudState, buildings: EntityRenderState[], registry: ContentRegistry): string | undefined {
  const nextId = AGE_ORDER[AGE_ORDER.indexOf(player.age) + 1];
  const next = nextId && registry.ages.get(nextId);
  if (!next || (['food', 'wood', 'gold', 'stone'] as const).some(r => player.resources[r] < next.advanceCost[r])) return;
  let town = false, castle = false, current = 0;
  for (const b of buildings) {
    if (b.productionQueue?.some(q => q.kind === 'age') || (b.landmarkAgeTarget && (b.constructionProgress ?? 1) < 1)) return;
    if ((b.constructionProgress ?? 1) < 1) continue;
    const def = registry.entities.get(b.defId);
    town ||= !!def?.production?.canAdvanceAge;
    if (def?.age === player.age) { current++; castle ||= def.tags.includes('castle'); }
  }
  if (town && (current >= next.requiredPreviousAgeBuildings || (player.age === 'castle' && castle))) return next.displayName;
}

export function diagnoseEmpire(snapshot: RenderSnapshot, playerId: number, registry: ContentRegistry, previousTier?: number): Advice[] {
  const player = snapshot.players.find(p => p.playerId === playerId);
  if (!player || player.defeated || playerId !== snapshot.viewerPlayerId) return [];
  const advice: Advice[] = [];
  const force = visibleEnemyForce(snapshot, registry.entities);
  if (force) {
    const responses = {
      cavalry: force.armorClass === 'camel' ? '用专攻骆驼骑兵的部队迎敌，先把骑兵撤出接战线。' : '让长兵器步兵迎住冲锋，把弓手留在阵后。',
      infantry: '用克步兵的远程部队隔着前排集火，别在窄口与他们挤作一团。',
      archer: '让盾兵掩护推进，或用骑兵绕侧逼近弓手。',
      siege: '派机动部队从侧面接近器械，先断掉攻城火力。',
      ship: '从船坞补上克制敌舰的战船，渔船先避开交战水域。',
    };
    const measure = force.type === 'siege' ? '台' : force.type === 'ship' ? '艘' : '名';
    let response = responses[force.type];
    for (const e of snapshot.entities) {
      if (e.ownerId !== playerId || e.kind !== 'unit' || e.hp <= 0 || e.action === 'dead') continue;
      const def = registry.entities.get(e.defId);
      if (def && counterBadge(def, force.type, force.armorClass)) {
        response = `让现有的${def.displayName}迎战，其他部队护住它的侧翼。`;
        break;
      }
    }
    advice.push({ kind: 'counter', text: `已看见 ${force.count} ${measure}敌方${force.armorClass === 'camel' ? '骆驼骑兵' : force.label}。${response}` });
  }
  const room = player.populationCap - player.population;
  if (room <= 2 && player.populationCap > 0) advice.push({ kind: 'population', text: `人口只余 ${Math.max(0, room)} 个位置，先让村民补一座民居。` });
  const tier = player.prosperityTier ?? 0;
  if (previousTier !== undefined && tier > previousTier) advice.push({ kind: 'prosperity', text: `城市已从${cityTiers[previousTier]}晋为${cityTiers[tier]}，市井比从前更繁盛了。` });
  if (player.resources.wood < 50) advice.push({ kind: 'wood', text: '木材已不足 50。让村民到伐木场附近采木，给下一轮建设留些余量。' });
  if (player.idleVillagerIds.length >= 3) advice.push({ kind: 'idle', text: `有 ${player.idleVillagerIds.length} 名村民在等差事。点顶栏的空闲村民，给他们分配最近的资源。` });
  if (advice.length >= 2) return advice.slice(0, 2);
  const own = snapshot.entities.filter(e => e.ownerId === playerId && e.hp > 0 && e.action !== 'dead');
  const buildings = own.filter(e => e.kind === 'building');
  const next = readyAge(player, buildings, registry);
  if (next) advice.push({ kind: 'age', text: `晋升${next}的条件已齐。选中城镇中心，挑选适合眼下战局的路线。` });
  if (advice.length < 2 && snapshot.tick >= SIM_TPS * 60) {
    const home = buildings.find(b => registry.entities.get(b.defId)?.production?.canAdvanceAge && (b.constructionProgress ?? 1) >= 1);
    if (home) {
      const distance2 = (a: EntityRenderState, b: EntityRenderState) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
      let frontier = home;
      for (const b of buildings) if (distance2(home, b) > distance2(home, frontier)) frontier = b;
      const guard = own.some(e => e.kind === 'unit' && registry.entities.get(e.defId)?.tags.includes('military') &&
        distance2(e, frontier) <= (9 * MILLI_TILE) ** 2);
      if (!guard) advice.push({ kind: 'border', text: '外围缺少驻军。留一小队守住通往城镇的路口，村民遇袭也好退回来。' });
    }
  }
  if (advice.length < 2) {
    let dark = 0;
    for (const tile of snapshot.fogGrid) {
      if (tile === FogState.UNEXPLORED && ++dark > snapshot.fogGrid.length / 3) {
        advice.push({ kind: 'explore', text: '地图还有大片空白。让斥候沿已探明的边缘绕一圈，找下一处资源或渡口。' });
        break;
      }
    }
  }
  if (!advice.length) advice.push({ kind: 'peace', text: `眼下${cityTiers[tier]}运转平稳，可以从容安排下一轮生产。` });
  return advice.slice(0, 2);
}

export class AdvisorGuide {
  private readonly progress: AdvisorProgress;
  private readonly root = document.createElement('aside');
  private readonly toggle: HTMLButtonElement;
  private readonly detail: HTMLElement;
  private readonly list: HTMLElement;
  private readonly tierLabel: HTMLElement;
  private readonly actions: HTMLButtonElement[];
  private snapshot?: RenderSnapshot;
  private lastRead = -Infinity;
  private tier?: number;
  private oldTier?: number;
  private promotedTick = -Infinity;
  private pressureTick = -Infinity;
  private available = false;
  private opened = false;
  private requested = false;
  private rendered = '';

  constructor(private readonly state: typeof game, private readonly registry: ContentRegistry) {
    let store: Storage | null = null;
    try { store = window.localStorage; } catch { /* Private browsing may deny access. */ }
    this.progress = new AdvisorProgress(registry, store);
    this.root.id = 'advisor-guide';
    this.root.hidden = true;
    this.root.setAttribute('aria-label', '王室顾问');
    this.root.innerHTML = `<div class="advisor-bar"><button class="advisor-toggle" type="button" aria-controls="advisor-detail" aria-expanded="false">
        ${hudIcon('archives')}<span>王室顾问</span><small></small><i aria-hidden="true"></i></button>
        <button class="advisor-dismiss" type="button" aria-label="关闭王室顾问" title="关闭顾问，可从 ? 帮助重新开启">×</button></div>
      <section id="advisor-detail" hidden><ul aria-label="当下建议" aria-live="polite"></ul>
        <div class="advisor-actions">
          <button type="button" data-action="shelter" title="遇袭时村民就近避难">自动避难</button>
          <button type="button" data-action="military" title="专注建城，让军团副官驻守主城周围">专注建城</button>
          <button type="button" data-action="economy" title="专注打仗，由内政副官管理资源">专注打仗</button>
        </div></section>`;
    this.toggle = this.root.querySelector('button')!;
    this.detail = this.root.querySelector('section')!;
    this.list = this.detail.querySelector('ul')!;
    this.tierLabel = this.toggle.querySelector('small')!;
    this.actions = [...this.detail.querySelectorAll('button')];
    for (const button of this.actions) button.addEventListener('click', () => {
      window.dispatchEvent(new CustomEvent<AdvisorAction>('empire:advisor-action', { detail: button.dataset.action as AdvisorAction }));
    });
    this.toggle.addEventListener('click', () => { this.opened = !this.opened; this.draw(true); });
    window.addEventListener('empire:counter-pressure', event => {
      const hit = (event as CustomEvent<{playerId: number; tick: number}>).detail;
      if (!this.available || hit?.playerId !== this.state.localPlayerId) return;
      this.pressureTick = hit.tick;
      this.draw(true);
    });
    this.root.querySelector('.advisor-dismiss')!.addEventListener('click', () => {
      this.progress.dismiss();
      this.opened = this.requested = false;
      this.root.hidden = true;
      document.getElementById('btn-hotkey-help')?.focus({ preventScroll: true });
    });
    document.getElementById('hud')!.append(this.root);
    this.mountHelp();
  }

  private mountHelp(): void {
    const mount = (): boolean => {
      const dialog = document.querySelector<HTMLDialogElement>('#hotkey-help-modal');
      const book = dialog?.querySelector('.hotkey-book');
      if (!dialog || !book) return false;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'advisor-help';
      button.textContent = '开启王室顾问';
      button.addEventListener('click', () => {
        this.progress.reopen();
        this.opened = this.requested = true;
        dialog.close();
        if (this.available) { this.root.hidden = false; this.draw(true); this.toggle.focus({ preventScroll: true }); }
      });
      book.append(button);
      return true;
    };
    if (!mount()) {
      // Keyboard help is created after the asynchronous asset manifest load.
      const observer = new MutationObserver(() => { if (mount()) observer.disconnect(); });
      observer.observe(document.body, { childList: true });
    }
  }

  reset(): void {
    this.progress.reset();
    this.available = false;
    this.root.hidden = true;
    this.opened = this.requested;
    this.rendered = '';
    this.snapshot = undefined;
    this.tier = this.oldTier = undefined;
    this.lastRead = this.promotedTick = this.pressureTick = -Infinity;
  }

  sync(snapshot: RenderSnapshot, regularMatch: boolean): void {
    const playerId = this.state.localPlayerId;
    this.snapshot = snapshot;
    const player = snapshot.players.find(p => p.playerId === playerId);
    this.available = !this.state.readOnly && !this.state.matchEnded && snapshot.viewerPlayerId === playerId && !!player && !player.defeated;
    const visible = this.available && !this.progress.dismissed && (this.requested || regularMatch);
    if (this.root.hidden === visible) this.root.hidden = !visible;
    if (!visible || !player) return;
    const tier = player.prosperityTier ?? 0;
    const changed = tier !== this.tier;
    if (changed) {
      this.oldTier = this.tier;
      this.tier = tier;
      this.promotedTick = snapshot.tick;
      this.tierLabel.textContent = cityTiers[tier]!;
    }
    this.draw(changed);
  }

  private draw(force = false): void {
    if (force) {
      this.toggle.setAttribute('aria-expanded', String(this.opened));
      this.detail.hidden = !this.opened;
    }
    const snapshot = this.snapshot;
    if (!snapshot || !this.opened || this.root.hidden || (!force && snapshot.tick - this.lastRead < SIM_TPS)) return;
    this.lastRead = snapshot.tick;
    const player = snapshot.players.find(p => p.playerId === this.state.localPlayerId);
    if (!player) return;
    const advice = diagnoseEmpire(snapshot, player.playerId, this.registry,
      snapshot.tick - this.promotedTick < SIM_TPS * 12 ? this.oldTier : undefined);
    if (snapshot.tick - this.pressureTick < SIM_TPS * 8) {
      const specific = advice.find(a => a.kind === 'counter');
      const pressure = specific ? `前线接连吃了克制打击。${specific.text}` : '前线接连吃了克制打击。先把受创部队拉开，再让援军接战。';
      if (specific) specific.text = pressure;
      else advice.unshift({ kind: 'counter', text: pressure });
    }
    for (const button of this.actions) {
      const action = button.dataset.action;
      const active = action === 'shelter' ? !!player.autoShelterVillagers : !!player.autopilotEnabled && player.autopilotMode === action &&
        (action !== 'military' || player.campaignDirective?.kind === 'defend_zone');
      button.setAttribute('aria-pressed', String(active));
      button.disabled = active || (action !== 'shelter' && this.state.multiplayer);
    }
    const messages = advice.slice(0, 2).map(a => a.text);
    const key = messages.join('\n');
    if (this.rendered === key) return;
    this.rendered = key;
    this.list.replaceChildren(...messages.map(message => {
      const item = document.createElement('li');
      item.textContent = message;
      return item;
    }));
  }
}
