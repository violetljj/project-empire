//! A personal best is useful for escalation, not for deciding whether the
//! current front is going anywhere. Measure a quiet front separately.
use super::super::{army::threatened_town, road::guardable};
use super::{
    AgeId, Intent, Operation, PlayerView, Route, SIM_TPS, Strategy, hostile, rival_seat, soldier,
};
use empire_contracts::generated::EntityActionState;
use serde::{Deserialize, Serialize};

const STANDSTILL: u32 = 5 * 60 * SIM_TPS;
const CONTACT: u32 = 90 * SIM_TPS;

impl Intent {
    // A merchant convoy may start producing before the main body has
    // decided the border war. Keep the campaign and its full reserve,
    // but do not buy a second army at the expense of a working treasury.
    pub(in super::super) fn protect_surplus(self, view: &PlayerView) -> bool {
        view.age == AgeId::Imperial
            && view.overlord_id.is_none()
            && view.treaty_remaining_ticks <= 0
            && !self.stalled
            && !matches!(
                self.operation,
                Some(Operation::Breach | Operation::Breakout)
            )
            && view
                .hegemony_progress
                .as_ref()
                .is_some_and(|p| p.economy.guarded_trade_routes > 0)
            && !super::race(view).is_some_and(|(left, leader, _)| {
                leader != view.player_id && left <= (3 * 60 * SIM_TPS) as i32
            })
            && threatened_town(view).is_none()
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Progress {
    position: Option<(AgeId, i32, usize)>,
    changed: u32,
    fighting: u32,
    strength: usize,
    // Only wealth on a *guarded* route advances an economic finish.
    savings: Option<(i32, u32)>,
    last_crossing: u32,
}

impl Strategy {
    pub(in super::super) fn reassess(
        &mut self,
        view: &PlayerView,
        intent: &mut Intent,
        review: bool,
    ) {
        let Some(ledger) = view.hegemony_progress.as_ref() else {
            return;
        };
        let progress = &mut self.progress;
        if !matches!(view.age, AgeId::Castle | AgeId::Imperial)
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
            || intent.intercept
            // Negotiated peace is not evidence that an attack failed.
            // Other fronts can still be open in a multi-seat match, and
            // a rival under truce can still have a winning clock.
            || !view.hegemony_countdowns.is_empty()
            || threatened_town(view).is_some()
        {
            // Restart the observation window even on a non-diplomacy beat.
            *progress = Progress::default();
            return;
        }
        let regions = view.regions.as_deref().unwrap_or_default();
        let secured = ledger.economy.guarded_trade_routes > 0
            && regions
                .iter()
                .filter(|r| guardable(view, r))
                .nth(1)
                .is_some();
        if !view.other_players.iter().any(|p| rival_seat(view, p)) {
            // Use a negotiated ceasefire to fund a real working road.
            // Do not retire the field army on the promise of a market,
            // in a starting treaty, or with another front still open.
            if secured
                && intent.operation.is_none()
                && view
                    .other_players
                    .iter()
                    .any(|p| p.has_truce && !p.defeated && !view.mutually_allied(p.player_id))
            {
                intent.route = Some(Route::Economy);
                intent.operation = Some(Operation::Bank);
                intent.rival = None;
            }
            *progress = Progress::default();
            return;
        }
        let control = ledger
            .diplomacy
            .controlled_region_milli
            .unwrap_or(ledger.diplomacy.controlled_regions * 1000);
        let position = (view.age, control, regions.len());
        if progress.position != Some(position) {
            progress.position = Some(position);
            progress.changed = view.tick;
            progress.savings = None;
        }
        if review {
            let mut strength = 0;
            for unit in view.own_entities.iter().filter(|e| soldier(view, e)) {
                strength += 1;
                if unit.action == EntityActionState::Attacking {
                    progress.fighting = view.tick;
                }
            }
            if strength < progress.strength {
                progress.fighting = view.tick;
            }
            progress.strength = strength;
        }
        if secured {
            progress.last_crossing = view.tick;
            if progress
                .savings
                .is_none_or(|(best, _)| ledger.economy.wealth > best)
            {
                progress.savings = Some((ledger.economy.wealth, view.tick));
            }
        } else if view.tick.saturating_sub(progress.last_crossing) >= 10 * SIM_TPS {
            // Do not reverse the army for a cart pausing at the apron.
            progress.savings = None;
        }
        if view.tick.saturating_sub(progress.changed) < STANDSTILL
            || view.tick.saturating_sub(progress.fighting) < CONTACT
        {
            return;
        }
        if progress
            .savings
            .is_some_and(|(_, at)| view.tick.saturating_sub(at) < CONTACT)
        {
            // Time since the last annexation must not abort a growing treasury.
            intent.route = Some(Route::Economy);
            intent.operation = Some(Operation::Bank);
            intent.rival = None;
        } else {
            // Change the field assignment, not the personality or the long
            // stalemate timer used by negotiation and construction.
            intent.route = Some(Route::Diplomacy);
            intent.operation = Some(Operation::Breakout);
            // Bank suppressed the campaign assignment. Resume against an
            // existing enemy only; a quiet front is not a new declaration.
            if intent.rival.is_none() {
                intent.rival = view
                    .other_players
                    .iter()
                    .filter(|p| rival_seat(view, p) && hostile(p))
                    .max_by_key(|p| (p.power, std::cmp::Reverse(p.player_id)))
                    .map(|p| p.player_id);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::*;

    fn level() -> PlayerView {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        view.treaty_remaining_ticks = 0;
        view.age = AgeId::Castle;
        view.visible_enemies.clear();
        use empire_contracts::generated::DiplomaticStance::Enemy;
        view.other_players.push(crate::engine::PublicSeat {
            player_id: 1,
            civ_id: view.civ_id.clone(),
            team: 1,
            defeated: false,
            age: view.age,
            score: 0,
            war_weariness: 0,
            overlord_id: None,
            our_stance: Enemy,
            their_stance: Enemy,
            has_truce: false,
            power: 100,
        });
        view.tick = 16_000;
        view
    }

    fn plan(planner: &mut Strategy, view: &PlayerView) -> Intent {
        let mut intent = Intent {
            route: Some(Route::Economy),
            rival: Some(1),
            ..Intent::default()
        };
        planner.reassess(view, &mut intent, true);
        intent
    }

    #[test]
    fn a_second_army_can_wait_but_do_not_cancel_a_committed_breach() {
        let mut view = level();
        let plan = Intent::default();
        view.age = AgeId::Imperial;
        assert!(!plan.protect_surplus(&view));
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        assert!(plan.protect_surplus(&view));
        let assault = Intent {
            operation: Some(Operation::Breach),
            ..plan
        };
        assert!(!assault.protect_surplus(&view));
        view.overlord_id = Some(1);
        assert!(!plan.protect_surplus(&view));
    }

    #[test]
    fn peace_is_not_a_stall_but_does_not_freeze_a_second_front() {
        let mut view = level();
        let mut planner = Strategy::default();
        plan(&mut planner, &view);
        view.tick += STANDSTILL;
        view.other_players[0].has_truce = true;
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.tick += STANDSTILL;
        assert_eq!(plan(&mut planner, &view).operation, None);
        let mut other = view.other_players[0].clone();
        other.player_id = 2;
        other.team = 2;
        other.has_truce = false;
        view.other_players.push(other);
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.tick += STANDSTILL;
        let mut intent = Intent::default();
        planner.reassess(&view, &mut intent, true);
        assert_eq!(intent.operation, Some(Operation::Breakout));
        assert_eq!(intent.rival, Some(2));
    }

    #[test]
    fn a_real_crossing_can_bank_during_peace_but_does_not_close_a_second_front() {
        let mut view = level();
        view.other_players[0].has_truce = true;
        for region in view.regions.iter_mut().flatten() {
            region.controller_player_id = Some(0);
            region.occupied_value_permille = None;
        }
        let mut planner = Strategy::default();
        let decision = |planner: &mut Strategy, view: &PlayerView| {
            let mut intent = Intent {
                route: Some(Route::Diplomacy),
                ..Intent::default()
            };
            planner.reassess(view, &mut intent, true);
            intent
        };
        assert_eq!(decision(&mut planner, &view).operation, None);
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        view.treaty_remaining_ticks = 60;
        assert_eq!(decision(&mut planner, &view).operation, None);
        view.treaty_remaining_ticks = 0;
        let loan = decision(&mut planner, &view);
        assert_eq!(loan.operation, Some(Operation::Bank));
        assert!(loan.rival.is_none() && loan.is_stockpiling());
        let mut other = view.other_players[0].clone();
        other.player_id = 2;
        other.team = 2;
        other.has_truce = false;
        view.other_players.push(other);
        assert_eq!(decision(&mut planner, &view).operation, None);
    }

    #[test]
    fn stock_without_a_road_does_not_keep_a_stalled_plan_alive() {
        let mut view = level();
        let mut planner = Strategy::default();
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.tick += STANDSTILL - 1;
        view.hegemony_progress.as_mut().unwrap().economy.wealth += 100_000;
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.tick += 1;
        let pivot = plan(&mut planner, &view);
        assert_eq!(pivot.operation, Some(Operation::Breakout));
        assert_eq!(pivot.route, Some(Route::Diplomacy));
        assert_eq!(pivot.rival, Some(1));
        assert!(!pivot.stalled, "do not accelerate the submission timer");

        // A call to intercept between reviews pre-empts the mission, then
        // the front needs a new period of observation, not just one beat.
        let mut alarm = Intent {
            intercept: true,
            ..Intent::default()
        };
        planner.reassess(&view, &mut alarm, false);
        assert!(alarm.intercept && alarm.operation.is_none());
        view.tick += 1;
        assert_eq!(plan(&mut planner, &view).operation, None);
    }

    #[test]
    fn a_fighting_front_and_a_change_below_the_historical_best_are_not_a_deadlock() {
        let mut view = level();
        let mut planner = Strategy::default();
        let index = view
            .own_entities
            .iter()
            .position(|e| soldier(&view, e))
            .unwrap();
        plan(&mut planner, &view);
        view.tick += STANDSTILL;
        view.own_entities[index].action = EntityActionState::Attacking;
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.own_entities[index].action = EntityActionState::Idle;
        view.tick += CONTACT - 1;
        assert_eq!(plan(&mut planner, &view).operation, None);
        view.tick += 1;
        assert_eq!(
            plan(&mut planner, &view).operation,
            Some(Operation::Breakout)
        );
        planner.held = Some(3000);
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(1500);
        assert_eq!(plan(&mut planner, &view).operation, None);
        assert_eq!(planner.held, Some(3000));
    }

    #[test]
    fn a_growing_treasury_survives_a_short_cart_delay_but_not_a_long_plateau() {
        let mut view = level();
        for region in view.regions.iter_mut().flatten() {
            region.controller_player_id = Some(0);
            region.occupied_value_permille = None;
        }
        let mut planner = Strategy::default();
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        plan(&mut planner, &view);
        view.tick += STANDSTILL;
        view.hegemony_progress.as_mut().unwrap().economy.wealth += 500;
        let bank = plan(&mut planner, &view);
        assert_eq!(bank.operation, Some(Operation::Bank));
        assert!(bank.rival.is_none());
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 0;
        view.tick += SIM_TPS;
        assert_eq!(plan(&mut planner, &view).operation, Some(Operation::Bank));
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        view.tick += CONTACT;
        assert_eq!(
            plan(&mut planner, &view).operation,
            Some(Operation::Breakout)
        );
    }
}
