//! Suspicious observations are leads for a repro, never simulation rules or failures.
//! Sample once per simulated second even in compact mode; keep only the longest
//! example for each entity and report three per category and seat.
use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState, EntityKind, SIM_TPS, SimCommand};
use empire_sim::engine::World;
use serde_json::{Value, json};

const MOTION_SECONDS: u32 = 20;
type Examples = BTreeMap<(i32, &'static str, u32), (u32, Value)>;

#[derive(Default)]
pub(super) struct Signals {
    watches: BTreeMap<u32, Watch>,
    longest: Examples,
    repeats: BTreeMap<(i32, String), (u32, u32, u32)>,
    turns: BTreeMap<(i32, Vec<u32>), Turns>,
    losses: BTreeMap<(i32, i32, i32), Cluster>,
}

#[derive(Default)]
struct Cluster {
    count: u32,
    first: u32,
    last: u32,
    at: (i32, i32),
}

impl Cluster {
    fn add(&mut self, tick: u32, at: (i32, i32)) {
        if self.count == 0 {
            self.first = tick;
            self.at = at;
        }
        self.count += 1;
        self.last = tick;
    }
}

#[derive(Default)]
struct Turns {
    last_two: [Option<(u32, (i32, i32))>; 2],
    flips: Cluster,
}

impl Turns {
    // Count successive A-B-A destinations within two military decision
    // intervals. Ordinary repeats and queued waypoints aren't reversals.
    fn visit(&mut self, tick: u32, goal: (i32, i32), position: (i32, i32)) {
        if let [Some((start, a)), Some((_, b))] = self.last_two
            && tick - start <= 16
            && a == goal
            && b != goal
        {
            self.flips.add(tick, position);
        }
        self.last_two = [self.last_two[1], Some((tick, goal))];
    }
}

struct Watch {
    since: u32,
    seen: u32,
    at: (i32, i32),
    seat: i32,
    project: bool,
    progress: i32,
}

impl Signals {
    pub(super) fn casualty(&mut self, seat: i32, tick: u32, x: i32, y: i32) {
        let cell = (seat, x.div_euclid(1000), y.div_euclid(1000));
        self.losses.entry(cell).or_default().add(tick, (x, y));
    }

    pub(super) fn order(&mut self, w: &World, order: &SimCommand) {
        let tick = w.tick.saturating_sub(1);
        if let SimCommand::Move {
            entity_ids,
            target,
            queued,
            ..
        }
        | SimCommand::AttackMove {
            entity_ids,
            target,
            queued,
            ..
        } = order
            && *queued != Some(true)
            && let Some(&first) = entity_ids.first()
        {
            let position = w
                .entities
                .get(first)
                .map_or((target.x, target.y), |e| (e.x, e.y));
            self.turns
                .entry((order.player_id(), entity_ids.clone()))
                .or_default()
                .visit(tick, (target.x, target.y), position);
        }
        if !matches!(
            order.wire_type(),
            "move"
                | "attack_move"
                | "attack_target"
                | "guard"
                | "unpack_building"
                | "set_stance"
                | "build"
                | "train"
                | "slaughter_herd"
                | "trade"
        ) {
            return;
        }
        // Group the entire command, including recipients, not merely its verb.
        if let Ok(key) = serde_json::to_string(order) {
            let entry = self
                .repeats
                .entry((order.player_id(), key))
                .or_insert((0, tick, tick));
            entry.0 += 1;
            entry.2 = tick;
        }
    }

    pub(super) fn sample(&mut self, world: &World) {
        let tick = world.tick;
        if !tick.is_multiple_of(SIM_TPS) {
            return;
        }
        for e in world
            .entities
            .owned()
            .filter(|e| e.owner_id >= 0 && e.hp > 0 && e.garrisoned_in_id.is_none())
        {
            let project = !e.is_complete
                && e.construction_work_total > 0
                && world.get_def_for_entity(e).kind == EntityKind::Building;
            if !project
                && !matches!(
                    e.action,
                    EntityActionState::Moving | EntityActionState::Returning
                )
            {
                continue;
            }
            let progress = if project {
                e.construction_work_done
            } else {
                e.carry_amount
            };
            let start = || Watch {
                since: tick,
                seen: tick,
                at: (e.x, e.y),
                seat: e.owner_id,
                project,
                progress,
            };
            let watch = self.watches.entry(e.id).or_insert_with(start);
            if e.owner_id != watch.seat
                || project != watch.project
                || progress != watch.progress
                || e.x.abs_diff(watch.at.0).max(e.y.abs_diff(watch.at.1)) >= 500
            {
                *watch = start();
            }
            watch.seen = tick;
            let delay = tick - watch.since;
            let (kind, limit) = if project {
                ("foundation", 60)
            } else {
                ("motion", MOTION_SECONDS)
            };
            if delay < limit * SIM_TPS {
                continue;
            }
            let key = (e.owner_id, kind, e.id);
            if let Some((best, event)) = self.longest.get_mut(&key) {
                if *best >= delay {
                    continue;
                }
                if event["since"] == watch.since {
                    *best = delay;
                    event["duration"] = delay.into();
                    continue;
                }
            }
            self.longest.insert(
                key,
                (
                    delay,
                    json!({
                        "type":kind, "seat":e.owner_id, "tick":watch.since + limit * SIM_TPS,
                        "since":watch.since, "duration":delay, "entity":e.id, "def":e.def_id,
                        "x":e.x, "y":e.y, "amount":e.carry_amount
                    }),
                ),
            );
        }
        self.watches.retain(|_, w| w.seen == tick);
        if tick.is_multiple_of(5 * SIM_TPS) {
            // A long game can see hundreds of isolated delays. Show the local
            // peak separately; do not count different waves as one blockage.
            let waiting = self.watches.iter().filter_map(|(&id, w)| {
                if w.project || tick - w.since < MOTION_SECONDS * SIM_TPS {
                    return None;
                }
                let actor = world.entities.get(id)?;
                Some((w.seat, actor.x.div_euclid(1000), actor.y.div_euclid(1000)))
            });
            Self::local_peak(&mut self.longest, tick, waiting);
        }
    }

    fn local_peak(
        longest: &mut Examples,
        tick: u32,
        waiting: impl Iterator<Item = (i32, i32, i32)>,
    ) {
        // Each tile belongs to nine sliding 3x3 windows. Never split a queue
        // simply because it crosses a multiple of three.
        let mut windows = BTreeMap::new();
        for (seat, x, y) in waiting {
            for cx in (x - 1).max(0)..=x + 1 {
                for cy in (y - 1).max(0)..=y + 1 {
                    *windows.entry((seat, cx, cy)).or_insert(0u32) += 1;
                }
            }
        }
        for ((seat, x, y), count) in windows {
            let key = (seat, "crowd", 0);
            if count >= 3 && longest.get(&key).is_none_or(|(n, _)| count > *n) {
                longest.insert(
                    key,
                    (
                        count,
                        json!({
                            "type":"crowd","seat":seat,"tick":tick,"count":count,
                            "x":x*1000+500,"y":y*1000+500,
                        }),
                    ),
                );
            }
        }
    }

    pub(super) fn report(&mut self) -> Value {
        let mut groups = BTreeMap::<(i32, &str), Vec<(u32, Value)>>::new();
        for ((seat, kind, _), sample) in std::mem::take(&mut self.longest) {
            groups.entry((seat, kind)).or_default().push(sample);
        }
        for ((seat, key), (count, first, last)) in std::mem::take(&mut self.repeats) {
            if count < 8 {
                continue;
            }
            let Ok(cmd) = serde_json::from_str::<Value>(&key) else {
                continue;
            };
            let target = &cmd["target"];
            groups.entry((seat,"repeated")).or_default().push((count,json!({
                "type":"repeated", "seat":seat, "tick":first, "last":last, "count":count,
                "action":cmd["type"], "entity":cmd["entityIds"][0].as_u64().or_else(||cmd["entityId"].as_u64()).or_else(||cmd["buildingId"].as_u64()),
                "def":cmd["unitDefId"],
                "x":target["x"].as_i64().or_else(|| cmd["tileX"].as_i64().map(|t| t * 1000 + 500)),
                "y":target["y"].as_i64().or_else(|| cmd["tileY"].as_i64().map(|t| t * 1000 + 500))
            })));
        }
        let mut reversals = 0;
        for ((seat, ids), turns) in std::mem::take(&mut self.turns) {
            let f = turns.flips;
            reversals += f.count;
            if f.count >= 2 {
                groups.entry((seat, "reversal")).or_default().push((
                    f.count,
                    json!({
                        "type":"reversal","seat":seat,"tick":f.first,"last":f.last,"count":f.count,
                        "entity":ids[0], "x":f.at.0,"y":f.at.1
                    }),
                ));
            }
        }
        for ((seat, ..), f) in std::mem::take(&mut self.losses) {
            if f.count >= 6 {
                groups.entry((seat, "hotspot")).or_default().push((
                    f.count,
                    json!({
                        "type":"hotspot","seat":seat,"tick":f.first,"last":f.last,"count":f.count,
                        "x":f.at.0,"y":f.at.1
                    }),
                ));
            }
        }
        let mut counts = BTreeMap::<i32, BTreeMap<&str, usize>>::new();
        let mut samples = Vec::new();
        for ((seat, kind), mut rows) in groups {
            counts.entry(seat).or_default().insert(kind, rows.len());
            rows.sort_by_key(|(n, _)| std::cmp::Reverse(*n));
            samples.extend(rows.into_iter().take(3).map(|(_, v)| v));
        }
        json!({"counts":counts,"samples":samples,"reversals":reversals})
    }
}

#[test]
fn congestion_requires_a_shared_time_window_and_owner() {
    let mut scan = Signals::default();
    for tick in [1000, 1100] {
        Signals::local_peak(
            &mut scan.longest,
            tick,
            [(0, 2, 6), (0, 3, 6), (1, 2, 6)].into_iter(),
        );
    }
    assert!(scan.longest.is_empty());
    Signals::local_peak(
        &mut scan.longest,
        1200,
        [(0, 2, 6), (0, 3, 6), (0, 4, 7), (0, 8, 8)].into_iter(),
    );
    let report = scan.report();
    let peak = &report["samples"][0];
    assert_eq!(peak["count"], 3);
    assert_eq!(peak["tick"], 1200);
    assert_eq!(peak["x"], 3500);
}

#[test]
fn repeated_destinations_are_not_rapid_reversals_and_losses_must_share_a_seat() {
    let mut turns = Turns::default();
    for (tick, x) in [
        (0, 1),
        (8, 2),
        (16, 1),
        (24, 2),
        (32, 2),
        (40, 2),
        (48, 1),
        (57, 2),
    ] {
        turns.visit(tick, (x, 0), (800, 600));
    }
    assert_eq!(
        (turns.flips.count, turns.flips.first, turns.flips.last),
        (2, 16, 24)
    );
    let mut scan = Signals::default();
    for tick in 0..5 {
        scan.casualty(0, tick, 1000, 1500);
        scan.casualty(1, tick, 1500, 1500);
        scan.casualty(0, tick, 2000, 1500);
    }
    scan.casualty(1, 30, 1999, 1500);
    let report = scan.report();
    let samples = report["samples"].as_array().unwrap();
    assert_eq!(samples.len(), 1);
    assert_eq!(samples[0]["seat"], 1);
    assert_eq!(samples[0]["count"], 6);
}
