#[path = "diplomatic_fronts.rs"]
mod fronts;
#[path = "diplomatic_terms.rs"]
mod terms;

use super::resource_priorities::resource_parts;
use super::{OrderBudget, TacticalFrame, has_tag};
use crate::engine::{PlayerView, PublicSeat};
use crate::math::StateHasher;
use empire_contracts::generated::{
    DiplomaticPersonality as Personality, DiplomaticStance as Stance, ResourceBundle, ResourceType,
    SIM_TPS, SimCommand,
};
use std::cmp::Reverse;
use std::collections::BTreeMap;

const STANCE_COOLDOWN: u32 = 105 * SIM_TPS;
const TRIBUTE_COOLDOWN: u32 = 120 * SIM_TPS;
const STALE_FRONT: u32 = 4 * 60 * SIM_TPS;
const PAIR_TRUCE_COOLDOWN: u32 = 8 * 60 * SIM_TPS;
const PEACE_GIFT: i32 = 180;

#[derive(Clone, Copy)]
struct Weights {
    balance: i64,
    revenge: i64,
    opportunism: i64,
    generosity: i64,
    alliance_gift: i32,
}

fn weights(personality: Personality) -> Weights {
    let (balance, revenge, opportunism, generosity, alliance_gift) = match personality {
        Personality::Ambitious => (55, 75, 85, 15, 300),
        Personality::Guardian => (85, 75, 20, 45, 0),
        Personality::Opportunist => (50, 45, 100, 35, 180),
        Personality::Mercantile => (75, 45, 20, 100, 0),
        Personality::Vengeful => (45, 100, 50, 20, 240),
        Personality::Balancer => (100, 65, 40, 45, 0),
    };
    Weights {
        balance,
        revenge,
        opportunism,
        generosity,
        alliance_gift,
    }
}

fn seeded_personality(view: &PlayerView) -> Personality {
    const SEATS: [Personality; 6] = [
        Personality::Ambitious,
        Personality::Guardian,
        Personality::Opportunist,
        Personality::Mercantile,
        Personality::Vengeful,
        Personality::Balancer,
    ];
    let mut hash = StateHasher::default();
    hash.write_string(&view.civ_id);
    hash.write_int(view.player_id);
    SEATS[hash.digest() as usize % SEATS.len()]
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct DiplomacyAgent {
    next_stance: u32,
    next_tribute: u32,
    next_terms: u32,
    personality: Option<Personality>,
    fronts: BTreeMap<i32, Front>,
    next_truce: BTreeMap<i32, u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Front {
    since: u32,
    margin: i64,
}

struct Diplomacy<'a> {
    view: &'a PlayerView,
    rivals: Vec<&'a PublicSeat>,
    threat: Option<&'a PublicSeat>,
    own_power: i64,
    weights: Weights,
}

impl Diplomacy<'_> {
    fn attacked_by(&self, rival: &PublicSeat) -> bool {
        self.view.visible_attackers.contains(&rival.player_id)
    }

    fn gift(&self, rival: &PublicSeat) -> i32 {
        self.view
            .received_tribute_by_player
            .get(&rival.player_id)
            .copied()
            .unwrap_or(0)
    }

    fn war_allowed(&self) -> bool {
        self.view.treaty_remaining_ticks == 0
    }
}

impl DiplomacyAgent {
    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        preference: Option<Personality>,
        reserve: Option<&ResourceBundle>,
    ) {
        let view = frame.view;
        if view.other_players.is_empty() {
            return;
        }
        let mut rivals: Vec<_> = view
            .other_players
            .iter()
            .filter(|rival| !rival.defeated)
            .collect();
        rivals.sort_by_key(|rival| (Reverse(rival.power), rival.player_id));
        let personality = preference.unwrap_or_else(|| {
            *self
                .personality
                .get_or_insert_with(|| seeded_personality(view))
        });
        let own_power = view
            .power_ratings
            .get(&view.player_id)
            .map_or(0, |rating| i64::from(rating.total));
        let weights = weights(personality);
        let threat = hegemon(view, &rivals, own_power, weights);
        let dip = Diplomacy {
            view,
            rivals,
            threat,
            own_power,
            weights,
        };
        if self.terms(frame, budget, &dip, personality)
            || view.diplomacy_locked
            || dip.rivals.len() < 2
            || view.overlord_id.is_some()
        {
            return;
        }
        self.observe_fronts(&dip);
        if view.tick >= self.next_stance && self.make_stance(frame, budget, &dip) {
            return;
        }
        if weights.generosity >= 80 && view.tick >= self.next_tribute {
            self.tribute(frame, budget, &dip, reserve);
        }
    }

    fn make_stance(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        dip: &Diplomacy<'_>,
    ) -> bool {
        let war = dip.war_allowed();
        let invader = dip.rivals.iter().copied().find(|&r| {
            dip.attacked_by(r)
                && i64::from(r.power) >= dip.own_power + 450
                && i64::from(r.power) * 100 >= dip.own_power * 130
        });
        if let Some(partner) = invader.and_then(|r| coalition_partner(dip, r))
            && self.set_stance(dip, budget, partner, Stance::Ally)
        {
            return true;
        }
        let aggressor = dip.rivals.iter().copied().find(|&r| {
            dip.attacked_by(r)
                && r.our_stance != Stance::Enemy
                && (dip.weights.revenge >= 65 || r.their_stance == Stance::Enemy)
        });
        if war
            && let Some(rival) = aggressor
            && self.set_stance(dip, budget, rival, Stance::Enemy)
        {
            return true;
        }
        for &rival in &dip.rivals {
            if same_as(rival, dip.threat)
                || dip.attacked_by(rival)
                || rival.our_stance == Stance::Ally
            {
                continue;
            }
            let paid = dip.gift(rival);
            let offer = rival.their_stance == Stance::Ally;
            if offer && (rival.our_stance == Stance::Neutral || paid >= dip.weights.alliance_gift) {
                if self.set_stance(dip, budget, rival, Stance::Ally) {
                    return true;
                }
            } else if rival.our_stance == Stance::Enemy
                && (offer || paid >= PEACE_GIFT)
                && self.set_stance(dip, budget, rival, Stance::Neutral)
            {
                return true;
            }
        }
        if war
            && let Some(partner) = self.truce(frame, dip)
            && self.set_stance(dip, budget, partner, Stance::Neutral)
        {
            return true;
        }
        if let Some(threat) = dip.threat {
            if war
                && threat.our_stance != Stance::Enemy
                && self.set_stance(dip, budget, threat, Stance::Enemy)
            {
                return true;
            }
            if let Some(partner) = coalition_partner(dip, threat)
                && self.set_stance(dip, budget, partner, Stance::Ally)
            {
                return true;
            }
        } else if war && dip.weights.opportunism >= 75 {
            let target = dip.rivals.iter().rev().copied().find(|&r| {
                r.team != dip.view.team
                    && r.our_stance != Stance::Enemy
                    && dip.gift(r) < PEACE_GIFT
                    && dip.own_power >= i64::from(r.power) + 850
                    && dip.own_power * 100 >= i64::from(r.power) * (250 - dip.weights.opportunism)
            });
            if let Some(target) = target
                && self.set_stance(dip, budget, target, Stance::Enemy)
            {
                return true;
            }
        }
        false
    }

    fn set_stance(
        &mut self,
        dip: &Diplomacy<'_>,
        budget: &mut OrderBudget<'_>,
        rival: &PublicSeat,
        stance: Stance,
    ) -> bool {
        let view = dip.view;
        if stance == Stance::Neutral
            && (view.tick < self.next_truce.get(&rival.player_id).copied().unwrap_or(0)
                || outmatches(dip.own_power, i64::from(rival.power)))
        {
            return false;
        }
        if !budget.issue(
            SimCommand::SetDiplomacy {
                player_id: view.player_id,
                target_player_id: rival.player_id,
                queued: None,
                stance,
            },
            None,
        ) {
            return false;
        }
        self.next_stance = view.tick + STANCE_COOLDOWN;
        if stance == Stance::Neutral {
            self.next_truce
                .insert(rival.player_id, view.tick + PAIR_TRUCE_COOLDOWN);
        }
        true
    }

    fn tribute(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        dip: &Diplomacy<'_>,
        reserve: Option<&ResourceBundle>,
    ) {
        if budget
            .commands()
            .iter()
            .any(|c| matches!(c, SimCommand::Tribute { .. }))
        {
            return;
        }
        let ally = dip.rivals.iter().rev().copied().find(|r| mutual_ally(r));
        let recipient = ally.or_else(|| {
            dip.rivals.iter().copied().find(|&r| {
                !same_as(r, dip.threat)
                    && i64::from(r.power) > dip.own_power
                    && r.their_stance != Stance::Enemy
                    && !dip.attacked_by(r)
            })
        });
        let Some(recipient) = recipient else { return };
        if ally.is_none()
            && !dip
                .view
                .own_entities
                .iter()
                .any(|e| e.is_complete && frame.definition(e).is_some_and(|d| has_tag(d, "market")))
        {
            return;
        }
        let kept = reserve.map_or([0; 4], resource_parts);
        let Some((index, surplus)) = resource_parts(budget.funds())
            .into_iter()
            .zip(kept)
            .enumerate()
            .map(|(i, (funds, reserve))| (i, funds - reserve))
            .max_by_key(|(i, surplus)| (*surplus, Reverse(*i)))
            .filter(|(_, s)| *s >= 1400)
        else {
            return;
        };
        let amount = (surplus / 10).min(300) as i32;
        let mut cost = [0; 4];
        cost[index] = amount;
        let [food, wood, gold, stone] = cost;
        let resource = [
            ResourceType::Food,
            ResourceType::Wood,
            ResourceType::Gold,
            ResourceType::Stone,
        ][index];
        if budget.issue(
            SimCommand::Tribute {
                player_id: dip.view.player_id,
                target_player_id: recipient.player_id,
                queued: None,
                resource,
                amount,
            },
            Some(&ResourceBundle {
                food,
                wood,
                gold,
                stone,
            }),
        ) {
            self.next_tribute = dip.view.tick + TRIBUTE_COOLDOWN;
            if ally.is_none()
                && recipient.our_stance == Stance::Enemy
                && dip.view.tick >= self.next_stance
            {
                self.set_stance(dip, budget, recipient, Stance::Neutral);
            }
        }
    }
}

fn same_as(rival: &PublicSeat, other: Option<&PublicSeat>) -> bool {
    other.is_some_and(|other| other.player_id == rival.player_id)
}

fn mutual_ally(rival: &PublicSeat) -> bool {
    rival.our_stance == Stance::Ally && rival.their_stance == Stance::Ally
}

fn outmatches(power: i64, other: i64) -> bool {
    power >= other + 650 && power * 100 >= other * 145
}

fn hegemon<'a>(
    view: &PlayerView,
    rivals: &[&'a PublicSeat],
    own_power: i64,
    weights: Weights,
) -> Option<&'a PublicSeat> {
    if let Some(clock) = &view.victory_countdown {
        return rivals
            .iter()
            .copied()
            .find(|r| r.player_id == clock.owner_player_id && !mutual_ally(r));
    }
    let first = *rivals.first()?;
    if mutual_ally(first) {
        return None;
    }
    let power = i64::from(first.power);
    let baseline = own_power.max(rivals.get(1).map_or(0, |r| i64::from(r.power)));
    let lead = 180 - weights.balance * 35 / 100;
    (power >= baseline + 800 && power * 100 >= baseline * lead).then_some(first)
}

fn coalition_partner<'a>(dip: &Diplomacy<'a>, opponent: &PublicSeat) -> Option<&'a PublicSeat> {
    dip.rivals
        .iter()
        .copied()
        .filter(|&r| {
            r.team != opponent.team
                && !same_as(r, dip.threat)
                && r.our_stance != Stance::Ally
                && !dip.attacked_by(r)
        })
        .min_by_key(|r| match r.their_stance {
            Stance::Ally => 0,
            Stance::Neutral => 1,
            Stance::Enemy => 2,
        })
}
