//! A raid can shut the productive quarter while a distant caravan is still
//! earning gold. Import one lot at a time, at the actual public ask. Do not
//! buy an army on credit or empty the treasury for a single late delivery.
use empire_contracts::generated::{ResourceType, SIM_TPS, SimCommand, SimCommandMarketTradeAction};
use serde::{Deserialize, Serialize};

use super::{CityView, Sites};

const RECHECK: u32 = 18 * SIM_TPS;
const RELIEF: i32 = 200;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub(super) struct Provisions {
    next_bid: Option<u32>,
}

impl CityView {
    // A player with enough plunder but no usable herds needs provisions
    // for the next move, not a second raid for a currency already in hand.
    fn reserves(&self) -> (i32, i32) {
        if let Some((_, cost)) = &self.standard_age {
            return (cost.food.max(RELIEF), cost.gold);
        }
        if let (Some(rules), Some(hud)) = (&self.rules, &self.mechanics)
            && let Some(age) = &hud.age_progress
        {
            if let Some(cost) = rules
                .plunder
                .as_ref()
                .and_then(|p| p.age_costs.iter().find(|c| c.target_age == age.target_age))
            {
                let ready = hud.plunder_balance >= cost.plunder;
                return (
                    if ready {
                        cost.resources.food.max(RELIEF)
                    } else {
                        RELIEF
                    },
                    cost.resources.gold,
                );
            }
            let gold = rules.age_progress.as_ref().and_then(|a| {
                a.transitions
                    .iter()
                    .find(|t| t.target_age == age.target_age)?
                    .gold_cost
            });
            return (RELIEF, gold.unwrap_or(0));
        }
        (RELIEF, 0)
    }
}

impl Provisions {
    pub(super) fn order(&mut self, sites: &Sites) -> Option<SimCommand> {
        let view = sites.view;
        let city = sites.city;
        let (food, gold) = city.reserves();
        let rationing = city.city.resident_counts.sheltered > 0;
        if view.resources.food >= food || (!rationing && food == RELIEF) {
            self.next_bid = None;
            return None;
        }
        // A sole outstanding food bill outside a siege must first wait a
        // full minute. A village under attack can use the exchange sooner.
        let due = *self.next_bid.get_or_insert_with(|| {
            view.tick
                .saturating_add(if rationing { RECHECK } else { 60 * SIM_TPS })
        });
        if view.tick < due {
            return None;
        }
        let quote = city.quotes.food;
        let high = if rationing && view.resources.food < 100 {
            250
        } else {
            165
        };
        if quote > high || view.resources.gold < gold.max(300) + quote {
            return None;
        }
        if !view.own_entities.iter().any(|e| {
            e.is_complete
                && e.hp > 0
                && crate::economy::is_trade_origin(&view.resolved_defs[&e.def_id])
        }) {
            return None;
        }
        self.next_bid = Some(view.tick.saturating_add(RECHECK));
        Some(SimCommand::MarketTrade {
            player_id: view.player_id,
            queued: None,
            action: SimCommandMarketTradeAction::Buy,
            resource: ResourceType::Food,
            amount: 100,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
    use crate::engine::PlayerView;

    #[test]
    fn siege_spending_needs_an_open_market_and_respects_stock_price_and_cadence() {
        let mut engine = opening_with_rival("plunder", false);
        let mut relief = Provisions::default();
        let decide = |relief: &mut Provisions, v: &PlayerView| {
            relief.order(&Sites::observe(v, v.desktop_city.as_ref().unwrap()))
        };
        let siege = |v: &mut PlayerView| {
            v.resources.gold = 3_000;
            v.resources.food = 10;
            v.desktop_city
                .as_mut()
                .unwrap()
                .city
                .resident_counts
                .sheltered = 6;
        };
        let mut view = engine.world().desktop_player_view(0).unwrap();
        siege(&mut view);
        assert!(decide(&mut relief, &view).is_none());
        view.tick += RECHECK;
        assert!(decide(&mut relief, &view).is_none());
        place_for(&mut engine, "market", 0, 14, 9);
        let mut view = engine.world().desktop_player_view(0).unwrap();
        siege(&mut view);
        view.tick += RECHECK;
        view.desktop_city.as_mut().unwrap().quotes.food = 300;
        assert!(decide(&mut relief, &view).is_none());
        view.desktop_city.as_mut().unwrap().quotes.food = 100;
        view.resources.gold = 399;
        assert!(decide(&mut relief, &view).is_none());
        view.resources.gold = 3_000;
        assert!(matches!(
            decide(&mut relief, &view),
            Some(SimCommand::MarketTrade {
                action: SimCommandMarketTradeAction::Buy,
                resource: ResourceType::Food,
                amount: 100,
                ..
            })
        ));
        assert!(decide(&mut relief, &view).is_none());
        view.tick += RECHECK;
        view.resources.food = 3_000;
        assert!(decide(&mut relief, &view).is_none());
        view.resources.food = 10;
        assert!(decide(&mut relief, &view).is_none());
    }
}
