//! Command-boundary checks on the shipped desktop rules. The fixtures
//! deliberately have no autonomous AI, so every turn can be traced to a
//! particular input rather than a military delegate.
use super::*;
use crate::input::{BattlefieldContext, frame::Frame, targeting::FormationLine};
use empire_contracts::generated::{MapBridge, MapBridgeStyle};
use glam::Vec3;

mod harvest;
mod turn;

fn actor(def: &str, x: i32, y: i32) -> MapEntityPlacement {
    MapEntityPlacement {
        def_id: def.to_owned(),
        owner_id: 0,
        tile_x: x,
        tile_y: y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}

fn visible(game: &EngineRunner) -> WorldView {
    let mut frame = WorldView {
        tick: game.engine().world().tick,
        ..Default::default()
    };
    game.write_view(&mut frame);
    frame
}

fn advance(ids: &[u32], x: i32, y: i32) -> SimCommand {
    SimCommand::Move {
        player_id: 0,
        entity_ids: ids.to_vec(),
        target: Vec2i { x, y },
        formation: None,
        queued: Some(false),
        line_end: None,
        facing_milli_deg: None,
    }
}

#[test]
fn reversing_the_line_reverses_the_front_and_keeps_the_supply_cart_out() {
    let game = EngineRunner::new(
        engine_with(|map| {
            map.placements.truncate(2);
            map.placements.extend([
                actor("spearman", 18, 17),
                actor("archer", 19, 17),
                actor("archer", 20, 17),
                actor("spearman", 18, 16),
                actor("spearman", 19, 16),
                actor("trade_cart", 20, 16),
            ]);
        }),
        0,
    );
    let view = visible(&game);
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&view, &ctx);
    let ids: Vec<_> = view
        .entities
        .iter()
        .filter(|e| e.owner_id == 0 && e.y >= 15_000 && e.y < 18_000)
        .map(|e| e.id)
        .collect();
    let pos = |x| Vec3::new(x, 0., 24.);
    let mut angles = Vec::new();
    for (a, b) in [(17., 19.), (19., 17.)] {
        let order = FormationLine::from_drag(&frame, pos(a), pos(b)).unwrap();
        let (start, end) = order.endpoints();
        let slots = line_slots(&view, &ids, start, end);
        let members: Vec<_> = slots.iter().map(|(id, _)| *id).collect();
        assert_eq!(members.len(), 5);
        assert!(
            members
                .iter()
                .all(|id| frame.by_id(*id).unwrap().def_id != "trade_cart")
        );
        assert!(
            slots.iter().any(|(_, p)| (p.y - 24.).abs() > 0.1),
            "a short front needs more than one rank"
        );
        if let SimCommand::Move {
            facing_milli_deg: Some(angle),
            ..
        } = order.order(0, members, false, false)
        {
            angles.push(angle);
        }
    }
    assert_eq!(angles, [90_000, 270_000]);
}

// Longer physical clearance checks, including slow siege and commercial
// agents, are run separately from the sub-second command-card tests.
#[test]
#[ignore = "desktop trace: 4 narrow crossings, up to 2,400 physics ticks"]
fn mixed_traffic_exits_the_known_bridge_gate_arcade_and_tree_lane() {
    let mut blocked = Vec::new();
    for kind in ["bridge", "gate", "market", "trees"] {
        let mut game = engine_with(|map| {
            map.placements.truncate(2);
            let bridge = kind == "bridge";
            for y in 0..map.height {
                if bridge || !(23..27).contains(&y) {
                    for x in 23..26 {
                        map.terrain[(y * map.width + x) as usize] = TerrainType::DeepWater;
                    }
                }
            }
            if bridge {
                map.bridges = Some(vec![MapBridge {
                    id: "two-lanes".into(),
                    style: MapBridgeStyle::Wood,
                    start_tile_x: 22,
                    start_tile_y: 24,
                    end_tile_x: 26,
                    end_tile_y: 24,
                    width_tiles: 2,
                    deck_height_offset: 0.,
                }]);
            } else if kind == "market" {
                map.placements.push(MapEntityPlacement {
                    footprint_tiles_x: Some(3),
                    footprint_tiles_y: Some(4),
                    ..actor("market", 23, 23)
                });
            } else {
                for y in [23, 26] {
                    for x in 23..26 {
                        map.placements.push(MapEntityPlacement {
                            owner_id: -1,
                            ..actor("pine_tree", x, y)
                        });
                    }
                }
                if kind == "gate" {
                    map.placements.extend([
                        actor("palisade_gate", 24, 24),
                        actor("palisade_gate", 24, 25),
                    ]);
                }
            }
            map.placements.extend([
                actor("battering_ram", 18, 24),
                actor("trade_cart", 31, 25),
                actor("spearman", 16, 24),
            ]);
        });
        let id = |def: &str| {
            game.world()
                .entities
                .iter()
                .find(|e| e.def_id == def)
                .unwrap()
                .id
        };
        let ids = [id("battering_ram"), id("trade_cart"), id("spearman")];
        game.step(&[
            advance(&ids[0..1], 32_500, 24_500),
            advance(&ids[1..2], 17_500, 25_500),
            advance(&ids[2..], 30_500, 24_500),
        ]);
        let mut arrived = [0; 3];
        let mut held = [0; 3];
        let mut longest = [0; 3];
        let mut previous = [(0, 0); 3];
        for tick in 1..=600 {
            for (i, &id) in ids.iter().enumerate() {
                let e = game.world().entities.get(id).unwrap();
                if (23_000..26_000).contains(&e.x) {
                    assert!(
                        (24_000..26_000).contains(&e.y),
                        "{kind} {id} entered a closed tile: {},{}",
                        e.x,
                        e.y
                    );
                }
                if arrived[i] != 0 {
                    continue;
                }
                if (i == 1 && e.x < 22_000) || (i != 1 && e.x > 27_000) {
                    arrived[i] = tick
                }
                let point = (e.x, e.y);
                if point == previous[i] {
                    held[i] += 1
                } else {
                    held[i] = 0
                }
                longest[i] = longest[i].max(held[i]);
                previous[i] = point;
            }
            if !arrived.contains(&0) {
                break;
            }
            game.step(&[]);
        }
        eprintln!(
            "route={kind}, IDs ram/cart/spear {ids:?}, exited at {arrived:?}, stopped ticks {longest:?}, exit positions {previous:?}"
        );
        if arrived.contains(&0) {
            blocked.push(kind)
        }
    }
    assert!(blocked.is_empty(), "unresolved crossing: {blocked:?}");
}

#[test]
#[ignore = "desktop trace: real ram blow and both infantry ranks through the breach"]
fn breach_opens_only_after_the_hit_and_the_rear_rank_can_follow() {
    let mut game = engine_with(|map| {
        map.placements.truncate(2);
        for y in 0..map.height {
            if y != 24 {
                map.terrain[(y * map.width + 24) as usize] = TerrainType::DeepWater
            }
        }
        map.placements.extend([
            actor("battering_ram", 21, 24),
            actor("spearman", 19, 24),
            actor("spearman", 17, 24),
        ]);
    });
    let by_def = |def: &str| {
        game.world()
            .entities
            .iter()
            .filter(|e| e.def_id == def)
            .map(|e| e.id)
            .collect::<Vec<_>>()
    };
    let ram = by_def("battering_ram")[0];
    let foot = by_def("spearman");
    assert_eq!(foot.len(), 2);
    let wall = game
        .world_mut()
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                owner_id: 1,
                ..actor("palisade_wall", 24, 24)
            },
            true,
        )
        .unwrap();
    game.world_mut().update_fog();
    // A late-siege wall with one hit remaining: do not remove its nav stamp
    // by hand. A real attack, destruction and publication must do that.
    game.world_mut().entities.get_mut(wall).unwrap().hp = 1;
    let mut game = EngineRunner::new(game, 0);
    let access = |game: &EngineRunner| {
        KnownGround::new(&visible(game))
            .unwrap()
            .access(Vec2::new(24.5, 24.5), 0.3)
    };
    assert_eq!(access(&game), Access::Blocked);
    game.tick(&[SimCommand::AttackTarget {
        player_id: 0,
        entity_ids: vec![ram],
        queued: None,
        target_entity_id: wall,
    }]);
    for _ in 0..160 {
        if game
            .engine()
            .world()
            .entities
            .get(wall)
            .is_none_or(|e| e.hp <= 0)
        {
            break;
        }
        game.tick(&[]);
    }
    assert_eq!(access(&game), Access::Clear);
    let breach = game.engine().world().tick;
    game.tick(&[
        advance(&[ram], 20_500, 21_500),
        advance(&foot, 30_500, 24_500),
    ]);
    let mut passed = [0; 2];
    for _ in 0..400 {
        for (i, &id) in foot.iter().enumerate() {
            let world = game.engine().world();
            let e = world.entities.get(id).unwrap();
            if (24_000..25_000).contains(&e.x) {
                assert_eq!(e.y / 1000, 24)
            }
            if e.x > 25_000 && passed[i] == 0 {
                passed[i] = world.tick
            }
        }
        if !passed.contains(&0) {
            break;
        }
        game.tick(&[]);
    }
    eprintln!(
        "wall={wall}, ram={ram}, breach tick={breach}, soldiers={foot:?}, entered at={passed:?}"
    );
    assert!(!passed.contains(&0));
}
