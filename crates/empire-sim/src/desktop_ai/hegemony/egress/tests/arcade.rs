use super::*;

fn approach() -> PlayerView {
    let mut view = pass();
    // The only two files through the woods are directly beyond the
    // proposed market. A solid hall at (7,4) seals both.
    for tree in &mut view.discovered_resources {
        if tree.id >= 61000 {
            tree.x = 10500;
        }
    }
    view.own_entities[0].y = 12500;
    let market = std::sync::Arc::make_mut(&mut view.resolved_defs)
        .get_mut("market")
        .unwrap();
    market.footprint.arcade_width = Some(4);
    view
}

fn market(view: &PlayerView, x: i32, y: i32) -> SimCommand {
    preparation::build_matching(
        view,
        &view.resolved_defs["market"],
        &Vec2i { x, y },
        0..=0,
        |_, _| Some(0),
    )
    .unwrap_or_else(|| panic!("no legal compact market at ({x}, {y})"))
}

#[test]
fn through_halls_keep_their_outside_lane_even_without_a_market() {
    for (w, h, x, y) in [(4, 3, 12, 7), (3, 4, 7, 12)] {
        let mut view = pass();
        view.discovered_resources.clear();
        let mut hall = view.own_entities[1].clone();
        hall.id = 65001;
        hall.def_id = "mead_hall".into();
        hall.x = 8000 + 500 * w;
        hall.y = 8000 + 500 * h;
        hall.footprint_tiles_x = Some(w);
        hall.footprint_tiles_y = Some(h);
        hall.open_passage = true;
        let lot = Footprint::of(&hall, &view.resolved_defs["mead_hall"]);
        view.own_entities.push(hall);
        let roads = Roads::new(&view, lot);
        let new_home = Footprint {
            x,
            y,
            width: 2,
            height: 2,
        };
        assert!(roads.cuts_street(new_home));
        assert!(!roads.cuts_street(Footprint {
            x: 17,
            y: 17,
            ..new_home
        }));
        let mut orders = vec![house(x, y)];
        Egress::default().keep_open(&view, &mut orders, false);
        let [SimCommand::Build { tile_x, tile_y, .. }] = orders.as_slice() else {
            panic!("a lot is available away from the through-hall")
        };
        assert!(!roads.cuts_street(Footprint {
            x: *tile_x,
            y: *tile_y,
            ..new_home
        }));
    }
}

#[test]
fn a_scout_sees_the_foreign_hall_passage_not_its_own_build_menu() {
    use super::super::super::survey;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::generated::{RevealMode, RulesetId};
    use serde_json::{Value, json};

    let mut fixture: Value =
        serde_json::from_str(include_str!("../../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Normal);
    let mut rival = config.players[0].clone();
    rival.player_id = 1;
    rival.team = 1;
    rival.civ_id = "frostwolf_jarldom".into();
    config.players.push(rival);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"militia","ownerId":0,"tileX":10,"tileY":8},
        {"defId":"mead_hall","ownerId":1,"tileX":9,"tileY":9,
         "footprintTilesX":4,"footprintTilesY":3}
    ]))
    .unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(registry.into(), config).unwrap();
    let world = engine.world_mut();
    let view = world.player_view(0).unwrap();
    let hall = view.visible_entities().find(|e| e.owner_id == 1).unwrap();
    let def = &view.resolved_defs[&hall.def_id];
    assert!(def.footprint.arcade_width.is_none());
    let plot = Footprint::of(hall, def);
    let roads = Roads::new(&view, plot);
    assert!(roads.leased(plot));
    let mut walls = Vec::new();
    survey::obstacles(
        &view,
        |(id, _, _)| id == hall.id,
        |x, y, w, h| walls.push((x, y, w, h)),
    );
    assert_eq!(walls, [(9, 9, 1, 3), (12, 9, 1, 3)]);
    for (x, y) in plot.tiles() {
        assert_eq!(
            roads.open((x, y)),
            world.nav.is_walkable(x, y, 3, Some(0), None)
        );
    }

    world.kill_entity(view.own_entities[0].id);
    world.update_fog();
    let fogged = world.player_view(0).unwrap();
    assert!(fogged.is_explored(11, 10) && !fogged.is_visible(11, 10));
    assert!(!fogged.visible_entities().any(|e| e.id == hall.id));
    assert!(!Roads::new(&fogged, plot).leased(plot));
}

#[test]
fn ordinary_market_rotates_over_the_gate_and_its_floor_is_not_a_second_lot() {
    let mut view = approach();
    let town = Footprint::of(&view.own_entities[1], &view.resolved_defs["town_center"]);
    let chart = Roads::new(&view, town);
    let compact = Footprint {
        x: 7,
        y: 4,
        width: 3,
        height: 3,
    };
    assert!(chart.path(town.rim(), Some(compact)).is_none());
    let original = chart.path(town.rim(), None).unwrap();
    let mut orders = vec![market(&view, 7, 4), house(7, 4)];
    Egress::default().keep_open(&view, &mut orders, false);
    let [
        SimCommand::Build {
            tile_x: 7,
            tile_y: 3,
            footprint_tiles_x: Some(3),
            footprint_tiles_y: Some(4),
            builder_ids,
            ..
        },
        SimCommand::Build {
            tile_x: x,
            tile_y: y,
            ..
        },
    ] = orders.as_slice()
    else {
        panic!("expected a street and a displaced house: {orders:?}");
    };
    assert!(builder_ids.is_empty());

    // Recreate a later observation: there is no batch-local state left.
    let mut shop = view.own_entities[1].clone();
    shop.id = 65001;
    shop.def_id = "market".into();
    shop.x = 8500;
    shop.y = 5000;
    shop.footprint_tiles_x = Some(3);
    shop.footprint_tiles_y = Some(4);
    shop.open_passage = true;
    view.own_entities.push(shop);
    let mut chart = Roads::new(&view, town);
    for x in 7..10 {
        assert!(chart.open((x, 4)) && chart.open((x, 5)));
        assert!(!chart.open((x, 3)) && !chart.open((x, 6)));
    }
    assert!(chart.leased(Footprint {
        width: 2,
        height: 2,
        ..compact
    }));
    let home = Footprint {
        x: *x,
        y: *y,
        width: 2,
        height: 2,
    };
    assert!(!chart.leased(home));
    chart.mark(home, false);
    assert_eq!(chart.path(town.rim(), None).unwrap().len(), original.len());
}

#[test]
fn a_second_avenue_can_span_the_square_but_not_blind_or_unrelated_land() {
    let mut view = approach();
    let order = market(&view, 3, 8);
    let mut orders = vec![order.clone()];
    Egress::default().keep_open(&view, &mut orders, false);
    assert!(
        matches!(
            orders.as_slice(),
            [SimCommand::Build {
                footprint_tiles_x: Some(4),
                footprint_tiles_y: Some(3),
                ..
            }]
        ),
        "north-south street: {orders:?}"
    );

    // Aegis influence extends 13 tiles from (4,4). The far corner of
    // this off-axis field is (14.5,10.5), inside the same building radius.
    let field = market(&view, 12, 8);
    let mut orders = vec![field.clone()];
    Egress::default().keep_open(&view, &mut orders, false);
    assert_eq!(orders, vec![field]);
    // Only the original 3x3 is observed now. No guessing whether the
    // fourth column is clear, and no veto on the compact shop.
    view.fog = (0..view.map_width * view.map_height)
        .map(|i| {
            if (3..6).contains(&(i % view.map_width)) && (8..11).contains(&(i / view.map_width)) {
                2
            } else {
                1
            }
        })
        .collect::<Vec<u8>>()
        .into();
    let mut orders = vec![order.clone()];
    Egress::default().keep_open(&view, &mut orders, false);
    assert_eq!(orders, vec![order]);
}

#[test]
fn a_builder_already_dispatched_to_a_trade_site_keeps_the_registered_centre() {
    let view = approach();
    let mut order = market(&view, 3, 8);
    if let SimCommand::Build { builder_ids, .. } = &mut order {
        builder_ids.push(23);
    }
    let mut orders = vec![order.clone()];
    Egress::default().keep_open(&view, &mut orders, false);
    assert_eq!(orders, vec![order]);
}
