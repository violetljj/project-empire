use empire_contracts::generated::{
    DiplomaticOffer, DiplomaticOfferTribute, DiplomaticStance, ResourceType, SimCommand,
    SimCommandProposeTermsKind, SimEvent, SimEventPlayerDefeatedReason, TermsKind,
};

use crate::engine::World;

use super::diplomacy::{hostile, release_vassal, set_realm_stance, stock_mut, swear_fealty};
use super::regional_terms;
use super::victory::{defeat_player, remove_defeated_assets};
use super::weariness::VASSAL_TAX_PCT;

const OFFER_DURATION_TICKS: i32 = 600;
const PEACE_TRUCE_TICKS: i32 = 9_600;

mod receipt;
use receipt::Decision;
pub use receipt::{TreatyBrief, TreatyReceipt};

fn eligible(world: &World, a: i32, b: i32, kind: TermsKind) -> bool {
    let (Some(a_player), Some(b_player)) = (world.players.get(&a), world.players.get(&b)) else {
        return false;
    };
    world.game_over.is_none()
        && a != b
        && !a_player.defeated
        && !b_player.defeated
        && hostile(a_player, b_player)
        && (kind == TermsKind::Surrender
            || (!world.config.diplomacy_locked.unwrap_or(false)
                && a_player.overlord_id.is_none()
                && b_player.overlord_id.is_none()))
}

fn other_party(offer: &DiplomaticOffer) -> i32 {
    if offer.subject_id == offer.from_player_id {
        offer.to_player_id
    } else {
        offer.from_player_id
    }
}

fn resolve(world: &mut World, offer: DiplomaticOffer, decision: Decision) {
    let subject = offer.subject_id;
    let other = other_party(&offer);
    let accepted = decision == Decision::Accepted;
    TreatyReceipt::record(world, &offer, decision);
    world.terms_offers.remove(&(offer.id as u32));
    world.human_terms_offer_ids.remove(&(offer.id as u32));
    world.events.push(SimEvent::TermsResolved {
        tick: world.tick,
        offer_id: offer.id,
        kind: offer.kind,
        subject_id: subject,
        other_id: other,
        accepted,
    });
    if !accepted {
        return;
    }
    regional_terms::accept(world, &offer, other);
    match offer.kind {
        TermsKind::Peace => {
            if let Some(gold) = offer.tribute.and_then(|gift| gift.gold) {
                world
                    .players
                    .get_mut(&subject)
                    .expect("subject owns a seat")
                    .resources
                    .gold -= gold;
                world
                    .players
                    .get_mut(&other)
                    .expect("recipient owns a seat")
                    .resources
                    .gold += gold;
            }
            set_realm_stance(
                world,
                subject,
                other,
                DiplomaticStance::Neutral,
                true,
                world.tick as i32 + PEACE_TRUCE_TICKS,
            );
        }
        TermsKind::Vassalage => swear_fealty(world, subject, other),
        TermsKind::Surrender => {
            for resource in [
                ResourceType::Food,
                ResourceType::Wood,
                ResourceType::Gold,
                ResourceType::Stone,
            ] {
                let balance = stock_mut(
                    &mut world
                        .players
                        .get_mut(&subject)
                        .expect("subject owns a seat")
                        .resources,
                    resource,
                );
                let amount = std::mem::take(balance);
                *stock_mut(
                    &mut world
                        .players
                        .get_mut(&other)
                        .expect("recipient owns a seat")
                        .resources,
                    resource,
                ) += amount;
            }
            defeat_player(
                world,
                subject,
                SimEventPlayerDefeatedReason::Surrender,
                Some(other),
            );
            remove_defeated_assets(world);
        }
    }
}

impl World {
    pub fn can_resign(&self, player_id: i32) -> bool {
        self.config.ruleset == Some(empire_contracts::generated::RulesetId::DesktopV1)
            && self.game_over.is_none()
            && self.players.get(&player_id).is_some_and(|seat| {
                !seat.defeated
                    && self
                        .players
                        .values()
                        .any(|other| !other.defeated && other.team != seat.team)
            })
    }
}

pub(super) fn command(world: &mut World, command: &SimCommand) -> bool {
    let from = command.player_id();
    match command {
        SimCommand::Resign { .. } => {
            // Only give up the issuing seat. Unlike a negotiated capitulation
            // there is no recipient, no asset transfer and no reply to await.
            // If both last seats resign in one turn, process in command order:
            // the surviving team may not surrender to an empty battlefield.
            if world.can_resign(from) {
                defeat_player(world, from, SimEventPlayerDefeatedReason::Surrender, None);
                remove_defeated_assets(world);
            }
        }
        SimCommand::DeclareIndependence { .. } => {
            if world.config.diplomacy_locked.unwrap_or(false) || world.game_over.is_some() {
                return true;
            }
            if let Some(lord) = world.players[&from]
                .overlord_id
                .filter(|id| world.players[id].war_weariness >= 60)
            {
                let ratings = world.power_ratings();
                if i64::from(ratings[&from].total) * 100 > i64::from(ratings[&lord].total) * 125 {
                    release_vassal(world, from, lord, DiplomaticStance::Enemy);
                }
            }
        }
        SimCommand::RespondTerms {
            offer_id, accept, ..
        } => {
            if world.game_over.is_some() {
                return true;
            }
            let Some(offer) = world
                .terms_offers
                .get(&(*offer_id as u32))
                .filter(|offer| offer.to_player_id == from)
                .cloned()
            else {
                return true;
            };
            let gold = offer
                .tribute
                .as_ref()
                .and_then(|gift| gift.gold)
                .unwrap_or_default();
            let funded = world.players[&offer.subject_id].resources.gold >= gold;
            let decision = if offer.expires_tick <= world.tick as i32 {
                Decision::Expired
            } else if !eligible(world, from, offer.from_player_id, offer.kind)
                || !regional_terms::valid(world, &offer, other_party(&offer))
            {
                Decision::Changed
            } else if !accept {
                Decision::Rejected
            } else if funded {
                Decision::Accepted
            } else {
                Decision::Changed
            };
            resolve(world, offer, decision);
        }
        SimCommand::ProposeTerms {
            target_player_id: to,
            kind,
            subject_id: subject,
            ..
        } => {
            let kind = match kind {
                SimCommandProposeTermsKind::Peace => TermsKind::Peace,
                SimCommandProposeTermsKind::Vassalage => TermsKind::Vassalage,
                SimCommandProposeTermsKind::Surrender => TermsKind::Surrender,
            };
            if (*subject != from && subject != to) || !eligible(world, from, *to, kind) {
                return true;
            }
            let duplicate = world.terms_offers.values().any(|offer| {
                (offer.from_player_id == from && offer.to_player_id == *to)
                    || (offer.from_player_id == *to && offer.to_player_id == from)
            });
            if duplicate {
                return true;
            }
            let legacy = world.territory.is_none();
            let other = if *subject == from { *to } else { from };
            let tribute = (legacy && kind == TermsKind::Peace).then(|| DiplomaticOfferTribute {
                food: None,
                wood: None,
                stone: None,
                gold: Some(receipt::peace_gold(world.players[subject].resources.gold)),
            });
            let offer = DiplomaticOffer {
                id: world.next_terms_offer_id,
                from_player_id: from,
                to_player_id: *to,
                kind,
                subject_id: *subject,
                tribute,
                tribute_rate_pct: (legacy && kind == TermsKind::Vassalage)
                    .then_some(VASSAL_TAX_PCT),
                regional_terms: regional_terms::propose(world, *subject, other, kind),
                expires_tick: world.tick as i32 + OFFER_DURATION_TICKS,
            };
            world.next_terms_offer_id += 1;
            let id = offer.id as u32;
            let player = &world.players[&from];
            if !player.is_ai && !player.autopilot_enabled {
                world.human_terms_offer_ids.insert(id);
            }
            world.terms_offers.insert(id, offer.clone());
            world.events.push(SimEvent::TermsOffered {
                tick: world.tick,
                offer,
            });
        }
        _ => return false,
    }
    true
}

pub(super) fn step(world: &mut World) {
    regional_terms::step(world);
    let expired: Vec<_> = world
        .terms_offers
        .values()
        .filter(|offer| {
            world.tick as i32 >= offer.expires_tick
                || !eligible(world, offer.from_player_id, offer.to_player_id, offer.kind)
                || !regional_terms::valid(world, offer, other_party(offer))
        })
        .cloned()
        .collect();
    for offer in expired {
        let decision = if world.tick as i32 >= offer.expires_tick {
            Decision::Expired
        } else {
            Decision::Changed
        };
        resolve(world, offer, decision);
    }
}
