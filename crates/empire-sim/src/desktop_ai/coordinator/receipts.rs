//! The economy and military deputies both quote against the pre-order stock.
//! Keep their original priority, but never buy the same timber twice in a
//! beat. Count a whole company rather than the cost of a single member.
use crate::{
    economy::{contains, spend},
    engine::PlayerView,
    regiments::regiment_cost,
};
use empire_contracts::generated::{ChainMechanic, ResourceBundle, SimCommand};

// The workshop quotes the same delivered arms as research and recruitment.
// A refit pays its own recipe, not the training price of the upgraded unit.
fn arms_due(view: &PlayerView, rules: &ChainMechanic, order: &SimCommand) -> i32 {
    match order {
        SimCommand::Train {
            unit_def_id, count, ..
        } => rules
            .unit_costs
            .iter()
            .find(|charge| charge.id == *unit_def_id)
            .map_or(0, |charge| {
                let size = view
                    .resolved_defs
                    .get(unit_def_id)
                    .and_then(|unit| unit.regiment.as_ref())
                    .map_or(1, |r| r.size);
                charge.arms.saturating_mul(size).saturating_mul(*count)
            }),
        SimCommand::Research { tech_id, .. } => rules
            .tech_costs
            .iter()
            .find(|charge| charge.id == *tech_id)
            .map_or(0, |charge| charge.arms),
        SimCommand::RefitUnit {
            entity_id,
            building_id,
            to_def_id,
            ..
        } => view
            .desktop_city
            .as_ref()
            .and_then(|city| city.mechanics.as_ref()?.refits.as_ref())
            .and_then(|offers| {
                offers.iter().find(|o| {
                    o.entity_id == *entity_id
                        && o.building_id == *building_id
                        && o.to_def_id == *to_def_id
                })
            })
            .map_or(0, |offer| offer.arms),
        _ => 0,
    }
}

fn quote(view: &PlayerView, order: &SimCommand) -> Option<ResourceBundle> {
    let (id, count) = match order {
        SimCommand::Train {
            unit_def_id, count, ..
        } => (unit_def_id, *count),
        SimCommand::Build {
            building_def_id, ..
        } => (building_def_id, 1),
        _ => return view.desktop_city.as_ref()?.order_cost(order),
    };
    let def = view.resolved_defs.get(id)?;
    if def.footprint.variable_span.is_some() {
        return None;
    }
    let mut bill = regiment_cost(def).or_else(|| def.cost.clone())?;
    for cost in [
        &mut bill.food,
        &mut bill.gold,
        &mut bill.stone,
        &mut bill.wood,
    ] {
        *cost = cost.saturating_mul(count);
    }
    Some(bill)
}

pub(super) fn reconcile(view: &PlayerView, orders: &mut Vec<SimCommand>) {
    if orders.len() < 2 {
        return;
    }
    let mut stock = view.resources.clone();
    let mut arsenal = view.desktop_city.as_ref().and_then(|city| {
        Some((
            city.rules.as_ref()?.chain.as_ref()?,
            city.mechanics.as_ref()?.chain.as_ref()?.arms,
        ))
    });
    let mut booked = false;
    orders.retain(|order| {
        let Some(bill) = quote(view, order) else {
            return true;
        };
        // Standalone offers were checked by their own deputy. Only defer
        // when the batch spends the same timber, coin or arms twice.
        if booked && !contains(&stock, &bill) {
            return false;
        }
        if let Some((rules, arms)) = &mut arsenal {
            let cost = arms_due(view, rules, order);
            if cost > *arms {
                return false;
            }
            *arms -= cost;
        }
        spend(&mut stock, &bill);
        booked = true;
        true
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        desktop_ai::economy::garrison::Defense,
        engine::{Engine, MatchConfig},
        mechanics::chain::seed_test_arms,
    };
    use empire_contracts::generated::{AgeId, RevealMode, RulesetId};
    use serde_json::{Value, json};
    use std::sync::Arc;

    #[test]
    fn workshop_cannot_refit_with_arms_already_committed_this_beat() {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Visible);
        config.players[0].civ_id = "ironforge_guild".into();
        config.map.player_starts.clear();
        config.map.placements = serde_json::from_value(json!([
            {"defId":"town_center","ownerId":0,"tileX":2,"tileY":3},
            {"defId":"guild_armory","ownerId":0,"tileX":9,"tileY":9},
            {"defId":"militia","ownerId":0,"tileX":8,"tileY":9},
            {"defId":"bellows_foundry","ownerId":0,"tileX":15,"tileY":9}
        ]))
        .unwrap();
        let registry = ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap();
        let mut engine = Engine::new(Arc::new(registry), config).unwrap();
        let world = engine.world_mut();
        let player = world.players.get_mut(&0).unwrap();
        player.age = AgeId::Imperial;
        player.resources = ResourceBundle {
            food: 1000,
            wood: 1000,
            gold: 1000,
            stone: 1000,
        };
        let site = |id: &str| world.entities.iter().find(|e| e.def_id == id).unwrap().id;
        let train = SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: site("guild_armory"),
            unit_def_id: "organ_gun".into(),
            count: 1,
        };
        let research = SimCommand::Research {
            player_id: 0,
            queued: None,
            building_id: site("bellows_foundry"),
            tech_id: "powder_grading".into(),
        };
        // 5 arms for an organ gun or 2 for powder grading, plus 2 to refit
        // a nearby militiaman. All ordinary resource costs are covered.
        for (order, both) in [(train, 7), (research, 4)] {
            for stock in [both - 1, both] {
                seed_test_arms(world, 0, stock);
                let mut view = world.desktop_player_view(0).unwrap();
                view.military_delegated = true;
                let mut orders = vec![order.clone()];
                Defense::default().orders(&view, true, false, &mut orders);
                assert!(matches!(&orders[..], [_, SimCommand::RefitUnit { .. }]));
                reconcile(&view, &mut orders);
                assert_eq!(orders[0], order);
                assert_eq!(orders.len(), if stock == both { 2 } else { 1 });
            }
        }
    }
}
