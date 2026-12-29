//! Eight minutes without an interception is expensive if only the other
//! side can exploit them. No estimate here reads their treasury or routes.
use super::{Controller, DiplomaticOffer, Front, PlayerView, PublicSeat, RETRY, regional_price};
use empire_contracts::generated::{
    AgeId, SIM_TPS, SimCommand, SimCommandProposeTermsKind, TermsKind,
};

impl Controller {
    /// Appraising five wars independently can buy everyone eight safe
    /// minutes. Keep title deals and actual recovery, not scout contacts.
    pub(in crate::desktop_ai) fn keep_fronts_open(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
    ) {
        orders.retain(|order| {
            let SimCommand::ProposeTerms {
                target_player_id,
                kind: SimCommandProposeTermsKind::Peace,
                ..
            } = order
            else {
                return true;
            };
            let Some(p) = view
                .other_players
                .iter()
                .find(|p| p.player_id == *target_player_id)
            else {
                return true;
            };
            let front = Front::observe(view, p);
            if front.occupied > 0
                || front.lost > 0
                || front.needs_refit(view, p) && !view.other_players.iter().any(|r| r.has_truce)
            {
                return true;
            }
            // No courier was dispatched. Keep the allowance for a genuine
            // threat later on this same beat.
            self.retry_at.remove(target_player_id);
            false
        });
    }

    /// Pay to close one secondary front, or take a neighbor's offer to
    /// do the same. This is a normal peace draft, not a unilateral alliance.
    /// Existing counteroffers, resignations and occupation prices stand.
    pub(in crate::desktop_ai) fn secure_flank(
        &mut self,
        view: &PlayerView,
        neighbor: i32,
        orders: &mut Vec<SimCommand>,
    ) {
        if finishing_capture(view, neighbor) {
            return;
        }
        if let Some(offer) = view
            .incoming_offers
            .iter()
            .find(|o| o.from_player_id == neighbor)
        {
            if offer.kind == TermsKind::Peace
                && offer.subject_id == neighbor
                && regional_price(offer).0 == 0
            {
                for order in orders {
                    if let SimCommand::RespondTerms {
                        offer_id, accept, ..
                    } = order
                        && *offer_id == offer.id
                    {
                        *accept = true;
                    }
                }
            }
            return;
        }
        // The normal war appraisal owns any existing negotiation thread.
        // Do not open several new liabilities on successive council beats.
        if self.retry_at.values().any(|&next| next > view.tick)
            || orders
                .iter()
                .any(|o| matches!(o, SimCommand::ProposeTerms { .. }))
        {
            return;
        }
        // Keep a cash reserve per controlled district. Tribute is assessed
        // and paid by the actual rules; the deputy cannot waive it.
        let Some(ledger) = &view.hegemony_progress else {
            return;
        };
        if view.resources.gold < 300 * ledger.diplomacy.controlled_regions.max(1) {
            return;
        }
        orders.push(SimCommand::ProposeTerms {
            player_id: view.player_id,
            queued: None,
            target_player_id: neighbor,
            subject_id: view.player_id,
            kind: SimCommandProposeTermsKind::Peace,
        });
        self.retry_at.insert(neighbor, view.tick + RETRY);
    }
}

// A late control clock is not the same threat as an economic sprint.
// Allow the eight-minute truce plus time to reach the front again.
fn time_to_recover(view: &PlayerView) -> bool {
    view.hegemony_countdowns.iter().all(|c| {
        c.player_id == view.player_id
            || [c.diplomacy, c.economy]
                .into_iter()
                .flatten()
                .all(|t| t > (10 * 60 * SIM_TPS) as i32)
    })
}

/// Preserve an already acceptable response only when the rival pays us
/// and no title changes hands. This cannot force an offer or acceptance.
pub(in crate::desktop_ai) fn recovery_offer(view: &PlayerView, offer: &DiplomaticOffer) -> bool {
    let (land, income) = regional_price(offer);
    offer.kind == TermsKind::Peace
        && offer.subject_id == offer.from_player_id
        && land == 0
        && income > 0
        && view
            .other_players
            .iter()
            .find(|p| p.player_id == offer.from_player_id)
            .is_some_and(|p| Front::observe(view, p).needs_refit(view, p))
}

impl Front {
    // Recovery has a real use when several companies have been mauled.
    // Only our own men count: the view may contain allied and enemy regiments.
    fn needs_refit(&self, view: &PlayerView, rival: &PublicSeat) -> bool {
        !view.conquest
            && view.war_weariness >= 90
            && rival.war_weariness >= 90
            && self.advantage <= 0
            && time_to_recover(view)
            && view
                .regiments
                .iter()
                .filter(|r| {
                    r.members.len() as i32 * 2 <= r.size
                        && r.members.first().is_some_and(|&id| {
                            view.own_entities
                                .binary_search_by_key(&(id as u32), |e| e.id)
                                .is_ok()
                        })
                })
                .nth(1)
                .is_some()
    }

    // A courier may arrive after a counter-capture. If we would concede
    // more titles than we gain, compare the letter with today's visible
    // front. Do not forgo a necessary refit or a payment for our recovery.
    pub(super) fn stale_cession(
        &self,
        view: &PlayerView,
        rival: &PublicSeat,
        offer: &DiplomaticOffer,
    ) -> bool {
        let (count, gold) = regional_price(offer);
        if !view.military_delegated
            || count == 0
            || (offer.subject_id == rival.player_id && gold > 0)
            || self.needs_refit(view, rival)
        {
            return false;
        }
        let named = offer
            .regional_terms
            .as_ref()
            .and_then(|terms| terms.cede_region_ids.as_deref())
            .unwrap_or_default();
        finishing_capture(view, rival.player_id)
            || (self.occupied > 0
                && view.regions.iter().flatten().any(|r| {
                    r.owner_player_id == Some(rival.player_id)
                        && r.controller_player_id == Some(view.player_id)
                        && view.is_visible(r.capture_tile.x, r.capture_tile.y)
                        && !named.contains(&r.id)
                }))
    }

    pub(super) fn needs_open_front(&self, view: &PlayerView, rival: &PublicSeat) -> bool {
        // A fresh battalion can still contest the roads. Do not block a
        // relief deal for a collapsing army. Once weariness impairs both
        // economies, peace would restore the rival's harvest as well.
        view.military_delegated
            && !rival.has_truce
            && !self.needs_refit(view, rival)
            && matches!(rival.age, AgeId::Castle | AgeId::Imperial)
            && (view.war_weariness <= 60 || rival.war_weariness > 60)
            && (self.lost < 2 || self.occupied > 0 || self.advantage >= 0)
            && self.advantage >= -300
            && view
                .hegemony_progress
                .as_ref()
                .is_some_and(|p| p.economy.guarded_trade_routes == 0 && p.economy.held_ticks == 0)
            && !view.hegemony_countdowns.iter().any(|clock| {
                clock.player_id == view.player_id
                    && (clock.diplomacy.is_some() || clock.economy.is_some())
            })
            && view
                .own_entities
                .iter()
                .filter(|e| e.regiment_id.is_some() && e.hp > 0)
                .nth(5)
                .is_some()
    }
}

// Peace recognises both occupations in the same list; the subject
// determines who pays tribute, not who receives every district. A flag
// that cannot be inspected is never credited as a guaranteed gain.
pub(in crate::desktop_ai) fn land_balance(view: &PlayerView, offer: &DiplomaticOffer) -> i32 {
    let count = regional_price(offer).0;
    if offer.kind != TermsKind::Peace {
        return if offer.subject_id == view.player_id {
            -count
        } else {
            count
        };
    }
    let known_gains = offer
        .regional_terms
        .iter()
        .flat_map(|terms| terms.cede_region_ids.iter().flatten())
        .filter(|id| {
            view.regions.iter().flatten().any(|r| {
                r.id == **id
                    && r.owner_player_id == Some(offer.from_player_id)
                    && r.controller_player_id == Some(view.player_id)
                    && view.is_visible(r.capture_tile.x, r.capture_tile.y)
            })
        })
        .count() as i32;
    known_gains * 2 - count
}

// A peace draft fixes the list of occupations now, and a truce can
// interrupt the last seconds of a capture. Reprice on the next diplomatic
// beat instead. A stale flag, a contested point or a different front is
// not a reason to postpone a real settlement.
pub(super) fn finishing_capture(view: &PlayerView, rival: i32) -> bool {
    view.military_delegated
        && view.regions.iter().flatten().any(|r| {
            r.controller_player_id == Some(rival)
                && r.capture.as_ref().is_some_and(|c| {
                    c.player_id == Some(view.player_id)
                        && !c.contested
                        && c.progress_permille >= 500
                })
                && view.is_visible(r.capture_tile.x, r.capture_tile.y)
        })
}
