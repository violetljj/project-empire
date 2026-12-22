//! No edits to terrain, waypoints or speed. Choose at most one known
//! landmark as a rendezvous, then let normal movement pick the trail.
use super::{
    crossings::deploy,
    gates::{distance, rush},
    *,
};
use empire_contracts::generated::{RegionValueKind, SimEvent};

#[path = "forest/column.rs"]
mod column;
#[path = "forest/meeting.rs"]
mod meeting;

fn run(game: &mut Engine, seat: i32, unit: &str, route: &str) -> Value {
    let w = game.world();
    let paths = Survey::paths(w, seat, Passage::Any);
    let start = paths.origin.clone();
    let flags = &w.map.territory.as_ref().unwrap().regions;
    let central = flags
        .iter()
        .min_by_key(|r| {
            (r.capture_tile.x - w.map.width / 2).pow(2)
                + (r.capture_tile.y - w.map.height / 2).pow(2)
        })
        .unwrap();
    let pass = center(central.capture_tile.x, central.capture_tile.y);
    let pasture = flags
        .iter()
        .filter(|r| {
            r.values
                .iter()
                .any(|v| v.kind == RegionValueKind::NeutralCity)
        })
        .min_by_key(|r| {
            paths
                .near(r.capture_tile.x, r.capture_tile.y, 1, 1)
                .map_or(UNREACHED, |i| paths.costs[i])
        })
        .expect("one of the trading districts");
    let flank = center(pasture.capture_tile.x, pasture.capture_tile.y);
    let target = w
        .map
        .player_starts
        .iter()
        .find(|s| s.player_index == 1 - seat)
        .unwrap();
    let toward = |v, other| if v < other { v + 9 } else { v - 9 };
    let end = w
        .nav
        .find_nearest_walkable_tile(
            toward(target.tile_x, start.x),
            toward(target.tile_y, start.y),
            MASK,
            5,
            Some(w.players[&seat].team),
        )
        .unwrap();
    let goal = center(end.x, end.y);
    let via = match route {
        "pass" => Some(&pass),
        "pasture" => Some(&flank),
        _ => None,
    };
    let side = pasture.name.clone();
    let id = deploy(game, seat, unit, start.clone());
    let mut orders = vec![rush(seat, id, via.unwrap_or(&goal).clone())];
    let mut last = center(start.x, start.y);
    let mut meters = 0;
    let mut nearest_pass = UNREACHED;
    let mut nearest_flank = UNREACHED;
    let mut through = None;
    let mut arrival = None;
    let mut down = None;
    let mut stalled = 0;
    let mut longest = 0;
    let mut refused = 0;
    for tick in 1..=2800 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        refused += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        let Some(actor) = w.entities.get(id).filter(|e| e.hp > 0) else {
            down = Some(tick);
            break;
        };
        let delta = distance(actor.x, actor.y, &last);
        meters += delta;
        stalled = if delta == 0 { stalled + 1 } else { 0 };
        longest = longest.max(stalled);
        last = Vec2i {
            x: actor.x,
            y: actor.y,
        };
        nearest_pass = nearest_pass.min(distance(actor.x, actor.y, &pass));
        nearest_flank = nearest_flank.min(distance(actor.x, actor.y, &flank));
        if let Some(mark) = via
            && through.is_none()
        {
            if distance(actor.x, actor.y, mark) <= 1500 {
                through = Some(tick);
                orders.push(rush(seat, id, goal.clone()));
            }
        } else if distance(actor.x, actor.y, &goal) <= 1500 {
            arrival = Some(tick);
            break;
        }
    }
    json!({"seat":seat,"unit":unit,"route":route,"side":side,"start":start,
        "pass":pass,"pasture":flank,"goal":goal,"arrival":arrival,"distance":meters,
        "through":through,"nearestPass":nearest_pass,"nearestPasture":nearest_flank,
        "down":down,"stalled":longest,"refused":refused})
}

#[test]
#[ignore = "Blackwood open march, stone pass or local pasture: 36 independent real walks"]
fn blackwood_march_free_or_via_the_pass_or_pasture() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let mut refused = 0;
        for seed in PAIRS {
            let initial = opening(&pack, map, 2, seed, false, BASE);
            let hash = initial.state_hash();
            for seat in [0, 1] {
                for unit in ["scout_cavalry", "spearman"] {
                    for route in ["free", "pass", "pasture"] {
                        let mut game =
                            Engine::from_save(Arc::clone(&pack), initial.capture_save().unwrap())
                                .unwrap();
                        assert_eq!(hash, game.state_hash());
                        let mut data = run(&mut game, seat, unit, route);
                        data["seed"] = seed.into();
                        data["branchHash"] = json!(hash);
                        println!("FOREST {data}");
                        refused += data["refused"].as_u64().unwrap();
                    }
                }
            }
        }
        assert_eq!(refused, 0);
    });
}

// The last tree at the western bend blocks the right-hand lane, not the
// whole opening. Following the old approach waypoint used to make a scout
// and spearman spin forever with nonzero velocity and zero recovery attempts.
#[test]
fn both_movers_clear_the_western_bend_without_a_second_click() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let initial = opening(&pack, map, 2, 160294, false, BASE);
        let start = Survey::paths(initial.world(), 0, Passage::Any).origin;
        let goal = center(4, 48);
        for unit in ["scout_cavalry", "spearman"] {
            let mut game =
                Engine::from_save(Arc::clone(&pack), initial.capture_save().unwrap()).unwrap();
            let id = deploy(&mut game, 0, unit, start.clone());
            game.step(&[rush(0, id, goal.clone())]);
            let mut remaining = i32::MAX;
            for _ in 0..800 {
                let w = game.world();
                let actor = w.entities.get(id).unwrap();
                assert!(actor.hp > 0);
                remaining = distance(actor.x, actor.y, &goal);
                if remaining <= 1500 {
                    break;
                }
                game.step(&[]);
            }
            assert!(
                remaining <= 1500,
                "{unit}: still {remaining} milli-tiles from the pasture"
            );
        }
    });
}

/// Set EMPIRE_PASTURE_TRACE to an existing, empty output directory to
/// preserve the two MessagePack resume points for the isolated lab.
fn snapshot(game: &Engine, unit: &str) {
    use std::io::Write;
    let Some(path) = std::env::var_os("EMPIRE_PASTURE_TRACE") else {
        return;
    };
    let path = std::path::PathBuf::from(path).join(format!("{}-{}.mpk", unit, game.world().tick));
    let mut file = std::fs::File::create_new(path).unwrap();
    file.write_all(&rmp_serde::to_vec_named(&game.capture_save().unwrap()).unwrap())
        .unwrap();
}

#[test]
#[ignore = "single western pasture detour, full resume points and destination pressure"]
fn replay_western_pasture() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let initial = opening(&pack, map, 2, 160294, false, BASE);
        let w = initial.world();
        let survey = Survey::paths(w, 0, Passage::Any);
        let start = survey.origin.clone();
        let goal = center(4, 48);
        let mut i = survey.near(4, 48, 1, 1).unwrap();
        let mut alternatives = Vec::new();
        let width = w.map.width as usize;
        while survey.parent[i] != usize::MAX {
            alternatives.push(center((i % width) as i32, (i / width) as i32));
            i = survey.parent[i];
        }
        let mid = &alternatives[alternatives.len() / 2];
        let raw = w
            .nav
            .find_path(&center(start.x, start.y), &goal, MASK, None, Some(1), false);
        println!(
            "TRACE {}",
            json!({"origin":start,"goal":goal,"raw":raw,"alternative":mid})
        );
        for unit in ["scout_cavalry", "spearman"] {
            for split in [false, true] {
                let mut game =
                    Engine::from_save(Arc::clone(&pack), initial.capture_save().unwrap()).unwrap();
                let id = deploy(&mut game, 0, unit, start.clone());
                let mut via = split.then_some(mid);
                let mut orders = vec![rush(0, id, via.unwrap_or(&goal).clone())];
                let mut arrival = None;
                let mut turn = None;
                let mut cleared = None;
                for _ in 0..1600 {
                    game.step(&orders);
                    orders.clear();
                    let w = game.world();
                    let actor = w.entities.get(id).unwrap();
                    let tick = w.tick;
                    if !split && matches!(tick, 2 | 1000) {
                        snapshot(&game, unit);
                    }
                    let remaining = distance(actor.x, actor.y, &goal);
                    if actor.y >= 30_500 && cleared.is_none() {
                        cleared = Some(tick);
                    }
                    if tick == 2
                        || tick.is_multiple_of(40)
                        || (75..=250).contains(&tick)
                        || (990..=1010).contains(&tick)
                    {
                        println!(
                            "STEP {}",
                            json!({"unit":unit,"id":id,"tick":tick,"split":split,
                            "pos":[actor.x,actor.y],"action":actor.action,"remaining":remaining,
                            "plan":actor.waypoints_revision,"points":actor.waypoints})
                        );
                    }
                    if let Some(mark) = via
                        && distance(actor.x, actor.y, mark) <= 1500
                    {
                        turn = Some(tick);
                        via = None;
                        orders.push(rush(0, id, goal.clone()));
                    }
                    if remaining <= 1500 && arrival.is_none() {
                        arrival = Some(tick);
                    }
                    if arrival.is_some() && tick >= 1000 {
                        break;
                    }
                }
                println!(
                    "VISIT {}",
                    json!({"unit":unit,"split":split,"arrival":arrival,"cleared":cleared,"turn":turn})
                );
            }
        }
    });
}
