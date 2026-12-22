//! The economy and military deputies both quote against the pre-order stock.
//! Keep their original priority, but never buy the same timber twice in a
//! beat. Count a whole company rather than the cost of a single member.
use super::{RegimentRules, military};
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

pub(super) fn quote(view: &PlayerView, order: &SimCommand) -> Option<ResourceBundle> {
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

pub(super) fn reconcile(
    view: &PlayerView,
    rules: &RegimentRules,
    military: &mut military::Controller,
    orders: &mut Vec<SimCommand>,
) {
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
        // The first contractor may already have used the timber quoted
        // to the camp. Check the remaining purse, not the pre-order HUD.
        if let SimCommand::Reinforce { regiment_id, .. } = order {
            return !booked || military.fund_refill(view, rules, *regiment_id, &stock);
        }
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
    fn a_foundation_cannot_buy_the_same_lumber_as_a_replacement() {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.starting_age = Some(AgeId::Feudal);
        config.reveal_mode = Some(RevealMode::Visible);
        config.players[0].is_ai = true;
        config
            .map
            .terrain
            .fill(empire_contracts::generated::TerrainType::Grass);
        config.map.elevation.fill(0);
        config.map.player_starts.clear();
        config.map.placements = serde_json::from_value(json!([
            {"defId":"town_center","ownerId":0,"tileX":2,"tileY":3},
            {"defId":"barracks","ownerId":0,"tileX":16,"tileY":10},
            {"defId":"spearman","ownerId":0,"tileX":16,"tileY":14},
            {"defId":"spearman","ownerId":0,"tileX":17,"tileY":14},
            {"defId":"spearman","ownerId":0,"tileX":18,"tileY":14}
        ]))
        .unwrap();
        let registry = ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap();
        let mut engine = Engine::new(Arc::new(registry), config).unwrap();
        engine.world_mut().update_fog();
        let world = engine.world();
        let rules = &world.regiments.as_ref().unwrap().rules;
        let mut view = world.player_view(0).unwrap();
        let group = view
            .regiments
            .iter()
            .find(|g| g.def_id == "spearman")
            .unwrap();
        let id = group.id;
        let refill = crate::regiments::reinforce_price(
            &view.resolved_defs[&group.def_id],
            rules.profile(group.archetype),
        );
        let site = SimCommand::Build {
            player_id: 0,
            queued: None,
            builder_ids: Vec::new(),
            building_def_id: "mining_camp".into(),
            tile_x: 7,
            tile_y: 6,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        };
        let needed = quote(&view, &site).unwrap().wood + refill.wood;
        view.resources = ResourceBundle {
            food: 1000,
            wood: needed - 1,
            gold: 1000,
            stone: 1000,
        };
        view.population_cap = view.population + 1;
        view.tick = 160;
        let mut deputy = military::Controller::default();
        let asks = |orders: &[SimCommand]| {
            orders.iter().any(
                |c| matches!(c, SimCommand::Reinforce { regiment_id, .. } if *regiment_id == id),
            )
        };
        // Missing one timber, then exactly enough to refill one vacancy.
        // No engine step between proposals: a deferred order is not a
        // failed attempt and must not lock out the next military beat.
        for enough in [false, true] {
            let mut orders = vec![site.clone()];
            orders.extend(deputy.decide(&view, rules).commands);
            assert!(asks(&orders));
            reconcile(&view, rules, &mut deputy, &mut orders);
            assert_eq!(orders[0], site);
            assert_eq!(asks(&orders), enough);
            view.tick += military::DECISION_TICKS;
            view.resources.wood += 1;
        }
        assert!(!asks(&deputy.decide(&view, rules).commands));
    }

    fn seat_with_producers(civ: &str, sites: Value) -> Engine {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Visible);
        config.players[0].civ_id = civ.into();
        config.map.player_starts.clear();
        config.map.placements = serde_json::from_value(sites).unwrap();
        let registry = ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap();
        Engine::new(Arc::new(registry), config).unwrap()
    }

    #[test]
    fn an_immediate_age_purchase_and_a_market_use_the_same_gold() {
        let mut engine = seat_with_producers(
            "crescent_sultanate",
            json!([
                {"defId":"town_center","ownerId":0,"tileX":2,"tileY":3}
            ]),
        );
        let world = engine.world_mut();
        world.players.get_mut(&0).unwrap().age = AgeId::Castle;
        let mut view = world.desktop_player_view(0).unwrap();
        let age = SimCommand::AdvanceAge {
            player_id: 0,
            queued: None,
            building_id: view
                .own_entities
                .iter()
                .find(|e| e.def_id == "town_center")
                .unwrap()
                .id,
            target_age: AgeId::Imperial,
            branch_id: None,
            landmark_tile: None,
            builder_ids: None,
        };
        let site = SimCommand::Build {
            player_id: 0,
            queued: None,
            builder_ids: Vec::new(),
            building_def_id: "caravanserai_palace".into(),
            tile_x: 10,
            tile_y: 8,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        };
        let cost = quote(&view, &age).unwrap();
        assert_eq!(cost.gold, 900);
        let market = quote(&view, &site).unwrap();
        assert_eq!(market.gold, 50);
        let rules = &world.regiments.as_ref().unwrap().rules;
        let mut military = military::Controller::default();
        for enough in [false, true] {
            view.resources = market.clone();
            view.resources.gold += cost.gold - i32::from(!enough);
            let mut orders = vec![age.clone(), site.clone()];
            reconcile(&view, rules, &mut military, &mut orders);
            assert_eq!(orders[0], age);
            assert_eq!(orders.len(), 1 + usize::from(enough));
        }

        // A points threshold alone is not a bill. Use a distinct price
        // and then remove it to guard against quoting the threshold.
        let stage = |view: &mut PlayerView, price| {
            let rules = view.desktop_city.as_mut().unwrap().rules.as_mut().unwrap();
            let progress = Arc::make_mut(rules).age_progress.as_mut().unwrap();
            progress.transitions.last_mut().unwrap().gold_cost = price;
        };
        stage(&mut view, Some(922));
        assert_eq!(quote(&view, &age).unwrap().gold, 922);
        stage(&mut view, None);
        assert!(quote(&view, &age).is_none());
    }

    #[test]
    fn workshop_cannot_refit_with_arms_already_committed_this_beat() {
        let mut engine = seat_with_producers(
            "ironforge_guild",
            json!([
                {"defId":"town_center","ownerId":0,"tileX":2,"tileY":3},
                {"defId":"guild_armory","ownerId":0,"tileX":9,"tileY":9},
                {"defId":"militia","ownerId":0,"tileX":8,"tileY":9},
                {"defId":"bellows_foundry","ownerId":0,"tileX":15,"tileY":9}
            ]),
        );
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
                reconcile(
                    &view,
                    &world.regiments.as_ref().unwrap().rules,
                    &mut military::Controller::default(),
                    &mut orders,
                );
                assert_eq!(orders[0], order);
                assert_eq!(orders.len(), if stock == both { 2 } else { 1 });
            }
        }
    }

    #[test]
    fn a_district_calls_the_whole_levy_from_the_post_age_stock() {
        let mut engine = seat_with_producers(
            "aurelian_empire",
            json!([
                {"defId":"town_center","ownerId":0,"tileX":2,"tileY":3},
                {"defId":"theme_barracks","ownerId":0,"tileX":12,"tileY":3},
                {"defId":"theme_barracks","ownerId":0,"tileX":12,"tileY":12}
            ]),
        );
        let world = engine.world_mut();
        let mut view = world.desktop_player_view(0).unwrap();
        let age = SimCommand::AdvanceAge {
            player_id: 0,
            queued: None,
            building_id: view
                .own_entities
                .iter()
                .find(|a| a.def_id == "town_center")
                .unwrap()
                .id,
            target_age: AgeId::Feudal,
            branch_id: None,
            landmark_tile: None,
            builder_ids: None,
        };
        let districts = view
            .desktop_city
            .as_ref()
            .unwrap()
            .mechanics
            .as_ref()
            .unwrap()
            .districts
            .as_ref()
            .unwrap();
        let (left, right) = (districts[0].entity_id, districts[1].entity_id);
        let bill = districts[0].cost.clone();
        assert!(bill.food > 0);
        let levy = |building_id| SimCommand::LevyDistrict {
            player_id: 0,
            queued: None,
            building_id,
        };
        let first = quote(&view, &age).unwrap();
        let rules = &world.regiments.as_ref().unwrap().rules;
        let mut military = military::Controller::default();
        for budget in 0..=2 {
            view.resources = first.clone();
            view.resources.food += budget * bill.food;
            view.resources.gold += budget * bill.gold;
            view.resources.wood += budget * bill.wood;
            view.resources.stone += budget * bill.stone;
            let mut orders = vec![age.clone(), levy(left), levy(right)];
            reconcile(&view, rules, &mut military, &mut orders);
            assert_eq!(orders.len(), 1 + budget as usize);
            assert_eq!(orders[0], age);
        }
        assert_eq!(quote(&view, &levy(left)), Some(bill));
        assert_eq!(quote(&view, &levy(u32::MAX)), None);
        view.military_delegated = true;
        let mut defense = Defense::default();
        let population = view.population;
        let rule = view
            .desktop_city
            .as_ref()
            .unwrap()
            .rules
            .as_ref()
            .unwrap()
            .district
            .as_ref()
            .unwrap();
        let unit_cost = view.resolved_defs[&rule.unit_def_id].population_cost;
        let beds = unit_cost * rule.unit_count;
        for companies in [0, 1, 2] {
            view.population_cap = population + companies * beds;
            let mut orders = vec![];
            defense.orders(&view, true, false, &mut orders);
            assert_eq!(
                orders
                    .iter()
                    .filter(|o| matches!(o, SimCommand::LevyDistrict { .. }))
                    .count(),
                companies as usize
            );
        }
    }
}
