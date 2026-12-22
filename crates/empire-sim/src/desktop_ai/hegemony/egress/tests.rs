use super::*;

mod arcade;
mod turn;

fn house(x: i32, y: i32) -> SimCommand {
    SimCommand::Build {
        player_id: 0,
        queued: None,
        builder_ids: vec![23],
        building_def_id: "house".into(),
        tile_x: x,
        tile_y: y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}

// A forest wall separates our town from our own forward post. The house
// at (9,4) fills its only two-tile opening. All fixtures use real definitions.
pub(super) fn pass() -> PlayerView {
    let engine = super::super::objective_tests::district_scene();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.tick = 44000;
    view.military_delegated = true;
    view.treaty_remaining_ticks = 0;
    for region in view.regions.iter_mut().flatten() {
        region.owner_player_id = Some(0);
        region.controller_player_id = Some(0);
    }
    let mut man = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    man.x = 7500;
    man.y = 4500;
    man.action = EntityActionState::Moving;
    let mut town = man.clone();
    town.def_id = "town_center".into();
    town.id = 60000;
    town.x = 4000;
    town.y = 4000;
    town.action = EntityActionState::Idle;
    town.footprint_tiles_x = None;
    town.footprint_tiles_y = None;
    view.own_entities = vec![man, town.clone()];
    for y in 0..view.map_height {
        if y == 4 || y == 5 {
            continue;
        }
        let mut tree = town.clone();
        tree.id = 61000 + y as u32;
        tree.owner_id = -1;
        tree.def_id = "pine_tree".into();
        tree.x = 9500;
        tree.y = y * 1000 + 500;
        view.discovered_resources.push(tree);
    }
    view
}

fn seal(view: &mut PlayerView) {
    let mut home = view.own_entities[1].clone();
    home.id = 60001;
    home.x = 10000;
    home.y = 5000;
    home.def_id = "house".into();
    view.own_entities.push(home);
}

#[test]
fn a_new_store_cannot_quietly_seal_an_occupied_blind_alley() {
    let view = pass();
    let town = Footprint::of(&view.own_entities[1], &view.resolved_defs["town_center"]);
    let mut map = Roads::new(&view, town);
    let gate = Footprint {
        x: 7,
        y: 6,
        width: 2,
        height: 2,
    };
    map.mark(gate.padded(6), false);
    map.mark(gate, true);
    map.mark(
        Footprint {
            x: 3,
            y: 6,
            width: 4,
            height: 1,
        },
        true,
    );
    map.mark(
        Footprint {
            x: 9,
            y: 6,
            width: 5,
            height: 2,
        },
        true,
    );
    assert!(map.traps(gate, &[(3, 6)]));
    assert!(!map.traps(gate, &[(10, 6)]));
    map.mark(gate, false);
    assert!(!map.traps(gate, &[(3, 6)]), "already sealed");
    map.mark(gate, true);
    map.mark(
        Footprint {
            x: 3,
            y: 7,
            width: 10,
            height: 1,
        },
        true,
    );
    assert!(!map.traps(gate, &[(3, 6)]), "enough floor space remains");
}

#[test]
fn preserve_only_the_last_road_even_when_the_outpost_is_ours() {
    let mut view = pass();
    let mut orders = vec![house(9, 4)];
    let mut streets = Egress::default();
    streets.keep_open(&view, &mut orders, false);
    let [
        SimCommand::Build {
            tile_x,
            tile_y,
            builder_ids,
            ..
        },
    ] = orders.as_slice()
    else {
        panic!("a spare site is available");
    };
    assert_eq!(builder_ids, &[23]);
    let p = Footprint {
        x: *tile_x,
        y: *tile_y,
        width: 2,
        height: 2,
    };
    assert!(!p.covers((9, 4)) || !p.covers((9, 5)));
    assert!(streets.openings.is_empty());
    view.discovered_resources.retain(|e| e.id != 61009);
    let mut orders = vec![house(9, 4)];
    streets.keep_open(&view, &mut orders, false);
    assert_eq!(orders, vec![house(9, 4)], "another path is still open");
}

#[test]
fn two_foundations_in_one_batch_cannot_close_both_exits() {
    let mut view = pass();
    view.discovered_resources
        .retain(|e| !matches!(e.id, 61008 | 61009));
    let mut orders = vec![house(9, 4), house(9, 8)];
    Egress::default().keep_open(&view, &mut orders, false);
    assert_eq!(orders[0], house(9, 4));
    let town = Footprint::of(&view.own_entities[1], &view.resolved_defs["town_center"]);
    let mut chart = Roads::new(&view, town);
    for order in &orders {
        let SimCommand::Build { tile_x, tile_y, .. } = order else {
            panic!("not a house")
        };
        chart.mark(
            Footprint {
                x: *tile_x,
                y: *tile_y,
                width: 2,
                height: 2,
            },
            false,
        );
    }
    assert!(chart.path(town.rim(), None).is_some());
}

#[test]
fn an_old_stalled_town_opens_one_route_only_after_confirmed_immobility() {
    let mut view = pass();
    seal(&mut view);
    assert!(view.resolved_defs["house"].production.is_some());
    let mut streets = Egress::default();
    let mut orders = Vec::new();
    streets.keep_open(&view, &mut orders, true);
    assert!(orders.is_empty());
    view.tick += 45 * SIM_TPS;
    view.own_entities[0].y += 2000;
    streets.keep_open(&view, &mut orders, true);
    assert!(orders.is_empty(), "a moving column is not trapped");
    view.tick += 45 * SIM_TPS;
    streets.keep_open(&view, &mut orders, true);
    assert!(
        matches!(orders.as_slice(),[SimCommand::DeleteEntity{player_id:0,entity_ids,..}] if entity_ids==&[60001])
    );
    orders.clear();
    for _ in 0..3 {
        view.tick += 45 * SIM_TPS;
        streets.keep_open(&view, &mut orders, true);
    }
    assert!(orders.is_empty(), "no repeated clearance on a stale view");
    orders.push(house(9, 4));
    streets.keep_open(&view, &mut orders, true);
    assert_ne!(orders, vec![house(9, 4)]);
}

#[test]
fn garrison_fog_and_human_handover_never_authorize_clearance() {
    let mut view = pass();
    seal(&mut view);
    let safe = |mut v: PlayerView| {
        let mut streets = Egress::default();
        let mut orders = Vec::new();
        streets.keep_open(&v, &mut orders, true);
        v.tick += 45 * SIM_TPS;
        streets.keep_open(&v, &mut orders, true);
        assert!(orders.is_empty());
    };
    let mut garrison = view.clone();
    garrison.own_entities[2].garrison_count = 1;
    safe(garrison);
    let mut foreign = view.clone();
    foreign.own_entities[2].owner_id = 1;
    safe(foreign);
    let mut military = view.clone();
    military.own_entities[2].def_id = "mead_hall".into();
    safe(military);
    let mut occupied = view.clone();
    let place = occupied
        .desktop_city
        .as_mut()
        .unwrap()
        .places
        .entry(60001)
        .or_default();
    place.residents = Some(2);
    place.capacity = Some(5);
    safe(occupied);
    let mut fog = view.clone();
    fog.fog = (0..fog.map_width * fog.map_height)
        .map(|i| if i % fog.map_width >= 12 { 0 } else { 2 })
        .collect::<Vec<u8>>()
        .into();
    safe(fog);
    view.military_delegated = false;
    safe(view.clone());
    let mut orders = vec![house(9, 4)];
    Egress::default().keep_open(&view, &mut orders, true);
    assert_eq!(orders, vec![house(9, 4)]);
}

#[test]
fn busy_towns_keep_two_files_but_build_when_only_one_can_remain() {
    let mut view = pass();
    view.population = 24;
    // A three-row breach. Covering the north two rows still leaves a
    // perfectly legal single-file route, but the town has room to do better.
    view.discovered_resources.retain(|e| e.id != 61003);
    let mut orders = vec![house(9, 3)];
    Egress::default().keep_open(&view, &mut orders, false);
    let [
        SimCommand::Build {
            tile_x: x,
            tile_y: y,
            ..
        },
    ] = orders.as_slice()
    else {
        panic!("expected house")
    };
    let house_site = Footprint {
        x: *x,
        y: *y,
        width: 2,
        height: 2,
    };
    let town = Footprint::of(&view.own_entities[1], &view.resolved_defs["town_center"]);
    let map = Roads::new(&view, town);
    let path = map.path(town.rim(), None).unwrap();
    assert!(map.boulevard(town, &path, Some(house_site)).is_some());

    // Remembered but currently unobserved alternatives are not available.
    // Don't cancel an affordable order just to protect the second lane.
    view.fog = (0..view.map_width * view.map_height)
        .map(|i| {
            if (9..11).contains(&(i % view.map_width)) && (3..5).contains(&(i / view.map_width)) {
                2
            } else {
                1
            }
        })
        .collect::<Vec<u8>>()
        .into();
    orders = vec![house(9, 3)];
    Egress::default().keep_open(&view, &mut orders, false);
    assert_eq!(orders, vec![house(9, 3)]);
}

#[test]
fn both_rectangular_musters_preserve_the_last_exit_at_the_far_corner() {
    for (width, height) in [(4, 3), (3, 4)] {
        let mut view = pass();
        // Authored non-rotatable rectangles must move, not change dimensions.
        let def = std::sync::Arc::make_mut(&mut view.resolved_defs)
            .get_mut("barracks")
            .unwrap();
        def.footprint.tiles_x = Some(width);
        def.footprint.tiles_y = Some(height);
        def.footprint.quarter_turn = Some(false);
        // Only the easternmost column of each barracks covers the gap.
        view.discovered_resources
            .retain(|e| e.id < 61006 || e.id >= 61004 + height as u32);
        view.own_entities[0].y = 9500;
        let mut order = house(10 - width, 4);
        if let SimCommand::Build {
            building_def_id,
            footprint_tiles_x,
            footprint_tiles_y,
            ..
        } = &mut order
        {
            *building_def_id = "barracks".into();
            *footprint_tiles_x = Some(width);
            *footprint_tiles_y = Some(height);
        }
        let mut orders = vec![order];
        Egress::default().keep_open(&view, &mut orders, false);
        let [
            SimCommand::Build {
                tile_x: x,
                tile_y: y,
                builder_ids,
                footprint_tiles_x,
                footprint_tiles_y,
                ..
            },
        ] = orders.as_slice()
        else {
            panic!("there is space for a muster")
        };
        assert_eq!(
            (*footprint_tiles_x, *footprint_tiles_y),
            (Some(width), Some(height))
        );
        assert_eq!(builder_ids, &[23]);
        let p = Footprint {
            x: *x,
            y: *y,
            width,
            height,
        };
        assert!(!(4..4 + height).all(|ty| p.covers((9, ty))));
    }
}

#[test]
fn an_armoury_keeps_the_scouted_neck_without_losing_its_furnace() {
    // The blackwood pass, translated by (-60,-44). A known market to
    // the south, but no knowledge of the far post is required.
    let mut view = pass();
    view.discovered_resources.clear();
    let actor = |id, kind: &str, x, y| {
        let mut unit = view.own_entities[1].clone();
        unit.id = id;
        unit.def_id = kind.into();
        let size = &view.resolved_defs[kind].footprint;
        unit.x = x * 1000 + size.tiles_x.unwrap_or(1) * 500;
        unit.y = y * 1000 + size.tiles_y.unwrap_or(1) * 500;
        unit
    };
    let works = actor(60001, "bellows_foundry", 14, 11);
    let bazaar = actor(60002, "market", 4, 15);
    let track = actor(60003, "timber_rail_depot", 15, 13);
    for y in 8..=10 {
        for x in 8..19 {
            if x == 13 || x == 14 && y > 8 || x == 12 && y == 8 {
                continue;
            }
            let mut tree = actor(62000 + (y * 24 + x) as u32, "pine_tree", x, y);
            tree.owner_id = -1;
            view.discovered_resources.push(tree);
        }
    }
    view.own_entities.extend([works, bazaar, track]);
    view.desktop_city.as_mut().unwrap().rules = Some(std::sync::Arc::new(
        serde_json::from_value(serde_json::json!({"chain":{
            "foundryDefId":"bellows_foundry","armoryDefId":"guild_armory","orePerBatch":2,
            "woodPerBatch":3,"armsPerBatch":2,"batchTicks":240,"adjacencyBonusBps":2500,
            "unitCosts":[],"techCosts":[]
        }}))
        .unwrap(),
    ));
    let foundry = Footprint {
        x: 14,
        y: 11,
        width: 2,
        height: 2,
    };
    let mut command = house(13, 9);
    if let SimCommand::Build {
        building_def_id, ..
    } = &mut command
    {
        *building_def_id = "guild_armory".into();
    }
    let mut orders = vec![command];
    Egress::default().keep_open(&view, &mut orders, false);
    let [
        SimCommand::Build {
            tile_x: x,
            tile_y: y,
            ..
        },
    ] = orders.as_slice()
    else {
        panic!("must keep the chain")
    };
    let shop = Footprint {
        x: *x,
        y: *y,
        width: 2,
        height: 2,
    };
    assert!(foundry.rim().any(|p| shop.covers(p)));
    assert!(!shop.covers((13, 9)) && !shop.covers((13, 10)) && !shop.covers((13, 11)));
}
