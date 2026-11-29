import { SIM_TPS, type CampaignDirective, type CampaignDirectiveKind, type StrategicIntent, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import type { FieldDirective } from './adaptive-campaign.js';
import { spatialFor } from './ai-spatial.js';
import { hostileVictoryCountdown, sacredInterception, victoryBuilding } from './multiplayer-targeting.js';
import { nearest, sq } from './unit-micro.js';

type Unit = VisibleEntityView;
export interface StrategicOperation {
  intent: StrategicIntent;
  site?: Unit;
  fieldKind?: CampaignDirectiveKind;
  recall?: boolean;
  winter?: FieldDirective;
}
type WinterSortie = { site: Unit; order: FieldDirective };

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

  decide(frame: AIFrame, sees: (p: Vec2i) => boolean, winter: () => WinterSortie | undefined, cmd?: CampaignDirective): StrategicOperation {
    const { view, home } = frame, prior = this.current;
    const targetId = prior?.intent.targetPlayerId;
    const targetGone = targetId !== undefined && (view.alliedPlayerIds?.includes(targetId) ||
      view.otherPlayers?.some(r => r.playerId === targetId && (r.defeated ||
        prior?.intent.goal !== 'coalition_strike' && r.ourStance !== 'enemy')));
    const active = prior && !targetGone && view.tick - prior.intent.sinceTick < termSeconds[prior.intent.goal] * SIM_TPS;
    if (cmd) {
      const key = [cmd.issuedTick, cmd.kind, cmd.x, cmd.y, cmd.retreatLossPct].join('/');
      if (active && key === this.mandate) return prior;
      this.mandate = key;
      return this.current = operation(frame, mandateGoals[cmd.kind], mandateNames[cmd.kind],
        '按主帅划定的目标区调兵。', '战损超过' + cmd.retreatLossPct + '%时撤回集结。', cmd);
    }
    const revoked = !!this.mandate;
    this.mandate = '';
    const intruders = home && view.visibleEnemies.length ? soldiers(frame, home, 9000) : undefined;
    const alarm = intruders && (intruders.length >= 2 || intruders.some(e => e.action === 'attacking'));
    const overrun = !targetGone && view.visibleEnemies.length && prior?.fieldKind && prior.site && soldiers(frame, prior.site, 6500).length >=
      Math.max(4, Math.ceil(frame.army.length * 3 / 4));
    if (home && (alarm || overrun || (prior?.winter && !view.waterFrozen))) {
      if (active && prior.recall) return prior;
      const reason = alarm ? '敌军已逼近主城，召回外线部队掩护城镇。' :
        overrun ? '目标区出现重兵，放弃硬攻，撤回主城重整。' : '渡口已融冰，结束冬袭，收拢部队。';
      return this.current = { ...operation(frame, 'fortify_frontier', '收兵回援主城', reason,
        '若主城外缘失守，收缩到城防火力内，等援军再出击。', home, alarm ? intruders[0]?.ownerId : undefined),
        site: home, fieldKind: 'defend_zone', recall: true };
    }
    const clock = hostileVictoryCountdown(view);
    if (clock && !view.alliedPlayerIds?.includes(clock.ownerPlayerId) && clock.remainingTicks > 0) {
      const key = clock.kind + '/' + clock.ownerPlayerId;
      const sameClock = active && !revoked && this.clockKey === key;
      if (sameClock && (prior.recall || prior.site && prior.intent.goal === 'coalition_strike')) return prior;
      const observed = clock.kind === 'sacred_sites' ? sacredInterception(view, frame.defs) :
        view.visibleEnemies.find(e => e.ownerId === clock.ownerPlayerId && victoryBuilding(clock.kind, frame.enemyDefs.get(e.defId)));
      const site = observed && (clock.kind !== 'sacred_sites' || sees(observed)) ? observed : undefined;
      if (sameClock && !site && prior.intent.goal === 'coalition_strike') return prior;
      this.clockKey = key;
      const name = { wonder: '奇观', sacred_sites: '圣地', relics: '圣物' }[clock.kind];
      const next = operation(frame, 'coalition_strike', '阻断敌方' + name + '胜利',
        '公开倒计时已经启动。' + (site ? '集中兵力争夺已知目标。' : '先侦察目标位置，再集中兵力。'),
        '正面遭重兵封锁时收拢主力，另择突破口。', site, clock.ownerPlayerId);
      if (sameClock) next.intent.sinceTick = prior.intent.sinceTick;
      return this.current = { ...next, site, fieldKind: site ? 'seize_hold' : undefined };
    }
    const clockEnded = !!this.clockKey;
    this.clockKey = '';
    if (active && !revoked && !clockEnded && (prior.recall || prior.winter || !view.waterFrozen)) return prior;
    const sortie = view.waterFrozen && winter();
    if (sortie) {
      return this.current = { ...operation(frame, 'winter_strike', '趁冰封突击对岸',
        '斥候已确认渡口结冰，对岸目标守备薄弱，机动队可往返。', '援兵逼近或冰期将尽时，沿已侦察的冰路撤回。',
        sortie.site, sortie.site.ownerId), site: sortie.site, fieldKind: sortie.order.kind, winter: sortie.order };
    }
    if (active && !revoked && !clockEnded) return prior;
    return this.current = this.ordinary(frame, sees);
  }

  private ordinary(frame: AIFrame, sees: (p: Vec2i) => boolean): StrategicOperation {
    const { view, home } = frame, origin = home ?? frame.army[0];
    const safe = (point: Unit) => !!origin && sees(point) && frame.safeLeg(origin, point);
    const fallback = '若敌方主力回援或主城告急，放弃外线目标，退回城防。';
    if (origin && view.resources.gold < 120) {
      const mines = view.visibleResources.filter(e => frame.defs.get(e.defId)?.resourceNode?.resourceType === 'gold' &&
        (e.resourceRemaining ?? 0) > 0 && safe(e));
      const mine = nearest(origin, mines.filter(e => frame.defs.get(e.defId)?.tags.includes('rich_resource'))) ?? nearest(origin, mines);
      return { ...operation(frame, 'secure_gold', '优先保障矿区供金', '国库仅余' + view.resources.gold +
        '金，' + (mine ? '派兵保护已侦察的金矿，优先补采。' : '先查明金矿位置并积攒军费。'), fallback, mine),
        site: mine, fieldKind: mine ? 'seize_hold' : undefined };
    }
    const cart = origin && nearest(origin, view.visibleEnemies.filter(e => e.ownerId >= 0 && frame.enemyDefs.get(e.defId)?.tags.includes('trade') && safe(e)));
    if (cart) return { ...operation(frame, 'raid_trade', '截断敌方商道', '斥候已目击敌方商车，袭扰其经过的路段。', fallback, cart, cart.ownerId),
      site: cart, fieldKind: 'raid_economy' };
    const choke = origin && nearest(origin, [...(view.visibleObjectives ?? []), ...view.visibleEnemies].filter(e => {
      const def = frame.enemyDefs.get(e.defId), owner = e.waystationOwnerId ?? e.sacredOwnerId;
      return (def?.isTradeWaystation || def?.tags.includes('sacred_site') || def?.footprint.isGate) &&
        owner !== view.playerId && !view.alliedPlayerIds?.includes(owner ?? -1) && safe(e);
    }));
    if (choke) return { ...operation(frame, 'seize_choke', '控制边境要冲', '已查明前线通道的位置，先占领并掩护后续部队。', fallback,
      choke, choke.waystationOwnerId ?? choke.sacredOwnerId ?? choke.ownerId), site: choke, fieldKind: 'seize_hold' };
    const front = origin && nearest(origin, view.visibleEnemies.filter(e => e.ownerId >= 0 && safe(e) &&
      !frame.enemyDefs.get(e.defId)?.gatherer && frame.enemyDefs.get(e.defId)?.combat?.weapons.length));
    if (front && (view.age === 'imperial' || frame.army.length >= 12))
      return { ...operation(frame, 'imperial_push', '集结主力向前线推进', '前线已确认敌军位置，依托现有军团逐段推进。',
        fallback, front, front.ownerId), site: front, fieldKind: 'seize_hold' };
    return operation(frame, 'fortify_frontier', '稳住本阵，侦察前线', '尚无适合投入主力的外线目标，先保住生产和集结点。',
      '敌军压境时停止外线集结，预备队回援主城。', home);
  }
}
