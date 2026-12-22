//! Issue, append, turn back. A group acknowledgement alone doesn't prove
//! that the slow engine or the last archer came home with the vanguard.
use super::*;
use empire_contracts::generated::SimEvent;

#[test]
#[ignore = "per-id traces of a mixed column turning at and beyond the gate"]
fn no_surviving_member_keeps_the_old_waypoint_after_a_mixed_retreat() {
    for stage in ["leading", "through"] {
        let mut game = engine_with(|map| {
            map.placements.truncate(2);
            for y in 0..map.height {
                if (23..=26).contains(&y) {
                    map.placements.push(actor("palisade_gate", 25, y));
                } else {
                    for x in 24..=26 {
                        map.terrain[(y * map.width + x) as usize] = TerrainType::DeepWater;
                    }
                }
            }
            for y in [24, 25] {
                for (def, x) in [
                    ("knight", 20),
                    ("spearman", 18),
                    ("archer", 16),
                    ("battering_ram", 14),
                ] {
                    map.placements.push(actor(def, x, y));
                }
            }
        });
        let ids: Vec<_> = game
            .world()
            .entities
            .iter()
            .filter(|e| {
                matches!(
                    e.def_id.as_str(),
                    "knight" | "spearman" | "archer" | "battering_ram"
                )
            })
            .map(|e| e.id)
            .collect();
        assert_eq!(ids.len(), 8);
        game.step(&[advance(&ids, 38_500, 24_500)]);
        let mut follow = advance(&ids, 50_500, 28_500);
        if let SimCommand::Move { queued, .. } = &mut follow {
            *queued = Some(true);
        }
        game.step(&[follow]);
        assert!(
            ids.iter()
                .all(|&id| game.world().entities.get(id).unwrap().command_queue.len() == 1)
        );
        let crossed = |game: &Engine| {
            ids.iter()
                .filter(|&&id| game.world().entities.get(id).is_some_and(|e| e.x > 27_000))
                .count()
        };
        let goal = if stage == "leading" { 1 } else { ids.len() };
        for _ in 0..520 {
            if crossed(&game) >= goal {
                break;
            }
            game.step(&[]);
        }
        let who = crossed(&game);
        assert!(who >= goal);
        let beyond = game.world().tick;
        let turn: Vec<_> = ids
            .iter()
            .map(|&id| {
                let e = game.world().entities.get(id).unwrap();
                (id, e.x, e.y, e.hp)
            })
            .collect();
        game.step(&[advance(&ids, 10_500, 24_500)]);
        assert!(
            !game
                .world()
                .events
                .iter()
                .any(|e| matches!(e, SimEvent::CommandRejected { .. }))
        );
        for &id in &ids {
            let e = game.world().entities.get(id).unwrap();
            assert!(e.command_queue.is_empty(), "old waypoint remained for {id}");
        }
        for _ in 0..600 {
            game.step(&[]);
        }
        let mut missing = Vec::new();
        for (id, x, y, hp) in turn {
            let Some(e) = game.world().entities.get(id).filter(|e| e.hp > 0) else {
                eprintln!("turn={stage}, ID={id}, died after the order");
                missing.push(id);
                continue;
            };
            eprintln!(
                "turn={stage}, tick={beyond}, crossed={who}, ID={id} {}, ({x},{y},{hp}) -> ({},{},{}), queue={}",
                e.def_id,
                e.x,
                e.y,
                e.hp,
                e.command_queue.len()
            );
            if e.x >= 18_000 || !e.command_queue.is_empty() {
                missing.push(id);
            }
        }
        assert!(missing.is_empty(), "missed the return: {missing:?}");
    }
}
