import { SIM_TPS, type CampaignDirective, type CampaignDirectiveKind, type StrategicIntent, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import type { FieldDirective } from './adaptive-campaign.js';
import { spatialFor } from './ai-spatial.js';
import { hostileVictoryCountdown, sacredInterception, victoryBuilding } from './multiplayer-targeting.js';
import { canStorm } from './siege-support.js';
import { sq } from './unit-micro.js';

type Unit = VisibleEntityView;
export interface StrategicOperation {
  intent: StrategicIntent;
  site?: Unit;
  breachTarget?: Unit;
  fieldKind?: CampaignDirectiveKind;
  recall?: boolean;
  winter?: FieldDirective;
}
type WinterSortie = { site: Unit; order: FieldDirective };
type OrdinaryGoal = 'fortify_frontier' | 'secure_gold' | 'raid_trade' | 'seize_choke' | 'imperial_push';
const fieldOrders = { secure_gold: 'seize_hold', raid_trade: 'raid_economy', seize_choke: 'seize_hold',
  imperial_push: 'seize_hold' } as const;
const headlines = { secure_gold: '优先保障矿区供金', raid_trade: '截断敌方商道', seize_choke: '控制边境要冲',
  imperial_push: '集结主力向前线推进', fortify_frontier: '稳住本阵，侦察前线' } as const;

const termSeconds: Record<StrategicIntent['goal'], number> = {
  secure_gold: 150, seize_choke: 120, raid_trade: 90, winter_strike: 90,
  fortify_frontier: 120, coalition_strike: 150, imperial_push: 180,
};

function operation(frame: AIFrame, goal: StrategicIntent['goal'], headline: string, rationale: string,
  fallback: string, point?: Vec2i, targetPlayerId?: number): StrategicOperation {
  return { intent: { goal, headline, rationale, fallback, sinceTick: frame.view.tick,
    ...(point && { x: point.x, y: point.y }), ...(targetPlayerId !== undefined && targetPlayerId >= 0 && { targetPlayerId }) } };
}

function soldiers(frame: AIFrame, at: Vec2i, radius: number): Unit[] {
  return spatialFor(frame).near('enemies', at, radius).filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return e.ownerId >= 0 && def?.kind === 'unit' && !def.gatherer && !!def.combat?.weapons.length;
  });
}

const mandateGoals = { defend_zone: 'fortify_frontier', raid_economy: 'raid_trade',
  seize_hold: 'seize_choke', feint_pressure: 'seize_choke' } as const;
const mandateNames = { defend_zone: '守住指定防区', raid_economy: '袭扰指定经济区',
  seize_hold: '夺取指定阵地', feint_pressure: '在指定前线佯攻' } as const;

/** A commitment is reconsidered on its deadline, on a new mandate or on
 * observed operational emergencies. Losing one frame of sight cannot renew it. */
export class StrategicIntentPlanner {
  private current?: StrategicOperation;
  private mandate = '';
  private clockKey = '';
  private safeSince?: number;
  private nextSurvey = 0;

  decide(frame: AIFrame, sees: (p: Vec2i) => boolean, winter: () => WinterSortie | undefined, cmd?: CampaignDirective): StrategicOperation {
    const { view, home } = frame, prior = this.current;
    const targetId = prior?.intent.targetPlayerId;
    const targetGone = targetId !== undefined && (view.alliedPlayerIds?.includes(targetId) ||
      view.otherPlayers?.some(r => r.playerId === targetId && (r.defeated ||
        prior?.intent.goal !== 'coalition_strike' && r.ourStance !== 'enemy')));
    let active = prior && !targetGone && view.tick - prior.intent.sinceTick < termSeconds[prior.intent.goal] * SIM_TPS;
    if (cmd) {
      this.safeSince = undefined;
      const key = [cmd.issuedTick, cmd.kind, cmd.x, cmd.y, cmd.retreatLossPct].join('/');
      if (active && prior && key === this.mandate) return prior;
      this.mandate = key;
      return this.current = operation(frame, mandateGoals[cmd.kind], mandateNames[cmd.kind],
        '按主帅划定的目标区调兵。', '战损超过' + cmd.retreatLossPct + '%时撤回集结。', cmd);
    }
    const revoked = !!this.mandate;
    this.mandate = '';
    const intruders = home && view.visibleEnemies.length ? soldiers(frame, home, 9000) : undefined;
    const alarm = intruders && (intruders.length >= 2 || intruders.some(e => e.action === 'attacking'));
    const overrun = !prior?.recall && !targetGone && view.visibleEnemies.length && prior?.fieldKind && prior.site && soldiers(frame, prior.site, 6500).length >=
      Math.max(4, Math.ceil(frame.army.length * 3 / 4));
    if (home && (alarm || overrun || (prior?.winter && !view.waterFrozen))) {
      this.safeSince = undefined;
      if (prior?.recall && !revoked && alarm) return prior;
      const reason = alarm ? '敌军已逼近主城，召回外线部队掩护城镇。' :
        overrun ? '目标区出现重兵，放弃硬攻，撤回主城重整。' : '渡口已融冰，结束冬袭，收拢部队。';
      return this.current = { ...operation(frame, 'fortify_frontier', '收兵回援主城', reason,
        '若主城外缘失守，收缩到城防火力内，等援军再出击。', home, alarm ? intruders[0]?.ownerId : undefined),
        site: home, fieldKind: 'defend_zone', recall: true };
    }
    if (prior?.recall && home && !revoked) {
      if (intruders?.length || !sees(home)) this.safeSince = undefined;
      else this.safeSince ??= view.tick;
      if (this.safeSince === undefined || view.tick - this.safeSince < 16 * SIM_TPS) return prior;
      active = false;
    }
    this.safeSince = undefined;
    const clock = hostileVictoryCountdown(view);
    if (clock && !view.alliedPlayerIds?.includes(clock.ownerPlayerId) && clock.remainingTicks > 0) {
      const key = clock.kind + '/' + clock.ownerPlayerId;
      const sameClock = active && !revoked && this.clockKey === key;
      if (sameClock && prior?.site && prior.intent.goal === 'coalition_strike') return prior;
      const observed = clock.kind === 'sacred_sites' ? sacredInterception(view, frame.defs) :
        view.visibleEnemies.find(e => e.ownerId === clock.ownerPlayerId && victoryBuilding(clock.kind, frame.enemyDefs.get(e.defId)));
      const site = observed && (clock.kind !== 'sacred_sites' || sees(observed)) ? observed : undefined;
      if (sameClock && !site && prior?.intent.goal === 'coalition_strike') return prior;
      this.clockKey = key;
      const name = { wonder: '奇观', sacred_sites: '圣地', relics: '圣物' }[clock.kind];
      const next = operation(frame, 'coalition_strike', '阻断敌方' + name + '胜利',
        '公开倒计时已经启动。' + (site ? '集中兵力争夺已知目标。' : '先侦察目标位置，再集中兵力。'),
        '正面遭重兵封锁时收拢主力，另择突破口。', site, clock.ownerPlayerId);
      if (sameClock && prior) next.intent.sinceTick = prior.intent.sinceTick;
      return this.current = { ...next, site, fieldKind: site ? 'seize_hold' : undefined };
    }
    const clockEnded = !!this.clockKey;
    this.clockKey = '';
    if (active && prior && !revoked && !clockEnded && this.finished(frame, prior, sees)) active = false;
    const frontier = prior?.intent.goal === 'fortify_frontier' && !prior.recall;
    const survey = frontier && view.tick >= this.nextSurvey;
    if (active && prior && !revoked && !clockEnded && !survey && (prior.winter || !view.waterFrozen)) return prior;
    const sortie = view.waterFrozen && winter();
    if (sortie) {
      return this.current = { ...operation(frame, 'winter_strike', '趁冰封突击对岸',
        '斥候已确认渡口结冰，对岸目标守备薄弱，机动队可往返。', '援兵逼近或冰期将尽时，沿已侦察的冰路撤回。',
        sortie.site, sortie.site.ownerId), site: sortie.site, fieldKind: sortie.order.kind, winter: sortie.order };
    }
    if (active && prior && !revoked && !clockEnded && !survey) return prior;
    this.nextSurvey = view.tick + 12 * SIM_TPS;
    const next = this.ordinary(frame, sees);
    if (active && frontier && !revoked && prior && next.intent.goal === prior.intent.goal) return prior;
    return this.current = next;
  }

  private finished(frame: AIFrame, prior: StrategicOperation, sees: (p: Vec2i) => boolean): boolean {
    const { view } = frame, site = prior.site;
    if (prior.intent.goal === 'secure_gold') {
      if (!site) return view.resources.gold >= 240;
      if (!sees(site)) return false;
      const mine = view.visibleResources.find(r => r.id === site.id);
      if (!mine?.resourceRemaining) return true;
      // A market exchange or tribute alone does not establish a working mine.
      const extracted = (site.resourceRemaining ?? 0) - mine.resourceRemaining;
      return extracted >= 15 && view.resources.gold >= 240 && frame.workers.some(w => w.action === 'gathering' && w.workTargetId === site.id)
        && !soldiers(frame, site, 6500).length;
    }
    if (!site || !sees(site)) return false;
    if (prior.intent.goal === 'seize_choke') {
      const objective = view.visibleObjectives?.find(e => e.id === site.id);
      const owner = objective?.waystationOwnerId ?? objective?.sacredOwnerId;
      if (owner === view.playerId || view.alliedPlayerIds?.includes(owner ?? -1)) return true;
      return !objective && !view.visibleEnemies.some(e => e.id === site.id);
    }
    if (prior.intent.goal === 'raid_trade' || prior.intent.goal === 'imperial_push') {
      const target = view.visibleEnemies.find(e => e.id === site.id);
      return !target || sq(target, site) > 6000 ** 2;
    }
    return false;
  }

  private ordinary(frame: AIFrame, sees: (p: Vec2i) => boolean): StrategicOperation {
    const { view, home, army } = frame, origin = home ?? army[0];
    const gold = view.resources.gold;
    const mobile = army.filter(u => u.hp * 2 >= u.maxHp && (frame.defs.get(u.defId)?.locomotion?.speedMilliPerTick ?? 0) >= 100).length;
    const fit = army.filter(u => u.hp * 2 >= u.maxHp), ready = fit.length;
    let best: { goal: OrdinaryGoal; score: number; reason: string; site?: Unit; owner?: number; breachTarget?: Unit } = {
      goal: 'fortify_frontier', score: 30 + Math.max(0, 5 - ready) * 4,
      reason: '外线机会不足以承担出兵风险，留守集结点并持续侦察。',
    };
    const offer = (goal: OrdinaryGoal, value: number, reason: string, site?: Unit, owner?: number) => {
      let score = value, breachTarget: Unit | undefined;
      if (site) {
        if (!origin || (!sees(site) && site !== frame.knownStronghold)) return;
        if (!frame.safeLeg(origin, site)) {
          const def = frame.enemyDefs.get(site.defId);
          if (goal !== 'imperial_push' || def?.kind !== 'building' || !def.combat?.weapons.length ||
              !canStorm(frame, fit, site) || !frame.safeLeg(origin, site, site.id)) return;
          breachTarget = site;
        }
        const guards = soldiers(frame, site, 6500).length;
        if (guards >= Math.max(4, Math.ceil(ready * 3 / 4))) return;
        const distance = distMilli(origin.x, origin.y, site.x, site.y);
        score -= Math.min(30, Math.floor(distance / 2000)) + guards * (goal === 'raid_trade' ? 12 : 6);
      }
      if (score > best.score || (score === best.score && site && best.site && site.id < best.site.id))
        best = { goal, score, reason, site, owner, breachTarget };
    };
    if (gold < 180) {
      const urgency = 55 + Math.floor((180 - gold) / 3);
      offer('secure_gold', urgency - 25, '国库仅余' + gold + '金，先侦察可投入开采的矿区。');
      for (const mine of view.visibleResources) {
        const def = frame.defs.get(mine.defId);
        if (def?.resourceNode?.resourceType !== 'gold' || !mine.resourceRemaining) continue;
        offer('secure_gold', urgency + (def.tags.includes('rich_resource') ? 12 : 0),
          '国库仅余' + gold + '金，掩护已侦察的矿区开采。', mine);
      }
    }
    const sites = [...(view.visibleObjectives ?? []), ...view.visibleEnemies];
    if (frame.knownStronghold && !view.visibleEnemies.some(e => e.id === frame.knownStronghold!.id)) sites.push(frame.knownStronghold);
    for (const site of sites) {
      const def = frame.enemyDefs.get(site.defId);
      if (!def) continue;
      const owner = site.waystationOwnerId ?? site.sacredOwnerId ?? site.ownerId;
      if (owner === view.playerId || view.alliedPlayerIds?.includes(owner)) continue;
      if (owner >= 0 && view.otherPlayers?.some(r => r.playerId === owner && (r.defeated || r.ourStance !== 'enemy'))) continue;
      if (def.isTradeWaystation || def.tags.includes('sacred_site') || def.footprint.isGate) {
        offer('seize_choke', 54 + Math.min(24, 3 * ready), '争夺已侦察的通道，掩护后续部队。', site, owner);
      }
      if (site.ownerId < 0) continue;
      if (ready >= 2 && def.tags.includes('trade')) {
        offer('raid_trade', 77 + Math.min(32, 8 * mobile), '敌方商车已暴露，调动分队截断运货路线。', site, owner);
      }
      if ((ready >= 10 || view.age === 'imperial' && ready >= 6) &&
          (def.combat?.weapons.length && !def.gatherer || def.kind === 'building' && def.production)) {
        const town = def.kind === 'building';
        offer('imperial_push', 45 + Math.min(45, ready * 2) + (town ? 15 : 0),
          town ? '敌方生产设施已经暴露，集结主力逐段推进。' : '前线已确认敌军位置，依托现有军团逐段推进。', site, owner);
      }
    }
    const { goal, site, owner, reason } = best;
    return { ...operation(frame, goal, headlines[goal], reason, '若目标区被重兵封锁或主城告急，收兵回防。',
      site ?? (goal === 'fortify_frontier' ? home : undefined), owner),
      site, breachTarget: best.breachTarget, fieldKind: site && goal !== 'fortify_frontier' ? fieldOrders[goal] : undefined };
  }
}
