//! The three gaps between four granaries are one, two and three tiles wide.
//! Count each villager once at the centre line, then wait for the formation
//! to come to rest on the far side. A crossing alone is not an arrival.
use empire_contracts::generated::{EntityActionState as Action, SimCommand, Vec2i};
use empire_sim::math::dist_milli;
use empire_sim::nav::{Axis, TravelProfile, clear_sweep};
use empire_sim::{content::ContentRegistry, engine::Engine};
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::sync::Arc;

#[test]
fn through_storehouse_row() {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    const TURN: i32 = 38;
    for (label, axis, delay, reverse, size) in [
        ("north", Axis::Y, None, false, 40),
        ("single", Axis::Y, None, false, 40),
        ("opposed", Axis::Y, Some(0), false, 40),
        ("east-west", Axis::X, Some(0), false, 40),
        ("staggered", Axis::Y, Some(10), false, 40),
        ("staggered-reverse", Axis::Y, Some(10), true, 40),
        ("approaching", Axis::Y, Some(25), false, 40),
        ("north-first", Axis::Y, Some(30), false, 40),
        ("south-first", Axis::Y, Some(30), true, 40),
        ("large", Axis::Y, Some(30), true, 48),
        ("recall", Axis::Y, None, false, 40),
    ] {
        let opposing = delay.is_some();
        let recall = label == "recall";
        let single = label == "single";
        let mut fixture: Value =
            serde_json::from_str(include_str!("../src/economy/fixtures/settlement.json")).unwrap();
        let config = &mut fixture["config"];
        config["ruleset"] = json!("desktop_v1");
        let map = &mut config["map"];
        map["width"] = json!(64);
        map["height"] = json!(64);
        map["terrain"] = json!(vec!["grass"; 4096]);
        map["elevation"] = json!(vec![1; 4096]);
        let mut placements = Vec::new();
        let mut place = |def: &str, along, across| {
            let p = axis.point(along, across);
            placements.push(
                json!({"ownerId":0,"defId":def,"tileX":p.x,"tileY":p.y,"facingMilliDeg":90000}),
            );
        };
        let posts: &[i32] = if single {
            &[35, 37, 39, 43, 45, 47]
        } else {
            &[36, 39, 43, 48]
        };
        for &across in posts {
            place("granary", 36, across);
        }
        for across in 39..47 {
            for along in 40..40 + size as i32 / 8 {
                place("villager", along, across);
                if opposing {
                    place("villager", 73 - along, across);
                }
            }
        }
        map["placements"] = json!(placements);
        let mut game = Engine::new(
            registry.clone(),
            serde_json::from_value(config.clone()).unwrap(),
        )
        .unwrap();
        game.install_gameplay_systems();
        let mut orders: Vec<SimCommand> = Vec::new();
        let mut tracked = Vec::new();
        for dir in [-1, 1] {
            let ids: Vec<_> = game
                .world()
                .entities
                .iter()
                .filter(|e| {
                    let along = axis.along(&Vec2i { x: e.x, y: e.y });
                    e.def_id == "villager" && (37000 - along) * dir > 0
                })
                .map(|e| e.id)
                .collect();
            if !ids.is_empty() {
                assert_eq!(ids.len(), size);
                let target = axis.point(37000 + dir * 8500, 42500);
                orders.push(
                    serde_json::from_value(
                        json!({"type":"move","playerId":0,"entityIds":ids,"target":target}),
                    )
                    .unwrap(),
                );
                tracked.extend(ids.into_iter().map(|id| {
                    let unit = game.world().entities.get(id).unwrap();
                    (
                        id,
                        dir,
                        false,
                        Vec2i {
                            x: unit.x,
                            y: unit.y,
                        },
                    )
                }));
            }
        }
        assert_eq!(tracked.len(), if opposing { 2 * size } else { size });
        if reverse {
            orders.reverse();
        }
        let rally = axis.point(44500, 39000);
        if recall {
            let mut back = orders[0].clone();
            let SimCommand::Move { target, .. } = &mut back else {
                unreachable!()
            };
            *target = rally.clone();
            orders.push(back);
        }
        let second_dir = if reverse { -1 } else { 1 };
        let mut crossing_order = [Vec::new(), Vec::new()];
        let mut runout = BTreeMap::<u32, (Vec2i, i64)>::new();
        let mut slots = Vec::new();
        let mut turned = 0;
        let mut bins = [[0; 5]; 2];
        let mut last = 0;
        let mut arrived = 0;
        let mut elapsed = 0;
        for tick in 0..=500 {
            if tick > 0 {
                let batch = match delay {
                    Some(0) if tick == 1 => orders.as_slice(),
                    _ if tick == 1 => &orders[..1],
                    _ if recall && tick == TURN + 1 => &orders[1..],
                    Some(d) if tick == d + 1 => &orders[1..],
                    _ => &[],
                };
                game.step(batch);
            }
            arrived = 0;
            for (id, dir, crossed, previous) in &mut tracked {
                let unit = game.world().entities.get(*id).unwrap();
                let fp = &game.world().get_def_for_entity(unit).footprint;
                let profile = TravelProfile {
                    mask: fp.passability_mask,
                    radius: fp.radius_milli.unwrap(),
                    team: Some(0),
                    excluded_tiles: None,
                };
                let next = Vec2i {
                    x: unit.x,
                    y: unit.y,
                };
                assert!(
                    clear_sweep(&game.world().nav, previous, &next, profile),
                    "wall collision {label}, tick={tick}, unit={id}, {previous:?} -> {next:?}"
                );
                if recall && tick == TURN + 1 {
                    let dx = next.x - previous.x;
                    let dy = next.y - previous.y;
                    if axis.along(&next) > axis.along(previous)
                        && dx * (rally.x - previous.x) + dy * (rally.y - previous.y) > 0
                    {
                        turned += 1;
                    }
                }
                let issued = if *dir == second_dir {
                    delay.unwrap_or(0)
                } else {
                    0
                };
                if !recall && tick == issued + 1 {
                    let slot = unit.march_goal.as_ref().unwrap();
                    slots.push((*dir, slot.x, slot.y));
                }
                if let Some((_, walked)) = runout.get_mut(id) {
                    *walked += dist_milli(previous.x, previous.y, next.x, next.y);
                }
                *previous = next;
                let delta = (axis.along(previous) - 37000) * *dir;
                let across = axis.across(previous);
                assert!(
                    !*crossed || delta >= 0,
                    "{label}: unit {id} doubled back at {tick}"
                );
                if !*crossed && delta >= 0 {
                    let gate = match across {
                        ..36000 => 0,
                        38000..39000 => 1,
                        41000..43000 => 2,
                        45000..48000 => 3,
                        50000.. => 4,
                        _ => panic!("walked into a wall: {},{}", unit.x, unit.y),
                    };
                    bins[usize::from(*dir > 0)][gate] += 1;
                    crossing_order[usize::from(*dir > 0)].push(*id);
                    runout.insert(*id, (previous.clone(), 0));
                    last = tick;
                    *crossed = true;
                }
                let near = if recall {
                    tick > TURN && delta < -3000 && (across - 39000).abs() < 6000
                } else {
                    delta > 4000 && (across - 42500).abs() < 6000
                };
                if near && unit.action == Action::Idle {
                    arrived += 1;
                }
            }
            elapsed = tick;
            if arrived == tracked.len() {
                break;
            }
        }
        println!(
            "{label} low,1,2,3,high: {bins:?}, crossed={} last_cross={last} arrived={arrived}/{} pending={} end_tick={elapsed}",
            tracked.iter().filter(|t| t.2).count(),
            tracked.len(),
            tracked.len() - arrived
        );
        assert_eq!(
            arrived,
            tracked.len(),
            "{label}: stranded on the approach or at a berth"
        );
        if !recall {
            let mut settled: Vec<_> = tracked
                .iter()
                .map(|(id, dir, _, _)| {
                    let slot = game
                        .world()
                        .entities
                        .get(*id)
                        .unwrap()
                        .march_goal
                        .as_ref()
                        .unwrap();
                    (*dir, slot.x, slot.y)
                })
                .collect();
            slots.sort_unstable();
            settled.sort_unstable();
            assert_eq!(settled, slots, "{label}: changed formation slots");

            // Follow the last quarter through each direction, not the highest
            // entity IDs. Charge only distance beyond a straight final leg.
            let mut excess = 0;
            let mut count = 0;
            for id in crossing_order
                .iter()
                .flat_map(|line| line.iter().rev().take(size / 4))
            {
                let (start, walked) = &runout[id];
                let unit = game.world().entities.get(*id).unwrap();
                excess += walked - dist_milli(start.x, start.y, unit.x, unit.y);
                count += 1;
            }
            assert!(
                excess < 700 * count,
                "{label}: rear detour {excess} for {count} units"
            );
        }
        // Allow order and steering changes without pinning an exact trajectory.
        if recall {
            assert!(
                turned >= 36,
                "only {turned}/40 reversed on the command tick"
            );
            assert_eq!(last, 0, "continued through the gate after recall");
            assert!(elapsed - TURN < 140, "reforming took too long");
        } else if single {
            assert_eq!(bins[0][2], size, "took the long way around the row");
            assert!(
                last < 300 && elapsed < 400,
                "queue backed up at the single opening"
            );
        } else if opposing {
            assert!(last < 300, "oncoming columns failed to separate");
            assert!(
                elapsed < 400,
                "{label}: laggard still moving after 20 seconds"
            );
            // Transposing the row mirrors which direction keeps right at the widest gap.
            let [wide, middle] = if axis == Axis::X { [1, 0] } else { [0, 1] };
            assert!(bins[wide][3] > bins[middle][3] && bins[middle][2] > bins[wide][2]);
            if axis == Axis::X {
                // The final straggler once took 450 ticks despite crossing by tick 210.
                assert!(elapsed <= 360, "{label}: still reforming at tick {elapsed}");
                // The two worst detours weren't among the last ten to cross.
                for (id, (start, walked)) in &runout {
                    let unit = game.world().entities.get(*id).unwrap();
                    let excess = walked - dist_milli(start.x, start.y, unit.x, unit.y);
                    assert!(excess < 6000, "{label}: unit {id} detoured {excess}");
                }
            }
        } else {
            assert!(last < 160, "formation funnelled into a single opening");
            assert!(bins[0][1] > 0 && bins[0][3] > bins[0][2]);
        }
    }
}
