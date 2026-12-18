//! Eight minutes without an interception is expensive if only the other
//! side can exploit them. No estimate here reads their treasury or routes.
use super::{DiplomaticOffer, Front, PlayerView, PublicSeat, regional_price};
use empire_contracts::generated::{AgeId, TermsKind};

impl Front {
    pub(super) fn needs_open_front(&self, view: &PlayerView, rival: &PublicSeat) -> bool {
        // A fresh battalion can still contest the roads. Do not block a
        // relief deal for a collapsing army. Once weariness impairs both
        // economies, peace would restore the rival's harvest as well.
        view.military_delegated
            && !rival.has_truce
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
pub(super) fn land_balance(view: &PlayerView, offer: &DiplomaticOffer) -> i32 {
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
