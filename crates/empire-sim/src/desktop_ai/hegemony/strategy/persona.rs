//! The same civilian policy must work for seats that cannot buy a trade
//! cart. Look for a real route in the public plan, not a civilization ID.
use super::{
    Intent, Operation, Personality, PlayerView, Route, hostile, mobilized, race, rival_seat,
};
use crate::desktop_ai::Persona;
use empire_contracts::generated::AgeId;

impl Intent {
    pub(in super::super) fn prioritize(
        &mut self,
        view: &PlayerView,
        persona: Persona,
        policy: Personality,
        minimum: usize,
    ) {
        if self.intercept
            || self.stalled
            || view.tick < policy.mobilize_ticks
            || view.age == AgeId::Dark
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
            || race(view).is_some()
            || super::super::army::threatened_town(view).is_some()
        {
            return;
        }
        match persona {
            Persona::Merchant => {
                // Secure a second province first. The public-lane planner
                // surveys actual endpoints and hires a cart. Only reserve
                // income once a guarded route pays into the real ledger.
                if view.hegemony_progress.as_ref().is_some_and(|p| {
                    p.diplomacy.controlled_regions >= 2 && p.economy.guarded_trade_routes > 0
                }) {
                    self.operation = Some(Operation::Bank);
                    self.route = Some(Route::Economy);
                    self.rival = None;
                } else if self.route.is_none() {
                    self.operation = Some(Operation::Expand);
                    self.route = Some(Route::Diplomacy);
                }
            }
            Persona::Aggressor if mobilized(view, minimum) => {
                // A public hostile seat is not a sighting of its base.
                // The army still needs a known objective to direct the march.
                if let Some(rival) = view
                    .other_players
                    .iter()
                    .filter(|p| hostile(p) && rival_seat(view, p))
                    .min_by_key(|p| (Some(p.player_id) != self.rival, p.power, p.player_id))
                {
                    self.rival = Some(rival.player_id);
                    self.route = Some(Route::Diplomacy);
                    self.operation.get_or_insert(Operation::Expand);
                }
            }
            _ => {}
        }
    }
}
