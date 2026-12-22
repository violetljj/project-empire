//! Live distractions and relief marches. Unlike the small guard-radius
//! fixture, nothing moves an actor except the simulation after launch.
use super::{crossings::deploy, *};
use empire_contracts::generated::{CombatStance, RegionBlockerKind, SimCommand, SimEvent};

fn distance(a: &Vec2i, b: &Vec2i) -> i64 {
    (i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)).isqrt()
}

fn march(seat: i32, id: u32, target: Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: seat,
        entity_ids: vec![id],
        queued: None,
        formation: None,
        target,
        line_end: None,
        facing_milli_deg: None,
    }
}

fn rejected(w: &World) -> usize {
    w.events
        .iter()
        .filter(|event| matches!(event, SimEvent::CommandRejected { .. }))
        .count()
}

/// Attack once, stop shooting, lead a retaliatory beast along an open trail
/// and cross its leash. A second unit holds the marker without killing it.
fn lure(content: &Arc<ContentRegistry>, atlas: &MapSkeletonDef, nearby: bool, late: bool) -> Value {
    let seed = 3775;
    let mut config = match_config(content, atlas, 2, seed, false, BASE);
    let region = config
        .map
        .territory
        .as_ref()
        .unwrap()
        .regions
        .iter()
        .min_by_key(|r| (r.capture_tile.x - 43).pow(2) + (r.capture_tile.y - 43).pow(2))
        .unwrap();
    let flag = region.capture_tile.clone();
    let marker = center(flag.x, flag.y);
    let name = region.id.clone();
    let index = region
        .blockers
        .iter()
        .flatten()
        .find(|b| b.kind == RegionBlockerKind::WildBeasts)
        .unwrap()
        .placement_indices[0] as usize;
    let animal = &mut config.map.placements[index];
    if nearby {
        // The authored den is far from this flag. Place the *same* den
        // on its approach for the counterexample before launching the match.
        let normal = opening(content, atlas, 2, seed, false, BASE);
        let post = normal
            .world()
            .nav
            .find_nearest_walkable_tile(flag.x + 3, flag.y + 1, MASK, 2, None)
            .unwrap();
        animal.tile_x = post.x;
        animal.tile_y = post.y;
    }
    let def = animal.def_id.clone();
    let den = center(animal.tile_x, animal.tile_y);
    let mut game = launch(content, config);
    let w = game.world();
    let beast = w
        .entities
        .iter()
        .filter(|e| e.def_id == def && e.owner_id == -1)
        .min_by_key(|e| distance(&Vec2i { x: e.x, y: e.y }, &den))
        .unwrap()
        .id;
    let on_watch = |w: &World| w.visible_region_blockers(-1).any(|id| id == beast);
    let held_at_start = on_watch(w);
    let presence = |w: &World| {
        w.region_views(-1)
            .unwrap()
            .into_iter()
            .find(|r| r.id == name)
            .unwrap()
    };
    let seat = i32::from(nearby);
    let survey = Survey::paths(w, seat, Passage::Any);
    let mut i = survey.near(den.x / 1000, den.y / 1000, 1, 1).unwrap();
    let width = w.map.width as usize;
    let mut start = None;
    let mut goal = None;
    while survey.parent[i] != usize::MAX {
        let (x, y) = ((i % width) as i32, (i / width) as i32);
        let p = center(x, y);
        let d = distance(&den, &p);
        if (1000..=2700).contains(&d) {
            start.get_or_insert(Vec2i { x, y });
        }
        if (12500..=16000).contains(&d) && distance(&marker, &p) > 10500 {
            goal.get_or_insert(p);
        }
        i = survey.parent[i];
    }
    let quit = center(survey.origin.x, survey.origin.y);
    let bait = goal.expect("a trail long enough to lure the boar");
    let post = if late {
        // Approach from outside the six-tile capture radius. Only march
        // after the beast leaves, rather than stationing a holder in advance.
        let path = Survey::paths(w, 0, Passage::Any);
        let mut i = path.near(flag.x, flag.y, 1, 1).unwrap();
        loop {
            let (x, y) = ((i % width) as i32, (i / width) as i32);
            if distance(&marker, &center(x, y)) > 6200 {
                break Vec2i { x, y };
            }
            i = path.parent[i];
        }
    } else {
        flag
    };
    let scout = deploy(&mut game, seat, "scout_cavalry", start.unwrap());
    let escort = deploy(&mut game, seat, "spearman", post.clone());
    game.world_mut().update_fog();
    let cease = |ids| SimCommand::SetStance {
        player_id: seat,
        entity_ids: ids,
        stance: CombatStance::NoAttack,
        queued: None,
    };
    let mut orders = vec![
        cease(vec![escort]),
        SimCommand::AttackTarget {
            player_id: seat,
            entity_ids: vec![scout],
            target_entity_id: beast,
            queued: None,
        },
    ];
    let mut errors = 0;
    let (mut engaged, mut left, mut fled, mut return_at, mut reset, mut rested) =
        (None, None, None, None, None, None);
    let (mut highest, mut displacement, mut closest) = (0, 0, i64::MAX);
    let mut seen_on_watch = false;
    let mut last_progress = 0;
    let mut claimed = None;
    let mut resumed = None;
    for t in 1..=1050 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        errors += rejected(w);
        let e = w.entities.get(beast).expect("living boar");
        let at = Vec2i { x: e.x, y: e.y };
        let watch = on_watch(w);
        seen_on_watch |= watch;
        closest = closest.min(distance(&at, &marker));
        displacement = displacement.max(distance(&at, &den));
        let region = presence(w);
        let before = last_progress;
        last_progress = region.capture.unwrap().progress_permille;
        if region.controller_player_id == Some(seat) {
            claimed.get_or_insert(t);
        }
        if last_progress > 0 {
            resumed.get_or_insert(t);
        }
        if e.wildlife_enraged && engaged.is_none() {
            engaged = Some(t);
            orders.extend([cease(vec![scout]), march(seat, scout, bait.clone())]);
        }
        if held_at_start && !watch && engaged.is_some() && left.is_none() {
            left = Some(t);
            if late {
                orders.push(march(seat, escort, marker.clone()));
            }
        }
        highest = highest.max(last_progress);
        if fled.is_none()
            && engaged.is_some()
            && ((!nearby && displacement >= 9000) || left.is_some_and(|departed| t - departed >= 5))
        {
            fled = Some(t);
            orders.push(march(seat, scout, quit.clone()));
        }
        if e.wildlife_returning {
            return_at.get_or_insert(t);
        }
        if return_at.is_some() && watch && last_progress == 0 && before > 0 && claimed.is_none() {
            reset.get_or_insert(t);
        }
        if return_at.is_some() && !e.wildlife_returning && distance(&at, &den) < 500 {
            rested = Some(t);
            break;
        }
    }
    json!({"seed":seed,"near":nearby,"flag":name,"beast":beast,"kind":def,"den":den,"marker":marker,"bait":bait,
        "scout":scout,"holder":escort,"firstGuard":held_at_start,"everGuard":seen_on_watch,"contact":engaged,
        "late":late,"post":post,"claimed":claimed,"resumed":resumed,
        "left":left,"quit":fled,"return":return_at,"reset":reset,"home":rested,"peak":highest,
        "final":last_progress,"range":displacement,"closest":closest,"rejected":errors})
}

#[test]
#[ignore = "real boar pursuit from the authored den and a matched near-marker den"]
fn chasing_and_returning_by_walk_only_affects_the_flag_in_range() {
    single_threaded(|| {
        let content = registry();
        let catalog = catalog(PACKAGED_CATALOG).unwrap();
        let atlas = catalog.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let runs = [(false, false), (true, false), (true, true)].map(|(nearby, late)| {
            let result = lure(&content, atlas, nearby, late);
            println!("LURE {result}");
            result
        });
        for r in &runs {
            assert_eq!(r["rejected"], 0);
            assert!(r["contact"].is_number() && r["home"].is_number(), "{r}");
        }
        assert_eq!(runs[0]["firstGuard"], false);
        assert!(runs[0]["claimed"].is_number());
        assert!(runs[1]["claimed"].is_number() && runs[1]["reset"].is_null());
        assert!(
            runs[2]["left"].is_number()
                && runs[2]["reset"].is_number()
                && runs[2]["claimed"].is_null()
        );
    });
}

/// Two mirrored scouts compete for the actual King's Bridge flag. Only
/// when they strike one another does a single reinforcement march out.
/// Compare the travel leg from an existing berth vs. the home exit. Neither
/// path comparison includes the cost of taking the berth or training a unit.
fn contest(game: &mut Engine, seat: i32, forward: bool) -> Value {
    let w = game.world();
    let entries = [0, 1].map(|owner| Survey::paths(w, owner, Passage::Any).origin);
    let regions = &w.map.territory.as_ref().unwrap().regions;
    let middle = regions
        .iter()
        .min_by_key(|r| {
            (r.capture_tile.x - w.map.width / 2).pow(2)
                + (r.capture_tile.y - w.map.height / 2).pow(2)
        })
        .unwrap();
    let flag = middle.capture_tile.clone();
    let mark = center(flag.x, flag.y);
    let title = middle.name.clone();
    let origin = entries[seat as usize].clone();
    let harbour = regions
        .iter()
        .filter(|r| r.id.starts_with("wharf-"))
        .min_by_key(|r| (r.capture_tile.x - origin.x).pow(2) + (r.capture_tile.y - origin.y).pow(2))
        .expect("near-bank harbour");
    let berth = harbour.name.clone();
    let relief = if forward {
        w.nav
            .find_nearest_walkable_tile(
                harbour.capture_tile.x,
                harbour.capture_tile.y,
                MASK,
                4,
                Some(w.players[&seat].team),
            )
            .unwrap()
    } else {
        origin
    };
    let [a, b] = entries;
    let scouts = [
        deploy(game, 0, "scout_cavalry", a),
        deploy(game, 1, "scout_cavalry", b),
    ];
    game.world_mut().update_fog();
    let mut orders = vec![];
    for (i, &id) in scouts.iter().enumerate() {
        orders.push(SimCommand::AttackMove {
            player_id: i as i32,
            entity_ids: vec![id],
            target: mark.clone(),
            formation: None,
            line_end: None,
            queued: None,
            facing_milli_deg: None,
        });
    }
    let mut seen = [None, None];
    let mut met = [None, None];
    let mut engaged = None;
    let mut contact_hash = None;
    let mut helper = None;
    let mut arrived = None;
    let mut errors = 0;
    let mut bridge_ticks = 0;
    let mut previous = scouts.map(|id| game.world().entities.get(id).unwrap().hp);
    for t in 1..=1800 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        errors += rejected(w);
        for i in 0..2 {
            if w.is_visible(i as i32, flag.x, flag.y) {
                seen[i].get_or_insert(t);
            }
            let Some(foe) = w.entities.get(scouts[1 - i]) else {
                continue;
            };
            if w.is_visible(i as i32, foe.x / 1000, foe.y / 1000) {
                met[i].get_or_insert(t);
            }
            if let Some(e) = w.entities.get(scouts[i]) {
                if previous[i] > e.hp && foe.target_entity_id == Some(e.id) {
                    engaged.get_or_insert(t);
                }
                previous[i] = e.hp;
            }
        }
        if let Some(id) = helper {
            let Some(unit) = w.entities.get(id) else {
                break;
            };
            let p = Vec2i {
                x: unit.x,
                y: unit.y,
            };
            bridge_ticks += usize::from(
                w.nav
                    .is_bridge_tile(w.nav.index(unit.x / 1000, unit.y / 1000)),
            );
            if distance(&p, &mark) <= 1500 {
                arrived = Some(t);
                break;
            }
        } else if engaged.is_some() {
            contact_hash = Some(game.state_hash());
            let id = deploy(game, seat, "spearman", relief.clone());
            helper = Some(id);
            orders.push(march(seat, id, mark.clone()));
        }
    }
    json!({"seat":seat,"flag":title,"berth":berth,"forward":forward,"from":relief,"marker":mark,
      "firstFlag":seen,"firstEnemy":met,"contact":engaged,"contactHash":contact_hash,
      "arrival":arrived,"travel":arrived.zip(engaged).map(|(a,b)|a-b),"bridgeTicks":bridge_ticks,"rejected":errors})
}

#[test]
#[ignore = "controlled scout contact and near/far relief races on the 144-tile map"]
fn longwater_contact_and_harbour_reinforcement_costs() {
    single_threaded(|| {
        let content = registry();
        let catalog = catalog(PACKAGED_CATALOG).unwrap();
        let atlas = catalog
            .iter()
            .find(|m| m.id == "longwater_demesne")
            .unwrap();
        for seed in PAIRS {
            let mut hash = None;
            for seat in 0..2 {
                for forward in [false, true] {
                    let mut game = opening(&content, atlas, 2, seed, false, BASE);
                    let mut result = contest(&mut game, seat, forward);
                    result["seed"] = seed.into();
                    println!("RELIEF {result}");
                    assert_eq!(result["rejected"], 0);
                    assert!(result["contact"].is_number());
                    assert_eq!(
                        hash.get_or_insert_with(|| result["contactHash"].clone()),
                        &result["contactHash"]
                    );
                }
            }
        }
    })
}
