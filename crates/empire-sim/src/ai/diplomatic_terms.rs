use super::{
    Diplomacy, DiplomacyAgent, OrderBudget, Personality, PublicSeat, STANCE_COOLDOWN, Stance,
    TacticalFrame,
};
use crate::ai::opening_plan::center;
use empire_contracts::generated::{SimCommand, SimCommandProposeTermsKind, TermsKind};

impl DiplomacyAgent {
    pub(super) fn terms(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        dip: &Diplomacy<'_>,
        personality: Personality,
    ) -> bool {
        let view = frame.view;
        let lord = view
            .overlord_id
            .and_then(|id| dip.rivals.iter().copied().find(|r| r.player_id == id));
        if lord.is_some_and(|r| {
            !view.diplomacy_locked
                && dip.own_power * 100 > i64::from(r.power) * 125
                && r.war_weariness >= 60
        }) {
            return budget.issue(
                SimCommand::DeclareIndependence {
                    player_id: view.player_id,
                    queued: None,
                },
                None,
            );
        }
        let ease = match personality {
            Personality::Guardian | Personality::Balancer => 0,
            Personality::Mercantile => 10,
            Personality::Opportunist => 5,
            Personality::Vengeful => -10,
            Personality::Ambitious => -5,
        };
        let hostile =
            |r: &PublicSeat| r.our_stance == Stance::Enemy || r.their_stance == Stance::Enemy;
        let home_intact = frame
            .own
            .items()
            .iter()
            .any(|unit| unit.is_complete && center(frame.definition(unit)));
        let can_recruit = frame.own.items().iter().any(|site| {
            site.is_complete
                && frame
                    .definition(site)
                    .and_then(|d| d.production.as_ref())
                    .is_some_and(|p| !p.trainable_ids.is_empty())
        });
        let willing = |kind, rival: &PublicSeat, bonus: i32| {
            let war_weariness = view.war_weariness;
            let power = i64::from(rival.power);
            if kind == TermsKind::Surrender {
                return !home_intact
                    && frame.army.len() <= 3
                    && 100 * dip.own_power < 35 * power
                    && war_weariness >= if can_recruit { 55 - bonus } else { 34 - bonus };
            }
            if view.diplomacy_locked || view.overlord_id.is_some() || rival.overlord_id.is_some() {
                return false;
            }
            if kind == TermsKind::Vassalage {
                return 100 * dip.own_power < power * i64::from(30 + bonus)
                    && war_weariness >= 65 - bonus;
            }
            (100 * dip.own_power < power * i64::from(65 + bonus) && war_weariness >= 38 - bonus)
                || (war_weariness >= 72 - bonus && dip.attacked_by(rival))
        };
        let offer = view.incoming_offers.iter().find(|offer| {
            offer.to_player_id == view.player_id
                && i64::from(offer.expires_tick) > i64::from(view.tick)
        });
        if let Some(offer) = offer {
            let rival = dip
                .rivals
                .iter()
                .copied()
                .find(|r| r.player_id == offer.from_player_id);
            let bonus = ease
                + if view.human_offerer_ids.contains(&offer.from_player_id) {
                    10
                } else {
                    0
                };
            let accept = rival.is_some_and(|rival| {
                hostile(rival)
                    && (offer.kind == TermsKind::Surrender
                        || (!view.diplomacy_locked
                            && view.overlord_id.is_none()
                            && rival.overlord_id.is_none()))
                    && (offer.subject_id == offer.from_player_id
                        || willing(offer.kind, rival, bonus))
            });
            return budget.issue(
                SimCommand::RespondTerms {
                    player_id: view.player_id,
                    queued: None,
                    offer_id: offer.id,
                    accept,
                },
                None,
            );
        }
        if view.tick < self.next_terms || !dip.war_allowed() {
            return false;
        }
        for (kind, wire_kind) in [
            (TermsKind::Surrender, SimCommandProposeTermsKind::Surrender),
            (TermsKind::Vassalage, SimCommandProposeTermsKind::Vassalage),
            (TermsKind::Peace, SimCommandProposeTermsKind::Peace),
        ] {
            let Some(target) = dip
                .rivals
                .iter()
                .find(|r| hostile(r) && willing(kind, r, ease))
            else {
                continue;
            };
            if !budget.issue(
                SimCommand::ProposeTerms {
                    player_id: view.player_id,
                    queued: None,
                    target_player_id: target.player_id,
                    kind: wire_kind,
                    subject_id: view.player_id,
                },
                None,
            ) {
                return false;
            }
            self.next_terms = view.tick + STANCE_COOLDOWN;
            self.next_stance = self.next_terms;
            return true;
        }
        false
    }
}
