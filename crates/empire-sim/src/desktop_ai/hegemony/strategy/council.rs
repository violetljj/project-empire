//! Match-level plans for the desktop field commander. A deadline beats
//! projected value. In an open game, re-evaluate alternatives from the
//! current position; a decision made in the opening is not a permanent vow.
use super::super::{army::threatened_town, road::guardable, tagged};
use super::{
    Intent, Personality, PlayerView, Route, Strategy, hostile, own_power, race, rival_seat,
};
use empire_contracts::generated::AgeId;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub(in super::super) enum Operation {
    Expand,
    Breakout,
    Secure,
    Interrupt,
    Bank,
    Breach,
}

impl Intent {
    /// Claim flags with the starting force, not the town's first supply of
    /// timber. The economy and local defence still run their normal queues.
    /// A slow age-up must not lock the army out of recruiting indefinitely.
    pub(in super::super) fn can_fund_campaign(
        self,
        view: &PlayerView,
        policy: Personality,
    ) -> bool {
        self.operation.is_none()
            || view.tick >= policy.mobilize_ticks
            || matches!(view.age, AgeId::Castle | AgeId::Imperial)
            || self.intercept
                && race(view).is_some_and(|(left, id, _)| {
                    id != view.player_id && left <= (2 * 60 * super::SIM_TPS) as i32
                })
    }
}

impl Strategy {
    pub(in super::super) fn council(
        &mut self,
        view: &PlayerView,
        policy: Personality,
        deliberate: bool,
    ) -> Intent {
        use Operation::*;
        if deliberate {
            self.observe(view);
        }
        if view.treaty_remaining_ticks > 0 || view.overlord_id.is_some() {
            self.last_interception = None;
            return Intent::default();
        }
        let Some(ledger) = &view.hegemony_progress else {
            return Intent::default();
        };
        let deadline = race(view);
        if let Some((_, owner, route)) = deadline {
            if owner != view.player_id {
                self.last_interception = Some((owner, route, view.tick));
                return Intent {
                    operation: Some(Interrupt),
                    route: Some(route),
                    intercept: true,
                    rival: Some(owner),
                    ..Intent::default()
                };
            }
            self.last_interception = None;
        } else if let Some((id, route, seen)) = self.last_interception
            && view.tick.saturating_sub(seen) < 10 * super::SIM_TPS
            && view
                .other_players
                .iter()
                .any(|p| p.player_id == id && hostile(p) && rival_seat(view, p))
        {
            // Maintain pursuit through a brief tie or a cart changing legs.
            return Intent {
                operation: Some(Interrupt),
                route: Some(route),
                rival: Some(id),
                intercept: true,
                ..Intent::default()
            };
        }

        let regions = view.regions.as_deref().unwrap_or_default();
        let recent = self.recent_occupier(view);
        let priority_rival = view
            .other_players
            .iter()
            .filter(|p| rival_seat(view, p))
            .max_by_key(|p| {
                let disputed = regions.iter().any(|r| {
                    r.owner_player_id == Some(view.player_id)
                        && r.controller_player_id == Some(p.player_id)
                });
                (
                    disputed,
                    hostile(p),
                    recent == Some(p.player_id),
                    p.power,
                    std::cmp::Reverse(p.player_id),
                )
            });
        let rival = priority_rival.map(|p| p.player_id);
        let inactive = deadline.is_none() && self.stalled(view);
        let operation = match deadline {
            Some((_, _, Route::Economy)) => Bank,
            Some((_, _, Route::Diplomacy)) => Secure,
            None => {
                let whole = regions
                    .iter()
                    .filter(|r| guardable(view, r))
                    .take(2)
                    .count();
                let road = whole == 2 && ledger.economy.guarded_trade_routes > 0;
                let safe = view.visible_attackers.is_empty() || threatened_town(view).is_none();
                let can_breach = priority_rival.is_some_and(|p| {
                    hostile(p)
                        && own_power(view) > p.power
                        && view.visible_enemies.iter().any(|e| {
                            e.owner_id == p.player_id
                                && e.hp > 0
                                && tagged(view, &e.def_id, "town_center")
                        })
                }) && view
                    .own_entities
                    .iter()
                    .any(|e| e.hp > 0 && tagged(view, &e.def_id, "siege"));
                if safe && road && !inactive {
                    Bank
                } else if can_breach && safe {
                    Breach
                } else {
                    Expand
                }
            }
        };
        let trading =
            operation == Bank || operation == Expand && policy.route == Route::Economy && !inactive;
        Intent {
            route: Some(if trading {
                Route::Economy
            } else {
                Route::Diplomacy
            }),
            rival: if operation == Bank { None } else { rival },
            operation: Some(operation),
            stalled: inactive,
            ..Intent::default()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Profiles, objective_tests::district_scene};
    use super::*;

    #[test]
    fn taking_an_early_flag_does_not_unlock_a_second_recruitment_queue() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let policy = Profiles::default().for_civilization(&view.civ_id);
        view.age = AgeId::Feudal;
        view.tick = policy.mobilize_ticks - 1;
        let mut order = Intent::default();
        assert!(order.can_fund_campaign(&view, policy));
        order.operation = Some(Operation::Secure);
        assert!(!order.can_fund_campaign(&view, policy));
        view.tick += 1;
        assert!(order.can_fund_campaign(&view, policy));
        view.tick = 0;
        view.age = AgeId::Castle;
        assert!(order.can_fund_campaign(&view, policy));
    }

    #[test]
    fn a_real_road_changes_the_plan_but_a_half_occupation_does_not() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let policy = Profiles::default().for_civilization(&view.civ_id);
        let mut planner = Strategy::default();
        view.treaty_remaining_ticks = 0;
        for r in view.regions.iter_mut().flatten() {
            r.controller_player_id = Some(0);
            r.occupied_value_permille = None;
        }
        let mut plan = |v: &PlayerView| planner.council(v, policy, true).operation;
        assert_eq!(plan(&view), Some(Operation::Expand));
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        view.regions.as_mut().unwrap()[1].occupied_value_permille = Some(500);
        assert_eq!(plan(&view), Some(Operation::Expand));
        view.regions.as_mut().unwrap()[1].occupied_value_permille = None;
        assert_eq!(plan(&view), Some(Operation::Bank));
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 0;
        assert_eq!(plan(&view), Some(Operation::Expand));
        view.treaty_remaining_ticks = 60;
        assert_eq!(plan(&view), None);
    }
}
