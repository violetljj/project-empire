//! A defender cannot both occupy a pass and park at the mine. Compare
//! alternative entries, not instantaneous raids spawned on the workplace.
use super::{
    crossings::deploy,
    districts::{market_site, place_mine},
    *,
};
use empire_contracts::generated::{CombatStance, SimCommand, SimEvent};

pub(super) fn hp(w: &World, id: u32) -> i32 {
    w.entities.get(id).map_or(0, |e| e.hp.max(0))
}

pub(super) fn distance(x: i32, y: i32, p: &Vec2i) -> i32 {
    (i64::from(x - p.x).pow(2) + i64::from(y - p.y).pow(2)).isqrt() as i32
}

pub(super) fn rush(attacker: i32, rider: u32, target: Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: attacker,
        entity_ids: vec![rider],
        queued: None,
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

/// A single rider leaves his own base. The raider has been briefed on
/// the workplace location but may only target the mine when it is visible.
fn raid(game: &mut Engine, seat: i32, camp: u32, defense: &str, flank: bool) -> Value {
    let attacker = 1 - seat;
    let w = game.world();
    let site = w.entities.get(camp).unwrap();
    let goal = Vec2i {
        x: site.x,
        y: site.y,
    };
    let full = site.hp;
    let paths = Survey::paths(w, attacker, Passage::Any);
    let mut gates = w
        .map
        .territory
        .as_ref()
        .unwrap()
        .regions
        .iter()
        .filter_map(|r| {
            let p = &r.capture_tile;
            let d = (p.x - w.map.width / 2).pow(2) + (p.y - w.map.height / 2).pow(2);
            if !(100..=1100).contains(&d) {
                return None;
            }
            let i = paths.near(p.x, p.y, 1, 1)?;
            Some((paths.costs[i], r.name.clone(), r.id.clone(), p.x, p.y))
        })
        .collect::<Vec<_>>();
    gates.sort();
    assert_eq!(gates.len(), 4);
    let (_, guard_name, guard_id, gx, gy) = &gates[0];
    let (route, name, _, x, y) = &gates[usize::from(flank)];
    let approach = w
        .nav
        .find_nearest_walkable_tile(*x, *y, MASK, 3, None)
        .unwrap();
    let waypoint = center(approach.x, approach.y);
    let (ax, ay) = if defense == "gate" {
        (*gx, *gy)
    } else {
        (goal.x / 1000, goal.y / 1000)
    };
    let mut watch = Vec::new();
    if defense != "none" {
        for ring in 0..=4 {
            for dx in -ring..=ring {
                for dy in -ring..=ring {
                    let (tx, ty) = (ax + dx, ay + dy);
                    if watch.len() < 4
                        && dx * dx + dy * dy <= ring * ring
                        && !watch.contains(&(tx, ty))
                        && w.nav
                            .is_walkable(tx, ty, MASK, Some(w.players[&seat].team), None)
                    {
                        watch.push((tx, ty));
                    }
                }
            }
        }
        assert_eq!(watch.len(), 4);
    }
    let origin = paths.origin;
    let guards = watch
        .iter()
        .map(|&(x, y)| deploy(game, seat, "spearman", Vec2i { x, y }))
        .collect::<Vec<_>>();
    let rider = deploy(game, attacker, "knight", origin.clone());
    game.world_mut().update_fog();
    let mut orders = vec![rush(attacker, rider, waypoint.clone())];
    if !guards.is_empty() {
        orders.push(SimCommand::SetStance {
            player_id: seat,
            queued: None,
            entity_ids: guards.clone(),
            stance: CombatStance::Defensive,
        });
    }
    let initial = hp(game.world(), rider);
    let mut rejected = 0;
    let mut watch_taken = None;
    let mut passage = None;
    let mut lost = None;
    let mut struck = None;
    let mut raided = None;
    let mut target = None;
    let mut hit = None;
    let mut closest = i32::MAX;
    let mut nearest_gate = i32::MAX;
    let mut midway = None;
    for t in 1..=3400 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        // The shorter paired mining trial ended here; several mines
        // still had only 4 HP. Keep the observation but follow through.
        if t == 2600 {
            midway = Some(hp(w, camp));
        }
        rejected += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        if hp(w, camp) < full {
            struck.get_or_insert(t);
        }
        if hp(w, camp) == 0 {
            lost.get_or_insert(t);
        }
        if hp(w, rider) < initial {
            hit.get_or_insert(t);
        }
        if hp(w, rider) == 0 {
            raided.get_or_insert(t);
        }
        if watch_taken.is_none()
            && defense == "gate"
            && w.region_views(-1)
                .unwrap()
                .iter()
                .any(|r| r.id == *guard_id && r.controller_player_id == Some(seat))
        {
            watch_taken = Some(t);
        }
        let Some(unit) = w.entities.get(rider).filter(|e| e.hp > 0) else {
            continue;
        };
        closest = closest.min(distance(unit.x, unit.y, &goal));
        nearest_gate = nearest_gate.min(distance(unit.x, unit.y, &waypoint));
        if passage.is_none() && nearest_gate <= 1500 {
            passage = Some(t);
            orders.push(rush(attacker, rider, goal.clone()));
        }
        if passage.is_some()
            && target.is_none()
            && hp(w, camp) > 0
            && w.is_visible(attacker, goal.x / 1000, goal.y / 1000)
        {
            target = Some(t);
            orders.push(SimCommand::AttackTarget {
                player_id: attacker,
                entity_ids: vec![rider],
                queued: None,
                target_entity_id: camp,
            });
        }
    }
    let w = game.world();
    json!({"defense":defense,"flank":flank,"guardPost":guard_name,"watch":watch,"postHeld":watch_taken,
        "pass":name,"route":route,"origin":origin,"mark":waypoint,"target":goal,
        "passed":passage,"firstVisible":target,"wounded":hit,"campHit":struck,"raiderDown":raided,"lost":lost,
        "campHpAt220":midway,"campHp":hp(w,camp),"raiderHp":hp(w,rider),"guardsAlive":guards.iter().filter(|&&id|hp(w,id)>0).count(),
        "closest":closest,"nearestGate":nearest_gate,"rejected":rejected})
}

#[test]
#[ignore = "equal mine and market at 90s; try both passes against three garrisons"]
fn basin_defender_cannot_be_in_two_places_at_once() {
    single_threaded(|| {
        let content = registry();
        let catalog = catalog(PACKAGED_CATALOG).unwrap();
        let map = catalog
            .iter()
            .find(|m| m.id == "golden_basin_highlands")
            .unwrap();
        let mut errors = 0;
        for seed in PAIRS {
            for seat in 0..2 {
                let mut initial = opening(&content, map, 2, seed, false, BASE);
                let (_, site, _) = place_mine(initial.world(), seat, true);
                let camp = deploy(&mut initial, seat, "mining_camp", site.clone());
                let depot = market_site(initial.world(), &site);
                deploy(&mut initial, seat, "market", depot);
                let gold = initial.world().players[&seat].resources.gold;
                for _ in 0..1800 {
                    initial.step(&[]);
                }
                let balance = initial.world().players[&seat].resources.gold - gold;
                let hash = initial.state_hash();
                for defense in ["none", "gate", "camp"] {
                    for flank in [false, true] {
                        let mut game = Engine::from_save(
                            Arc::clone(&content),
                            initial.capture_save().unwrap(),
                        )
                        .unwrap();
                        assert_eq!(hash, game.state_hash());
                        let mut data = raid(&mut game, seat, camp, defense, flank);
                        data["seed"] = seed.into();
                        data["seat"] = seat.into();
                        data["start"] = balance.into();
                        data["end"] = (game.world().players[&seat].resources.gold - gold).into();
                        data["branchHash"] = json!(hash);
                        println!("GATE {data}");
                        errors += data["rejected"].as_u64().unwrap();
                    }
                }
            }
        }
        assert_eq!(errors, 0);
    });
}
