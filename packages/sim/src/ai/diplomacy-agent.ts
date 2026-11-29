import {
  SIM_TPS, type DiplomaticPersonality, type DiplomaticStance, type PlayerId, type PlayerView,
  type ResourceBundle, type RivalDiplomacyView,
} from '@empire/contracts';
import { StateHasher } from '@empire/math';
import { resourceKeys, type AIFrame } from './ai-context.js';

/** In-process perception shared by the simulation's view builder and its AI. */
export const diplomacyObservations = Symbol('diplomacy observations');
export interface DiplomacyObservation {
  readonly [diplomacyObservations]?: Readonly<{ ownScore: number; visibleAttackers: readonly PlayerId[] }>;
}

const personalities = {
  ambitious:   { balance: 55, revenge: 75, opportunism: 85, generosity: 15 },
  guardian:    { balance: 85, revenge: 75, opportunism: 20, generosity: 45 },
  opportunist: { balance: 50, revenge: 45, opportunism: 100, generosity: 35 },
  mercantile:  { balance: 75, revenge: 45, opportunism: 20, generosity: 100 },
  vengeful:    { balance: 45, revenge: 100, opportunism: 50, generosity: 20 },
  balancer:    { balance: 100, revenge: 65, opportunism: 40, generosity: 45 },
} satisfies Record<DiplomaticPersonality, Record<string, number>>;
type Weights = typeof personalities[DiplomaticPersonality];
const personalityIds = Object.keys(personalities) as DiplomaticPersonality[];
const STANCE_COOLDOWN = 105 * SIM_TPS;
const TRIBUTE_COOLDOWN = 120 * SIM_TPS;

type DiplomacyFrame = Pick<AIFrame, 'defs' | 'budget'> & { view: PlayerView & DiplomacyObservation };

function personalityOf(view: PlayerView): DiplomaticPersonality {
  const hash = new StateHasher();
  hash.writeString(view.civId);
  hash.writeInt(view.playerId);
  return personalityIds[hash.digest() % personalityIds.length]!;
}

function mutualAlly(rival: RivalDiplomacyView): boolean {
  return rival.ourStance === 'ally' && rival.theirStance === 'ally';
}

function hegemon(view: PlayerView, rivals: readonly RivalDiplomacyView[], ownScore: number, weights: Weights):
  RivalDiplomacyView | undefined {
  if (view.victoryCountdown) {
    return rivals.find(rival => rival.playerId === view.victoryCountdown!.ownerPlayerId && !mutualAlly(rival));
  }
  const [first, second] = rivals;
  if (!first || mutualAlly(first)) return;
  const baseline = Math.max(ownScore, second?.score ?? 0);
  const leadPct = 180 - Math.floor(weights.balance * 35 / 100);
  if (first.score >= baseline + 800 && first.score * 100 >= baseline * leadPct) return first;
}

export class DiplomacyAgent {
  private nextStance = 0;
  private nextTribute = 0;
  private personality?: DiplomaticPersonality;

  run(frame: DiplomacyFrame, preference?: DiplomaticPersonality, reserve?: ResourceBundle): void {
    const { view } = frame;
    if (view.diplomacyLocked || !view.otherPlayers || view.otherPlayers.length < 2) return;
    const rivals = view.otherPlayers.filter(rival => !rival.defeated)
      .sort((a, b) => b.score - a.score || a.playerId - b.playerId);
    if (rivals.length < 2) return;
    const weights = personalities[preference ?? (this.personality ??= personalityOf(view))];
    const observation = view[diplomacyObservations];
    const ownScore = observation?.ownScore ?? 0;
    const attackers = observation?.visibleAttackers ?? [];
    const threat = hegemon(view, rivals, ownScore, weights);
    const warAllowed = !view.treatyRemainingTicks;

    if (view.tick >= this.nextStance) {
      const aggressor = rivals.find(rival => attackers.includes(rival.playerId) && rival.ourStance !== 'enemy' &&
        (weights.revenge >= 65 || rival.theirStance === 'enemy'));
      if (warAllowed && aggressor && this.setStance(frame, aggressor, 'enemy')) return;
      if (threat) {
        if (warAllowed && threat.ourStance !== 'enemy' && this.setStance(frame, threat, 'enemy')) return;
        const partners = rivals.filter(rival => rival !== threat && rival.ourStance !== 'ally' &&
          !attackers.includes(rival.playerId));
        const partner = partners.find(rival => rival.theirStance === 'ally') ??
          partners.find(rival => rival.theirStance === 'neutral') ?? partners[0];
        if (partner && this.setStance(frame, partner, 'ally')) return;
      } else if (warAllowed && weights.opportunism >= 75) {
        const target = rivals.findLast(rival => rival.team !== view.playerTeam && rival.ourStance !== 'enemy' &&
          ownScore >= rival.score + 850 && ownScore * 100 >= rival.score * (250 - weights.opportunism));
        if (target && this.setStance(frame, target, 'enemy')) return;
      }
    }
    if (weights.generosity >= 80 && view.tick >= this.nextTribute) this.tribute(frame, rivals, attackers, threat, ownScore, reserve);
  }

  private setStance(frame: DiplomacyFrame, rival: RivalDiplomacyView, stance: DiplomaticStance): boolean {
    const { view, budget } = frame;
    if (!budget.issue({ type: 'set_diplomacy', playerId: view.playerId, targetPlayerId: rival.playerId, stance })) return false;
    this.nextStance = view.tick + STANCE_COOLDOWN;
    return true;
  }

  private tribute(frame: DiplomacyFrame, rivals: readonly RivalDiplomacyView[], attackers: readonly PlayerId[],
    threat: RivalDiplomacyView | undefined, ownScore: number, reserve: ResourceBundle | undefined): void {
    const { view, budget, defs } = frame;
    if (budget.commands.some(command => command.type === 'tribute')) return;
    const ally = rivals.findLast(mutualAlly);
    const recipient = ally ?? rivals.find(rival => rival !== threat && rival.score > ownScore &&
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
