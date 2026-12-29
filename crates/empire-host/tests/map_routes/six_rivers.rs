//! The six capitals must be independent and all have a working hinterland.
//! Use the live navigation grid after starting buildings and bridges are stamped.
use super::*;
use std::collections::BTreeSet;

#[test]
fn each_crown_can_build_and_reach_all_flags_and_markets() {
    let content = registry();
    let atlas = catalog(PACKAGED_CATALOG).unwrap();
    let map = atlas.iter().find(|m| m.id == "six_rivers").unwrap();
    assert_eq!(team_size(map, 6), 1);
    // The outer gold deposit originally failed on both competitive seeds.
    for (seed, competitive) in [(1000, false), (1069, true), (1197, true)] {
        let game = opening(&content, map, 6, seed, competitive, BASE);
        let world = game.world();
        let teams: BTreeSet<_> = world.players.values().map(|p| p.team).collect();
        assert_eq!(teams.len(), 6);
        assert_eq!(world.map.bridges.as_ref().unwrap().len(), 6);
        let land = world.map.territory.as_ref().unwrap();
        assert_eq!(land.regions.len(), 13);
        let markets: Vec<_> = world
            .map
            .placements
            .iter()
            .filter(|p| p.def_id == "neutral_market")
            .collect();
        assert_eq!(markets.len(), 6);
        let quays: BTreeSet<_> = markets
            .iter()
            .map(|p| land.tile_region_indices[world.nav.index(p.tile_x, p.tile_y)])
            .collect();
        assert_eq!(quays.len(), 6);
        assert!(
            quays
                .iter()
                .all(|&i| land.regions[i as usize].id.starts_with("quay-"))
        );
        for seat in 0..6 {
            let paths = Survey::paths(world, seat, Passage::Any);
            let who = format!("six_rivers #{seed}, seat {seat}");
            assert!(paths.plot_count(3) > 0, "{who}: no site in reach");
            for resource in ["tree", "gold", "stone", "berries"] {
                let cost = paths.nearest(resource).expect("a reachable resource");
                assert!(cost <= 24_000, "{who}: {resource} at {cost}");
            }
            for region in &land.regions {
                let p = &region.capture_tile;
                assert!(
                    paths.near(p.x, p.y, 1, 1).is_some(),
                    "{who}: {}",
                    region.name
                );
            }
            if seed == 1000 {
                // Each crown's counterclockwise quay is across its boundary river.
                // A path around the river's end isn't proof of a crossing.
                let opposite = format!("quay-{}", (seat + 5) % 6);
                let flag = &land
                    .regions
                    .iter()
                    .find(|r| r.id == opposite)
                    .unwrap()
                    .capture_tile;
                for (passage, crossing) in [(Passage::Dry, "bridge"), (Passage::NoBridge, "ford")] {
                    let route = Survey::paths(world, seat, passage)
                        .route(flag.x, flag.y)
                        .unwrap();
                    assert!(
                        route[crossing].as_u64().unwrap() > 0,
                        "{who}: {crossing} {route}"
                    );
                }
            }
            for market in &markets {
                assert!(
                    paths
                        .near(
                            market.tile_x,
                            market.tile_y,
                            market.footprint_tiles_x.unwrap_or(1),
                            market.footprint_tiles_y.unwrap_or(1),
                        )
                        .is_some(),
                    "{who}: market at {},{}",
                    market.tile_x,
                    market.tile_y
                );
            }
        }
    }
}
