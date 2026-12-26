use super::*;
use crate::nav::{LAND, SHALLOW};
use empire_contracts::generated::RulesetId;
use empire_contracts::map::{MapBridge, MapBridgeStyle, MapDocument, TerrainType};

fn map() -> NavGrid {
    let (width, height) = (37, 21);
    let map = MapDocument {
        format_version: 1,
        id: "hpa-fields".into(),
        name: "Bridge and partial chunks".into(),
        template_id: "open_plains".into(),
        seed: 7211,
        width,
        height,
        elevation: vec![0; (width * height) as usize],
        terrain: (0..width * height)
            .map(|i| {
                if (14..=16).contains(&(i % width)) {
                    TerrainType::ShallowWater
                } else {
                    TerrainType::Grass
                }
            })
            .collect(),
        player_starts: Vec::new(),
        placements: Vec::new(),
        territory: None,
        bridges: Some(vec![MapBridge {
            id: "bridge_x_13_9".into(),
            style: MapBridgeStyle::Wood,
            start_tile_x: 13,
            start_tile_y: 9,
            end_tile_x: 17,
            end_tile_y: 9,
            width_tiles: 3,
            deck_height_offset: 0.0,
        }]),
        triggers: Vec::new(),
    };
    let mut nav = NavGrid::for_ruleset(&map, Some(RulesetId::DesktopV1));
    nav.stamp_obstacle(33, 18, 1, 1, 1, None);
    nav
}

// Independent priority queue for both weighted and ordinary chunks.
fn reference(c: &Chunk, source: usize) -> [i16; chunk::CELLS] {
    let mut d = [-1; chunk::CELLS];
    d[source] = 0;
    let mut queue = BinaryHeap::from([Reverse((0, source))]);
    while let Some(Reverse((cost, tile))) = queue.pop() {
        if cost != d[tile] {
            continue;
        }
        for (dir, offset) in ADJACENT.into_iter().enumerate() {
            let next = tile.wrapping_add_signed(offset);
            if c.edges[tile] & (1 << dir) != 0 || c.open[next] == 0 {
                continue;
            }
            let new = cost + i16::from(c.open[tile].max(c.open[next]));
            if d[next] == -1 || new < d[next] {
                d[next] = new;
                queue.push(Reverse((new, next)));
            }
        }
    }
    d
}

#[test]
fn cached_portals_and_ordinary_tiles_match_shortest_paths() {
    let nav = map();
    for mask in [LAND, LAND | SHALLOW] {
        for id in 0..(nav.chunk_rows * nav.chunk_columns) as usize {
            let c = Chunk::new(&nav, id, 0, mask, None);
            if c.clear {
                assert!(c.distances(STRIDE + 1).is_none());
                continue;
            }
            let interior = (0..chunk::CELLS).step_by(11).filter(|&i| c.open[i] != 0);
            for source in interior.chain(c.portals.iter().map(|p| p.local)) {
                let field = c.distances(source).unwrap();
                assert_eq!(field, &reference(&c, source));
                assert!(std::ptr::eq(field, c.distances(source).unwrap()));
            }
        }
    }
}

#[test]
fn rerouting_refreshes_fields_for_teams_gates_ice_and_bridges() {
    let mut nav = map();
    let tiles = (nav.width * nav.height) as usize;
    let mut warm = HpaPathfinder::new(tiles);
    for step in 0..7 {
        match step {
            1 => nav.stamp_obstacle(6, 4, 1, 1, 1, Some(1)),
            2 => nav.stamp_bridge(14, 4, 3, 1, 1),
            3 => nav.stamp_bridge(14, 4, 3, 1, -1),
            4 => nav.set_winter_freeze(true),
            5 => nav.set_winter_freeze(false),
            6 => nav.stamp_obstacle(6, 4, 1, 1, -1, Some(1)),
            _ => {}
        }
        for team in [1, 2] {
            let domain = (LAND | SHALLOW, Some(team));
            // Same local tiles, different exact route keys; include a repeat.
            for offset in [step, step, step + 10] {
                let start = Vec2i {
                    x: 4500 + offset,
                    y: 4500,
                };
                let goal = Vec2i { x: 30500, y: 4500 };
                let path = warm.find_path(&nav, &start, &goal, domain, None, false);
                let cold =
                    HpaPathfinder::new(tiles).find_path(&nav, &start, &goal, domain, None, false);
                assert!(!path.is_empty());
                assert_eq!(path, cold, "step {step}, team {team}");
            }
            let c = warm.layers[&domain][0].as_ref().unwrap();
            let distance = |from, to| {
                let local = |x| c.local(nav.index(x, 4), nav.width);
                local_distance(local(from), local(to), c.distances(local(from)))
            };
            let closed = (1..6).contains(&step) && team != 1;
            assert_eq!(distance(4, 8), if closed { 6 } else { 4 });
            assert_eq!(distance(13, 15), if matches!(step, 2 | 4) { 2 } else { 4 });
        }
    }
}
