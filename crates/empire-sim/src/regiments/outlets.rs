//! Choose a usable side of the producer, not a pocket between its walls and the map edge.
use crate::{
    math::MILLI_TILE,
    nav::{NavGrid, TravelProfile, clear_sweep},
};
use empire_contracts::generated::Vec2i;

/// Only classify actual doors. This is a bounded probe for room to form up,
/// not a new pathfinder: the destination must still have a clear sweep from a
/// retained door. If every yard is small, prefer the largest legal yard.
pub(super) fn prefer_room(nav: &NavGrid, profile: TravelProfile<'_>, exits: &mut Vec<Vec2i>) {
    prefer_room_by(exits, |a, b| clear_sweep(nav, a, b, profile));
}

pub(crate) const ROOM: usize = 32;

// The planning side supplies only surfaces visible to that player.
pub(crate) fn prefer_room_by(exits: &mut Vec<Vec2i>, clear: impl Fn(&Vec2i, &Vec2i) -> bool) {
    if exits.len() < 2 {
        return;
    }
    let mut sizes = vec![0; exits.len()];
    let mut queue = Vec::with_capacity(ROOM);
    for (i, door) in exits.iter().enumerate() {
        if sizes[i] != 0 {
            continue;
        }
        queue.clear();
        queue.push(door.clone());
        let mut cursor = 0;
        while cursor < queue.len() && queue.len() < ROOM {
            let here = queue[cursor].clone();
            cursor += 1;
            for (dx, dy) in [(0, -1), (1, 0), (0, 1), (-1, 0)] {
                let next = Vec2i {
                    x: here.x + dx * MILLI_TILE,
                    y: here.y + dy * MILLI_TILE,
                };
                if !queue.contains(&next) && clear(&here, &next) {
                    queue.push(next);
                    if queue.len() == ROOM {
                        break;
                    }
                }
            }
        }
        for (door, size) in exits.iter().zip(&mut sizes) {
            if queue.contains(door) {
                *size = queue.len();
            }
        }
    }
    let best = sizes.iter().copied().max().unwrap_or(0);
    let mut scores = sizes.into_iter();
    exits.retain(|_| scores.next() == Some(best));
}

#[cfg(test)]
mod tests {
    use super::super::{spawn_tiles, tests::barracks_fixture_for};

    #[test]
    fn tree_pocket_is_not_a_mustering_ground() {
        let (mut engine, camp) = barracks_fixture_for(|_| {});
        let w = engine.world_mut();
        let plan = |w: &crate::engine::World| {
            spawn_tiles(w, camp, 0, w.definition(0, "spearman").unwrap(), 8, 6, &[])
        };
        // 4x3 barracks at (10,8). Boxing in the preferred south edge leaves
        // eight perfectly walkable but completely disconnected spawning cells.
        assert_eq!((plan(w)[0].x, plan(w)[0].y), (12, 11));
        for (x, y, width, height) in [(9, 11, 1, 2), (14, 11, 1, 2), (9, 13, 6, 1)] {
            w.nav.stamp_obstacle(x, y, width, height, 1, None);
        }
        let tiles = plan(w);
        assert_eq!(tiles.len(), 8);
        assert!(
            tiles
                .iter()
                .all(|p| !(10..14).contains(&p.x) || !(11..13).contains(&p.y))
        );
        // Open one side. The same cells become useful again, with no stale cache.
        w.nav.stamp_obstacle(9, 11, 1, 2, -1, None);
        assert_eq!((plan(w)[0].x, plan(w)[0].y), (12, 11));
    }

    #[test]
    fn an_enemy_at_the_door_is_not_a_threat_during_a_treaty() {
        let (mut engine, camp) = barracks_fixture_for(|cfg| {
            let mut rival = cfg.players[0].clone();
            rival.player_id = 1;
            rival.team = 1;
            cfg.players.push(rival);
            cfg.reveal_mode = Some(empire_contracts::generated::RevealMode::Visible);
            cfg.map.placements.push(
                serde_json::from_value(serde_json::json!({
                    "defId": "militia", "ownerId": 1, "tileX": 12, "tileY": 12
                }))
                .unwrap(),
            );
        });
        let w = engine.world_mut();
        w.update_fog();
        let south = |w: &crate::engine::World| {
            let plan = spawn_tiles(w, camp, 0, w.definition(0, "militia").unwrap(), 1, 5, &[]);
            (plan[0].x, plan[0].y) == (12, 11)
        };
        w.treaty_remaining_ticks = 100;
        assert!(south(w));
        w.treaty_remaining_ticks = 0;
        assert!(!south(w));
        w.players.get_mut(&0).unwrap().truces.insert(1, 100);
        assert!(w.player_view(0).unwrap().other_players[0].has_truce);
        assert!(south(w));
    }

    #[test]
    fn never_jump_a_sealed_wall_to_fill_the_company() {
        let (mut engine, camp) = barracks_fixture_for(|_| {});
        let w = engine.world_mut();
        for (x, y, width, height) in [(9, 7, 6, 1), (9, 8, 1, 4), (14, 8, 1, 4), (9, 12, 6, 1)] {
            w.nav.stamp_obstacle(x, y, width, height, 1, None);
        }
        let before = w.entities.next_id();
        assert_eq!(
            super::super::spawn_trained(w, camp, 0, "spearman"),
            Some(false)
        );
        assert_eq!(w.entities.next_id(), before);
        let tiles = spawn_tiles(w, camp, 0, w.definition(0, "militia").unwrap(), 1, 5, &[]);
        assert_eq!((tiles[0].x, tiles[0].y), (12, 11));
    }
}
