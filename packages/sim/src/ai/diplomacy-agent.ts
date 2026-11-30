import {
  SIM_TPS, type DiplomaticPersonality, type DiplomaticStance, type PlayerId, type PlayerView,
  type ResourceBundle, type RivalDiplomacyView, type DiplomaticOffer, type CampaignDirective, type TermsKind,
} from '@empire/contracts';
import { ENDGAME_RULES as rules } from '../endgame-rules.js';
import { StateHasher } from '@empire/math';
import { resourceKeys, type AIFrame } from './ai-context.js';

/** In-process perception shared by the simulation's view builder and its AI. */
export const diplomacyObservations = Symbol('diplomacy observations');
export interface DiplomacyObservation {
  readonly [diplomacyObservations]?: Readonly<{
    ownPower: number;
    warWeariness?: number;
    overlordId?: PlayerId;
    incomingOffers?: readonly DiplomaticOffer[];
    humanOffererIds?: ReadonlySet<PlayerId>;
    overlordCampaign?: CampaignDirective;
    visibleAttackers: readonly PlayerId[];
    receivedTributeByPlayer?: ReadonlyMap<PlayerId, number>;
  }>;
}

// Gift required to accept an alliance offer directly from an enemy. A truce
// already in place can be upgraded on the strength of the offer alone.
const personalities = {
  ambitious:   { balance: 55, revenge: 75, opportunism: 85, generosity: 15, allianceGift: 300 },
  guardian:    { balance: 85, revenge: 75, opportunism: 20, generosity: 45, allianceGift: 0 },
  opportunist: { balance: 50, revenge: 45, opportunism: 100, generosity: 35, allianceGift: 180 },
  mercantile:  { balance: 75, revenge: 45, opportunism: 20, generosity: 100, allianceGift: 0 },
  vengeful:    { balance: 45, revenge: 100, opportunism: 50, generosity: 20, allianceGift: 240 },
  balancer:    { balance: 100, revenge: 65, opportunism: 40, generosity: 45, allianceGift: 0 },
} satisfies Record<DiplomaticPersonality, Record<string, number>>;
type Weights = typeof personalities[DiplomaticPersonality];
const personalityIds = Object.keys(personalities) as DiplomaticPersonality[];
const STANCE_COOLDOWN = 105 * SIM_TPS;
const TRIBUTE_COOLDOWN = 120 * SIM_TPS;
const PEACE_GIFT = 180;
const STALE_FRONT = 4 * 60 * SIM_TPS;
const PAIR_TRUCE_COOLDOWN = 8 * 60 * SIM_TPS;

function outmatches(power: number, opponent: number): boolean {
  return power >= opponent + 650 && 100 * power >= 145 * opponent;
}

type KnownRival = RivalDiplomacyView & { power: number };

type DiplomacyFrame = Pick<AIFrame, 'defs' | 'budget'> & Partial<Pick<AIFrame, 'army'>> &
  { view: PlayerView & DiplomacyObservation };

function personalityOf(view: PlayerView): DiplomaticPersonality {
  const hash = new StateHasher();
  hash.writeString(view.civId);
  hash.writeInt(view.playerId);
  return personalityIds[hash.digest() % personalityIds.length]!;
}

function mutualAlly(rival: KnownRival): boolean {
  return rival.ourStance === 'ally' && rival.theirStance === 'ally';
}

function hegemon(view: PlayerView, rivals: readonly KnownRival[], ownPower: number, weights: Weights):
  KnownRival | undefined {
  if (view.victoryCountdown) {
    return rivals.find(rival => rival.playerId === view.victoryCountdown!.ownerPlayerId && !mutualAlly(rival));
  }
  const [first, second] = rivals;
  if (!first || mutualAlly(first)) return;
  const baseline = Math.max(ownPower, second?.power ?? 0);
  const leadPct = 180 - Math.floor(weights.balance * 35 / 100);
  if (first.power >= baseline + 800 && first.power * 100 >= baseline * leadPct) return first;
}

function coalitionPartner(rivals: readonly KnownRival[], opponent: KnownRival,
  attackers: readonly PlayerId[], threat: KnownRival | undefined): KnownRival | undefined {
  // Third-party stances aren't in PlayerView. Use public teams, powers and the
  // candidate's own stance toward us; rivals arrive in descending power order.
  const partners = rivals.filter(r => r.team !== opponent.team && r !== threat &&
    r.ourStance !== 'ally' && !attackers.includes(r.playerId));
  return partners.find(r => r.theirStance === 'ally') ?? partners.find(r => r.theirStance === 'neutral') ?? partners[0];
}

export class DiplomacyAgent {
  private nextStance = 0;
  private nextTribute = 0;
  private nextTerms = 0;
  private personality?: DiplomaticPersonality;
  private readonly fronts = new Map<PlayerId, { since: number; margin: number }>();
  private readonly nextTruce = new Map<PlayerId, number>();

  private observeFronts(view: PlayerView, rivals: readonly KnownRival[], ownPower: number): void {
    for (const rival of rivals) {
      if (rival.ourStance !== 'enemy') { this.fronts.delete(rival.playerId); continue; }
      // Use the public power share: simultaneous economic growth is not a breakthrough.
      const margin = Math.trunc(100 * (ownPower - rival.power) / Math.max(1000, ownPower + rival.power));
      const front = this.fronts.get(rival.playerId);
      if (!front || Math.abs(margin - front.margin) >= 20) {
        this.fronts.set(rival.playerId, { since: view.tick, margin });
      }
    }
  }

  private truce(frame: DiplomacyFrame, rivals: readonly KnownRival[], attackers: readonly PlayerId[],
    threat: KnownRival | undefined, weights: Weights, gifts: ReadonlyMap<PlayerId, number> | undefined,
    ownPower: number): KnownRival | undefined {
    const { view, army } = frame, { food, wood, gold } = view.resources;
    // A developed economy can replace a single depleted stockpile after a purchase.
    const strained = (food <= 60 && (view.population <= 8 || wood < 120)) || (wood < 65 && gold < 65 && food < 180);
    const wounded = army?.filter(unit => unit.hp * 2 <= unit.maxHp).length ?? 0;
    const regroup = wounded >= 2 && wounded * 4 >= (army?.length ?? 0);
    // The grudge ledger spans three minutes. Require current combat contacts
    // on two fronts before counting it as simultaneous pressure.
    const multipleAttacks = attackers.length >= 2 && attackers.filter(id =>
      view.visibleEnemies.some(e => e.ownerId === id && e.action === 'attacking')).length >= 2;
    const pacified = rivals.some(r => r.ourStance === 'neutral' && r.theirStance !== 'ally');
    let best: KnownRival | undefined, bestValue = 0;
    for (const rival of rivals) {
      if (rival === threat || rival.ourStance !== 'enemy' || attackers.includes(rival.playerId) ||
          outmatches(ownPower, rival.power) || view.tick < (this.nextTruce.get(rival.playerId) ?? 0)) continue;
      const offer = rival.theirStance === 'neutral';
      if (!offer && rival.theirStance !== 'enemy') continue;
      const age = view.tick - this.fronts.get(rival.playerId)!.since;
      const stalled = age >= STALE_FRONT;
      const aid = gifts?.get(rival.playerId) ?? 0;
      const commonThreat = threat && threat.team !== rival.team &&
        (view.victoryCountdown?.ownerPlayerId === threat.playerId || outmatches(threat.power, rival.power));
      const losing = outmatches(rival.power, ownPower);
      if (!commonThreat && !multipleAttacks && !(regroup && attackers.length) && !strained && !losing && aid < PEACE_GIFT) continue;
      // One quiet front already buys breathing room. A further concession needs a new military crisis.
      if (pacified && !(multipleAttacks && regroup) && aid < PEACE_GIFT) continue;
      if (!offer && (!rivals.some(r => r !== rival && r.ourStance === 'enemy') ||
          age < 90 * SIM_TPS || (!stalled && !multipleAttacks && !commonThreat && aid < PEACE_GIFT))) continue;
      const value = Math.floor(weights.balance / 6) + Math.floor(weights.generosity / 8) - Math.floor(weights.opportunism / 8) +
        (offer ? 12 : 0) + (stalled ? 8 : 0) + (commonThreat ? 16 : 0) + (multipleAttacks ? 18 : 0) +
        (strained ? 15 : 0) + (regroup ? 12 : 0) + (losing ? 10 : 0) + Math.min(18, Math.floor(aid / 10));
      if (value >= 32 && value > bestValue) { best = rival; bestValue = value; }
    }
    return best;
  }

  private terms(frame: DiplomacyFrame, rivals: readonly KnownRival[], personality: DiplomaticPersonality): boolean {
    const { view, budget } = frame;
    const facts = view[diplomacyObservations];
    if (!facts || facts.warWeariness === undefined) return false;
    const { ownPower, warWeariness, overlordId } = facts;
    const lord = overlordId === undefined ? undefined : rivals.find(r => r.playerId === overlordId);
    if (lord && !view.diplomacyLocked && ownPower * 100 > rules.independencePowerPct * lord.power &&
        (lord.warWeariness ?? 0) >= rules.independenceWeariness) {
      return budget.issue({ type: 'declare_independence', playerId: view.playerId });
    }
    const ease = rules.personalityEasePct[personality];
    const hostile = (r: KnownRival) => r.ourStance === 'enemy' || r.theirStance === 'enemy';
    let noCenters: boolean | undefined, noProduction: boolean | undefined;
    const willing = (kind: TermsKind, rival: KnownRival, bonus: number): boolean => {
      if (kind === 'surrender') return warWeariness >= rules.surrenderWeariness - bonus &&
        (noProduction ??= !view.ownEntities.some(e => (e.constructionProgress ?? 1) >= 1 &&
          frame.defs.get(e.defId)?.production?.trainableIds.length));
      if (view.diplomacyLocked || overlordId !== undefined || rival.overlordId !== undefined) return false;
      if (kind === 'vassalage') return ownPower < rival.power &&
        ((ownPower * 100 < rival.power * (rules.vassalPowerPct + bonus) && warWeariness >= rules.vassalWeariness - bonus) ||
         (noCenters ??= !view.ownEntities.some(e => frame.defs.get(e.defId)?.tags.includes('town_center'))));
      return ownPower * 100 < rival.power * (rules.peacePowerPct + bonus) && warWeariness >= rules.peaceWeariness - bonus;
    };

    // The authoritative inbox is ordered by offer id; handle one before proposing anything ourselves.
    const offer = facts.incomingOffers?.find(o => o.toPlayerId === view.playerId && o.expiresTick > view.tick);
    if (offer) {
      const rival = rivals.find(r => r.playerId === offer.fromPlayerId);
      const bonus = ease + (facts.humanOffererIds?.has(offer.fromPlayerId) ? rules.playerOfferBonusPct : 0);
      const accept = !!rival && hostile(rival) && (offer.kind === 'surrender' ||
        (!view.diplomacyLocked && overlordId === undefined && rival.overlordId === undefined)) &&
        (offer.subjectId === offer.fromPlayerId || willing(offer.kind, rival, bonus));
      return budget.issue({ type: 'respond_terms', playerId: view.playerId, offerId: offer.id, accept });
    }
    if (view.tick < this.nextTerms || view.treatyRemainingTicks) return false;
    for (const kind of ['surrender', 'vassalage', 'peace'] as const) {
      const target = rivals.find(r => hostile(r) && willing(kind, r, ease));
      if (!target) continue;
      if (!budget.issue({ type: 'propose_terms', playerId: view.playerId, targetPlayerId: target.playerId,
        kind, subjectId: view.playerId })) return false;
      this.nextTerms = view.tick + STANCE_COOLDOWN;
      this.nextStance = this.nextTerms;
      return true;
    }
    return false;
  }

  run(frame: DiplomacyFrame, preference?: DiplomaticPersonality, reserve?: ResourceBundle): void {
    const { view } = frame;
    if (!view.otherPlayers?.length) return;
    const rivals = view.otherPlayers.filter((r): r is KnownRival => !r.defeated && r.power !== undefined)
      .sort((a, b) => b.power - a.power || a.playerId - b.playerId);
    const personality = preference ?? (this.personality ??= personalityOf(view));
    if (this.terms(frame, rivals, personality) || view.diplomacyLocked || rivals.length < 2 ||
        view[diplomacyObservations]?.overlordId !== undefined) return;
    const weights = personalities[personality];
    const observation = view[diplomacyObservations];
    const ownPower = observation?.ownPower ?? 0;
    const attackers = observation?.visibleAttackers ?? [];
    const gifts = observation?.receivedTributeByPlayer;
    const threat = hegemon(view, rivals, ownPower, weights);
    const warAllowed = !view.treatyRemainingTicks;
    this.observeFronts(view, rivals, ownPower);

    if (view.tick >= this.nextStance) {
      const invader = rivals.find(r => attackers.includes(r.playerId) &&
        r.power >= ownPower + 450 && r.power * 100 >= ownPower * 130);
      if (invader) {
        const partner = coalitionPartner(rivals, invader, attackers, threat);
        if (partner && this.setStance(frame, partner, 'ally')) return;
      }
      const aggressor = rivals.find(rival => attackers.includes(rival.playerId) && rival.ourStance !== 'enemy' &&
        (weights.revenge >= 65 || rival.theirStance === 'enemy'));
      if (warAllowed && aggressor && this.setStance(frame, aggressor, 'enemy')) return;
      for (const rival of rivals) {
        if (rival === threat || attackers.includes(rival.playerId) || rival.ourStance === 'ally') continue;
        const paid = gifts?.get(rival.playerId) ?? 0;
        const offer = rival.theirStance === 'ally';
        if (offer && (rival.ourStance === 'neutral' || paid >= weights.allianceGift)) {
          if (this.setStance(frame, rival, 'ally')) return;
        } else if (rival.ourStance === 'enemy' && (offer || paid >= PEACE_GIFT)) {
          if (this.setStance(frame, rival, 'neutral')) return;
        }
      }
      if (warAllowed) {
        const partner = this.truce(frame, rivals, attackers, threat, weights, gifts, ownPower);
        if (partner && this.setStance(frame, partner, 'neutral')) return;
      }
      if (threat) {
        if (warAllowed && threat.ourStance !== 'enemy' && this.setStance(frame, threat, 'enemy')) return;
        const partner = coalitionPartner(rivals, threat, attackers, threat);
        if (partner && this.setStance(frame, partner, 'ally')) return;
      } else if (warAllowed && weights.opportunism >= 75) {
        const target = rivals.findLast(rival => rival.team !== view.playerTeam && rival.ourStance !== 'enemy' &&
          (gifts?.get(rival.playerId) ?? 0) < PEACE_GIFT &&
          ownPower >= rival.power + 850 && ownPower * 100 >= rival.power * (250 - weights.opportunism));
        if (target && this.setStance(frame, target, 'enemy')) return;
      }
    }
    if (weights.generosity >= 80 && view.tick >= this.nextTribute) this.tribute(frame, rivals, attackers, threat, ownPower, reserve);
  }

  private setStance(frame: DiplomacyFrame, rival: KnownRival, stance: DiplomaticStance): boolean {
    const { view, budget } = frame;
    if (stance === 'neutral' && (view.tick < (this.nextTruce.get(rival.playerId) ?? 0) ||
        outmatches(view[diplomacyObservations]?.ownPower ?? 0, rival.power))) return false;
    if (!budget.issue({ type: 'set_diplomacy', playerId: view.playerId, targetPlayerId: rival.playerId, stance })) return false;
    this.nextStance = view.tick + STANCE_COOLDOWN;
    if (stance === 'neutral') this.nextTruce.set(rival.playerId, view.tick + PAIR_TRUCE_COOLDOWN);
    return true;
  }

  private tribute(frame: DiplomacyFrame, rivals: readonly KnownRival[], attackers: readonly PlayerId[],
    threat: KnownRival | undefined, ownPower: number, reserve: ResourceBundle | undefined): void {
    const { view, budget, defs } = frame;
    if (budget.commands.some(command => command.type === 'tribute')) return;
    const ally = rivals.findLast(mutualAlly);
    const recipient = ally ?? rivals.find(rival => rival !== threat && rival.power > ownPower &&
      rival.theirStance !== 'enemy' && !attackers.includes(rival.playerId));
    if (!recipient || (!ally && !view.ownEntities.some(entity => (entity.constructionProgress ?? 1) >= 1 &&
      defs.get(entity.defId)?.tags.includes('market')))) return;
    let resource = resourceKeys[0] as keyof ResourceBundle, surplus = 0;
    for (const key of resourceKeys) {
      const remaining = budget.funds[key] - (reserve?.[key] ?? 0);
      if (remaining > surplus) { surplus = remaining; resource = key; }
    }
    if (surplus < 1400) return;
    const amount = Math.min(300, Math.floor(surplus / 10));
    const cost: ResourceBundle = { food: 0, wood: 0, gold: 0, stone: 0 };
    cost[resource] = amount;
    if (!budget.issue({ type: 'tribute', playerId: view.playerId, targetPlayerId: recipient.playerId, resource, amount }, cost)) return;
    this.nextTribute = view.tick + TRIBUTE_COOLDOWN;
    if (!ally && recipient.ourStance === 'enemy' && view.tick >= this.nextStance) this.setStance(frame, recipient, 'neutral');
  }
}
