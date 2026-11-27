import { GAIA_PLAYER_ID, type AlliedFlareView, type PlayerView, type ResourceBundle, type SimCommand, type Vec2i } from '@empire/contracts';
import { distMilli } from '@empire/math';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { ScoutMemory } from './scout-memory.js';
import { structurePriority } from './siege-support.js';
import type { StrategyPlan } from './strategic-director.js';
import { treatyActive } from './treaty-muster.js';

type Request = Exclude<AlliedFlareView['intent'], 'ping'>;
type Flare = Extract<SimCommand, { type: 'map_flare' }>;
const replies: Record<Request, string> = {
  attack: '收到协同进攻信号，正在集结出击！',
  defend: '已派援军赶往支援！',
  resources: '已调拨补给运往盟友国库！',
};
const square = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

// Older views expose only the diplomacy-filtered inbox. An explicit roster
// also identifies silent teammates and takes precedence after a change of sides.
function roster(view: PlayerView): readonly number[] | undefined {
  return view.alliedPlayerIds;
}

function friendly(view: PlayerView, id: number): boolean {
  if (id === view.playerId || id === GAIA_PLAYER_ID) return false;
  return roster(view)?.includes(id) ?? !view.visibleEnemies.some(e => e.ownerId === id);
}

function hasAudience(view: PlayerView): boolean {
  const allies = roster(view);
  if (allies) return allies.some(id => friendly(view, id));
  const clock = view.victoryCountdown;
  return !!(clock && clock.ownerTeam === view.playerTeam && friendly(view, clock.ownerPlayerId)) ||
    !!view.alliedFlares?.some(f => f.tick <= view.tick && view.tick - f.tick <= 600 && friendly(view, f.playerId));
}

interface Expedition { playerId: number; target: Vec2i; until: number; ids: Set<number> }
interface Report { intent: 'attack' | 'defend'; target: Vec2i; tick: number }

export class AllyCoordination {
  private nextPoll = 0;
  private lastTribute = -900;
  private lastReport = -1200;
  private pendingReply?: { playerId: number; flare: Flare };
  private report?: Report;
  private readonly served = new Map<string, number>();
  private expeditions: Expedition[] = [];
  private teamGame = false;

  wake(tick: number): boolean { return this.teamGame && tick === this.nextPoll; }

  respond(frame: AIFrame, plan: Pick<StrategyPlan, 'threat' | 'advance' | 'advancing'>): void {
    const { view, budget } = frame;
    if (plan.threat || frame.crisis || treatyActive(view)) this.expeditions = [];
    if (this.expeditions.length) {
      this.expeditions = this.expeditions.filter(mission => {
        if (view.tick > mission.until || !friendly(view, mission.playerId)) return false;
        const traveling = frame.army.filter(unit => mission.ids.has(unit.id) &&
          unit.action !== 'dead' && square(unit, mission.target) > 3500 ** 2);
        budget.hold(traveling.map(unit => unit.id));
        mission.ids = new Set(traveling.map(unit => unit.id));
        return !!traveling.length;
      });
    }
    if (view.tick < this.nextPoll) return;
    this.teamGame = hasAudience(view);
    this.nextPoll = view.tick + 30;
    if (!this.teamGame) {
      this.pendingReply = undefined;
      this.report = undefined;
      return;
    }
    if (this.pendingReply) {
      if (friendly(view, this.pendingReply.playerId) && !budget.issue(this.pendingReply.flare)) return;
      this.pendingReply = undefined;
    }
    for (const [key, expiry] of this.served) if (view.tick > expiry) this.served.delete(key);
    if (plan.threat && frame.home && !treatyActive(view) && view.tick - this.lastReport >= 1200) {
      const home = frame.home;
      const attackers = view.visibleEnemies.filter(unit => {
        const def = frame.enemyDefs.get(unit.defId);
        return unit.ownerId !== GAIA_PLAYER_ID && def?.kind === 'unit' && def.combat && !def.gatherer &&
          square(unit, home) <= 9000 ** 2;
      });
      if (attackers.length >= 4 && frame.defs.get(home.defId)?.production?.canAdvanceAge) {
        this.report = { intent: 'defend', target: home, tick: view.tick };
      }
    }
    this.sendReport(frame);
    const inbox = view.alliedFlares;
    if (!inbox?.length) return;
    for (const intent of ['defend', 'attack', 'resources'] as const) {
      // Prefer the latest request of equal priority. Older unserved requests
      // can still receive a different detachment on the next poll.
      for (let i = inbox.length - 1; i >= 0; i--) {
        const f = inbox[i]!;
        const ttl = intent === 'defend' ? 500 : 600;
        if (f.intent !== intent || f.tick > view.tick || view.tick - f.tick > ttl || !friendly(view, f.playerId)) continue;
        const key = [f.playerId, f.tick, f.intent, f.x, f.y].join('/');
        if (this.served.has(key)) continue;
        const target = { x: f.x, y: f.y };
        if (intent === 'resources') {
          if (view.tick - this.lastTribute < 900 || !this.tribute(frame, plan, f.playerId)) continue;
          this.lastTribute = view.tick;
        } else {
          if (frame.crisis || treatyActive(view) || plan.threat || !this.dispatch(frame, intent, f.playerId, target)) continue;
        }
        this.served.set(key, f.tick + ttl);
        const flare: Flare = { type: 'map_flare', playerId: view.playerId, target, intent: 'ping', note: replies[intent] };
        if (!budget.issue(flare)) this.pendingReply = { playerId: f.playerId, flare };
        return;
      }
    }
  }

  private dispatch(frame: AIFrame, intent: 'attack' | 'defend', playerId: number, target: Vec2i): boolean {
    const troops = frame.army.filter(u => frame.budget.available(u.id) &&
      (intent === 'defend' ? u.action === 'idle' : u.action === 'idle' || u.action === 'moving') &&
      (frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0) > 0);
    if (troops.length < (intent === 'attack' ? 4 : 1)) return false;
    troops.sort((a, b) => square(a, target) - square(b, target) || a.id - b.id);
    const squad = troops.slice(0, intent === 'defend' ? 6 : Math.max(4, Math.ceil(troops.length * 2 / 3)));
    const ids = squad.map(u => u.id);
    if (!frame.budget.issue({ type: 'attack_move', playerId: frame.view.playerId, target, entityIds: ids, formation: 'box' })) return false;
    const travel = Math.max(...squad.map(u => Math.ceil(distMilli(u.x, u.y, target.x, target.y) /
      frame.defs.get(u.defId)!.locomotion!.speedMilliPerTick)));
    this.expeditions.push({ playerId, ids: new Set(ids), target, until: frame.view.tick + 2 * travel + 120 });
    return true;
  }

  private tribute(frame: AIFrame, plan: Pick<StrategyPlan, 'advance' | 'advancing'>, targetPlayerId: number): boolean {
    // A mutual ally is itself a legal tribute recipient, even before a market is built.
    const { funds } = frame.budget;
    const reserve = plan.advancing ? undefined : plan.advance?.advanceCost;
    const resource = resourceKeys.filter(k => funds[k] >= 650 && funds[k] - 200 >= (reserve?.[k] ?? 0))
      .sort((a, b) => funds[b] - funds[a])[0];
    if (!resource) return false;
    const cost: ResourceBundle = { food: 0, wood: 0, gold: 0, stone: 0 };
    cost[resource] = 200;
    return frame.budget.issue({ type: 'tribute', playerId: frame.view.playerId, targetPlayerId, resource, amount: 200 }, cost);
  }

  /** Announce an actual ordered push. Rallying, scouting and assisting an ally do not qualify. */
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
        this.report = { intent: 'attack', target, tick: frame.view.tick };
        this.sendReport(frame);
        return;
      }
    }
  }

  private sendReport(frame: AIFrame): void {
    const report = this.report;
    if (!report) return;
    if (frame.view.tick - report.tick > 60 || treatyActive(frame.view)) { this.report = undefined; return; }
    const { x, y } = report.target;
    if (frame.budget.issue({ type: 'map_flare', playerId: frame.view.playerId, intent: report.intent, target: { x, y },
      note: report.intent === 'attack' ? '主力已向敌方核心出击，请协同推进！' : '敌军压境，主城请求增援！' })) {
      this.lastReport = frame.view.tick;
      this.report = undefined;
    }
  }
}
