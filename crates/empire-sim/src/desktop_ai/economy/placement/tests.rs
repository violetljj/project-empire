use super::{Plot, Sites};
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};

#[test]
fn perimeter_keeps_the_square_scans_first_fit_order() {
    for radius in 0..=32_i32 {
        let square = (-radius..=radius)
            .flat_map(|y| (-radius..=radius).map(move |x| (x, y)))
            .filter(|(x, y)| x.abs().max(y.abs()) == radius);
        assert!(super::perimeter(radius).eq(square));
    }
}

#[test]
fn live_surface_matches_separate_fog_height_bridge_and_terrain_checks() {
    use super::{TerrainType, board_index};
    use crate::rules::FogOfWar;
    use empire_contracts::generated::RevealMode;
    let mut engine = opening_with_rival("estate", false);
    place_for(&mut engine, "scout_cavalry", 0, 11, 8);
    place_for(&mut engine, "pine_tree", -1, 6, 9);
    let w = engine.world_mut();
    let map = std::sync::Arc::make_mut(&mut w.map);
    map.terrain[(7 * map.width + 8) as usize] = TerrainType::Rock;
    map.terrain[(8 * map.width + 8) as usize] = TerrainType::ShallowWater;
    map.elevation[(10 * map.width + 6) as usize] = 4;
    w.fog = FogOfWar::new(map.width, map.height, RevealMode::Normal);
    w.nav.stamp_bridge(9, 6, 1, 1, 1);
    w.update_fog();
    let view = w.desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let geometry = sites.geometry();
    for kind in ["house", "farm", "barracks"] {
        let def = &view.resolved_defs[kind];
        for y in -1..=view.map_height {
            for x in -1..=view.map_width {
                let plot = Plot::new(x, y, def);
                let mut low = i32::MAX;
                let mut high = i32::MIN;
                let direct = (def.footprint.blocks_movement
                    || !plot.center_is_blocked(&geometry.parked))
                    && plot.footprint().all(|(x, y)| {
                        let Some(elevation) = view.tile_elevation(x, y) else {
                            return false;
                        };
                        low = low.min(elevation);
                        high = high.max(elevation);
                        board_index(&view, x, y).is_some_and(|i| !geometry.occupied[i])
                            && high - low <= 1
                            && view.is_visible(x, y)
                            && !view.is_bridge_tile(x, y)
                            && view.tile_terrain(x, y).is_some_and(|t| {
                                !matches!(
                                    t,
                                    TerrainType::Rock
                                        | TerrainType::DeepWater
                                        | TerrainType::ShallowWater
                                )
                            })
                    });
                assert_eq!(sites.land_site(def, plot), direct, "{kind} {x} {y}");
            }
        }
    }
}

#[test]
fn coastal_sites_must_fit_the_whole_dock_not_just_its_centre() {
    let mut engine = opening_with_rival("estate", false);
    let map = std::sync::Arc::make_mut(&mut engine.world_mut().map);
    map.terrain[(20 * map.width) as usize..].fill(super::TerrainType::DeepWater);
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let dock = &view.resolved_defs["dock"];
    let near = Plot::new(10, 19, dock);
    let far = Plot::new(18, 19, dock);
    assert!(sites.fits(dock, near));
    assert!(sites.coastal_site(far));
    assert!(far.within(super::super::town(&view).unwrap(), 13));
    assert!(!sites.fits(dock, far));
}

#[test]
fn a_half_turn_rotates_the_whole_plot_without_changing_player_id() {
    use super::{SimCommand, tile};

    let mut engine = opening_with_rival("herd", false);
    let farm = place_for(&mut engine, "farm", 0, 3, 5);
    engine.install_gameplay_systems();
    engine.world_mut().update_fog();
    let mut north = engine.world().desktop_player_view(0).unwrap();
    north.resources.wood = 500;
    let mut south = north.clone();
    for entity in &mut south.own_entities {
        entity.x = south.map_width * 1000 - entity.x;
        entity.y = south.map_height * 1000 - entity.y;
    }
    let a = Sites::observe(&north, north.desktop_city.as_ref().unwrap());
    let b = Sites::observe(&south, south.desktop_city.as_ref().unwrap());
    let check = |p: Plot, q: Plot| {
        assert_eq!(q.x, north.map_width - p.x - p.width);
        assert_eq!(q.y, north.map_height - p.y - p.height);
    };
    let first = |sites: &Sites, id: &str| {
        let home = super::super::town(sites.view).unwrap();
        let def = &sites.view.resolved_defs[id];
        sites.find(def, tile(home), 3, 7, true).unwrap()
    };
    let house = first(&a, "house");
    assert_eq!((house.x, house.y), (14, 8));
    check(house, first(&b, "house"));
    check(first(&a, "farm"), first(&b, "farm"));

    // A three-tile farm, unlike a town, has its centre inside a tile.
    let near_farm = |sites: &Sites| {
        let anchor = sites
            .view
            .own_entities
            .iter()
            .find(|e| e.id == farm)
            .unwrap();
        let def = &sites.view.resolved_defs["house"];
        let SimCommand::Build { tile_x, tile_y, .. } = sites.build_within(def, anchor, 5).unwrap()
        else {
            unreachable!()
        };
        Plot::new(tile_x, tile_y, def)
    };
    check(near_farm(&a), near_farm(&b));
}

#[test]
fn a_living_herd_blocks_a_foundation_but_only_discourages_a_neighbour() {
    let mut engine = opening_with_rival("herd", false);
    engine.install_gameplay_systems();
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let def = &view.resolved_defs["house"];
    let land = sites.find(def, (10, 10), 0, 12, true).unwrap();
    let next = Plot {
        x: land.x + land.width,
        ..land
    };
    let before = sites.access_penalty(def, next);
    place_for(
        &mut engine,
        "steppe_herd_horse",
        0,
        land.x + land.width - 1,
        land.y,
    );
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(!sites.fits(def, land));
    assert!(sites.access_penalty(def, next) > before);
}

#[test]
fn a_parked_scout_blocks_the_center_of_a_passable_foundation() {
    let farm = Plot {
        x: 12,
        y: 40,
        width: 3,
        height: 3,
    };
    let scout = [(13_500, 41_500)];
    assert!(farm.center_is_blocked(&scout));
    assert!(!Plot { x: 14, ..farm }.center_is_blocked(&scout));
}
