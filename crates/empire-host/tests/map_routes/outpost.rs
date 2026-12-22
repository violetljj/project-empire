//! Pair the established-berth march with settlement and mustering times.
//! Only the sites are placed. Neither a population transfer nor a free
//! marching unit is scripted. Missing services are deliberate controls.
use super::{crossings::deploy, *};
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, ResidentState, SimCommand, SimEvent,
};
use std::collections::BTreeMap;

fn plot(w: &World, near: &Vec2i, size: (i32, i32), reserve: Option<(i32, i32)>) -> Vec2i {
    let actors = w
        .entities
        .owned()
        .map(|e| (e.x / 1000, e.y / 1000))
        .collect::<Vec<_>>();
    let (a, b) = size;
    (1..w.map.height - b)
        .flat_map(|y| (1..w.map.width - a).map(move |x| (x, y)))
        .filter(|&(x, y)| {
            w.nav.can_place_building(x, y, a, b, None)
                && reserve.is_none_or(|(u, v)| x + a <= u || x >= u + 7 || y + b <= v || y >= v + 6)
                && !actors
                    .iter()
                    .any(|&(u, v)| (x..x + a).contains(&u) && (y..y + b).contains(&v))
        })
        .min_by_key(|&(x, y)| (x + a / 2 - near.x).pow(2) + (y + b / 2 - near.y).pow(2))
        .map(|(x, y)| Vec2i { x, y })
        .expect("a free plot")
}

fn distance(x: i32, y: i32, at: &Vec2i) -> i64 {
    (i64::from(x - at.x).pow(2) + i64::from(y - at.y).pow(2)).isqrt()
}

/// Reaching the first recruit's spawn point is not equivalent to reaching
/// one's own assigned berth. Keep both measures, even after a group arrives.
#[derive(Default)]
struct ReturnTrip {
    goal: Option<Vec2i>,
    near: Option<u32>,
    idle: Option<u32>,
    last_motion: Option<u32>,
    recent: Option<(i32, i32)>,
    moving_ticks: usize,
}

impl ReturnTrip {
    fn record(&mut self, w: &World, id: u32, start: &Vec2i) {
        let e = w.entities.get(id).unwrap();
        if self.goal.is_none() {
            self.goal.clone_from(&e.march_goal);
        }
        if self.recent.replace((e.x, e.y)) != Some((e.x, e.y)) {
            self.last_motion = Some(w.tick);
        }
        if distance(e.x, e.y, start) <= 3000 {
            self.near.get_or_insert(w.tick);
        }
        if e.action == Action::Idle {
            self.idle.get_or_insert(w.tick);
        }
        self.moving_ticks += usize::from(e.action == Action::Moving);
    }

    fn report(&self, w: &World, id: u32, start: &Vec2i) -> Value {
        let e = w.entities.get(id).unwrap();
        json!({
            "id":id,"goal":self.goal,"firstNear":self.near,"firstIdle":self.idle,
            "lastMotion":self.last_motion,"movingTicks":self.moving_ticks,
            "end":[e.x,e.y],"action":e.action,"hp":e.hp,"unreached":e.march_goal,
            "toStart":distance(e.x,e.y,start),"waypoints":e.waypoints,
            "toGoal":self.goal.as_ref().map(|p|distance(e.x,e.y,p)),
        })
    }
}

fn setup(game: &mut Engine, seat: i32) -> (String, Vec2i, Vec2i, Vec2i) {
    let w = game.world();
    let from = Survey::paths(w, seat, Passage::Any).origin;
    let regions = &w.map.territory.as_ref().unwrap().regions;
    let bridge = regions
        .iter()
        .min_by_key(|r| {
            (r.capture_tile.x - w.map.width / 2).pow(2)
                + (r.capture_tile.y - w.map.height / 2).pow(2)
        })
        .unwrap();
    let goal = center(bridge.capture_tile.x, bridge.capture_tile.y);
    let wharf = regions
        .iter()
        .filter(|r| r.id.starts_with("wharf-"))
        .min_by_key(|r| (r.capture_tile.x - from.x).pow(2) + (r.capture_tile.y - from.y).pow(2))
        .unwrap();
    let dock = wharf.capture_tile.clone();
    let name = wharf.name.clone();

    // Every original resident can find a day-one home before opening
    // the wharf. Filling a previously homeless slot is not a migration.
    for _ in 0..3 {
        let p = plot(game.world(), &from, (2, 2), None);
        deploy(game, seat, "house", p);
    }
    for _ in 0..39 {
        game.step(&[]);
    }
    (name, dock, goal, from)
}

fn district(game: &mut Engine, seat: i32, market: bool, watch: bool) -> Value {
    let (name, dock, bridge, from) = setup(game, seat);
    let common = game.state_hash();
    let Vec2i { x, y } = plot(game.world(), &dock, (7, 6), None);
    let place = |dx, dy| Vec2i {
        x: x + dx,
        y: y + dy,
    };
    let home = deploy(game, seat, "house", place(0, 0));
    let job = deploy(game, seat, "lumber_camp", place(0, 4));
    if market {
        deploy(game, seat, "market", place(3, 0));
    }
    if watch {
        deploy(game, seat, "outpost", place(4, 4));
    }
    // Use the same space reservation in the controls, even when one
    // building is omitted. No free slot may move the barracks closer.
    let post = plot(game.world(), &place(10, 2), (3, 3), Some((x, y)));
    let camp = deploy(game, seat, "barracks", post.clone());
    game.world_mut().update_fog();
    let start = game.world().players[&seat].resources.clone();
    let original_spears: Vec<_> = game
        .world()
        .entities
        .owned()
        .filter(|e| e.owner_id == seat && e.def_id == "spearman")
        .map(|e| e.id)
        .collect();
    let mut price = None;
    let mut orders = vec![SimCommand::Train {
        player_id: seat,
        queued: None,
        building_id: camp,
        unit_def_id: "spearman".into(),
        count: 1,
    }];
    let mut failures = Vec::new();
    let mut soldiers = Vec::new();
    let mut trained = None;
    let mut rally = None;
    let mut head = None;
    let mut tail = None;
    let mut back = None;
    let mut returned = None;
    let mut returns = BTreeMap::<u32, ReturnTrip>::new();
    let mut all_idle = None;
    let mut first_job = None;
    let mut first_work = None;
    let mut moved = std::collections::BTreeMap::new();
    let mut first_wood = None;
    let mut route = None;
    let mut traffic = 0;
    let mut original_homes = std::collections::BTreeMap::new();
    let mut first_occupied = None;
    for _ in 0..3600 {
        let event_offset = game.world().events.len();
        game.step(&orders);
        orders.clear();
        let w = game.world();
        let t = w.tick;
        if price.is_none() {
            let r = &w.players[&seat].resources;
            price = Some([start.food - r.food, start.wood - r.wood]);
        }
        for event in w.events.iter().skip(event_offset) {
            if let SimEvent::CommandRejected { reason, .. } = event {
                failures.push(json!([t, reason]));
            }
        }
        let city = w.residents.as_ref().unwrap();
        if t.is_multiple_of(10) {
            if city.entity_view(home).residents.is_some_and(|n| n > 0) {
                first_occupied.get_or_insert(t);
            }
            for e in w
                .entities
                .owned()
                .filter(|e| e.owner_id == seat && e.def_id == "villager")
            {
                let view = city.entity_view(e.id);
                if t == 50
                    && let Some(old) = view.home
                {
                    *original_homes.entry(old).or_insert(0_u32) += 1;
                }
                if view.job == Some(job) {
                    first_job.get_or_insert(t);
                    if view.resident_state == Some(ResidentState::Working)
                        && !view.away
                        && !view.blocked
                        && distance(e.x, e.y, &center(x, y + 4)) < 4500
                    {
                        first_work.get_or_insert(t);
                    }
                }
                if let Some(reloc) = view.last_move
                    && reloc.home == home
                    && reloc.job == job
                {
                    let old = w.entities.get(reloc.origin).unwrap();
                    let new = w.entities.get(home).unwrap();
                    let shop = w.entities.get(job).unwrap();
                    let work = Vec2i {
                        x: shop.x,
                        y: shop.y,
                    };
                    moved.entry(e.id).or_insert_with(|| {
                        json!({
                            "person":e.id,"tick":reloc.tick,"from":reloc.origin,
                            "before":distance(old.x,old.y,&work),"after":distance(new.x,new.y,&work)
                        })
                    });
                }
            }
        }
        if w.analytics
            .as_ref()
            .unwrap()
            .seat_totals(seat)
            .unwrap()
            .resources_collected
            .wood
            > 0
        {
            first_wood.get_or_insert(t);
        }
        if soldiers.is_empty() {
            soldiers = w
                .entities
                .owned()
                .filter(|e| {
                    e.owner_id == seat && e.def_id == "spearman" && !original_spears.contains(&e.id)
                })
                .map(|e| e.id)
                .collect();
            if !soldiers.is_empty() {
                trained = Some(t);
                let e = w.entities.get(soldiers[0]).unwrap();
                rally = Some([e.x, e.y]);
                route = Some(bridge.clone());
            }
        }
        if let Some(target) = route.take() {
            orders.push(SimCommand::Move {
                player_id: seat,
                entity_ids: soldiers.clone(),
                target,
                queued: None,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        }
        if let Some(start) = &back
            && orders.is_empty()
        {
            for &id in &soldiers {
                returns.entry(id).or_default().record(w, id, start);
            }
            if soldiers.iter().all(|&id| {
                w.entities
                    .get(id)
                    .is_some_and(|e| e.hp > 0 && e.action == Action::Idle)
            }) {
                all_idle.get_or_insert(t);
            }
            if t == 1200
                && all_idle.is_none()
                && market
                && watch
                && let Some(root) = std::env::var_os("EMPIRE_WHARF_TRACE")
            {
                use std::io::Write;
                let path = std::path::PathBuf::from(root).join(format!("{common}-{seat}.mpk"));
                let mut file = std::fs::File::create_new(path).unwrap();
                file.write_all(&rmp_serde::to_vec_named(&game.capture_save().unwrap()).unwrap())
                    .unwrap();
            }
        }
        if soldiers.is_empty() || returned.is_some() {
            continue;
        }
        let at = back.as_ref().unwrap_or(&bridge);
        let inside = soldiers
            .iter()
            .filter_map(|&id| w.entities.get(id))
            .filter(|e| distance(e.x, e.y, at) <= 3000)
            .count();
        if inside > 0 {
            head.get_or_insert(t);
        }
        traffic += usize::from(inside > 0);
        if inside == soldiers.len() {
            if tail.is_some() {
                returned = Some(t);
            } else {
                tail = Some(t);
                let [x, y] = rally.unwrap();
                back = Some(Vec2i { x, y });
                route = back.clone();
            }
        }
    }
    let w = game.world();
    let individual: Vec<_> = returns
        .iter()
        .map(|(&id, trip)| trip.report(w, id, back.as_ref().unwrap()))
        .collect();
    let city = w.residents.as_ref().unwrap();
    let house = city.entity_view(home);
    let wood = w
        .analytics
        .as_ref()
        .unwrap()
        .seat_totals(seat)
        .unwrap()
        .resources_collected
        .wood;
    json!({
        "seat":seat,"common":common,"origin":from,"wharf":name,"dock":dock,"village":[x,y],
        "market":market,"watch":watch,"before":original_homes,"firstOccupied":first_occupied,
        "home":home,"camp":post,"soldiers":soldiers,
        "price":price,"trained":trained,"rally":rally,"mark":bridge,"first":head,"tail":tail,
        "return":returned,"nearTicks":traffic,"assign":first_job,"work":first_work,
        "returning":individual,"allIdle":all_idle,
        "address":moved.into_values().collect::<Vec<_>>(),"occupied":house.residents,
        "needs":house.unmet_needs,"firstWood":first_wood,"wood":wood,"errors":failures
    })
}

#[test]
#[ignore = "Longwater: household relocation, paid regiment and round trip from a riverside district"]
fn longwater_harbour_services_and_paid_muster() {
    single_threaded(|| {
        let content = registry();
        let maps = catalog(PACKAGED_CATALOG).unwrap();
        let atlas = maps.iter().find(|m| m.id == "longwater_demesne").unwrap();
        for seed in PAIRS {
            for seat in 0..2 {
                let mut common = None;
                for (market, watch) in [(false, false), (true, false), (false, true), (true, true)]
                {
                    // All branches need the same legal spearman order. The
                    // ordinary Dark Age opening cannot yet train this unit.
                    let mut config = match_config(&content, atlas, 2, seed, false, BASE);
                    config.starting_age = Some(AgeId::Feudal);
                    let mut game = launch(&content, config);
                    let mut row = district(&mut game, seat, market, watch);
                    row["seed"] = seed.into();
                    println!("WHARF {row}");
                    assert!(row["price"][0].as_i64().unwrap() > 0);
                    assert_eq!(row["soldiers"].as_array().unwrap().len(), 8);
                    assert_eq!(
                        common.get_or_insert_with(|| row["common"].clone()),
                        &row["common"]
                    );
                    if !market || !watch {
                        assert!(row["address"].as_array().unwrap().is_empty());
                    }
                }
            }
        }
    })
}
