//! Compare the same paid woodlot before and after a raid. Only the rider
//! and the two sentries are supplied; no free buildings or instant attack.
use super::{
    super::{
        crossings::deploy,
        gates::{distance, hp, rush},
    },
    *,
};
use empire_contracts::generated::CombatStance;

fn wood(w: &World, seat: i32) -> i32 {
    w.analytics
        .as_ref()
        .unwrap()
        .seat_totals(seat)
        .unwrap()
        .resources_collected
        .wood
}

fn sentries(w: &World, seat: i32, goal: &Vec2i) -> Vec<Vec2i> {
    let mut points = Vec::new();
    for y in goal.y / 1000 - 4..=goal.y / 1000 + 4 {
        for x in goal.x / 1000 - 4..=goal.x / 1000 + 4 {
            let p = center(x, y);
            if w.nav
                .is_walkable(x, y, MASK, Some(w.players[&seat].team), None)
                && w.entities.owned().all(|e| distance(e.x, e.y, &p) >= 950)
            {
                points.push((distance(p.x, p.y, goal), x, y));
            }
        }
    }
    points.sort_unstable();
    assert!(points.len() >= 2);
    points
        .into_iter()
        .take(2)
        .map(|(_, x, y)| Vec2i { x, y })
        .collect()
}

/// From the opposite city exit, either head straight to a briefed location
/// or swing out to the map edge. Entity orders still require line of sight.
fn run(game: &mut Engine, seat: i32, camp: u32, route: &str, defended: bool) -> Value {
    let attacker = 2 - seat;
    let w = game.world();
    assert_ne!(w.players[&seat].team, w.players[&attacker].team);
    let site = w.entities.get(camp).unwrap();
    assert!(site.is_complete);
    let goal = Vec2i {
        x: site.x,
        y: site.y,
    };
    let full = site.hp;
    let city = w
        .entities
        .owned()
        .find(|e| e.owner_id == seat && e.def_id == "town_center")
        .map(|e| Vec2i { x: e.x, y: e.y })
        .unwrap();
    let initial = wood(w, seat);
    let origin = Survey::paths(w, attacker, Passage::Any).origin;
    let via = (route == "flank").then(|| {
        let (x, y) = if goal.x < w.map.width * 500 {
            (5, goal.y / 1000 + 20)
        } else {
            (w.map.width - 6, goal.y / 1000 - 20)
        };
        let p = w
            .nav
            .find_nearest_walkable_tile(x, y, MASK, 8, Some(w.players[&attacker].team))
            .unwrap();
        center(p.x, p.y)
    });
    let mut orders = Vec::new();
    let posts = if defended {
        sentries(w, seat, &goal)
    } else {
        Vec::new()
    };
    let guards: Vec<_> = posts
        .iter()
        .map(|p| deploy(game, seat, "spearman", p.clone()))
        .collect();
    if defended {
        orders.push(SimCommand::SetStance {
            player_id: seat,
            queued: None,
            entity_ids: guards.clone(),
            stance: CombatStance::Defensive,
        });
    }
    let rider = (route != "peace").then(|| deploy(game, attacker, "knight", origin.clone()));
    game.world_mut().update_fog();
    if let Some(id) = rider {
        orders.push(rush(attacker, id, via.as_ref().unwrap_or(&goal).clone()));
    }
    let mut attacked = None;
    let mut struck = None;
    let mut lost = None;
    let mut removed = None;
    let mut turn = None;
    let mut nearest_city = None;
    let mut nearest_camp = None;
    let mut rejected = 0;
    for t in 1..=4000 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        rejected += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        let current = hp(w, camp);
        if current < full {
            struck.get_or_insert(t);
        }
        if current == 0 {
            lost.get_or_insert(t);
        }
        let Some(id) = rider else { continue };
        let Some(unit) = w.entities.get(id).filter(|e| e.hp > 0) else {
            removed.get_or_insert(t);
            continue;
        };
        for (nearest, point) in [(&mut nearest_city, &city), (&mut nearest_camp, &goal)] {
            let d = distance(unit.x, unit.y, point);
            *nearest = Some(nearest.unwrap_or(d).min(d));
        }
        if let Some(mark) = &via
            && turn.is_none()
        {
            if distance(unit.x, unit.y, mark) > 1500 {
                continue;
            }
            turn = Some(t);
            orders.push(rush(attacker, id, goal.clone()));
        }
        if attacked.is_none() && current > 0 && w.is_visible(attacker, goal.x / 1000, goal.y / 1000)
        {
            attacked = Some(t);
            orders.push(SimCommand::AttackTarget {
                player_id: attacker,
                entity_ids: vec![id],
                queued: None,
                target_entity_id: camp,
            });
        }
    }
    let w = game.world();
    json!({"seat":seat,"attacker":attacker,"origin":origin,"via":via,"turn":turn,"route":route,
        "defended":defended,"posts":posts,"city":city,"camp":goal,"closestCity":nearest_city,"closestCamp":nearest_camp,
        "firstOrder":attacked,"campHit":struck,"lost":lost,"raiderDown":removed,
        "campHp":hp(w,camp),"campInitial":full,"riderHp":rider.map(|id|hp(w,id)),
        "guardsAlive":guards.iter().filter(|&&id|hp(w,id)>0).count(),"rejected":rejected,
        "beginWood":initial,"woodGain":wood(w,seat)-initial})
}

#[test]
#[ignore = "48 attack and defense branches from paid Grass Sea openings at t=80s"]
fn exposure_depends_on_site_and_approach() {
    single_threaded(|| {
        let content = registry();
        let catalog = catalog(PACKAGED_CATALOG).unwrap();
        let map = catalog.iter().find(|m| m.id == "grass_sea").unwrap();
        let mut refusals = 0;
        for (seed, competitive) in [(991321, false), (991109, true)] {
            for mode in ["home", "grove"] {
                let mut initial = opening(&content, map, 4, seed, competitive, BASE);
                let camps = play(&mut initial, mode);
                let hash = initial.state_hash();
                for seat in [0, 2] {
                    let lot = &camps[seat as usize];
                    assert_eq!(lot["ordersRefusedAllSeats"], 0);
                    assert!(lot["firstDrop"].is_number());
                    let camp = lot["building"].as_u64().unwrap() as u32;
                    for defended in [false, true] {
                        for route in ["peace", "direct", "flank"] {
                            let mut game = Engine::from_save(
                                Arc::clone(&content),
                                initial.capture_save().unwrap(),
                            )
                            .unwrap();
                            assert_eq!(game.state_hash(), hash);
                            let mut row = run(&mut game, seat, camp, route, defended);
                            row["seed"] = seed.into();
                            row["competitive"] = competitive.into();
                            row["mode"] = mode.into();
                            row["firstDrop"] = lot["firstDrop"].clone();
                            row["firstWood"] = lot["firstWood"].clone();
                            row["branchHash"] = json!(hash);
                            println!("WOODRAID {row}");
                            refusals += row["rejected"].as_u64().unwrap();
                        }
                    }
                }
            }
        }
        assert_eq!(refusals, 0);
    });
}
