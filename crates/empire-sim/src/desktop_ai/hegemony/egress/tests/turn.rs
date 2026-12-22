use super::*;

fn courtyard(width: i32, height: i32) -> (PlayerView, SimCommand) {
    let mut view = pass();
    view.own_entities[1].x = 6000;
    view.own_entities[1].y = 9000;
    view.population = 8;
    view.inward_muster = true;
    view.discovered_resources.retain(|e| e.id == 61000);
    let def = std::sync::Arc::make_mut(&mut view.resolved_defs)
        .get_mut("barracks")
        .unwrap();
    def.footprint.tiles_x = Some(4);
    def.footprint.tiles_y = Some(3);
    def.footprint.quarter_turn = Some(true);
    let mut order = house(10, 12);
    if let SimCommand::Build {
        building_def_id,
        footprint_tiles_x,
        footprint_tiles_y,
        ..
    } = &mut order
    {
        *building_def_id = "barracks".into();
        if width != 4 {
            *footprint_tiles_x = Some(width);
            *footprint_tiles_y = Some(height);
        }
    }
    (view, order)
}

#[test]
fn a_clear_plot_is_unchanged_but_an_obstructed_corner_turns_in_place() {
    for (w, h) in [(4, 3), (3, 4)] {
        let (mut view, plan) = courtyard(w, h);
        let mut orders = vec![plan.clone()];
        Egress::default().keep_open(&view, &mut orders, false);
        assert_eq!(orders, vec![plan]);
        let tree = &mut view.discovered_resources[0];
        (tree.x, tree.y) = if w == 4 {
            (13500, 13500)
        } else {
            (11500, 15500)
        };
        Egress::default().keep_open(&view, &mut orders, false);
        let [
            SimCommand::Build {
                tile_x,
                tile_y,
                footprint_tiles_x,
                footprint_tiles_y,
                builder_ids,
                ..
            },
        ] = orders.as_slice()
        else {
            panic!("a quarter turn clears the tree")
        };
        assert_eq!((*tile_x, *tile_y), (10, 12));
        assert_eq!((*footprint_tiles_x, *footprint_tiles_y), (Some(h), Some(w)));
        assert_eq!(builder_ids, &[23]);
    }
}

#[test]
fn rotating_in_place_can_reopen_the_last_exit() {
    let (mut view, mut plan) = courtyard(4, 3);
    let pass = pass();
    view.own_entities = pass.own_entities;
    view.discovered_resources = pass.discovered_resources;
    // The forest is one tile *beyond* the long wall of the barracks.
    // A turn frees x=9 so a soldier can approach (10,4) from the north
    // without walking diagonally through a corner.
    view.discovered_resources
        .retain(|e| e.def_id == "pine_tree" && e.id != 61006);
    for tree in &mut view.discovered_resources {
        tree.x = 10500;
    }
    view.own_entities[0].y = 9500;
    let town = Footprint::of(&view.own_entities[1], &view.resolved_defs["town_center"]);
    let map = Roads::new(&view, town);
    let wide = Footprint {
        x: 6,
        y: 4,
        width: 4,
        height: 3,
    };
    let turned = Footprint {
        width: 3,
        height: 4,
        ..wide
    };
    assert!(map.path(town.rim(), None).is_some());
    assert!(map.path(town.rim(), Some(wide)).is_none());
    assert!(map.path(town.rim(), Some(turned)).is_some());
    if let SimCommand::Build { tile_x, tile_y, .. } = &mut plan {
        (*tile_x, *tile_y) = (wide.x, wide.y);
    }
    let mut orders = vec![plan.clone()];
    Egress::default().keep_open(&view, &mut orders, false);
    if let SimCommand::Build {
        footprint_tiles_x,
        footprint_tiles_y,
        ..
    } = &mut plan
    {
        (*footprint_tiles_x, *footprint_tiles_y) = (Some(turned.width), Some(turned.height));
    }
    assert_eq!(
        orders,
        vec![plan],
        "a turn should preserve the builder and corner"
    );
}

#[test]
fn inward_musters_prefer_a_clear_north_apron_but_a_tight_site_is_still_legal() {
    use crate::desktop_ai::economy::arsenal::yard;
    let mut view = pass();
    view.inward_muster = true;
    // 4x3 in the south, with a single-file passage against a tree line.
    let front = yard(&view, (10, 17), (4, 3), None);
    assert_eq!(front.apron(0, 0), (11, 16));
    // district_scene starts with non-blocking wild boar. Select the pine,
    // not whichever resource happened to be first in the observation.
    view.discovered_resources.retain(|e| e.id == 61000);
    view.discovered_resources[0].x = 11500;
    view.discovered_resources[0].y = 15500;
    let town = &mut view.own_entities[1];
    town.x = 10000;
    town.y = 10000;
    let lot = Footprint::of(town, &view.resolved_defs["town_center"]);
    assert!(!Roads::new(&view, lot).open(front.apron(0, 1)));
    let mut plan = house(10, 17);
    if let SimCommand::Build {
        building_def_id,
        footprint_tiles_x,
        footprint_tiles_y,
        ..
    } = &mut plan
    {
        *building_def_id = "barracks".into();
        *footprint_tiles_x = Some(4);
        *footprint_tiles_y = Some(3);
    }
    let build = |view: &PlayerView| {
        let mut orders = vec![plan.clone()];
        Egress::default().keep_open(view, &mut orders, false);
        assert_eq!(orders.len(), 1);
        orders.remove(0)
    };
    assert_ne!(build(&view), plan);
    view.inward_muster = false;
    assert_eq!(build(&view), plan);
    view.inward_muster = true;
    view.fog = (0..view.map_width * view.map_height)
        .map(|i| {
            if (10..14).contains(&(i % view.map_width)) && (17..20).contains(&(i / view.map_width))
            {
                2
            } else {
                1
            }
        })
        .collect::<Vec<u8>>()
        .into();
    assert_eq!(build(&view), plan);
}

#[test]
fn later_housing_respects_the_producers_saved_rally_side() {
    let mut view = pass();
    view.discovered_resources.clear();
    view.inward_muster = true;
    let mut producer = view.own_entities[1].clone();
    producer.id = 60001;
    producer.def_id = "barracks".into();
    producer.footprint_tiles_x = Some(4);
    producer.footprint_tiles_y = Some(3);
    producer.x = 12000;
    producer.y = 18500;
    producer.rally_point = Some(Vec2i { x: 19500, y: 18500 });
    view.own_entities.push(producer);
    let mut orders = vec![house(14, 18)];
    Egress::default().keep_open(&view, &mut orders, false);
    let [SimCommand::Build { tile_x, tile_y, .. }] = orders.as_slice() else {
        panic!("a house fits around the corner")
    };
    assert!(!(*tile_x..*tile_x + 2).contains(&14) || !(*tile_y..*tile_y + 2).contains(&18));
}

#[test]
fn a_flag_is_not_a_housing_lot_even_if_the_next_lane_is_open() {
    let mut view = pass();
    view.discovered_resources.clear();
    let mut orders = vec![house(13, 5)];
    let front = &mut view.regions.as_mut().unwrap()[1];
    front.capture_tile.x = 14;
    front.capture_tile.y = 6;
    front.owner_player_id = Some(1);
    front.controller_player_id = Some(1);
    Egress::default().keep_open(&view, &mut orders, false);
    let [
        SimCommand::Build {
            tile_x,
            tile_y,
            builder_ids,
            ..
        },
    ] = orders.as_slice()
    else {
        panic!("keep building around the flag");
    };
    assert_eq!(builder_ids, &[23]);
    let plot = Footprint {
        x: *tile_x,
        y: *tile_y,
        width: 2,
        height: 2,
    };
    assert!(!plot.covers((14, 6)));
}
