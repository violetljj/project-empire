use std::io;

use empire_contracts::{generated::SimCommand, map::MapDocument};
use empire_sim::{
    engine::World,
    math::{MILLI_TILE, dist_sq_big_int},
};

use super::Home;

const BUILDER: (i32, i32) = (3, -5);
const HOUSE: (i32, i32) = (4, -5);

pub(super) fn prepare(map: &mut MapDocument, home: Home) {
    home.clear(map, -7, -6, 8, 6);
    for (id, x, y) in [
        ("gold_mine", -5, 1),
        ("gold_mine", -6, 3),
        ("berry_bush", -1, 2),
        ("berry_bush", 1, 2),
        ("stone_mine", -2, 4),
        ("oak_tree", 6, 2),
        ("oak_tree", 6, 3),
    ] {
        home.place(map, id, -1, x, y);
    }
    // The opening kit supplies four more gatherers next to the berries and stone.
    for (x, y) in [(-5, 2), (-5, 3), (-4, 1), (5, 2), (5, 3), (6, 4), BUILDER] {
        home.place(map, "villager", 0, x, y);
    }
}

pub(super) fn orders(world: &World, home: Home) -> io::Result<Vec<SimCommand>> {
    let nodes: Vec<_> = world
        .entities
        .iter()
        .filter(|e| {
            e.owner_id == -1
                && matches!(
                    e.def_id.as_str(),
                    "oak_tree" | "gold_mine" | "stone_mine" | "berry_bush"
                )
        })
        .collect();
    world
        .entities
        .iter()
        .filter(|e| e.owner_id == 0 && e.def_id == "villager")
        .map(|worker| {
            if (
                worker.x / MILLI_TILE - home.x,
                worker.y / MILLI_TILE - home.y,
            ) == BUILDER
            {
                return Ok(SimCommand::Build {
                    player_id: 0,
                    queued: None,
                    builder_ids: vec![worker.id],
                    building_def_id: "house".into(),
                    tile_x: home.x + HOUSE.0,
                    tile_y: home.y + HOUSE.1,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                });
            }
            let target = nodes
                .iter()
                .min_by_key(|n| (dist_sq_big_int(worker.x, worker.y, n.x, n.y), n.id))
                .ok_or_else(|| io::Error::other("economy scene has no gatherable nodes"))?;
            Ok(SimCommand::Gather {
                player_id: 0,
                queued: None,
                entity_ids: vec![worker.id],
                resource_entity_id: target.id,
            })
        })
        .collect()
}
