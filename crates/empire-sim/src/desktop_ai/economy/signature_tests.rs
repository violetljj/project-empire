use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::{
    generated::{AgeId, RevealMode, RulesetId},
    map::MapEntityPlacement,
};
use std::sync::Arc;

mod commercial;
mod timber_recovery;
mod vanguard_posts;

fn opening(mechanic: &str) -> Engine {
    opening_with_rival(mechanic, false)
}

pub(super) fn opening_with_rival(mechanic: &str, rival: bool) -> Engine {
    let pack: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../../../../../packages/data/src/packs/desktop/content.json"
    ))
    .unwrap();
    let civs = pack["triggers"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|trigger| trigger["actions"].as_array().unwrap())
        .find(|action| action["type"] == "civilization_mechanics")
        .unwrap()["params"]["civilizations"]
        .as_object()
        .unwrap();
    let (id, _) = civs
        .iter()
        .find(|(_, row)| !row["mechanics"][mechanic].is_null())
        .unwrap();
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    if rival {
        let mut opponent = config.players[0].clone();
        opponent.player_id = 1;
        opponent.team = 1;
        config.players.push(opponent);
    }
    config.players[0].civ_id = id.clone();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.placements.clear();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    place(&mut engine, "town_center", 9, 9);
    engine
}

fn place(engine: &mut Engine, id: &str, x: i32, y: i32) {
    place_for(engine, id, 0, x, y);
}

pub(super) fn place_for(engine: &mut Engine, id: &str, owner: i32, x: i32, y: i32) -> u32 {
    let building = MapEntityPlacement {
        def_id: id.into(),
        owner_id: owner,
        tile_x: x,
        tile_y: y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    };
    let id = engine
        .world_mut()
        .spawn_entity_at_tile(&building, true)
        .unwrap();
    engine.world_mut().recompute_populations();
    id
}

#[test]
fn a_patent_research_offer_uses_an_owned_producer_and_is_not_bought_twice() {
    let mut engine = opening("patent");
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources.gold = 500;
    view.resources.food = 500;
    view.resources.wood = 500;
    let research = |view: &PlayerView| {
        let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
        study::order(&sites)
    };
    let Some(SimCommand::Research {
        building_id,
        tech_id,
        ..
    }) = research(&view)
    else {
        panic!("missing starter research")
    };
    assert_eq!(Some(building_id), town(&view).map(|tc| tc.id));
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .researched_tech_ids
        .insert(tech_id.clone());
    let next = engine.world().desktop_player_view(0).unwrap();
    assert!(
        !matches!(research(&next),Some(SimCommand::Research{tech_id:next,..}) if next==tech_id)
    );
}

#[test]
fn a_stalled_town_imports_missing_construction_timber_only_at_a_completed_market() {
    let mut engine = opening("district");
    let mut relief = timber::Relief::default();
    let decisions = |relief: &mut timber::Relief, view: &PlayerView| {
        let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
        relief.orders(&sites)
    };
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.resources.wood = 0;
    view.resources.gold = 3_000;
    assert!(decisions(&mut relief, &view).is_empty());
    view.tick += 3 * 60 * empire_contracts::generated::SIM_TPS;
    assert!(decisions(&mut relief, &view).is_empty());
    place(&mut engine, "market", 15, 7);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.resources.wood = 0;
    view.resources.gold = 3_000;
    view.tick = 6 * 60 * empire_contracts::generated::SIM_TPS;
    let orders = decisions(&mut relief, &view);
    assert!(matches!(orders.as_slice(), [SimCommand::MarketTrade {
        action: empire_contracts::generated::SimCommandMarketTradeAction::Buy,
        resource: empire_contracts::generated::ResourceType::Wood, amount, ..
    }] if *amount > 0 && amount % 100 == 0));
    assert!(decisions(&mut relief, &view).is_empty());
    view.resources.wood = 1_000;
    view.tick *= 2;
    assert!(decisions(&mut relief, &view).is_empty());
}

#[test]
fn a_visible_raid_calls_the_foundry_guard_and_a_clear_line_releases_it() {
    use empire_contracts::generated::DiplomaticStance;
    let mut engine = opening_with_rival("chain", true);
    let world = engine.world();
    let rules = crate::mechanics::civilization_mechanics(world, 0).unwrap();
    let chain = rules.chain.unwrap();
    let recruit = &rules.refit.unwrap().recipes[0].from_def_id;
    place_for(&mut engine, &chain.foundry_def_id, 0, 16, 16);
    let guard = place_for(&mut engine, recruit, 0, 14, 14);
    let raider = place_for(&mut engine, recruit, 1, 20, 15);
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .diplomacy
        .insert(1, DiplomaticStance::Enemy);
    engine.world_mut().update_fog();
    let mut defense = garrison::Defense::default();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.military_delegated = true;
    assert!(view.visible_enemies.iter().any(|e| e.id == raider));
    let mut submitted = Vec::new();
    let reserved = defense.orders(&view, true, false, &mut submitted);
    assert!(reserved.contains(&guard));
    assert!(submitted.iter().any(|c|matches!(c,SimCommand::AttackTarget{entity_ids,target_entity_id,..} if entity_ids.contains(&guard)&&*target_entity_id==raider)));
    engine.world_mut().entities.get_mut(raider).unwrap().hp = 0;
    let mut clear = engine.world().desktop_player_view(0).unwrap();
    clear.military_delegated = true;
    let field_order = SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![guard],
        target: empire_contracts::generated::Vec2i { x: 7000, y: 7000 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    let mut orders = vec![field_order.clone()];
    assert!(defense.orders(&clear, true, false, &mut orders).is_empty());
    assert_eq!(orders, vec![field_order]);
}

#[test]
fn merchant_opens_dry_land_with_a_well_then_hires_a_real_affordable_quote() {
    let mut engine = opening("mercenary");
    let view = engine.world().desktop_player_view(0).unwrap();
    let rules = view.desktop_city.as_ref().unwrap().rules.as_ref().unwrap();
    let well = rules.influence.as_ref().unwrap().anchors[0]
        .building_def_id
        .clone();
    let market = rules.mercenary.as_ref().unwrap().market_def_id.clone();
    assert!(Controller::default().decide(&view).iter().any(
        |cmd| matches!(cmd, SimCommand::Build { building_def_id, .. } if building_def_id == &well)
    ));

    place(&mut engine, &market, 15, 7);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Feudal;
    view.resources.gold = 500;
    view.population_cap = 30;
    let city = view.desktop_city.as_ref().unwrap();
    let quotes = city.mechanics.as_ref().unwrap().mercenary.as_ref().unwrap();
    let sites = Sites::observe(&view, city);
    assert!(
        matches!(water_market::hire(&sites), Some(SimCommand::HireMercenaries {offer_id, round, ..})
        if round == quotes.round && quotes.offers.iter().any(|offer| offer.id == offer_id && offer.gold_cost <= view.resources.gold))
    );
    view.resources.wood = 0;
    view.resources.gold = 1_000;
    view.population_cap = view.population;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(water_market::army_needs_housing(&sites));
    assert!(matches!(
        water_market::finance(&sites),
        Some(SimCommand::MarketTrade {
            action: empire_contracts::generated::SimCommandMarketTradeAction::Buy,
            resource: empire_contracts::generated::ResourceType::Wood,
            ..
        })
    ));
}

#[test]
fn town_planner_completes_the_existing_ward_on_its_actual_grid() {
    let mut engine = opening("ward");
    place(&mut engine, "house", 2, 2);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources.wood = 1_000;
    let city = view.desktop_city.as_ref().unwrap();
    let rule = city.rules.as_ref().unwrap().ward.as_ref().unwrap();
    let sites = Sites::observe(&view, city);
    let Some(SimCommand::Build {
        building_def_id,
        tile_x,
        tile_y,
        ..
    }) = ward::complete_combination(&sites, town(&view).unwrap())
    else {
        panic!("no ward order");
    };
    let building = &view.resolved_defs[&building_def_id];
    assert_eq!(
        (tile_x, tile_y),
        crate::mechanics::ward::snap_tile(rule, building, tile_x, tile_y)
    );
    assert_eq!(
        (tile_x / rule.grid_size_tiles, tile_y / rule.grid_size_tiles),
        (0, 0)
    );
    assert!(
        building
            .tags
            .iter()
            .any(|tag| rule.combinations[0].required_tags.contains(tag) && tag != "house")
    );
}

#[test]
fn an_incomplete_civil_ward_saves_for_its_market_instead_of_buying_drill_fields() {
    let mut engine = opening("ward");
    place(&mut engine, "house", 2, 2);
    let first = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&first, first.desktop_city.as_ref().unwrap());
    let recipe = ward::civil_project(&sites).unwrap();
    let workshop = recipe
        .required_tags
        .iter()
        .find(|tag| *tag != "house" && *tag != "market")
        .and_then(|tag| settlement::tagged_building(&sites, tag))
        .unwrap()
        .id
        .clone();
    place(&mut engine, &workshop, 6, 2);
    place(&mut engine, "farm", 2, 6);
    place(&mut engine, "lumber_camp", 6, 6);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Feudal;
    view.resources.wood = 100;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(settlement::build(&sites, town(&view).unwrap()).is_none());
}

#[test]
fn river_producer_trains_its_armed_transport_and_does_not_duplicate_a_live_hull() {
    let mut engine = opening("landingBuff");
    let start = engine.world().desktop_player_view(0).unwrap();
    let rule = start
        .desktop_city
        .as_ref()
        .unwrap()
        .rules
        .as_ref()
        .unwrap()
        .landing_buff
        .as_ref()
        .unwrap();
    let hull = start
        .resolved_defs
        .values()
        .find(|def| expeditions::tagged_any(def, &rule.transport_tags) && def.garrison.is_some())
        .unwrap();
    let dock = start
        .resolved_defs
        .values()
        .find(|def| {
            def.production
                .as_ref()
                .is_some_and(|p| p.trainable_ids.contains(&hull.id))
        })
        .unwrap();
    place(&mut engine, &dock.id, 15, 7);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources = hull.cost.clone().unwrap();
    view.population_cap = 30;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(
        matches!(expeditions::train(&sites),Some(SimCommand::Train {unit_def_id,..}) if unit_def_id==hull.id)
    );
    place(&mut engine, &hull.id, 17, 10);
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(
        !matches!(expeditions::train(&sites),Some(SimCommand::Train {unit_def_id,..}) if unit_def_id==hull.id)
    );
}

#[test]
fn only_a_delivered_prisoner_pays_tribute_and_the_next_tier_keeps_its_reserve() {
    use empire_contracts::generated::{
        DesktopHudCaptive, DesktopHudCaptiveStatus, DesktopHudTemple,
    };

    let mut engine = opening("stagedBuilding");
    let start = engine.world().desktop_player_view(0).unwrap();
    let stages = start
        .desktop_city
        .as_ref()
        .unwrap()
        .rules
        .as_ref()
        .unwrap()
        .staged_building
        .as_ref()
        .unwrap();
    place(&mut engine, &stages.building_def_id, 15, 7);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources = stages.stages[0].resources.clone();
    let altar = view
        .own_entities
        .iter()
        .find(|e| e.def_id == stages.building_def_id)
        .unwrap()
        .id;
    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.temples = Some(vec![DesktopHudTemple {
        entity_id: altar,
        level: 0,
        target_age: None,
        remaining_ticks: None,
    }]);
    hud.captives = Some(vec![DesktopHudCaptive {
        entity_id: 100,
        former_owner_id: 1,
        target_entity_id: Some(101),
        building_id: Some(altar),
        status: DesktopHudCaptiveStatus::Escorting,
    }]);
    assert!(expeditions::offering(view.desktop_city.as_ref().unwrap(), &view).is_none());
    let captive = &mut view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap()
        .captives
        .as_mut()
        .unwrap()[0];
    captive.target_entity_id = None;
    captive.status = DesktopHudCaptiveStatus::Held;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(
        matches!(expeditions::offering(sites.city,&view),Some(SimCommand::AdvanceAge {building_id,target_age:AgeId::Feudal,..}) if building_id==altar)
    );
    assert!(expeditions::redeem(&sites).is_none());
    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.temples.as_mut().unwrap()[0].level = 1;
    let held = hud.captives.as_mut().unwrap();
    let mut second = held[0].clone();
    second.entity_id += 100;
    held.push(second);
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    // One prisoner would pay for Castle, but trading away the other would leave
    // the two-prisoner Imperial offering short.
    assert!(expeditions::redeem(&sites).is_none());
}
