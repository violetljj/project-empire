use std::collections::BTreeMap;

use empire_contracts::generated::{
    DiplomaticOffer, DiplomaticStance, SIM_TPS, SimCommand, SimCommandProposeTermsKind, TermsKind,
};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, PublicSeat};

mod armistice;
pub(super) mod surrender;

pub(super) const DECISION_TICKS: u32 = 64;
const RETRY: u32 = 40 * SIM_TPS;
const CONTACT_MEMORY: u32 = 120 * SIM_TPS;
const STALEMATE: u32 = 8 * 60 * SIM_TPS;

pub(super) fn decision_beat(tick: u32, seat: i32) -> bool {
    decision_beat_at(tick, seat, DECISION_TICKS)
}

pub(super) fn decision_beat_at(tick: u32, seat: i32, period: u32) -> bool {
    tick % period == ((seat as u32 % 8) * 8 + 3) % period
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Personality {
    pub aggression_permille: u16,
    pub terms_floor: u16,
    #[serde(skip_serializing_if = "Option::is_none")]
    endgame: Option<Endgame>,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct Endgame {
    opens_at_ticks: u32,
    peace_deficit_permille: u16,
    vassal_deficit_permille: u16,
    weariness_discount_permille: u16,
    vassal_without_loss_after_ticks: u32,
    vassal_without_loss_deficit_permille: u16,
    ally_support_permille: u16,
}

impl Endgame {
    fn weak(self, disadvantage: i32, weariness: i32, vassal: bool) -> bool {
        let threshold = if vassal {
            self.vassal_deficit_permille
        } else {
            self.peace_deficit_permille
        };
        let discount = i32::from(self.weariness_discount_permille) * weariness / 100;
        disadvantage >= (i32::from(threshold) - discount).max(1)
    }

    fn would_yield(self, view: &PlayerView, rival: &PublicSeat, front: &Front) -> bool {
        let disadvantage = -front.advantage;
        if front.lost > 0 {
            return self.weak(disadvantage, view.war_weariness, true);
        }
        // In a long, one-sided war, a peer ally can still make independence viable.
        view.tick >= self.vassal_without_loss_after_ticks
            && disadvantage >= i32::from(self.vassal_without_loss_deficit_permille)
            && !view.other_players.iter().any(|ally| {
                !ally.defeated
                    && ally.overlord_id.is_none()
                    && view.mutually_allied(ally.player_id)
                    && i64::from(ally.power) * 1000
                        >= i64::from(rival.power) * i64::from(self.ally_support_permille)
            })
    }
}

impl Default for Personality {
    fn default() -> Self {
        super::profiles::Profiles::bundled().default.diplomacy
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub struct Controller {
    personality: Personality,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    occupied_cession_cost: Option<i32>,
    contacts: BTreeMap<i32, Contact>,
    retry_at: BTreeMap<i32, u32>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Contact {
    last_seen: u32,
    fought_since: Option<u32>,
}

impl Controller {
    pub fn new(mut personality: Personality) -> Self {
        if personality.endgame.is_none() {
            personality.endgame = Personality::default().endgame;
        }
        Self {
            personality,
            ..Self::default()
        }
    }

    pub(super) fn with_occupation_cost(mut self, cost: Option<i32>) -> Self {
        self.occupied_cession_cost = cost;
        self
    }

    pub fn should_decide(&self, tick: u32, seat: i32) -> bool {
        decision_beat(tick, seat)
    }

    pub fn decide(&mut self, view: &PlayerView) -> Vec<SimCommand> {
        self.decide_at(view, false)
    }

    pub(super) fn decide_at(&mut self, view: &PlayerView, review_peace: bool) -> Vec<SimCommand> {
        if view.defeated || view.match_ended || view.diplomacy_locked || view.overlord_id.is_some()
        {
            return Vec::new();
        }
        let endgame = self.personality.endgame.filter(|endgame| {
            view.hegemony_progress.is_some() && view.tick >= endgame.opens_at_ticks
        });
        let mut commands = Vec::new();
        for rival in &view.other_players {
            let id = rival.player_id;
            if !is_warring(view, rival) {
                self.contacts.remove(&id);
                self.retry_at.remove(&id);
                continue;
            }
            let front = Front::observe(view, rival);
            let fought =
                view.visible_attackers.contains(&id) || front.lost > 0 || front.occupied > 0;
            if front.contact || fought {
                let contact = self.contacts.entry(id).or_insert(Contact {
                    last_seen: view.tick,
                    fought_since: None,
                });
                contact.last_seen = view.tick;
                if fought {
                    contact.fought_since.get_or_insert(view.tick);
                }
            }
            let contact = self.contacts.get(&id);
            let recent =
                contact.is_some_and(|contact| view.tick - contact.last_seen <= CONTACT_MEMORY);
            let war_cost = i32::from(self.personality.terms_floor / 2).max(5);
            // An old front can still merit a truce after both armies have gone home.
            let exhausted = view.war_weariness >= war_cost
                && contact
                    .and_then(|contact| contact.fought_since)
                    .is_some_and(|tick| view.tick - tick >= STALEMATE);
            let floor = i32::from(self.personality.terms_floor)
                + i32::from(self.personality.aggression_permille / 100);
            let need_peace = endgame
                .is_some_and(|endgame| endgame.weak(-front.advantage, view.war_weariness, false));
            // When a crown is the only victory condition, the stronger,
            // rested side need not sell eight minutes of peace for a token
            // payment. Real exhaustion, submission and other modes keep
            // their normal negotiations.
            let press = view.conquest
                && view.military_delegated
                && front.advantage >= 0
                && !exhausted
                && !need_peace
                && view
                    .own_entities
                    .iter()
                    .any(|e| e.regiment_id.is_some() && e.hp > 0);
            let keep_options = review_peace && !need_peace && front.needs_open_front(view, rival);
            if let Some(offer) = view
                .incoming_offers
                .iter()
                .find(|offer| offer.from_player_id == id)
            {
                if offer.expires_tick > view.tick as i32 {
                    let balance = armistice::land_balance(view, offer);
                    commands.push(SimCommand::RespondTerms {
                        player_id: view.player_id,
                        queued: None,
                        offer_id: offer.id,
                        accept: !(offer.kind == TermsKind::Peace
                            && (press || keep_options && balance <= 0))
                            && (front.accepts(
                                view.player_id,
                                view.resources.gold,
                                offer,
                                floor,
                                balance,
                                self.cession_discount(view, offer, front.advantage),
                            ) || endgame.is_some_and(|endgame| {
                                front.accepts_endgame(view, rival, offer, endgame)
                            })),
                    });
                    self.retry_at.insert(id, view.tick + RETRY);
                }
                continue;
            }
            let wants_vassalage = endgame.is_some_and(|rule| rule.would_yield(view, rival, &front));
            if (!recent && !exhausted && !wants_vassalage)
                || self.retry_at.get(&id).is_some_and(|&tick| view.tick < tick)
            {
                continue;
            }
            // The rules attach land held by the beneficiary to this proposal. An
            // advantaged occupier asks for title before offering its own concessions.
            let subject = if self.occupied_cession_cost.is_some()
                && front.occupied > 0
                && front.advantage >= 0
            {
                id
            } else if front.lost > 0
                || front.ours >= floor
                || exhausted
                || need_peace
                || wants_vassalage
            {
                view.player_id
            } else if front.occupied > 0 || front.theirs >= floor + 8 {
                id
            } else {
                continue;
            };
            let vassal = if subject == view.player_id {
                wants_vassalage || (front.lost >= 2 && front.ours >= 65 && front.advantage < -300)
            } else {
                (front.occupied >= 2 && front.theirs >= 65 && front.advantage > 300)
                    || (front.occupied > 0
                        && endgame.is_some_and(|endgame| {
                            endgame.weak(front.advantage, rival.war_weariness, true)
                        }))
            };
            let gains_title = subject == id && front.occupied > front.lost;
            if !vassal && (press || keep_options && !gains_title) {
                continue;
            }
            commands.push(SimCommand::ProposeTerms {
                player_id: view.player_id,
                queued: None,
                target_player_id: id,
                kind: if vassal {
                    SimCommandProposeTermsKind::Vassalage
                } else {
                    SimCommandProposeTermsKind::Peace
                },
                subject_id: subject,
            });
            self.retry_at.insert(id, view.tick + RETRY);
        }
        commands
    }

    fn cession_discount(&self, view: &PlayerView, offer: &DiplomaticOffer, advantage: i32) -> i32 {
        let Some(cost) = self.occupied_cession_cost else {
            return 0;
        };
        if offer.subject_id != view.player_id || advantage >= 0 {
            return 0;
        }
        let cessions = offer
            .regional_terms
            .as_ref()
            .and_then(|terms| terms.cede_region_ids.as_deref())
            .unwrap_or_default();
        let occupied = view
            .regions
            .iter()
            .flatten()
            .filter(|region| {
                region.owner_player_id == Some(view.player_id)
                    && region.controller_player_id == Some(offer.from_player_id)
                    && view.is_visible(region.capture_tile.x, region.capture_tile.y)
                    && cessions.contains(&region.id)
            })
            .count() as i32;
        occupied * LAND_PRICE * (1000 - cost) / 1000
    }
}

const LAND_PRICE: i32 = 6;

#[cfg(test)]
mod occupation_tests;

fn is_warring(view: &PlayerView, rival: &PublicSeat) -> bool {
    !rival.defeated
        && rival.overlord_id.is_none()
        && view.treaty_remaining_ticks <= 0
        && !view.mutually_allied(rival.player_id)
        && (rival.our_stance == DiplomaticStance::Enemy
            || rival.their_stance == DiplomaticStance::Enemy)
}

struct Front {
    lost: i32,
    occupied: i32,
    advantage: i32,
    ours: i32,
    theirs: i32,
    contact: bool,
}

impl Front {
    fn observe(view: &PlayerView, rival: &PublicSeat) -> Self {
        let seat = view.player_id;
        let opponent = rival.player_id;
        let mut lost = 0;
        let mut occupied = 0;
        for region in view
            .regions
            .iter()
            .flatten()
            .filter(|region| view.is_visible(region.capture_tile.x, region.capture_tile.y))
        {
            match (region.owner_player_id, region.controller_player_id) {
                (Some(owner), Some(controller)) if owner == seat && controller == opponent => {
                    lost += 1;
                }
                (Some(owner), Some(controller)) if owner == opponent && controller == seat => {
                    occupied += 1;
                }
                _ => {}
            }
        }
        let own_power = i64::from(view.power_ratings.get(&seat).map_or(0, |own| own.total));
        let enemy_power = i64::from(rival.power);
        let advantage =
            ((own_power - enemy_power) * 1000 / (own_power + enemy_power).max(1)) as i32;
        Self {
            lost,
            occupied,
            advantage,
            ours: view.war_weariness + 18 * lost + (-advantage).max(0) / 20,
            theirs: rival.war_weariness + 18 * occupied + advantage.max(0) / 20,
            contact: view
                .visible_enemies
                .iter()
                .any(|actor| actor.owner_id == opponent && actor.regiment_id.is_some()),
        }
    }

    fn accepts_endgame(
        &self,
        view: &PlayerView,
        rival: &PublicSeat,
        offer: &DiplomaticOffer,
        endgame: Endgame,
    ) -> bool {
        if offer.subject_id != view.player_id {
            return offer.kind == TermsKind::Vassalage
                && endgame.weak(self.advantage, rival.war_weariness, true);
        }
        let (_, gold) = regional_price(offer);
        if view.resources.gold < gold {
            return false;
        }
        match offer.kind {
            TermsKind::Peace => endgame.weak(-self.advantage, view.war_weariness, false),
            TermsKind::Vassalage => endgame.would_yield(view, rival, self),
            TermsKind::Surrender => false,
        }
    }

    fn accepts(
        &self,
        player_id: i32,
        available_gold: i32,
        offer: &DiplomaticOffer,
        floor: i32,
        balance: i32,
        cession_discount: i32,
    ) -> bool {
        let (_, gold) = regional_price(offer);
        let cost = (-balance * LAND_PRICE - cession_discount).max(0);
        if offer.subject_id != player_id {
            if cost > 0 {
                return self.ours >= floor + cost;
            }
            return balance > 0 || gold > 0 || self.ours >= floor || self.theirs >= floor;
        }
        if offer.kind == TermsKind::Surrender || available_gold < gold {
            return false;
        }
        let price = cost + gold.div_euclid(15);
        if offer.kind == TermsKind::Vassalage {
            self.lost > 0 && self.advantage < -250 && self.ours >= 55 + price
        } else {
            self.ours >= floor + price
        }
    }
}

fn regional_price(offer: &DiplomaticOffer) -> (i32, i32) {
    offer.regional_terms.as_ref().map_or((0, 0), |terms| {
        (
            terms.cede_region_ids.as_ref().map_or(0, Vec::len) as i32,
            terms
                .tribute_by_region
                .iter()
                .flatten()
                .map(|p| p.gold)
                .sum(),
        )
    })
}

#[cfg(test)]
mod tests {
    use empire_contracts::generated::{
        DiplomaticRegionalTerms, DiplomaticRegionalTermsTributeByRegion,
    };

    use super::*;

    #[test]
    fn a_costly_truce_requires_pressure_and_an_affordable_first_payment() {
        let offer = DiplomaticOffer {
            id: 1,
            from_player_id: 2,
            to_player_id: 1,
            kind: TermsKind::Peace,
            subject_id: 1,
            tribute: None,
            tribute_rate_pct: None,
            regional_terms: Some(DiplomaticRegionalTerms {
                cede_region_ids: Some(vec!["flank".into()]),
                tribute_by_region: Some(vec![DiplomaticRegionalTermsTributeByRegion {
                    region_id: "home".into(),
                    gold: 30,
                    interval_ticks: 400,
                }]),
            }),
            expires_tick: 600,
        };
        let mut front = Front {
            lost: 1,
            occupied: 0,
            advantage: -120,
            ours: 22,
            theirs: 5,
            contact: true,
        };
        assert!(!front.accepts(1, 100, &offer, 19, -1, 0));
        front.ours = 40;
        assert!(!front.accepts(1, 29, &offer, 19, -1, 0));
        assert!(front.accepts(1, 30, &offer, 19, -1, 0));
    }
}
