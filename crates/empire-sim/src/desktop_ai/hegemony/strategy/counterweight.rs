//! Break a two-front war without creating a new team. A public finish
//! tells us who to disrupt, not where their convoy or army is. Before a
//! finish is announced, rely on witnessed occupations and local contact.
use super::super::army::threatened_town;
use super::{
    DiplomaticStance, Intent, Operation, Personality, PlayerView, PublicSeat, Route, fastest,
    hostile, rival_seat,
};
use empire_contracts::generated::TermsKind;

fn independent(view: &PlayerView, p: &PublicSeat) -> bool {
    !p.defeated
        && p.overlord_id.is_none()
        && p.team != view.team
        && p.our_stance != DiplomaticStance::Ally
        && p.their_stance != DiplomaticStance::Ally
}
impl Intent {
    pub(in super::super) fn multipolar(view: &PlayerView) -> bool {
        if view.other_players.len() < 2
            || view.diplomacy_locked
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
        {
            return false;
        }
        let mut countries = view.other_players.iter().filter(|p| independent(view, p));
        countries
            .next()
            .is_some_and(|first| countries.any(|p| p.team != first.team))
    }

    /// The field plan runs on military beats too. Only ask the diplomacy
    /// deputy to negotiate on its own beat, and with at most one neighbor.
    pub(in super::super) fn counterweight(
        &mut self,
        view: &PlayerView,
        policy: Personality,
        negotiate: bool,
    ) -> Option<i32> {
        if !Self::multipolar(view) {
            return None;
        }
        let foreign = |p: &PublicSeat| independent(view, p);
        let country = |id| {
            view.other_players
                .iter()
                .find(|p| p.player_id == id && foreign(p))
        };
        let alarms = &view.hegemony_countdowns;
        let danger = if let Some((_, leader, _)) =
            fastest(alarms.iter().map(|c| (c.player_id, c.economy, c.diplomacy)))
        {
            // The army may be racing a different, reachable contender
            // while the earliest finisher is protected by a truce.
            let p = country(leader)?;
            if !self.intercept || self.rival != Some(leader) || !rival_seat(view, p) {
                return None;
            }
            p
        } else {
            if view.tick < policy.mobilize_ticks
                || self.intercept
                || self.stalled
                || self.is_stockpiling()
                || threatened_town(view).is_some()
            {
                return None;
            }
            let occupier = view
                .regions
                .iter()
                .flatten()
                .filter(|r| view.is_visible(r.capture_tile.x, r.capture_tile.y))
                .filter_map(|r| {
                    let owner = country(r.owner_player_id?)?;
                    let invader = country(r.controller_player_id?)?;
                    (owner.team != invader.team
                        && invader.power > owner.power
                        && hostile(invader)
                        && rival_seat(view, invader))
                    .then_some(invader)
                })
                .max_by_key(|p| (p.power, std::cmp::Reverse(p.player_id)));
            let Some(occupier) = occupier else {
                // A campaign against a distant weak seat is no reason to
                // march past a known hostile border. Don't buy a truce
                // unless there is also evidence of a common threat.
                let chosen = self.rival?;
                let foothold = |id| {
                    view.regions
                        .iter()
                        .flatten()
                        .any(|r| r.controller_player_id == Some(id))
                };
                if !foothold(chosen)
                    && !view
                        .visible_enemies
                        .iter()
                        .any(|e| e.owner_id == chosen && e.hp > 0)
                    && let Some(border) = view
                        .other_players
                        .iter()
                        .filter(|p| {
                            foreign(p) && hostile(p) && rival_seat(view, p) && foothold(p.player_id)
                        })
                        .min_by_key(|p| (p.power, p.player_id))
                {
                    self.rival = Some(border.player_id);
                }
                return None;
            };
            // A buffer worth defending is not an emergency. Send the
            // normal campaign column; don't draft the town's workers.
            self.rival = Some(occupier.player_id);
            self.route = Some(Route::Diplomacy);
            self.operation = Some(Operation::Expand);
            occupier
        };
        if !negotiate || view.other_players.iter().any(|p| foreign(p) && p.has_truce) {
            return None;
        }
        view.other_players
            .iter()
            .filter(|p| {
                foreign(p)
                    && p.team != danger.team
                    && hostile(p)
                    && !alarms.iter().any(|c| c.player_id == p.player_id)
            })
            .filter_map(|p| {
                let id = p.player_id;
                let mut buffer = false;
                let mut exposed = view.visible_attackers.contains(&id);
                for flag in view.regions.iter().flatten() {
                    let owner = flag.owner_player_id;
                    let holder = flag.controller_player_id;
                    // Peace automatically transfers titles in both directions.
                    // Never sweeten such an offer behind the normal appraiser.
                    if owner == Some(view.player_id) && holder == Some(id)
                        || owner == Some(id) && holder == Some(view.player_id)
                    {
                        return None;
                    }
                    if view.is_visible(flag.capture_tile.x, flag.capture_tile.y) {
                        buffer |= owner == Some(id) && holder == Some(danger.player_id);
                        exposed |= holder == Some(id);
                    }
                }
                let letter = view.incoming_offers.iter().any(|o| {
                    o.from_player_id == id && o.kind == TermsKind::Peace && o.subject_id == id
                });
                let contact = view
                    .visible_enemies
                    .iter()
                    .any(|e| e.owner_id == id && e.hp > 0 && e.regiment_id.is_some());
                (letter || buffer || exposed || contact)
                    .then_some((!letter, !buffer, !exposed, p.power, id))
            })
            .min()
            .map(|(_, _, _, _, id)| id)
    }
}

#[cfg(test)]
mod tests;
