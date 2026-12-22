//! The public finish line is not a reason to spend blindly or to stop
//! responding to raids. Limit extra recruits and expansion only on a real
//! guarded income stream. A brief missed crossing should not flip the plan.
use super::{
    Personality, PlayerView,
    army::threatened_town,
    strategy::{Intent, Operation},
};
use crate::rules::HegemonyTargets;
use empire_contracts::generated::{AgeId, EntityActionState, SIM_TPS, SimCommand};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
struct Goal {
    wealth: i32,
    routes: u8,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Treasury {
    goal: Option<Goal>,
    best: Option<(i32, u32)>,
    valid_until: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    timber_until: Option<u32>,
}

impl Treasury {
    pub(super) fn new(targets: Option<HegemonyTargets>) -> Self {
        let goal = targets.and_then(|t| {
            let wealth = t.wealth?;
            let routes = u8::try_from(t.guarded_trade_routes?).ok()?;
            (wealth > 0 && routes > 0).then_some(Goal { wealth, routes })
        });
        Self {
            goal,
            ..Self::default()
        }
    }

    pub(super) fn maintain(&self, mut policy: Personality) -> Personality {
        if let Some(goal) = self.goal {
            policy.caravans = policy.caravans.min(goal.routes);
        }
        policy
    }

    /// A purchase for a training hall is not a windfall for the next
    /// market or farm. Hold it across two muster cycles, never indefinitely.
    /// Only mobilisation can start this reservation; an ordinary purchase
    /// for a lost workshop cannot freeze the city.
    pub(super) fn note_muster(&mut self, tick: u32, order: &SimCommand) {
        if matches!(order, SimCommand::MarketTrade { .. }) {
            self.timber_until
                .get_or_insert(tick.saturating_add(18 * SIM_TPS));
        } else {
            self.timber_until = None;
        }
    }

    pub(super) fn protect_import(
        &mut self,
        view: &PlayerView,
        race: bool,
        orders: &mut Vec<SimCommand>,
    ) {
        let Some(until) = self.timber_until else {
            return;
        };
        if !race
            || view.tick >= until
            || view.population >= view.population_cap
            || view
                .desktop_city
                .as_ref()
                .is_none_or(|c| c.city.wood_rebuild || c.city.resident_counts.sheltered > 0)
        {
            self.timber_until = None;
            return;
        }
        orders.retain(|order| {
            super::super::receipts::quote(view, order).is_none_or(|cost| cost.wood == 0)
        });
    }

    pub(super) fn save_for_finish(&mut self, view: &PlayerView, intent: Intent) -> bool {
        let (Some(goal), Some(p)) = (self.goal, &view.hegemony_progress) else {
            return false;
        };
        if self.valid_until <= view.tick {
            self.best = None;
        }
        let ledger = &p.economy;
        if intent.intercept
            || intent.stalled
            || matches!(
                intent.operation,
                Some(Operation::Breach | Operation::Breakout)
            )
            || !matches!(view.age, AgeId::Castle | AgeId::Imperial)
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
            || i64::from(ledger.wealth) * 4 < i64::from(goal.wealth) * 3
            || p.diplomacy.controlled_regions < 2
            || !view
                .own_entities
                .iter()
                .any(|e| e.hp > 0 && e.action == EntityActionState::Trading)
            || threatened_town(view).is_some()
        {
            self.best = None;
            return false;
        }
        if ledger.guarded_trade_routes >= i32::from(goal.routes) {
            self.valid_until = view.tick.saturating_add(15 * SIM_TPS);
            if self.best.is_none_or(|(peak, _)| ledger.wealth > peak) {
                self.best = Some((ledger.wealth, view.tick));
            }
        }
        // No progress for a minute and a half? Release the treasury so the
        // unconstrained planner can replace the road or attempt a siege.
        self.best.is_some_and(|(_, t)| {
            ledger.held_ticks > 0 || view.tick.saturating_sub(t) < 90 * SIM_TPS
        })
    }
}

#[cfg(test)]
mod tests {
    use super::super::objective_tests::district_scene;
    use super::*;

    #[test]
    fn a_second_lot_does_not_extend_the_clock_or_cancel_labour() {
        let mut v = district_scene().world().desktop_player_view(0).unwrap();
        v.population_cap = 99;
        v.desktop_city.as_mut().unwrap().city.wood_rebuild = false;
        let buy = SimCommand::MarketTrade {
            player_id: 0,
            queued: None,
            action: empire_contracts::generated::SimCommandMarketTradeAction::Buy,
            resource: empire_contracts::generated::ResourceType::Wood,
            amount: 100,
        };
        let order = SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: 1,
            unit_def_id: "trade_cart".into(),
            count: 1,
        };
        let staff = SimCommand::SetWorkerSlots {
            player_id: 0,
            queued: None,
            building_id: 2,
            slots: 3,
        };
        let mut bank = Treasury::default();
        bank.note_muster(0, &buy);
        bank.note_muster(6 * SIM_TPS, &buy);
        let mut orders = vec![order.clone(), staff.clone()];
        v.tick = 12 * SIM_TPS;
        bank.protect_import(&v, true, &mut orders);
        assert_eq!(orders, [staff]);
        v.tick = 18 * SIM_TPS;
        bank.protect_import(&v, true, &mut vec![order.clone()]);
        assert!(bank.timber_until.is_none());
        bank.note_muster(v.tick, &buy);
        bank.protect_import(&v, false, &mut vec![order]);
        assert!(bank.timber_until.is_none());
    }

    #[test]
    fn the_purse_requires_both_gates_and_can_be_interrupted() {
        let mut v = district_scene().world().desktop_player_view(0).unwrap();
        v.age = AgeId::Imperial;
        v.treaty_remaining_ticks = 0;
        v.tick = 12345;
        v.own_entities[0].action = EntityActionState::Trading;
        let p = v.hegemony_progress.as_mut().unwrap();
        p.diplomacy.controlled_regions = 2;
        p.economy.guarded_trade_routes = 1;
        p.economy.wealth = 749;
        let mut bank = Treasury {
            goal: Some(Goal {
                wealth: 1000,
                routes: 1,
            }),
            ..Default::default()
        };
        let save = |purse: &mut Treasury, seat: &PlayerView| {
            purse.save_for_finish(seat, Intent::default())
        };
        assert!(!save(&mut bank, &v));
        v.hegemony_progress.as_mut().unwrap().economy.wealth = 750;
        assert!(save(&mut bank, &v));
        v.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 0;
        assert!(!save(&mut Treasury::default(), &v));
        v.tick += 14 * SIM_TPS;
        assert!(save(&mut bank, &v));
        v.tick += SIM_TPS;
        assert!(!save(&mut bank, &v));
        v.hegemony_progress
            .as_mut()
            .unwrap()
            .economy
            .guarded_trade_routes = 1;
        assert!(save(&mut bank, &v));
        for _ in 0..90 {
            v.tick += SIM_TPS;
            save(&mut bank, &v);
        }
        assert!(!save(&mut bank, &v));
        v.hegemony_progress.as_mut().unwrap().economy.wealth += 1;
        assert!(save(&mut bank, &v));
        assert!(!bank.save_for_finish(
            &v,
            Intent {
                intercept: true,
                ..Default::default()
            }
        ));
    }
}
