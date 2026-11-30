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
type Advice = {
  kind: 'counter' | 'population' | 'wood' | 'idle' | 'border' | 'age' | 'explore' | 'prosperity' | 'peace'
    | 'attack' | 'market' | 'defense' | 'town' | 'composition';
  text: string; title?: string; shortcut?: 'builder' | 'market';
};

function isCityMarket(entity: EntityRenderState, registry: ContentRegistry): boolean {
  const tags = registry.entities.get(entity.defId)?.tags;
  return entity.kind === 'building' && !!tags?.includes('market') && !tags.includes('neutral_objective');
}

function cityMilestone(buildings: EntityRenderState[], player: PlayerHudState, registry: ContentRegistry): Advice | undefined {
  const markets = buildings.filter(b => isCityMarket(b, registry));
  const complete = (b: EntityRenderState) => (b.constructionProgress ?? 1) >= 1;
  if (!markets.some(complete)) return {
    kind: 'market', title: '建立商贸枢纽', shortcut: markets.length ? 'market' : 'builder',
    text: markets.length ? '市场正在施工。完工后，可以派商车与另一处市场往来。'
      : (player.age === 'dark' ? '封建时代可以修建市场。' : '可以在自家城镇修一座市场。') + '与另一处市场通商，便有了持续进账的商路。',
  };
  const defenses = buildings.filter(b => registry.entities.get(b.defId)?.tags.some(t =>
    ['outpost', 'tower', 'wall', 'barracks', 'castle'].includes(t)));
  if (!defenses.some(complete)) return { kind: 'defense', title: '构筑第一道防线',
    text: defenses.length ? '第一道防线正在施工。建成后，可以留一小队守住商路入口。'
      : '商路已有了起点。可以在进城路口立一座哨塔，或在附近设兵营，让守军就近接应。' };
  if ((player.prosperityTier ?? 0) < 1) return { kind: 'town', title: '迈向繁华市镇', shortcut: 'market',
    text: '市场和防线已经齐备。让民居、磨坊和粮仓在主城周围相连，繁荣起来便能从村落晋为商镇。' };
}

const armyPartners = {
  frontline: '前排已经厚实，可以添弓手在后方齐射；遇到敌军后排，再用骑兵绕侧。',
  ranged: '射手已有规模，可以补枪盾兵挡住冲锋，让弓手在阵后安心输出。',
  mobile: '骑兵适合绕后。留一队步兵正面抗线，配弓手牵住敌军，骑兵才有侧击的空间。',
  siege: '器械能破城，却怕骑兵贴身。让步兵护住炮阵两翼，弓手从后面接应。',
};

function armyAdvice(own: EntityRenderState[], registry: ContentRegistry): Advice | undefined {
  const counts = { frontline: 0, ranged: 0, mobile: 0, siege: 0 };
  let total = 0;
  for (const unit of own) {
    if (unit.kind !== 'unit') continue;
    const def = registry.entities.get(unit.defId);
    if (!def?.tags.includes('military') || def.tags.includes('ship') || !def.combat?.weapons.length) continue;
    const tags = def.tags;
    const role = tags.includes('siege') ? 'siege' : tags.includes('cavalry') || tags.includes('camel') ? 'mobile'
      : tags.includes('ranged') || tags.includes('archer') ? 'ranged' : 'frontline';
    counts[role]++;
    total++;
  }
  if (total < 6) return;
  for (const role of Object.keys(counts) as (keyof typeof counts)[]) {
    if (counts[role] * 5 >= total * 4) return { kind: 'composition', title: '给主力配个搭档', text: armyPartners[role] };
  }
}

function latestAttack(snapshot: RenderSnapshot, playerId: number, previous = -Infinity): number {
  for (const event of snapshot.events) {
    if (event.type === 'under_attack' && event.playerId === playerId) previous = Math.max(previous, event.tick);
  }
  return previous;
}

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

export function diagnoseEmpire(snapshot: RenderSnapshot, playerId: number, registry: ContentRegistry, previousTier?: number,
  attackTick = latestAttack(snapshot, playerId)): Advice[] {
  const player = snapshot.players.find(p => p.playerId === playerId);
  if (!player || player.defeated || playerId !== snapshot.viewerPlayerId) return [];
  const advice: Advice[] = [];
  const own = snapshot.entities.filter(e => e.ownerId === playerId && e.hp > 0 && e.action !== 'dead');
  const buildings = own.filter(e => e.kind === 'building');
  const alarm = snapshot.tick - attackTick < 12 * SIM_TPS || buildings.some(b => b.townBellActive);
  if (alarm) advice.push({ kind: 'attack', text: '警报已响。先把村民撤到驻防建筑，让守军接应遇袭的一侧。' });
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
  if (!alarm && !(room <= 2 && player.populationCap > 0) && player.idleVillagerIds.length < 3) {
    const partners = armyAdvice(own, registry);
    if (partners) advice.push(partners);
    const stage = cityMilestone(buildings, player, registry);
    if (stage) advice.push(stage);
  }
  if (advice.length >= 2) return advice.slice(0, 2);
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
  private attackTick = -Infinity;
  private readonly foldedCards = new Set<Advice['kind']>();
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
        ${hudIcon('advisor')}<span>王室顾问</span><small></small><i aria-hidden="true"></i></button>
        <button class="advisor-dismiss" type="button" aria-label="关闭王室顾问" title="关闭顾问，可从 ? 帮助重新开启">${hudIcon('close')}</button></div>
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
    this.attackTick = -Infinity;
    this.foldedCards.clear();
  }

  sync(snapshot: RenderSnapshot, regularMatch: boolean): void {
    const playerId = this.state.localPlayerId;
    this.snapshot = snapshot;
    const player = snapshot.players.find(p => p.playerId === playerId);
    this.available = !this.state.readOnly && !this.state.matchEnded && snapshot.viewerPlayerId === playerId && !!player && !player.defeated;
    const visible = this.available && !this.progress.dismissed && (this.requested || regularMatch);
    if (this.root.hidden === visible) this.root.hidden = !visible;
    if (!visible || !player) return;
    const attackTick = latestAttack(snapshot, playerId, this.attackTick);
    const justAttacked = attackTick > this.attackTick && snapshot.tick - this.attackTick >= 12 * SIM_TPS;
    this.attackTick = attackTick;
    const tier = player.prosperityTier ?? 0;
    const changed = tier !== this.tier;
    if (changed) {
      this.oldTier = this.tier;
      this.tier = tier;
      this.promotedTick = snapshot.tick;
      this.tierLabel.textContent = cityTiers[tier]!;
    }
    this.draw(changed || justAttacked);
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
      snapshot.tick - this.promotedTick < SIM_TPS * 12 ? this.oldTier : undefined, this.attackTick);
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
      button.disabled = active || (action !== 'shelter' && !this.state.autopilotAllowed);
    }
    const messages = advice.slice(0, 2);
    const key = messages.map(a => a.kind + a.text + (a.shortcut ?? '')).join('\n');
    if (this.rendered === key) return;
    this.rendered = key;
    this.list.replaceChildren(...messages.map(message => {
      const item = document.createElement('li');
      if (!message.title) { item.textContent = message.text; return item; }
      const card = document.createElement('details'), heading = document.createElement('summary');
      const body = document.createElement('p');
      heading.textContent = message.title;
      body.textContent = message.text;
      card.open = !this.foldedCards.has(message.kind);
      card.addEventListener('toggle', () => {
        if (card.open) this.foldedCards.delete(message.kind); else this.foldedCards.add(message.kind);
      });
      card.append(heading, body);
      if (message.shortcut) {
        const shortcut = message.shortcut, button = document.createElement('button');
        button.type = 'button'; button.className = 'advisor-shortcut';
        button.textContent = shortcut === 'market' ? '定位市场' : '选村民 · 经济建造';
        button.addEventListener('click', () => void this.focusMilestone(shortcut));
        card.append(button);
      }
      item.append(card);
      return item;
    }));
  }

  private async focusMilestone(shortcut: 'builder' | 'market'): Promise<void> {
    const { updateHud } = await import('../app/hud-controller.js');
    const snapshot = this.snapshot, playerId = this.state.localPlayerId;
    if (!snapshot || !this.available || this.state.readOnly || this.state.matchEnded || snapshot.viewerPlayerId !== playerId) return;
    const candidates = snapshot.entities.filter(e => e.ownerId === playerId && e.hp > 0 && e.action !== 'dead' &&
      (shortcut === 'market' ? isCityMarket(e, this.registry) : this.registry.entities.get(e.defId)?.tags.includes('villager')));
    const entity = candidates.find(e => e.action === 'idle') ?? candidates[0];
    if (!entity) return;
    this.state.clearSubgroupFocus();
    this.state.selectedIds.clear();
    this.state.selectedIds.add(entity.id);
    this.state.pendingPlacement = null;
    this.state.world?.updateBuildGhost(0, 0, 1, 1, false);
    if (shortcut === 'builder') this.state.villagerBuildTab = 'eco';
    this.state.world?.cameraRig.focusOnTile(entity.x / MILLI_TILE, entity.y / MILLI_TILE);
    updateHud();
  }
}
