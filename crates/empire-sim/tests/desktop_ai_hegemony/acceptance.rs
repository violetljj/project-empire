use std::{
    collections::{BTreeMap, BTreeSet},
    error::Error,
    fs, io,
    path::{Path, PathBuf},
    process::Command,
    sync::{Arc, Mutex},
    time::Instant,
};

use empire_contracts::generated::{
    MapDocument, MapSkeletonDef, ReplayDocument, SIM_TPS, SimCommand, SimEvent, Vec2i,
};
use empire_sim::{
    content::ContentRegistry,
    desktop_ai::{economy, military},
    engine::{Engine, World, open_replay, play_replay},
    mapgen::skeleton,
};
use serde::Serialize;

use super::{REGISTRY, match_config, players};

#[path = "../support/long_matches.rs"]
mod pool;

const LIMIT: u32 = 45 * 60 * SIM_TPS;
const INTERCEPT_LIMIT: u32 = 2 * 60 * SIM_TPS;
const REPLAY_SEEDS: [i64; 2] = [1000, 1002];
const AI_LIMIT_NS: u128 = 500_000;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
enum Route {
    Economy,
    Diplomacy,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Clock {
    player: i32,
    route: Route,
    tick: u32,
    intercept: Option<Response>,
}

#[derive(Debug, Serialize)]
struct Response {
    player: i32,
    tick: u32,
    order: SimCommand,
}

#[derive(Default, Serialize)]
#[serde(rename_all = "camelCase")]
struct Peak {
    guarded_routes: i32,
    wealth: i32,
    regions: i32,
    total_regions: i32,
}

#[derive(Default)]
struct Timing {
    started: Option<Instant>,
    nanos: Vec<(u128, u32)>,
}

#[derive(Default, Serialize)]
struct SlowBeats {
    economy: usize,
    military: usize,
    diplomacy: usize,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Row {
    seed: i64,
    tick: u32,
    hash: u32,
    game_over: Option<SimEvent>,
    clocks: Vec<Clock>,
    peaks: [Peak; 4],
    rejected: Vec<SimEvent>,
    p50_ns: [u128; 4],
    p99_ns: [u128; 4],
    slow_beats: [SlowBeats; 4],
}

enum Job {
    Match(i64),
    Replay(Box<Tape>),
}

struct Tape {
    seed: i64,
    tick: u32,
    hash: u32,
    map: Arc<MapDocument>,
    replay: ReplayDocument,
}

impl Tape {
    fn verify(self, registry: &Arc<ContentRegistry>) -> Result<(), io::Error> {
        let replay = |round| {
            let mut engine = open_replay(Arc::clone(registry), (*self.map).clone(), &self.replay)
                .map_err(io::Error::other)?;
            engine.install_gameplay_systems();
            play_replay(&mut engine, &self.replay, self.tick).map_err(io::Error::other)?;
            assert_eq!(
                engine.state_hash(),
                self.hash,
                "seed {} replay {round}",
                self.seed
            );
            println!(
                "seed {} replay {round}/2 reproduced {:08x}",
                self.seed, self.hash
            );
            Ok(())
        };
        std::thread::scope(|scope| {
            let first = scope.spawn(|| empire_sim::batch::single_threaded(|| replay(1)));
            replay(2)?;
            first.join().expect("replay worker")
        })
    }
}

#[test]
#[ignore = "ten full Blackwood 2v2 matches and fixed-order replays"]
fn blackwood_two_on_two() -> Result<(), Box<dyn Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let output = std::env::var_os("EMPIRE_HEGEMONY_OUT")
        .map_or_else(|| root.join("tmp/task-259/blackwood"), PathBuf::from);
    let limit = std::env::var("EMPIRE_HEGEMONY_TICKS")
        .ok()
        .map(|value| value.parse())
        .transpose()?
        .unwrap_or(LIMIT);
    let seed = std::env::var("EMPIRE_HEGEMONY_SEED")
        .ok()
        .map(|value| value.parse::<i64>())
        .transpose()?;
    let run = Command::new("node")
        .args([
            "--experimental-strip-types",
            "tools/map-preview/skeletons.mjs",
        ])
        .current_dir(&root)
        .output()?;
    assert!(
        run.status.success(),
        "{}",
        String::from_utf8_lossy(&run.stderr)
    );
    let definition = serde_json::from_slice::<Vec<MapSkeletonDef>>(&run.stdout)?
        .into_iter()
        .find(|map| map.id == "blackwood_pass")
        .expect("authored Blackwood");
    let registry = Arc::new(ContentRegistry::from_json(REGISTRY)?);
    fs::create_dir_all(&output)?;
    let jobs: Vec<_> = (1000..1010)
        .filter(|s| seed.is_none_or(|id| *s == id))
        .map(Job::Match)
        .collect();
    assert!(!jobs.is_empty(), "no configured seed");
    let mut rows: Vec<_> = pool::run_matches(jobs, |job| {
        empire_sim::batch::single_threaded(|| match job {
            Job::Match(id) => {
                let verify = limit == LIMIT && seed.is_none() && REPLAY_SEEDS.contains(&id);
                match play(&registry, &definition, id, limit, &output, verify) {
                    Ok((row, replay)) => (Ok(Some(row)), replay),
                    Err(error) => (Err(io::Error::other(error.to_string())), None),
                }
            }
            Job::Replay(tape) => (tape.verify(&registry).map(|()| None), None),
        })
    })
    .into_iter()
    .collect::<Result<Vec<_>, _>>()?
    .into_iter()
    .flatten()
    .collect();
    rows.sort_by_key(|row| row.seed);
    fs::write(output.join("suite.json"), serde_json::to_vec_pretty(&rows)?)?;
    if limit == LIMIT && seed.is_none() {
        assert!(
            rows.iter()
                .all(|row| row.tick == LIMIT || row.game_over.is_some())
        );
        assert!(
            rows.iter()
                .all(|row| row.p99_ns.iter().all(|&ns| ns < AI_LIMIT_NS))
        );
        let starters = rows.iter().filter(|row| !row.clocks.is_empty()).count();
        let wins = rows
            .iter()
            .filter(|row| {
                matches!(&row.game_over, Some(SimEvent::GameOver { reason, .. })
                if reason == "economic_hegemony" || reason == "diplomatic_hegemony")
            })
            .count();
        let missed = rows
            .iter()
            .flat_map(|row| &row.clocks)
            .filter(|clock| clock.intercept.is_none())
            .count();
        assert!(
            starters >= 4 && wins >= 1 && missed == 0,
            "started {starters}/10, hegemony wins {wins}/10, unanswered clocks {missed}"
        );
    }
    Ok(())
}

fn play(
    registry: &Arc<ContentRegistry>,
    definition: &MapSkeletonDef,
    seed: i64,
    limit: u32,
    out: &Path,
    verify: bool,
) -> Result<(Row, Option<Job>), Box<dyn Error>> {
    let map = skeleton::generate_desktop(registry, definition, seed, 4, false)?.map;
    let mut engine = Engine::new_live(
        Arc::clone(registry),
        match_config(map, players(registry, 4)),
    )?;
    let timing: [Mutex<Timing>; 4] = Default::default();
    let mut peaks: [Peak; 4] = Default::default();
    let mut starts: Vec<Clock> = Vec::new();
    let mut active = BTreeMap::new();
    let mut waiting: Vec<usize> = Vec::new();
    observe_progress(engine.world(), &mut peaks);
    while engine.world().tick < limit && engine.world().game_over.is_none() {
        let tick = engine.world().tick;
        let observe = |seat: i32, started: bool| {
            let mut sample = timing[seat as usize].lock().expect("seat timing");
            if started {
                sample.started = Some(Instant::now());
            } else {
                let elapsed = sample.started.take().expect("decision start").elapsed();
                sample.nanos.push((elapsed.as_nanos(), tick));
            }
        };
        engine.step_with_ai_observer(&[], &observe);
        assert_eq!(engine.world().tick, tick + 1, "seed {seed} stalled");
        let commands = engine.take_replay_commands();
        waiting.retain(|&idx| {
            let clock = &mut starts[idx];
            if tick.saturating_sub(clock.tick) > INTERCEPT_LIMIT {
                return false;
            }
            if let Some(order) = commands
                .iter()
                .find(|order| intercepts(engine.world(), clock, order))
            {
                clock.intercept = Some(Response {
                    player: order.player_id(),
                    tick,
                    order: order.clone(),
                });
                return false;
            }
            true
        });
        observe_progress(engine.world(), &mut peaks);
        let already_observed = starts.len();
        observe_clocks(engine.world(), &mut starts, &mut active);
        waiting.extend(already_observed..starts.len());
        for clock in &starts[already_observed..] {
            println!(
                "seed {seed} tick {} {:?} countdown for seat {}",
                clock.tick, clock.route, clock.player
            );
        }
    }
    let world = engine.world();
    let mut p50_ns = [0; 4];
    let mut p99_ns = [0; 4];
    let mut slow_beats: [SlowBeats; 4] = Default::default();
    let economy = economy::Controller::default();
    let military = military::Controller::default();
    for (seat, lock) in timing.into_iter().enumerate() {
        let mut active = lock.into_inner().expect("seat timing").nanos;
        for &(_, tick) in active.iter().filter(|&&(ns, _)| ns >= AI_LIMIT_NS) {
            let slow = &mut slow_beats[seat];
            if economy.should_decide(tick, seat as i32) {
                slow.economy += 1;
            } else if military.should_decide(tick, seat as i32) {
                slow.military += 1;
            } else {
                slow.diplomacy += 1;
            }
        }
        active.sort_unstable();
        let all = world.tick as usize;
        let idle = all.saturating_sub(active.len());
        let percentile = |p: usize| {
            (all * p)
                .div_ceil(100)
                .checked_sub(idle + 1)
                .map_or(0, |i| active[i].0)
        };
        p50_ns[seat] = percentile(50);
        p99_ns[seat] = percentile(99);
    }
    let row = Row {
        seed,
        tick: world.tick,
        hash: engine.state_hash(),
        game_over: world.game_over.clone(),
        clocks: starts,
        peaks,
        rejected: world
            .events
            .iter()
            .filter(|event| matches!(event, SimEvent::CommandRejected { .. }))
            .cloned()
            .collect(),
        p50_ns,
        p99_ns,
        slow_beats,
    };
    let replay = engine.export_replay()?;
    let map = &*world.map;
    fs::write(
        out.join(format!("seed-{seed}.json")),
        serde_json::to_vec_pretty(&row)?,
    )?;
    fs::write(
        out.join(format!("seed-{seed}.replay.json")),
        serde_json::to_vec(&replay)?,
    )?;
    fs::write(
        out.join(format!("seed-{seed}.map.json")),
        serde_json::to_vec(map)?,
    )?;
    println!(
        "seed {seed} tick {} {:08x}, clocks {}, p99 {:?} ns",
        row.tick,
        row.hash,
        row.clocks.len(),
        row.p99_ns
    );
    let replay_job = verify.then(|| {
        Job::Replay(Box::new(Tape {
            seed,
            tick: row.tick,
            hash: row.hash,
            map: Arc::clone(&world.map),
            replay,
        }))
    });
    Ok((row, replay_job))
}

fn observe_progress(world: &World, peaks: &mut [Peak; 4]) {
    for (seat, peak) in peaks.iter_mut().enumerate() {
        let progress = world
            .hegemony_progress(seat as i32)
            .expect("Blackwood territories");
        peak.guarded_routes = peak
            .guarded_routes
            .max(progress.economy.guarded_trade_routes);
        peak.wealth = peak.wealth.max(progress.economy.wealth);
        peak.regions = peak.regions.max(progress.diplomacy.controlled_regions);
        peak.total_regions = progress.diplomacy.total_regions;
    }
}

fn observe_clocks(
    world: &World,
    starts: &mut Vec<Clock>,
    active: &mut BTreeMap<(i32, Route), usize>,
) {
    let current: BTreeSet<_> = world
        .hegemony_countdowns()
        .flat_map(|clock| {
            [
                (Route::Economy, clock.economy),
                (Route::Diplomacy, clock.diplomacy),
            ]
            .into_iter()
            .filter_map(move |(route, remaining)| remaining.map(|_| (clock.player_id, route)))
        })
        .collect();
    active.retain(|key, _| current.contains(key));
    for (player, route) in current {
        active.entry((player, route)).or_insert_with(|| {
            let index = starts.len();
            starts.push(Clock {
                player,
                route,
                tick: world.tick,
                intercept: None,
            });
            index
        });
    }
}

fn intercepts(world: &World, clock: &Clock, order: &SimCommand) -> bool {
    let player = order.player_id();
    if player == clock.player || world.mutually_allied(player, clock.player) {
        return false;
    }
    let claimant = |seat| {
        seat == clock.player
            || world
                .players
                .get(&seat)
                .is_some_and(|subject| subject.overlord_id == Some(clock.player))
    };
    match order {
        SimCommand::AttackTarget {
            target_entity_id, ..
        } if clock.route == Route::Economy => {
            world.entities.get(*target_entity_id).is_some_and(|actor| {
                claimant(actor.owner_id)
                    && world
                        .get_def_for_entity(actor)
                        .tags
                        .iter()
                        .any(|tag| tag == "market" || tag == "trade")
            })
        }
        SimCommand::AttackMove { target, .. } => {
            world.region_views(-1).into_iter().flatten().any(|region| {
                region.controller_player_id.is_some_and(claimant)
                    && near(target, &region.capture_tile)
            })
        }
        _ => false,
    }
}

fn near(target: &Vec2i, tile: &Vec2i) -> bool {
    let square = |milli: i32, tile: i32| (i64::from(milli) - i64::from(tile) * 1000 - 500).pow(2);
    square(target.x, tile.x) + square(target.y, tile.y) <= 6_000_i64.pow(2)
}
