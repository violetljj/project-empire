use super::*;
use empire_contracts::generated::{ResourceType, SimCommandMarketTradeAction};

#[test]
fn an_empty_front_can_muster_from_the_existing_armory_without_wood() {
    let mut v = muster_view("ironforge_guild", "guild_armory");
    v.resources.wood = 0;
    let ask = |v: &PlayerView, urgent: bool| mobilize(v, Gaps::default, 10, &[], None, urgent);
    assert!(ask(&v, false).is_none());
    let Some(SimCommand::Train {
        building_id,
        unit_def_id,
        ..
    }) = ask(&v, true)
    else {
        panic!("unused armory")
    };
    assert_eq!(v.own_entities[0].id, building_id);
    assert_eq!(v.resolved_defs[&unit_def_id].cost.as_ref().unwrap().wood, 0);
    v.desktop_city
        .as_mut()
        .unwrap()
        .city
        .resident_counts
        .sheltered = 6;
    assert!(matches!(ask(&v, true), Some(SimCommand::Train { .. })));
    assert!(ask(&v, false).is_none());
    v.population_cap = v.population;
    assert!(ask(&v, true).is_none());
}

#[test]
fn the_last_levy_can_import_one_lot_but_the_market_and_a_new_stock_read_matter() {
    let engine = muster_engine(
        "aegis_kingdom",
        json!([
            {"defId":"town_center","ownerId":0,"tileX":10,"tileY":9},
            {"defId":"market","ownerId":0,"tileX":4,"tileY":5}
        ]),
    );
    let mut v = engine.world().desktop_player_view(0).unwrap();
    v.age = AgeId::Imperial;
    v.population_cap = 50;
    v.resources.wood = 100;
    v.resources.gold = 1000;
    let ask = |v: &PlayerView, urgent: bool| mobilize(v, Gaps::default, 10, &[], None, urgent);
    assert!(ask(&v, false).is_none());
    let order = ask(&v, true).unwrap();
    assert!(matches!(
        order,
        SimCommand::MarketTrade {
            resource: ResourceType::Wood,
            action: SimCommandMarketTradeAction::Buy,
            amount: 100,
            ..
        }
    ));
    assert!(mobilize(&v, Gaps::default, 10, &[order], None, true).is_none());
    v.resources.wood += 100;
    assert!(matches!(ask(&v, true), Some(SimCommand::Build { .. })));
    v.desktop_city
        .as_mut()
        .unwrap()
        .city
        .resident_counts
        .sheltered = 1;
    assert!(ask(&v, true).is_none());
    v.desktop_city
        .as_mut()
        .unwrap()
        .city
        .resident_counts
        .sheltered = 0;
    v.resources.wood -= 100;
    v.resources.gold = 0;
    assert!(ask(&v, true).is_none());
    v.resources.gold = 1000;
    v.own_entities
        .iter_mut()
        .find(|e| e.def_id == "market")
        .unwrap()
        .is_complete = false;
    assert!(ask(&v, true).is_none());
}

#[test]
fn an_emergency_hall_uses_the_protected_side_in_both_corners() {
    for start in [6_i32, 14] {
        let engine = muster_engine(
            "aegis_kingdom",
            json!([
                {"defId":"town_center","ownerId":0,"tileX":start,"tileY":start}
            ]),
        );
        let mut v = engine.world().desktop_player_view(0).unwrap();
        v.age = AgeId::Imperial;
        v.population_cap = 50;
        v.resources.wood = 1000;
        let Some(SimCommand::Build {
            building_def_id,
            tile_x,
            tile_y,
            ..
        }) = mobilize(&v, Gaps::default, 10, &[], None, true)
        else {
            panic!("no hall")
        };
        let def = &v.resolved_defs[&building_def_id];
        let x = tile_x + def.footprint.tiles_x.unwrap_or(1) / 2;
        let y = tile_y + def.footprint.tiles_y.unwrap_or(1) / 2;
        let offset = x + y - 2 * (start + 2);
        assert!(offset * (12 - start - 2) < 0, "{start} -> {x},{y}");
    }
}
