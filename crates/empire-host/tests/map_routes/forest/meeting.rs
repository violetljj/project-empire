//! The same western bend as the single-mover regression. Do not force a
//! shared route. Align departure times from each mover's independent run,
//! then measure where the two actually meet, including alternate routes.
use super::*;

struct Trip {
    actor: u32,
    launch: i32,
    target: Vec2i,
    previous: Vec2i,
    sample: Vec2i,
    stalled: i32,
    longest: i32,
    near_static: i32,
    longest_slow: i32,
    crossing: Option<i32>,
    arrival: Option<i32>,
    lost: Option<i32>,
}

impl Trip {
    fn new(game: &mut Engine, def: &str, from: &Vec2i, to: &Vec2i, wait: i32) -> Self {
        let start = center(from.x, from.y);
        Self {
            actor: deploy(game, 0, def, from.clone()),
            launch: wait + 1,
            target: center(to.x, to.y),
            previous: start.clone(),
            sample: start,
            stalled: 0,
            longest: 0,
            near_static: 0,
            longest_slow: 0,
            crossing: None,
            arrival: None,
            lost: None,
        }
    }

    fn observe(&mut self, w: &World, tick: i32) {
        if self.arrival.is_some() || self.lost.is_some() {
            return;
        }
        let Some(actor) = w.entities.get(self.actor).filter(|e| e.hp > 0) else {
            self.lost = Some(tick);
            return;
        };
        let pos = Vec2i {
            x: actor.x,
            y: actor.y,
        };
        if tick >= self.launch {
            self.stalled = if pos == self.previous {
                self.stalled + 1
            } else {
                0
            };
            self.longest = self.longest.max(self.stalled);
            // Watching speed alone misses cycles. Count consecutive complete
            // two-second windows with under 1/4 tile net displacement.
            if (tick - self.launch + 1) % 40 == 0 {
                self.near_static = if distance(pos.x, pos.y, &self.sample) < 250 {
                    self.near_static + 40
                } else {
                    0
                };
                self.longest_slow = self.longest_slow.max(self.near_static);
                self.sample = pos.clone();
            }
            if (pos.y - 30_500).abs() <= 150 && (12_000..=15_000).contains(&pos.x) {
                self.crossing.get_or_insert(tick);
            }
            if distance(pos.x, pos.y, &self.target) <= 1500 {
                self.arrival = Some(tick);
            }
        } else {
            self.sample = pos.clone();
        }
        self.previous = pos;
    }

    fn row(&self) -> Value {
        json!({"actor":self.actor,"launch":self.launch,"crossing":self.crossing,
            "arrival":self.arrival,"lost":self.lost,"longestStill":self.longest,
            "longestSlow":self.longest_slow,"pos":self.previous,
            "left":distance(self.previous.x,self.previous.y,&self.target)})
    }
}

// Positive offset: cart first. Empty cart with a normal Move, not a sale.
fn measure(game: &mut Engine, home: &Vec2i, unit: Option<&str>, cart: bool, offset: i32) -> Value {
    let west = Vec2i { x: 4, y: 48 };
    let mut trips = Vec::new();
    if let Some(def) = unit {
        trips.push(Trip::new(game, def, home, &west, offset.max(0)));
    }
    if cart {
        trips.push(Trip::new(game, "trade_cart", &west, home, (-offset).max(0)));
    }
    let mut nearest = i32::MAX;
    let mut encounter = None;
    let mut overlap = 0;
    let mut refused = 0;
    for tick in 1..=1800 {
        let orders: Vec<_> = trips
            .iter()
            .filter(|t| t.launch == tick)
            .map(|t| rush(0, t.actor, t.target.clone()))
            .collect();
        game.step(&orders);
        let w = game.world();
        refused += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        for t in &mut trips {
            t.observe(w, tick);
        }
        if let [a, b] = trips.as_slice()
            && trips
                .iter()
                .all(|t| tick >= t.launch && t.arrival.is_none() && t.lost.is_none())
        {
            let (p, q) = (&a.previous, &b.previous);
            if [p, q]
                .iter()
                .all(|p| (12_000..=15_000).contains(&p.x) && (27_000..=33_999).contains(&p.y))
            {
                overlap += 1;
            }
            let distance = distance(p.x, p.y, q);
            if distance < nearest {
                nearest = distance;
                encounter = Some(json!({"tick":tick,"a":p,"b":q,"gap":distance}));
            }
        }
        if trips
            .iter()
            .all(|t| t.arrival.is_some() || t.lost.is_some())
        {
            break;
        }
    }
    let data = json!({"unit":unit,"cart":cart,"offset":offset,"refused":refused,
        "encounter":encounter,"overlap":overlap,"trips":trips.iter().map(Trip::row).collect::<Vec<_>>()});
    println!("MEET {data}");
    assert_eq!(refused, 0);
    data
}

#[test]
#[ignore = "Blackwood 160294: cart returning against reinforcements, synchronized at the tree"]
fn west_lane_opposing_traffic() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let initial = opening(&pack, map, 2, 160294, false, BASE);
        let home = Survey::paths(initial.world(), 0, Passage::Any).origin;
        let replay = |unit, cart, offset| {
            let mut game =
                Engine::from_save(Arc::clone(&pack), initial.capture_save().unwrap()).unwrap();
            assert_eq!(game.state_hash(), initial.state_hash());
            measure(&mut game, &home, unit, cart, offset)
        };
        let landmark = |row: &Value| row["trips"][0]["crossing"].as_i64().unwrap_or(0) as i32;
        let cart = replay(None, true, 0);
        for unit in ["scout_cavalry", "spearman", "battering_ram"] {
            let alone = replay(Some(unit), false, 0);
            let sync = landmark(&cart) - landmark(&alone);
            for offset in [0, sync - 40, sync, sync + 40, sync + 400] {
                replay(Some(unit), true, offset);
            }
        }
    });
}
