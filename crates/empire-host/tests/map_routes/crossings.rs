//! One controlled march per simulation. Movement, slopes, shallow speed,
//! prior obstacles and wildlife remain active; other players do not issue orders.
use super::*;
use empire_contracts::generated::{CombatStance, MapEntityPlacement, SimCommand, SimEvent};

fn nearby_flag(w: &World) -> Vec2i {
    let map = &w.map;
    map.territory
        .as_ref()
        .unwrap()
        .regions
        .iter()
        .map(|r| &r.capture_tile)
        .min_by_key(|p| (p.x - map.width / 2).pow(2) + (p.y - map.height / 2).pow(2))
        .unwrap()
        .clone()
}

fn waypoint(paths: &Survey<'_>, flag: &Vec2i, passage: Passage) -> Option<Vec2i> {
    let mut i = paths.near(flag.x, flag.y, 1, 1)?;
    let nav = &paths.world.nav;
    let width = paths.world.map.width as usize;
    let mut route = Vec::new();
    while paths.parent[i] != usize::MAX {
        let use_tile = match passage {
            Passage::Dry => nav.is_bridge_tile(i),
            Passage::NoBridge => nav.is_unfrozen_shallows(i),
            Passage::Any => false,
        };
        if use_tile {
            route.push(center((i % width) as i32, (i / width) as i32));
        }
        i = paths.parent[i];
    }
    route.get(route.len() / 2).cloned()
}

pub(super) fn deploy(game: &mut Engine, seat: i32, def: &str, start: Vec2i) -> u32 {
    game.world_mut()
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: seat,
                tile_x: start.x,
                tile_y: start.y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

fn walk(
    game: &mut Engine,
    seat: i32,
    def: &str,
    flag: &Vec2i,
    via: Passage,
    rendezvous: &Vec2i,
) -> Value {
    let paths = Survey::paths(game.world(), seat, via);
    let start = paths.origin.clone();
    let waypoint = waypoint(&paths, rendezvous, via);
    let mut points = waypoint.clone().into_iter().collect::<Vec<_>>();
    points.push(center(flag.x, flag.y));
    if via == Passage::Any {
        points.push(center(start.x, start.y));
    }
    let id = deploy(game, seat, def, start);
    let before = game.world().entities.get(id).unwrap().hp;
    let mut ticks = 0;
    let mut on_bridge = 0;
    let mut on_ford = 0;
    let mut river_log = Vec::new();
    let mut previous_surface = None;
    let mut last = (0, 0);
    let mut furthest = 0;
    let mut failures = 0;
    let mut stall = 0;
    let mut arrived = false;
    let mut distance = 0;
    let mut killed = false;
    let mut outbound = None;
    let mut seen = None;
    let mut contact = None;
    for (leg, target) in points.into_iter().enumerate() {
        arrived = false;
        let order = SimCommand::Move {
            player_id: seat,
            entity_ids: vec![id],
            queued: None,
            target: target.clone(),
            line_end: None,
            facing_milli_deg: None,
            formation: None,
        };
        for t in 0..2600 {
            game.step(if t == 0 {
                std::slice::from_ref(&order)
            } else {
                &[]
            });
            ticks += 1;
            let w = game.world();
            failures += w
                .events
                .iter()
                .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
                .count();
            let Some(actor) = w.entities.get(id).filter(|e| e.hp > 0) else {
                killed = true;
                break;
            };
            let at = w.nav.index(actor.x / 1000, actor.y / 1000);
            if actor.hp < actor.max_hp && contact.is_none() {
                contact = Some(ticks);
            }
            if seen.is_none() && w.is_visible(seat, flag.x, flag.y) {
                seen = Some(ticks);
            }
            let bridge = w.nav.is_bridge_tile(at);
            let ford = w.nav.is_unfrozen_shallows(at);
            on_bridge += usize::from(bridge);
            on_ford += usize::from(ford);
            if flag != rendezvous {
                let surface = if bridge {
                    Some("bridge")
                } else if ford {
                    Some("ford")
                } else {
                    None
                };
                if surface != previous_surface
                    && let Some(kind) = surface
                {
                    river_log.push(json!({"tick":ticks,"kind":kind,"x":actor.x,"y":actor.y}));
                }
                previous_surface = surface;
            }
            let current = (actor.x, actor.y);
            if current == last {
                stall += 1
            } else {
                stall = 0
            }
            furthest = furthest.max(stall);
            last = current;
            let dx = i64::from(actor.x - target.x);
            let dy = i64::from(actor.y - target.y);
            distance = (dx * dx + dy * dy).isqrt();
            if distance <= 1100 {
                arrived = true;
                break;
            }
            if stall > 240 {
                break;
            }
        }
        if !arrived {
            break;
        }
        if via == Passage::Any && leg == 0 {
            outbound = Some(ticks);
        }
    }
    let remaining = game.world().entities.get(id).map_or(0, |e| e.hp.max(0));
    let mut result = json!({"seat":seat,"def":def,"target":flag,"via":waypoint,"ticks":ticks,"arrived":arrived,"killed":killed,"lost":before-remaining,
        "flagSeen":seen,"firstHit":contact,"outbound":outbound,
        "bridgeTicks":on_bridge,"fordTicks":on_ford,"idleMax":furthest,"rejected":failures,"distanceLeft":distance});
    if flag != rendezvous {
        result["surfaces"] = river_log.into();
    }
    result
}

fn sentries(game: &mut Engine, seat: i32, flag: &Vec2i) {
    let paths = Survey::paths(game.world(), seat, Passage::Dry);
    let at = waypoint(&paths, flag, Passage::Dry).expect("the bridge");
    let positions: Vec<_> = [(-1, -1), (0, -1), (-1, 1), (0, 1)]
        .into_iter()
        .map(|(dx, dy)| {
            game.world()
                .nav
                .find_nearest_walkable_tile(at.x / 1000 + dx, at.y / 1000 + dy, MASK, 4, None)
                .unwrap()
        })
        .collect();
    let ids = positions
        .into_iter()
        .map(|p| deploy(game, 1 - seat, "archer", p))
        .collect();
    game.step(&[SimCommand::SetStance {
        player_id: 1 - seat,
        entity_ids: ids,
        queued: None,
        stance: CombatStance::StandGround,
    }]);
    assert!(
        !game
            .world()
            .events
            .iter()
            .any(|e| matches!(e, SimEvent::CommandRejected { .. }))
    );
}

#[test]
#[ignore = "controlled physical marches on real maps; run single-threaded"]
fn bridge_and_ford_against_the_same_flag_then_a_longwater_relay() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        for (name, routes) in [
            (
                "twin_river_crossings",
                vec![("bridge", Passage::Dry), ("ford", Passage::NoBridge)],
            ),
            ("longwater_demesne", vec![("road", Passage::Any)]),
        ] {
            let map = atlas.iter().find(|m| m.id == name).unwrap();
            for seed in PAIRS {
                for seat in 0..2 {
                    for (route, passage) in &routes {
                        for defended in [false, true] {
                            if defended && *passage == Passage::Any {
                                continue;
                            }
                            for unit in ["scout_cavalry", "spearman", "battering_ram"] {
                                let mut game = opening(&content, map, 2, seed, false, BASE);
                                let target = nearby_flag(game.world());
                                if defended {
                                    sentries(&mut game, seat, &target);
                                }
                                let mut result =
                                    walk(&mut game, seat, unit, &target, *passage, &target);
                                result["map"] = name.into();
                                result["route"] = (*route).into();
                                result["seed"] = seed.into();
                                result["defended"] = defended.into();
                                println!("MARCH {result}");
                                assert_eq!(result["rejected"], 0);
                            }
                        }
                    }
                }
            }
        }
    });
}

// Same first bridge / ford and sentries as the central flag run above.
// Only the final target changes. Reaching the opposing bank might involve
// another bridge even after starting through the shallows.
#[test]
#[ignore = "twin river rear approach, 72 marches paired with the central flag"]
fn twin_river_back_line_via_the_same_first_crossing() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas
            .iter()
            .find(|m| m.id == "twin_river_crossings")
            .unwrap();
        for seed in PAIRS {
            for seat in 0..2 {
                for defended in [false, true] {
                    let mut initial = opening(&content, map, 2, seed, false, BASE);
                    let center = nearby_flag(initial.world());
                    let w = initial.world();
                    let exit = Survey::paths(w, 1 - seat, Passage::Any).origin;
                    let distance = |at: &Vec2i| (exit.x - at.x).pow(2) + (exit.y - at.y).pow(2);
                    let region = w
                        .map
                        .territory
                        .as_ref()
                        .unwrap()
                        .regions
                        .iter()
                        .filter(|r| distance(&r.capture_tile) > 16)
                        .min_by_key(|r| distance(&r.capture_tile))
                        .unwrap();
                    let name = region.name.clone();
                    let target = region.capture_tile.clone();
                    assert!(distance(&target) <= 14 * 14);
                    if defended {
                        sentries(&mut initial, seat, &center);
                    }
                    let hash = initial.state_hash();
                    for (route, passage) in [("bridge", Passage::Dry), ("ford", Passage::NoBridge)]
                    {
                        for unit in ["scout_cavalry", "spearman", "battering_ram"] {
                            let mut game = Engine::from_save(
                                Arc::clone(&content),
                                initial.capture_save().unwrap(),
                            )
                            .unwrap();
                            assert_eq!(game.state_hash(), hash);
                            let mut result = walk(&mut game, seat, unit, &target, passage, &center);
                            result["name"] = json!(name);
                            result["branchHash"] = json!(hash);
                            result["route"] = route.into();
                            result["seed"] = seed.into();
                            result["defended"] = defended.into();
                            println!("REAR {result}");
                            assert_eq!(result["rejected"], 0);
                            assert!(result["via"].is_object());
                        }
                    }
                }
            }
        }
    });
}
