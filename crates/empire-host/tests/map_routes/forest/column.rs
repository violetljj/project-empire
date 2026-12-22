//! The most pinched of 3,616 opening paths, and two independent seeds.
//! The static graph is a comparator; units receive one normal Move. Do
//! not steer them along its chosen edges, or clear trees for the column.
use super::*;
use empire_contracts::generated::{EntityActionState, SimCommand};

struct Walker {
    id: u32,
    at: Vec2i,
    anchor: Vec2i,
    goal: Option<Vec2i>,
    first: Option<i32>,
    stopped: Option<i32>,
    slow: i32,
    peak: i32,
    length: i32,
    tight: i32,
    path: Vec<[i32; 4]>,
}

impl Walker {
    fn update(&mut self, w: &World, tick: i32, flag: &Vec2i) {
        let e = w.entities.get(self.id).expect("truce");
        assert!(e.hp > 0);
        if tick == 1 {
            self.goal.clone_from(&e.march_goal);
        }
        let d = distance(e.x, e.y, flag);
        let pos = Vec2i { x: e.x, y: e.y };
        if d <= 4_000 {
            self.first.get_or_insert(tick);
            if e.action == EntityActionState::Idle {
                self.stopped.get_or_insert(tick);
            }
        }
        self.length += distance(e.x, e.y, &self.at);
        let (x, y) = (e.x / 1000, e.y / 1000);
        if (x, y) != (self.at.x / 1000, self.at.y / 1000) {
            let narrow = i32::from(narrow_cell(w, w.players[&0].team, x, y));
            self.tight += narrow;
            self.path.push([tick, x, y, narrow]);
        }
        if tick % 40 == 0 {
            self.slow = if d > 4_000 && distance(e.x, e.y, &self.anchor) < 250 {
                self.slow + 40
            } else {
                0
            };
            self.peak = self.peak.max(self.slow);
            self.anchor = pos.clone();
        }
        self.at = pos;
    }

    fn record(&self, w: &World, flag: &Vec2i) -> Value {
        let e = w.entities.get(self.id).unwrap();
        json!({"id":self.id,"first":self.first,"stop":self.stopped,"tight":self.tight,
            "length":self.length,"slow":self.peak,"position":self.at,"slot":self.goal,"action":e.action,"path":self.path,
            "left":distance(e.x,e.y,flag),"shift":self.goal.as_ref().map(|p| distance(e.x,e.y,p))})
    }
}

fn exercise(game: &mut Engine, seed: i64, size: usize) -> bool {
    let w = game.world();
    let s = Survey::paths(w, 0, Passage::Any);
    let tile = &w.map.territory.as_ref().unwrap().regions[3].capture_tile;
    let flag = center(tile.x, tile.y);
    let route = s.route(tile.x, tile.y).expect("static route");
    let to = s.near(tile.x, tile.y, 1, 1).unwrap();
    let target = center(to as i32 % w.map.width, to as i32 / w.map.width);
    let mut static_path = Vec::new();
    let mut cell = to;
    while cell != usize::MAX {
        let x = cell as i32 % w.map.width;
        let y = cell as i32 / w.map.width;
        let narrow = s.parent[cell] != usize::MAX && narrow_cell(w, s.team, x, y);
        static_path.push([s.costs[cell], x, y, i32::from(narrow)]);
        cell = s.parent[cell];
    }
    static_path.reverse();
    // Offline inspection only. The command below receives no terrain data.
    let surface = (size == 1).then(|| {
        (0..w.map.height)
            .map(|y| {
                (0..w.map.width)
                    .map(|x| {
                        if !w.nav.is_walkable(x, y, MASK, Some(s.team), None) {
                            '#'
                        } else if narrow_cell(w, s.team, x, y) {
                            ':'
                        } else {
                            '.'
                        }
                    })
                    .collect::<String>()
            })
            .collect::<Vec<_>>()
    });
    let mut pads = Vec::new();
    for y in s.origin.y - 5..=s.origin.y + 5 {
        for x in s.origin.x - 5..=s.origin.x + 5 {
            if !w.nav.in_bounds(x, y) {
                continue;
            }
            let cost = s.costs[w.nav.index(x, y)];
            let p = center(x, y);
            if cost <= 5_000 && !w.entities.iter().any(|e| distance(e.x, e.y, &p) < 1_000) {
                pads.push((cost, x, y));
            }
        }
    }
    pads.sort_unstable();
    let mut actors = Vec::new();
    for &(_, x, y) in pads.iter().take(size) {
        let id = deploy(game, 0, "spearman", Vec2i { x, y });
        actors.push(Walker {
            id,
            at: center(x, y),
            anchor: center(x, y),
            goal: None,
            first: None,
            stopped: None,
            slow: 0,
            peak: 0,
            length: 0,
            tight: 0,
            path: vec![[0, x, y, 0]],
        });
    }
    assert_eq!(actors.len(), size);
    empire_sim::regiments::register_opening(game.world_mut());
    let regiments = game.world().regiments.as_ref().unwrap();
    let company = regiments.id_for(actors[0].id).expect("spearmen");
    assert!(
        actors
            .iter()
            .all(|a| regiments.id_for(a.id) == Some(company))
    );
    let mut orders = vec![SimCommand::Move {
        player_id: 0,
        entity_ids: actors.iter().map(|a| a.id).collect(),
        target: target.clone(),
        queued: None,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }];
    let mut refused = 0;
    let mut done = None;
    let archive = format!("birch-{seed}-{size}");
    let mut samples = Vec::new();
    for t in 1..=4_000 {
        game.step(&orders);
        orders.clear();
        if t == 1 || t == 3_000 {
            snapshot(game, &archive);
        }
        let w = game.world();
        refused += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        for a in &mut actors {
            a.update(w, t, &flag);
        }
        if t == 1 || t % 100 == 0 {
            samples.push(
                json!({"tick":t,"positions":actors.iter().map(|a| &a.at).collect::<Vec<_>>()}),
            );
        }
        if actors.iter().all(|a| {
            let e = w.entities.get(a.id).unwrap();
            e.action == EntityActionState::Idle && distance(e.x, e.y, &flag) <= 4_000
        }) {
            done = Some(t);
            break;
        }
    }
    let rows: Vec<_> = actors
        .iter()
        .map(|a| a.record(game.world(), &flag))
        .collect();
    println!(
        "BIRCH {}",
        json!({"seed":seed,"size":size,"done":done,"route":route,"refused":refused,
        "survey":static_path,"width":game.world().map.width,"surface":surface,
        "target":target,"flag":flag,"company":company,"units":rows,"samples":samples,"hash":game.state_hash()})
    );
    refused == 0 && done.is_some()
}

#[test]
#[ignore = "full crossing of the most pinched 2v2 road, alone and as a company"]
fn eight_spearmen_at_southern_birches() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let mut failures = Vec::new();
        for seed in [991321, 160294, 224311] {
            let mut cfg = match_config(&pack, map, 4, seed, false, BASE);
            // The flag is at a rival's home. Test routing, not tower fire.
            cfg.treaty_minutes = Some(5);
            let initial = launch(&pack, cfg);
            for size in [1, 8] {
                let mut game =
                    Engine::from_save(Arc::clone(&pack), initial.capture_save().unwrap()).unwrap();
                assert_eq!(game.state_hash(), initial.state_hash());
                if !exercise(&mut game, seed, size) {
                    failures.push((seed, size));
                }
            }
        }
        assert!(failures.is_empty(), "late or rejected: {failures:?}");
    });
}
