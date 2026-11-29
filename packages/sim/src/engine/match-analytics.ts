import { MILLI_TILE, SIM_TPS, type AgeId, type ChronicleEntry, type DiplomaticStance, type EntityDef, type HistoricalLandmark, type MatchAnalytics, type PlayerId,
  type PlayerMatchSummary, type ResourceType, type SimEvent } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import { getStance } from '../systems/diplomacy.js';
import { tradeCargoValue } from '../systems/m10a-depth.js';
import type { SimEntity, SimPlayerState } from '../types.js';

const SAMPLE_INTERVAL = 30 * SIM_TPS;
const CHRONICLE_LIMIT = 60;
const BATTLE_GAP = 12 * SIM_TPS;
const BATTLE_SPAN = 35 * SIM_TPS;
const BATTLE_RADIUS = 9 * MILLI_TILE;
const LANDMARK_SPACING = 14 * MILLI_TILE;
const RAID_WINDOW = 180 * SIM_TPS;
const landmarkNames = {
  battlefield: ['断戟台', '古战场', '埋锋岗'],
  fallen_citadel: ['孤城旧垒', '残堞台', '遗壁关'],
  trade_crossroad: ['断商古道', '劫金驿口', '失辎亭'],
  winter_crossing: ['霜刃关', '寒锋营', '折戟隘'],
} as const;
const terrainNames = {
  grass: '原', meadow: '甸', dirt: '陌', sand: '沙', rock: '岩',
  shallow_water: '津', deep_water: '浦', snow: '雪岭',
} as const;
const TRIBUTE_GAP = 20 * SIM_TPS;
const resourceLabel: Record<ResourceType, string> = { food: '食物', wood: '木材', gold: '黄金', stone: '石料' };
const objectiveLabel = { wonder: '帝国奇观', relics: '全圣物', sacred_sites: '圣地控制' } as const;
type GameOver = Readonly<Extract<SimEvent, { type: 'game_over' }>>;
type Tribute = Extract<SimEvent, { type: 'tribute_sent' }>;

interface ChronicleRecord {
  entry: ChronicleEntry;
  weight: number;
  tribute?: { resource: ResourceType; net: number; lastTick: number };
}

interface Battle {
  start: number;
  last: number;
  low: PlayerId;
  high: PlayerId;
  lowLosses: number;
  highLosses: number;
  x: number;
  y: number;
  sumX: number;
  sumY: number;
  frozenLosses: number;
  battlefieldMarked?: boolean;
  crossingMarked?: boolean;
  entry?: ChronicleEntry;
}

/** Reads completed events and combat observations without consuming the live event stream. */
class EmpireChronicle {
  private readonly records: ChronicleRecord[] = [];
  private readonly battles: Battle[] = [];
  private readonly defeated = new Set<PlayerId>();
  private readonly stances = new Map<PlayerId, Map<PlayerId, DiplomaticStance>>();
  private readonly cargo = new Map<number, { resource: ResourceType; loot: number }>();
  private readonly raids: { tick: number; x: number; y: number; playerIds: PlayerId[] }[] = [];

  constructor(players: ReadonlyMap<PlayerId, SimPlayerState>, private readonly landmarks: HistoricalLandmark[]) {
    for (const player of players.values()) {
      this.stances.set(player.playerId, new Map([...players.keys()].map(id => [id, getStance(player, id)])));
      if (player.defeated) this.defeated.add(player.playerId);
    }
  }

  private mark(engine: SimEngine, kind: HistoricalLandmark['kind'], x: number, y: number, playerIds: PlayerId[]): void {
    if (this.landmarks.length >= 12 || this.landmarks.some(site =>
      site.kind === kind && (site.x - x) ** 2 + (site.y - y) ** 2 < LANDMARK_SPACING ** 2)) return;
    const { width, height, terrain, elevation } = engine.map;
    const tx = Math.floor(x / MILLI_TILE), ty = Math.floor(y / MILLI_TILE);
    const index = ty * width + tx;
    const ground = terrain[index] ?? 'grass';
    const dx = (2 * tx + 1 - width) * height, dy = (2 * ty + 1 - height) * width;
    const bearing = Math.abs(dx) < width * height / 5 && Math.abs(dy) < width * height / 5 ? '中' :
      Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? '西' : '东') : (dy < 0 ? '北' : '南');
    const terrainName = (elevation[index] ?? 0) >= 3 ? '岭' : terrainNames[ground];
    const endings = kind === 'winter_crossing' && (ground === 'shallow_water' || ground === 'deep_water')
      ? ['冰河渡', '寒江津', '折戟渡'] : landmarkNames[kind];
    const serial = this.landmarks.length + 1;
    const base = bearing + terrainName + endings[(serial - 1) % endings.length]!;
    const stem = '甲乙丙丁戊己庚辛壬癸子丑'[serial - 1];
    const name = this.landmarks.some(site => site.name === base) ? `${base}·${stem}址` : base;
    this.landmarks.push({ id: `${kind}-${serial}`, tick: engine.tick, name, kind, x, y, playerIds });
  }

  private observeRaid(engine: SimEngine, x: number, y: number, playerIds: PlayerId[]): void {
    if (this.landmarks.length >= 12) return;
    // Three distinct laden carts lost on the same stretch of road within three minutes.
    for (let i = this.raids.length - 1; i >= 0; i--) {
      if (engine.tick - this.raids[i]!.tick > RAID_WINDOW) this.raids.splice(i, 1);
    }
    const nearby = this.raids.filter(raid => (raid.x - x) ** 2 + (raid.y - y) ** 2 <= BATTLE_RADIUS ** 2);
    this.raids.push({ tick: engine.tick, x, y, playerIds });
    if (nearby.length < 2) return;
    const sides = new Set(playerIds);
    for (const raid of nearby) for (const id of raid.playerIds) sides.add(id);
    this.mark(engine, 'trade_crossroad', x, y, [...sides].sort((a, b) => a - b));
  }

  private name(engine: SimEngine, id: PlayerId): string {
    const civ = engine.players.get(id)?.civId;
    const realm = civ && engine.registry.civilizations.get(civ)?.displayName;
    return realm ? `${id + 1} 号 · ${realm}` : `${id + 1} 号势力`;
  }

  private keep(entry: ChronicleEntry, weight: number): ChronicleRecord | undefined {
    if (this.records.length === CHRONICLE_LIMIT) {
      let weakest = 0;
      for (let i = 1; i < this.records.length; i++) {
        if (this.records[i]!.weight < this.records[weakest]!.weight) weakest = i;
      }
      if (weight < this.records[weakest]!.weight) return;
      this.records.splice(weakest, 1);
    }
    const record = { entry, weight };
    this.records.push(record);
    return record;
  }

  beforeCombat(engine: SimEngine): void {
    this.cargo.clear();
    for (const entity of engine.entities.roster.tradeRepairGates) {
      if (!entity.tradeGoldCarried || entity.action === 'dead') continue;
      const loot = Math.floor(tradeCargoValue(entity) / 2);
      if (loot > 0) this.cargo.set(entity.id, { loot, resource: entity.tradeCargoResource ?? 'gold' });
    }
  }

  kill(engine: SimEngine, victor: SimPlayerState, victim: SimEntity, def: EntityDef, hostile: boolean): void {
    const tick = engine.tick, owner = victim.ownerId, attacker = victor.playerId;
    const { x, y } = victim;
    const cargo = this.cargo.get(victim.id);
    const opposed = attacker !== owner && getStance(victor, owner) !== 'ally';
    if (cargo && victim.tradeGoldCarried === 0 && opposed && def.tags.includes('trade')) {
      const title = '商道劫掠', playerIds = [attacker, owner];
      const detail = `${this.name(engine, attacker)}截获${this.name(engine, owner)}的商车，夺取 ${cargo.loot} ${resourceLabel[cargo.resource]}。`;
      this.keep({ tick, kind: 'raid', playerIds, title, detail, x, y }, 1);
      this.observeRaid(engine, x, y, playerIds);
    }
    if (opposed && def.kind === 'building' && victim.isComplete && def.tags.some(tag =>
      tag === 'town_center' || tag === 'castle' || tag === 'landmark' || tag === 'wonder')) {
      this.keep({ tick, kind: 'landmark', playerIds: [attacker, owner], title: `${def.displayName}陷落`,
        detail: `${this.name(engine, attacker)}攻陷了${this.name(engine, owner)}的${def.displayName}。`, x, y }, 4);
      this.mark(engine, 'fallen_citadel', x, y, [attacker, owner]);
    }
    if (hostile && def.kind === 'unit') this.casualty(engine, attacker, owner, x, y);
  }

  private casualty(engine: SimEngine, attacker: PlayerId, owner: PlayerId, x: number, y: number): void {
    const tick = engine.tick, low = Math.min(attacker, owner), high = Math.max(attacker, owner);
    let battle = this.battles.find(b => b.low === low && b.high === high && this.open(b, tick) &&
      (b.x - x) ** 2 + (b.y - y) ** 2 <= BATTLE_RADIUS ** 2);
    if (!battle) {
      battle = { start: tick, last: tick, low, high, lowLosses: 0, highLosses: 0, x, y, sumX: 0, sumY: 0, frozenLosses: 0 };
      this.battles.push(battle);
    }
    battle.last = tick;
    battle.sumX += x;
    battle.sumY += y;
    if (engine.nav.waterFrozen) battle.frozenLosses++;
    if (owner === low) battle.lowLosses++;
    else battle.highLosses++;
    const total = battle.lowLosses + battle.highLosses;
    if (total < 6 || !battle.lowLosses || !battle.highLosses) return;
    const detail = `${this.name(engine, low)}阵亡 ${battle.lowLosses} 人，${this.name(engine, high)}阵亡 ${battle.highLosses} 人。`;
    const centerX = Math.trunc(battle.sumX / total), centerY = Math.trunc(battle.sumY / total);
    if (total >= 10 && !battle.battlefieldMarked) {
      this.mark(engine, 'battlefield', centerX, centerY, [low, high]);
      battle.battlefieldMarked = true;
    }
    if (battle.frozenLosses >= 6 && engine.nav.waterFrozen && !battle.crossingMarked) {
      this.mark(engine, 'winter_crossing', centerX, centerY, [low, high]);
      battle.crossingMarked = true;
    }
    if (battle.entry) Object.assign(battle.entry, { detail, x: centerX, y: centerY });
    else {
      const entry: ChronicleEntry = { tick: battle.start, kind: 'battle', playerIds: [low, high],
        title: '关键战役', detail, x: centerX, y: centerY };
      if (this.keep(entry, 3)) battle.entry = entry;
    }
  }

  private open(battle: Battle, tick: number): boolean {
    return tick - battle.last <= BATTLE_GAP && tick - battle.start <= BATTLE_SPAN;
  }

  private diplomacy(engine: SimEngine, { tick, playerId, targetPlayerId, stance }:
    Extract<SimEvent, { type: 'diplomacy_changed' }>): void {
    const directed = this.stances.get(playerId);
    if (!directed || !this.stances.has(targetPlayerId)) return;
    const previous = directed.get(targetPlayerId);
    directed.set(targetPlayerId, stance);
    if (previous === stance) return;
    const mutual = this.stances.get(targetPlayerId)?.get(playerId) === stance;
    const betrayal = previous === 'ally' && stance === 'enemy';
    const proposal = stance === 'ally' ? '结盟提议' : stance === 'neutral' ? '停战宣告' : '宣战';
    const title = betrayal ? '背盟宣战' : mutual && stance === 'ally' ? '缔结同盟' :
      mutual && stance === 'neutral' ? '达成停战' : proposal;
    const from = this.name(engine, playerId), to = this.name(engine, targetPlayerId);
    const detail = stance === 'ally' ? (mutual ? `${from}与${to}正式结盟。` : `${from}向${to}表达结盟意愿。`) :
      stance === 'neutral' ? (mutual ? `${from}与${to}达成停战。` : `${from}对${to}宣布停战。`) :
        betrayal ? `${from}撕毁对${to}的同盟承诺，正式宣战。` : `${from}向${to}宣战。`;
    const entry: ChronicleEntry = { tick, kind: 'diplomacy', playerIds: [playerId, targetPlayerId], title, detail };
    // A reciprocal declaration in the same turn completes the first entry.
    const reciprocal = mutual && stance !== 'enemy' && this.records.find(r =>
      r.entry.tick === tick && r.entry.kind === 'diplomacy' && r.entry.title === proposal &&
      r.entry.playerIds[0] === targetPlayerId && r.entry.playerIds[1] === playerId);
    if (reciprocal) {
      Object.assign(reciprocal.entry, { title, detail });
      return;
    }
    this.keep(entry, betrayal ? 5 : 2);
  }

  private tribute(engine: SimEngine, event: Tribute): void {
    const { tick, fromPlayerId, toPlayerId, resource, netAmount } = event;
    const describe = (net: number) => `${this.name(engine, fromPlayerId)}向${this.name(engine, toPlayerId)}进贡，实收 ${net} ${resourceLabel[resource]}。`;
    const prior = this.records.findLast(r => r.tribute?.resource === resource && tick - r.tribute.lastTick <= TRIBUTE_GAP &&
      tick - r.entry.tick <= 60 * SIM_TPS && r.entry.playerIds[0] === fromPlayerId && r.entry.playerIds[1] === toPlayerId);
    if (prior?.tribute) {
      prior.tribute.net += netAmount;
      prior.tribute.lastTick = tick;
      prior.entry.detail = describe(prior.tribute.net);
    } else {
      const record = this.keep({ tick, kind: 'tribute', playerIds: [fromPlayerId, toPlayerId],
        title: '进贡', detail: describe(netAmount) }, 1);
      if (record) record.tribute = { resource, lastTick: tick, net: netAmount };
    }
  }

  private event(engine: SimEngine, event: SimEvent): void {
    const { tick } = event;
    switch (event.type) {
      case 'age_advanced': {
        const age = engine.registry.ages.get(event.newAge)?.displayName ?? event.newAge;
        this.keep({ tick, kind: 'age', playerIds: [event.playerId], title: `晋升${age}`,
          detail: `${this.name(engine, event.playerId)}迈入${age}。` }, 3);
        break;
      }
      case 'diplomacy_changed': this.diplomacy(engine, event); break;
      case 'tribute_sent': this.tribute(engine, event); break;
      case 'treaty_ended':
        this.keep({ tick, kind: 'diplomacy', playerIds: [], title: '停战期结束', detail: '各方进入交战阶段。' }, 3);
        break;
      case 'victory_countdown_started': {
        const objective = objectiveLabel[event.kind];
        const seconds = Math.ceil(event.totalTicks / SIM_TPS);
        const wonder = event.kind === 'wonder' ? engine.entities.roster.wonders.find(entity =>
          entity.ownerId === event.ownerPlayerId && entity.isComplete && entity.action !== 'dead') : undefined;
        this.keep({ tick, kind: 'wonder', playerIds: [event.ownerPlayerId], title: `${objective}倒计时`,
          detail: `${this.name(engine, event.ownerPlayerId)}需守住目标 ${seconds} 秒，即可赢得对局。`,
          ...(wonder && { x: wonder.x, y: wonder.y }) }, 5);
        break;
      }
      case 'edict_enacted':
        if (!this.records.some(r => r.entry.kind === 'edict' && r.entry.playerIds[0] === event.playerId &&
            r.entry.title === event.label && tick - r.entry.tick < 30 * SIM_TPS)) {
          this.keep({ tick, kind: 'edict', playerIds: [event.playerId], title: event.label,
            detail: `${this.name(engine, event.playerId)}颁布《${event.label}》。`, x: event.x, y: event.y }, 1);
        }
        break;
      case 'season_changed':
        if (event.season === 'winter') this.keep({ tick, kind: 'season', playerIds: [],
          title: '严冬降临', detail: '冰雪覆盖战场，远征与补给进入严冬。' }, 2);
        break;
    }
  }

  observeTick(engine: SimEngine, events: readonly SimEvent[]): void {
    const tick = engine.tick;
    // Producers append in tick order. Unread events can survive multiple ticks.
    let from = events.length;
    while (from && events[from - 1]!.tick >= tick) from--;
    for (let i = from; i < events.length; i++) {
      const event = events[i]!;
      if (event.tick === tick) this.event(engine, event);
    }
    for (let i = this.battles.length - 1; i >= 0; i--) {
      if (!this.open(this.battles[i]!, tick)) this.battles.splice(i, 1);
    }
    for (const player of engine.players.values()) {
      if (!player.defeated || this.defeated.has(player.playerId)) continue;
      this.defeated.add(player.playerId);
      this.keep({ tick, kind: 'defeat', playerIds: [player.playerId], title: '势力灭亡',
        detail: `${this.name(engine, player.playerId)}退出了帝国争夺。` }, 5);
    }
  }

  report(): ChronicleEntry[] {
    return structuredClone(this.records.map(({ entry }) => entry).sort((a, b) => a.tick - b.tick));
  }
}

export function emptyMatchAnalytics(finalTick: number): MatchAnalytics {
  return { finalTick, sampleIntervalTicks: SAMPLE_INTERVAL, players: [] };
}

/** Observer data is owned by recording matches and kept outside the authoritative state hash. */
export class MatchAnalyticsTracker {
  private readonly summaries = new Map<PlayerId, PlayerMatchSummary>();
  private readonly chronicle: EmpireChronicle;
  readonly landmarks: HistoricalLandmark[] = [];
  private finishedAt?: number;

  constructor(players: ReadonlyMap<PlayerId, SimPlayerState>) {
    this.chronicle = new EmpireChronicle(players, this.landmarks);
    for (const player of [...players.values()].sort((a, b) => a.playerId - b.playerId)) {
      const { playerId, name, civId, team, colorIndex } = player;
      this.summaries.set(playerId, {
        playerId, name, civId, team, colorIndex,
        unitsKilled: 0, unitsLost: 0, buildingsDestroyed: 0, buildingsLost: 0,
        resourcesCollected: { food: 0, wood: 0, gold: 0, stone: 0 },
        tradeGoldEarned: 0, peakPopulation: 0, ageReachedTicks: {}, timeline: [],
      });
    }
  }

  beforeCombat(engine: SimEngine): void {
    if (this.finishedAt === undefined) this.chronicle.beforeCombat(engine);
  }

  observeKill(engine: SimEngine, victor: SimPlayerState, victim: SimEntity, def: EntityDef, hostile: boolean): void {
    if (this.finishedAt === undefined) this.chronicle.kill(engine, victor, victim, def, hostile);
  }

  observeTick(engine: SimEngine, events: readonly SimEvent[]): void {
    if (this.finishedAt === undefined) this.chronicle.observeTick(engine, events);
  }

  recordKill(playerId: PlayerId, victim: SimEntity, def: EntityDef): void {
    if (this.finishedAt !== undefined || playerId === victim.ownerId) return;
    const summary = this.summaries.get(playerId);
    if (!summary) return;
    if (def.kind === 'unit') summary.unitsKilled++;
    if (def.kind === 'building') summary.buildingsDestroyed++;
  }

  recordLoss(entity: SimEntity, def: EntityDef): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(entity.ownerId);
    if (!summary) return;
    if (def.kind === 'unit') summary.unitsLost++;
    if (def.kind === 'building') summary.buildingsLost++;
  }

  recordDeposit(playerId: PlayerId, resource: ResourceType, amount: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.resourcesCollected[resource] += amount;
  }

  recordTradeGold(playerId: PlayerId, amount: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.tradeGoldEarned += amount;
  }

  recordAge(playerId: PlayerId, age: AgeId, tick: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary) summary.ageReachedTicks[age] ??= tick;
  }

  recordPopulation(playerId: PlayerId, population: number): void {
    if (this.finishedAt !== undefined) return;
    const summary = this.summaries.get(playerId);
    if (summary && population > summary.peakPopulation) summary.peakPopulation = population;
  }

  capture(engine: SimEngine, tick: number): void {
    const counts = new Map<PlayerId, { villagers: number; military: number }>();
    for (const id of engine.players.keys()) counts.set(id, { villagers: 0, military: 0 });
    for (const unit of engine.entities.roster.units) {
      if (unit.action === 'dead' || !unit.isComplete) continue;
      const count = counts.get(unit.ownerId);
      if (!count) continue;
      const { tags } = engine.getDefForEntity(unit);
      if (tags.includes('villager')) count.villagers++;
      if (tags.includes('military')) count.military++;
    }

    for (const player of engine.players.values()) {
      const summary = this.summaries.get(player.playerId)!;
      summary.peakPopulation = Math.max(summary.peakPopulation, player.population);
      summary.ageReachedTicks[player.age] ??= tick;
      const { food, wood, gold, stone } = player.resources;
      const sample = {
        tick, score: player.score, totalResources: food + wood + gold + stone,
        ...counts.get(player.playerId)!, population: player.population,
      };
      const last = summary.timeline.length - 1;
      // Victory at a previously sampled tick replaces that sample with the final state.
      if (summary.timeline[last]?.tick === tick) summary.timeline[last] = sample;
      else summary.timeline.push(sample);
    }
  }

  /** Called after the simulation phases and before advancing the engine tick counter. */
  step(engine: SimEngine, result?: GameOver): void {
    if (this.finishedAt !== undefined) return;
    if (result) {
      this.capture(engine, result.tick);
      this.finishedAt = result.tick;
    } else if ((engine.tick + 1) % SAMPLE_INTERVAL === 0) {
      this.capture(engine, engine.tick + 1);
    }
  }

  report(engine: SimEngine): MatchAnalytics {
    return {
      finalTick: this.finishedAt ?? engine.tick,
      sampleIntervalTicks: SAMPLE_INTERVAL,
      players: structuredClone([...this.summaries.values()]),
      chronicle: this.chronicle.report(),
      historicalLandmarks: structuredClone(this.landmarks),
    };
  }
}
