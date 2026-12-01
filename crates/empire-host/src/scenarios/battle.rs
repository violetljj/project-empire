use std::io;

use empire_contracts::{generated::SimCommand, map::MapDocument};
use empire_sim::{engine::World, math::dist_sq_big_int};

use super::Home;

pub(super) fn prepare(map: &mut MapDocument, home: Home) {
    home.clear(map, -2, 5, 9, 11);
    for side in 0..2 {
        for rank in 0..4 {
            let troop = if rank < 2 { "spearman" } else { "archer" };
            let x = if side == 0 { 3 - rank } else { 4 + rank };
            for row in 5..10 {
                home.place(map, troop, side, x, row);
            }
        }
    }
}

pub(super) fn orders(world: &World) -> io::Result<Vec<SimCommand>> {
    let troops: Vec<_> = world
        .entities
        .iter()
        .filter(|e| matches!(e.def_id.as_str(), "spearman" | "archer"))
        .collect();
    troops
        .iter()
        .map(|unit| {
            let target = troops
                .iter()
                .filter(|e| e.owner_id != unit.owner_id)
                .min_by_key(|e| (dist_sq_big_int(unit.x, unit.y, e.x, e.y), e.id))
                .ok_or_else(|| io::Error::other("battle scene has no opposing army"))?;
            Ok(SimCommand::AttackTarget {
                player_id: unit.owner_id,
                queued: None,
                entity_ids: vec![unit.id],
                target_entity_id: target.id,
            })
        })
        .collect()
}
