import { GAIA_PLAYER_ID, type AlliedFlareView, type PlayerView, type ResourceBundle, type ResourceType, type SimCommand, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import { resourceKeys, type AIFrame } from './ai-context.js';
import { alliedReports, fieldReport, requestedResource } from './ally-reports.js';
import { assaultSize } from './assault-waves.js';
import type { ScoutMemory } from './scout-memory.js';
import { structurePriority } from './siege-support.js';
import type { StrategyPlan } from './strategic-director.js';
import { treatyActive } from './treaty-muster.js';

type Request = Exclude<AlliedFlareView['intent'], 'ping'>;
type Flare = Extract<SimCommand, { type: 'map_flare' }>;
type Plan = Pick<StrategyPlan, 'threat' | 'advance' | 'advancing'> & Partial<StrategyPlan>;
type Unit = VisibleEntityView;
const replies: Record<Request, string> = {
  attack: '收到协同进攻信号，正在集结出击！',
  defend: '已派援军赶往支援！',
  resources: '已调拨补给运往盟友国库！',
};
const square = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const near = (spot: Vec2i) => (a: Unit, b: Unit) => square(a, spot) - square(b, spot) || a.id - b.id;
const flareKey = (f: AlliedFlareView) => [f.playerId, f.tick, f.intent, f.x, f.y, f.note ?? ''].join('/');

function friendly(view: PlayerView, id: number): boolean {
  if (id === view.playerId || id === GAIA_PLAYER_ID) return false;
  return view.alliedPlayerIds?.includes(id) ?? !view.visibleEnemies.some(e => e.ownerId === id);
}

function hasAudience(view: PlayerView): boolean {
  if (view.alliedPlayerIds) return view.alliedPlayerIds.some(id => friendly(view, id));
  const clock = view.victoryCountdown;
  return !!(clock && clock.ownerTeam === view.playerTeam && friendly(view, clock.ownerPlayerId)) ||
    !!view.alliedFlares?.some(f => f.tick <= view.tick && view.tick - f.tick <= 600 && friendly(view, f.playerId));
}

interface Expedition {
  playerId: number;
  ids: Set<number>;
  target: Vec2i;
  until: number;
  /** An agreed H-hour also releases the column if an ally never acknowledges. */
  launch?: number;
  invitedAt?: number;
  guard?: boolean;
  requestedAt?: number;
}

function departure(frame: AIFrame, squad: Unit[], objective: Vec2i): Vec2i {
  const x = Math.trunc(squad.reduce((sum, u) => sum + u.x, 0) / squad.length);
  const y = Math.trunc(squad.reduce((sum, u) => sum + u.y, 0) / squad.length);
  const lead = [...squad].sort(near({ x, y }))[0]!;
  const dir = normalizeMilli(objective.x - lead.x, objective.y - lead.y);
  const ahead = { x: Math.max(500, Math.min(frame.view.mapWidth * 1000 - 500, lead.x + dir.x * 2)),
    y: Math.max(500, Math.min(frame.view.mapHeight * 1000 - 500, lead.y + dir.y * 2)) };
  return frame.safeLeg(lead, ahead) ? ahead : { x: lead.x, y: lead.y };
}

export class AllyCoordination {
  private nextPoll = 0;
  private lastTribute = -900;
  private lastReport = -1200;
  private lastBrief = -540;
  private lastRescue = -360;
  private lastAlert?: { id: number; tick: number };
  private pendingReply?: { playerId: number; flare: Flare };
  private invitation?: { flare: Flare; until: number };
  private report?: { target: Vec2i; tick: number };
  private readonly served = new Map<string, number>();
  private expeditions: Expedition[] = [];
  private teamGame = false;

  wake(tick: number): boolean { return this.teamGame && tick === this.nextPoll; }

  respond(frame: AIFrame, plan: Plan): void {
    const { view, budget } = frame;
    const peace = treatyActive(view);
    const alliedHold = frame.crisis?.mode === 'hold' && view.victoryCountdown?.ownerPlayerId !== view.playerId;
    const inbox = view.alliedFlares ?? [];
    let releasedAt: Map<number, number> | undefined;
    for (const flare of inbox) {
      if (flare.intent !== 'attack' || flare.note !== '自由进攻' ||
          !friendly(view, flare.playerId) || flare.tick > view.tick || view.tick - flare.tick > 600) continue;
      releasedAt ??= new Map();
      releasedAt.set(flare.playerId, Math.max(releasedAt.get(flare.playerId) ?? -1, flare.tick));
      if (this.served.has(flareKey(flare))) continue;
      this.expeditions = this.expeditions.filter(m => !m.guard || m.playerId !== flare.playerId ||
        (m.requestedAt ?? -1) > flare.tick);
      this.served.set(flareKey(flare), flare.tick + 600);
    }
    if (plan.threat || frame.crisis && !alliedHold || peace) {
      this.expeditions = [];
      this.invitation = undefined;
    } else {
      const emergency = view.alliedFlares?.some(f => f.intent === 'defend' && f.note !== '固守防线' &&
        friendly(view, f.playerId) && f.tick <= view.tick && view.tick - f.tick < 120 && !this.served.has(flareKey(f)));
      // When allied commanders announce simultaneously, the lower seat leads this muster.
      const join = view.alliedFlares?.some(f => f.intent === 'attack' && f.note?.startsWith('集结总攻：') &&
        f.playerId < view.playerId && friendly(view, f.playerId) && f.tick <= view.tick && view.tick - f.tick <= 90 &&
        !this.served.has(flareKey(f)));
      if (emergency || join) {
        this.invitation = undefined;
        this.expeditions = this.expeditions.filter(m =>
          emergency ? m.guard : !(m.launch !== undefined && m.playerId === view.playerId));
      }
    }
    this.advanceExpeditions(frame);
    if (view.tick < this.nextPoll) return;
    this.teamGame = hasAudience(view);
    this.nextPoll = view.tick + 30;
    if (!this.teamGame) { this.pendingReply = this.report = undefined; return; }
    for (const [key, expiry] of this.served) if (view.tick > expiry) this.served.delete(key);
    if (this.pendingReply) {
      if (friendly(view, this.pendingReply.playerId) && !budget.issue(this.pendingReply.flare)) return;
      this.pendingReply = undefined;
    }
    if (!peace) this.distress(frame, plan);
    this.sendReport(frame);
    for (const intent of ['defend', 'attack', 'resources'] as const) {
      for (let i = inbox.length - 1; i >= 0; i--) {
        const f = inbox[i]!, ttl = intent === 'defend' ? 500 : 600;
        if (f.intent !== intent || f.tick > view.tick || view.tick - f.tick > ttl ||
            !friendly(view, f.playerId) || this.served.has(flareKey(f))) continue;
        if ((intent === 'attack' && f.note === '自由进攻') ||
            (f.note === '固守防线' && (releasedAt?.get(f.playerId) ?? -1) >= f.tick)) continue;
        const target = { x: f.x, y: f.y };
        if (intent === 'resources') {
          if (!this.tribute(frame, plan, f.playerId, requestedResource(f.note))) continue;
        } else {
          if (frame.crisis && !(alliedHold && intent === 'defend') || peace || plan.threat) continue;
          // A commander already gathering for its own invitation keeps the earlier commitment.
          const committed = this.expeditions.some(m => m.launch !== undefined);
          if (intent === 'attack' && committed) continue;
          const repaired = intent === 'defend' && this.sendRepair(frame, f);
          if (!this.dispatch(frame, intent, f.playerId, target, f) && !repaired) continue;
        }
        this.served.set(flareKey(f), f.tick + ttl);
        const flare: Flare = { type: 'map_flare', playerId: view.playerId, target, intent: 'ping', note: replies[intent] };
        if (!budget.issue(flare)) this.pendingReply = { playerId: f.playerId, flare };
        return;
      }
    }
    if (frame.rules.microDepth < 2) return;
    for (const { flare, need } of alliedReports(view)) {
      if (!plan.threat && !frame.crisis && !peace && view.tick - this.lastRescue >= 360 &&
          this.threats(frame, flare) >= 2 && this.dispatch(frame, 'defend', flare.playerId, flare)) {
        this.lastRescue = view.tick;
        return;
      }
      if (need && this.tribute(frame, plan, flare.playerId, need)) return;
    }
    if (frame.home && !plan.threat && !peace && !frame.crisis && view.tick - this.lastBrief >= 540 &&
        budget.issue({ type: 'map_flare', playerId: view.playerId, intent: 'ping', note: fieldReport(frame, plan),
          target: { x: frame.home.x, y: frame.home.y } })) this.lastBrief = view.tick;
  }

  private advanceExpeditions(frame: AIFrame): void {
    const tick = frame.view.tick;
    this.expeditions = this.expeditions.filter(m => {
      if (tick > m.until || (m.playerId !== frame.view.playerId && !friendly(frame.view, m.playerId))) return false;
      const squad = frame.army.filter(u => m.ids.has(u.id) && u.action !== 'dead');
      if (!squad.length) return false;
      if (m.launch !== undefined && tick >= m.launch && (m.invitedAt === undefined || tick >= m.launch + 30 ||
          frame.view.alliedFlares?.some(f => f.tick >= m.invitedAt! && f.tick <= tick && friendly(frame.view, f.playerId) &&
            f.intent === 'ping' && f.note === replies.attack && f.x === m.target.x && f.y === m.target.y))) {
        if (frame.budget.issue({ type: 'attack_move', playerId: frame.view.playerId, target: m.target,
          entityIds: squad.map(u => u.id), formation: 'box' })) m.launch = undefined;
      }
      // Local micro takes over inside the objective or when a marching column meets opposition.
      const held = m.guard || m.launch !== undefined ? squad : squad.filter(u =>
        square(u, m.target) > 3500 ** 2 && u.action !== 'attacking');
      m.ids = new Set(held.map(u => u.id));
      frame.budget.hold([...m.ids]);
      return !!held.length;
    });
  }

  private troops(frame: AIFrame, target: Vec2i): Unit[] {
    return frame.army.filter(u => frame.budget.available(u.id) && (u.action === 'idle' || u.action === 'moving') &&
      (frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0) > 0).sort(near(target));
  }

  private dispatch(frame: AIFrame, intent: 'attack' | 'defend', playerId: number, objective: Vec2i, flare?: AlliedFlareView): boolean {
    const troops = this.troops(frame, objective), attack = intent === 'attack';
    if (troops.length < (attack ? 4 : 1)) return false;
    const squad = troops.slice(0, attack ? Math.max(4, Math.ceil(troops.length * 2 / 3)) : 6);
    const signal = /^集结总攻：集结点 (\d+),(\d+)；出发 (\d+)$/u.exec(flare?.note ?? '');
    const local = departure(frame, squad, objective);
    const join = signal && { x: Number(signal[1]), y: Number(signal[2]) };
    const staging = attack && (!!signal || frame.rules.microDepth >= 2 || flare?.note === '集结总攻');
    const rally = join && square(local, join) <= 12000 ** 2 && frame.safeLeg(local, join) ? join : local;
    const tick = frame.view.tick;
    const launch = staging ? (signal ? Math.max(tick, Math.min(Number(signal[3]), tick + 140)) : tick + 60) : undefined;
    const ids = squad.map(u => u.id), target = { x: objective.x, y: objective.y };
    if (!frame.budget.issue({ type: 'attack_move', playerId: frame.view.playerId, target: staging ? rally : target,
      entityIds: ids, formation: 'box' })) return false;
    const travel = Math.max(...squad.map(u => Math.ceil(distMilli(u.x, u.y, target.x, target.y) /
      frame.defs.get(u.defId)!.locomotion!.speedMilliPerTick)));
    const guard = flare?.note === '固守防线';
    this.expeditions.push({ playerId, ids: new Set(ids), target, launch, guard, requestedAt: flare?.tick,
      invitedAt: playerId === frame.view.playerId ? tick : undefined,
      until: guard ? tick + travel + 600 : (launch ?? tick) + 2 * travel + 120 });
    return true;
  }

  private tribute(frame: AIFrame, plan: Plan, recipient: number, requested?: ResourceType): boolean {
    if (frame.view.tick - this.lastTribute < 900 || plan.threat || frame.crisis) return false;
    const funds = frame.budget.funds, reserve = !plan.advancing && plan.advance?.advanceCost;
    const spare = (k: ResourceType) => funds[k] - Math.max(150, reserve ? reserve[k] : 0);
    const resource = requested ?? resourceKeys.filter(k => funds[k] >= 650 && spare(k) >= 200)
      .sort((a, b) => funds[b] - funds[a])[0];
    if (!resource) return false;
    const amount = Math.min(200, Math.floor(spare(resource) / 50) * 50);
    if (amount < 100) return false;
    const cost: ResourceBundle = { food: 0, wood: 0, gold: 0, stone: 0 };
    cost[resource] = amount;
    if (!frame.budget.issue({ type: 'tribute', playerId: frame.view.playerId, targetPlayerId: recipient,
      resource, amount }, cost)) return false;
    this.lastTribute = frame.view.tick;
    return true;
  }

  private threats(frame: AIFrame, at: Vec2i): number {
    return frame.view.visibleEnemies.filter(u => u.ownerId !== GAIA_PLAYER_ID && square(u, at) <= 9000 ** 2 &&
      frame.enemyDefs.get(u.defId)?.combat && !frame.enemyDefs.get(u.defId)?.gatherer &&
      frame.enemyDefs.get(u.defId)?.kind === 'unit').length;
  }

  private distress(frame: AIFrame, plan: Plan): void {
    const deep = frame.rules.microDepth >= 2, tick = frame.view.tick;
    if (!deep && !plan.threat || this.lastAlert && tick - this.lastAlert.tick < (deep ? 120 : 1200)) return;
    if (!frame.view.visibleEnemies.length) return;
    const anchors = deep ? frame.own.filter(e => {
      const d = frame.defs.get(e.defId);
      return (e.constructionProgress ?? 1) >= 1 && (d?.production?.canAdvanceAge || d?.tags.includes('wonder') ||
        (d?.kind === 'building' && d.combat && e.hp < e.maxHp));
    }) : frame.home ? [frame.home] : [];
    for (const site of anchors) {
      if (!deep && !frame.defs.get(site.defId)?.production?.canAdvanceAge) continue;
      if (this.lastAlert && tick - this.lastAlert.tick < (deep ? 300 : 1200) && this.lastAlert.id === site.id) continue;
      const foes = this.threats(frame, site);
      if (foes < (deep ? (site.hp < site.maxHp ? 1 : 2) : 4)) continue;
      if (frame.budget.issue({ type: 'map_flare', playerId: frame.view.playerId, intent: 'defend',
        target: { x: site.x, y: site.y }, note: site.hp < site.maxHp ? '据点受袭，请抢修 #' + site.id : '敌军压境，主城请求增援！' })) {
        this.lastAlert = { id: site.id, tick };
      }
      return;
    }
  }

  private sendRepair(frame: AIFrame, flare: AlliedFlareView): boolean {
    const match = /^据点受袭，请抢修 #(\d+)$/u.exec(flare.note ?? '');
    if (!match || frame.workers.length < 3 || !frame.budget.funds.wood || this.threats(frame, flare) > frame.army.length) return false;
    const crew = frame.workers.filter(w => frame.budget.available(w.id) &&
      (w.action === 'idle' || w.action === 'gathering') && square(w, flare) <= 14000 ** 2 &&
      frame.safeLeg(w, flare)).sort(near(flare)).slice(0, 2);
    return !!crew.length && frame.budget.issue({ type: 'repair', playerId: frame.view.playerId,
      entityIds: crew.map(w => w.id), targetEntityId: Number(match[1]) });
  }

  prepareAssault(frame: AIFrame, memory: ScoutMemory, posture: StrategyPlan['posture']): void {
    if (!this.teamGame || frame.rules.microDepth < 2 || posture === 'defend' || this.expeditions.length ||
        frame.view.tick - this.lastReport < 600 || !frame.home) return;
    const priority = (u: Unit) => structurePriority(frame.enemyDefs.get(u.defId));
    const objective = memory.campaignObjective ?? memory.campaignContacts.filter(u => !u.vacated && priority(u) >= 3)
      .sort((a, b) => priority(b) - priority(a) || near(frame.home!)(a, b))[0];
    if (!objective || objective.vacated || structurePriority(frame.enemyDefs.get(objective.defId)) < 3) return;
    const troops = this.troops(frame, objective);
    if (troops.length < Math.max(8, assaultSize(frame.view.age, frame.profile))) return;
    const squad = troops.slice(0, Math.ceil(troops.length * 2 / 3));
    const rally = departure(frame, squad, objective), target = { x: objective.x, y: objective.y };
    const launch = frame.view.tick + 100, note = `集结总攻：集结点 ${rally.x},${rally.y}；出发 ${launch}`;
    if (!this.dispatch(frame, 'attack', frame.view.playerId, target, { ...target, tick: frame.view.tick,
      playerId: frame.view.playerId, intent: 'attack', note })) return;
    this.lastReport = frame.view.tick;
    this.invitation = { flare: { type: 'map_flare', playerId: frame.view.playerId, intent: 'attack', target, note }, until: launch };
    this.sendReport(frame);
  }

  /** Standard and older allies can still signal an unplanned attack already in progress. */
  observeAssault(frame: AIFrame, memory: ScoutMemory, firstOrder: number): void {
    if (!this.teamGame || frame.view.tick - this.lastReport < 1200 || frame.army.length < 8 ||
        firstOrder === frame.budget.commands.length) return;
    const cores = memory.campaignContacts.filter(e => !e.vacated && structurePriority(frame.enemyDefs.get(e.defId)) >= 3);
    const columns = new Map<number, Set<number>>();
    for (let i = firstOrder; i < frame.budget.commands.length; i++) {
      const cmd = frame.budget.commands[i]!;
      if (cmd.type !== 'attack_move' && cmd.type !== 'attack_target') continue;
      const target = cores.find(core => cmd.type === 'attack_target' ? core.id === cmd.targetEntityId :
        core.x === cmd.target.x && core.y === cmd.target.y);
      if (!target) continue;
      const marching = columns.get(target.id) ?? new Set<number>();
      columns.set(target.id, marching);
      for (const id of cmd.entityIds) marching.add(id);
      if (marching.size >= 8) {
        this.report = { target, tick: frame.view.tick };
        this.sendReport(frame);
        return;
      }
    }
  }

  private sendReport(frame: AIFrame): void {
    if (this.invitation && (frame.view.tick >= this.invitation.until || frame.budget.issue(this.invitation.flare))) this.invitation = undefined;
    if (!this.report || this.report.tick + 60 < frame.view.tick || treatyActive(frame.view)) { this.report = undefined; return; }
    const { x, y } = this.report.target;
    if (frame.budget.issue({ type: 'map_flare', playerId: frame.view.playerId, intent: 'attack', target: { x, y },
      note: '主力已向敌方核心出击，请协同推进！' })) {
      this.lastReport = frame.view.tick;
      this.report = undefined;
    }
  }
}
