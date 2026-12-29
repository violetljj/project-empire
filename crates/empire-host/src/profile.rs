//! Native tick profiling at the same engine, view-writer and clock boundaries as the live host.
use std::{
    env, io,
    path::Path,
    sync::{Arc, Mutex, mpsc},
    time::{Duration, Instant},
};

use empire_contracts::generated::{ReplayPlayer, RulesetId, SIM_TPS};
use empire_sim::engine::{AiStage, NavigationStage, Phase, TickStage};
use serde::Serialize;

use crate::{
    EngineRunner, SimSpeed,
    clock::TickClock,
    match_files,
    replay::ReplayRecorder,
    runner::{SimRunner, WorldView},
    saves::SaveStore,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
    view::{ViewExchange, ViewWriter},
};

pub const LATE_START: u32 = 64 * 60 * SIM_TPS;
const CHECKPOINT_SLOT: &str = "blackwood-64";

// Sim phase buckets, then host projection, view publication, and total work.
pub const COLUMNS: [&str; 10] = [
    "ai",
    "navigation",
    "combat",
    "economy",
    "fog",
    "commands",
    "other",
    "hostProjection",
    "publication",
    "total",
];

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Report {
    seed: i64,
    ruleset: Option<RulesetId>,
    seats: Vec<ReplayPlayer>,
    map_tiles: [i32; 2],
    initial_hash: u32,
    columns: [&'static str; 10],
    profiled: bool,
    windows: Vec<Window>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Window {
    ticks: [u32; 2],
    elapsed_ns: u64,
    samples_ns: Vec<[u64; 10]>,
    publication_parts_ns: Vec<[u64; 4]>,
    navigation_parts_ns: Vec<[u64; 8]>,
    ai_seats_ns: Vec<[[u64; 2]; 4]>,
    population: [i32; 2],
    published: u32,
    start_hash: u32,
    end_hash: u32,
}

fn bucket(stage: TickStage) -> usize {
    match stage {
        TickStage::Ai => 0,
        TickStage::Rules(Phase::Movement) | TickStage::Navigation(_) => 1,
        TickStage::Rules(Phase::BeforeCombat | Phase::Combat | Phase::Relics | Phase::Wildlife) => {
            2
        }
        TickStage::Economy(_)
        | TickStage::Rules(
            Phase::BuildingAuras
            | Phase::Influence
            | Phase::Economy
            | Phase::TradeAndGates
            | Phase::Production
            | Phase::AutoShelter,
        ) => 3,
        TickStage::Rules(Phase::Fog) => 4,
        TickStage::Commands => 5,
        TickStage::Rules(_) | TickStage::Finish => 6,
    }
}

fn navigation_bucket(stage: TickStage) -> usize {
    match stage {
        TickStage::Navigation(NavigationStage::Spatial) => 0,
        TickStage::Navigation(NavigationStage::Prepare) => 1,
        TickStage::Navigation(NavigationStage::Traffic) => 2,
        TickStage::Navigation(NavigationStage::Steering) => 3,
        TickStage::Navigation(NavigationStage::Avoidance) => 4,
        TickStage::Navigation(NavigationStage::Contacts) => 5,
        TickStage::Navigation(NavigationStage::Apply) => 6,
        _ => 7,
    }
}

fn nanos(duration: std::time::Duration) -> u64 {
    duration.as_nanos() as u64
}

#[derive(Default)]
struct TickSample {
    stages: [u64; 10],
    publication: [u64; 4],
    navigation: [u64; 8],
    ai_seats: [[u64; 2]; 4],
    published: bool,
}

#[derive(Default)]
struct SeatTiming {
    starts: [[Option<Instant>; 2]; 4],
    elapsed: [[u64; 2]; 4],
}

struct Probe {
    runner: EngineRunner,
    replay: ReplayRecorder,
    views: ViewWriter,
    view_reader: Arc<ViewExchange>,
    events: Vec<empire_contracts::generated::SimEvent>,
}

impl Probe {
    fn new(runner: EngineRunner) -> io::Result<Self> {
        let tick = runner.engine().world().tick;
        let header = runner.engine().export_replay().map_err(io::Error::other)?;
        let replay = ReplayRecorder::resume(header);
        let mut initial = WorldView {
            speed: SimSpeed::Octuple,
            observing: true,
            tick,
            state_hash: runner.state_hash(),
            ..WorldView::default()
        };
        runner.write_view(&mut initial);
        let (views, view_reader) = ViewWriter::new(initial);
        Ok(Self {
            runner,
            replay,
            views,
            view_reader,
            events: Vec::new(),
        })
    }

    fn tick(&mut self, window: Option<(&TickClock, bool, bool)>) -> TickSample {
        let mut sample = TickSample::default();
        let row = &mut sample.stages;
        let tick = self.runner.engine().world().tick;
        if let Some((clock, profiled, force_view)) = window {
            let started = Instant::now();
            let seats = Mutex::new(SeatTiming::default());
            let observe_ai = |id: i32, stage, begin| {
                let at = Instant::now();
                let mut seats = seats.lock().expect("seat timing collector");
                let index = match stage {
                    AiStage::View => 0,
                    AiStage::Planning => 1,
                    // These nested spans are already included in View.
                    AiStage::Ratings | AiStage::Projection | AiStage::Economy | AiStage::Recruitment => return,
                };
                // This probe always opens the four Blackwood seats with IDs 0..4.
                let seat = id as usize;
                if begin {
                    seats.starts[seat][index] = Some(at);
                } else {
                    let start = seats.starts[seat][index]
                        .take()
                        .expect("AI end without start");
                    seats.elapsed[seat][index] += nanos(at.duration_since(start));
                }
            };
            let (mut at, mut col, mut nav_col) = (started, 6, 7);
            let projection = if profiled {
                self.runner.tick_with_phase_observer(
                    &[],
                    |stage| {
                        let now = Instant::now();
                        let elapsed = nanos(now.duration_since(at));
                        row[col] += elapsed;
                        if col == 1 {
                            sample.navigation[nav_col] += elapsed;
                        }
                        (at, col, nav_col) = (now, bucket(stage), navigation_bucket(stage));
                    },
                    &observe_ai,
                    Instant::now,
                )
            } else {
                self.runner.tick_with_sim_boundary(&[], Instant::now)
            };
            row[col] += nanos(projection.duration_since(at));
            let publish = Instant::now();
            row[7] = nanos(publish.duration_since(projection));
            let hash = self.runner.state_hash();
            let commands = self.runner.take_replay_commands(Vec::new());
            self.replay.record(tick, commands, hash);
            let view_started = Instant::now();
            let built = if self.views.needs_tick(force_view) {
                sample.published = true;
                self.views
                    .publish_with_boundary(
                        &self.runner,
                        tick + 1,
                        hash,
                        clock.interpolation_period(),
                        Instant::now,
                    )
                    .1
            } else {
                view_started
            };
            let published = Instant::now();
            self.runner.take_events(&mut self.events);
            self.events.clear();
            let end = Instant::now();
            row[8] = nanos(end.duration_since(publish));
            row[9] = nanos(end.duration_since(started));
            sample.ai_seats = seats.into_inner().expect("seat timing collector").elapsed;
            sample.publication = [
                nanos(view_started.duration_since(publish)),
                nanos(built.duration_since(view_started)),
                nanos(published.duration_since(built)),
                nanos(end.duration_since(published)),
            ];
        } else {
            // Fast-forward the same match without waiting for clocks or building unused views.
            self.runner.tick(&[]);
            self.runner.take_events(&mut self.events);
            self.events.clear();
            let hash = self.runner.state_hash();
            let commands = self.runner.take_replay_commands(Vec::new());
            self.replay.record(tick, commands, hash);
        }
        sample
    }

    fn can_step(&self, tick: u32) -> io::Result<()> {
        if self.runner.match_ended() {
            return Err(io::Error::other(format!(
                "match ended at tick {tick} before the requested window"
            )));
        }
        Ok(())
    }

    fn fast_forward(&mut self, boundary: u32) -> io::Result<()> {
        let mut tick = self.runner.engine().world().tick;
        while tick < boundary {
            self.can_step(tick)?;
            self.tick(None);
            tick += 1;
            if tick.is_multiple_of(12_000) {
                eprintln!("[sim-profile] fast-forwarded to tick {tick}");
            }
        }
        Ok(())
    }

    fn measure(&mut self, start: u32, end: u32, profiled: bool) -> io::Result<Window> {
        self.fast_forward(start)?;
        let start_hash = self.runner.engine().state_hash();
        let mut tick = self.runner.engine().world().tick;
        // Keep the sender alive so waits have the same timeout semantics as the live inbox.
        let (_sender, inbox) = mpsc::channel::<()>();
        let started = Instant::now();
        let mut clock = TickClock::new(started, SimSpeed::Octuple, false);
        let mut burst = 0;
        let mut published = 0;
        let mut next_frame = started;
        let frame_period = Duration::from_nanos(1_000_000_000 / 60);
        let mut samples_ns = Vec::with_capacity((end - start) as usize);
        let mut publication_parts_ns = Vec::with_capacity(samples_ns.capacity());
        let mut navigation_parts_ns = Vec::with_capacity(samples_ns.capacity());
        let mut ai_seats_ns = Vec::with_capacity(samples_ns.capacity());
        let mut population = [i32::MAX, 0];
        eprintln!("[sim-profile] sampling [{start}, {end}) at 8x");
        while tick < end {
            let now = Instant::now();
            if now >= next_frame {
                // Emulate the renderer's 60 Hz pull without GPU or persistent snapshot holds.
                self.view_reader.sample(now);
                next_frame += frame_period;
                if next_frame <= now {
                    next_frame = now + frame_period;
                }
            }
            if !clock.claim_tick(now, burst) {
                burst = 0;
                if let Some(wait) = clock.wait(now) {
                    let _ = inbox.recv_timeout(wait);
                }
                continue;
            }
            self.can_step(tick)?;
            let pop = self
                .runner
                .engine()
                .world()
                .players
                .values()
                .map(|seat| seat.population)
                .sum();
            population = [population[0].min(pop), population[1].max(pop)];
            let sample = self.tick(Some((&clock, profiled, tick + 1 == end)));
            published += u32::from(sample.published);
            samples_ns.push(sample.stages);
            publication_parts_ns.push(sample.publication);
            navigation_parts_ns.push(sample.navigation);
            ai_seats_ns.push(sample.ai_seats);
            tick += 1;
            burst += 1;
        }
        Ok(Window {
            ticks: [start, end],
            elapsed_ns: nanos(started.elapsed()),
            samples_ns,
            publication_parts_ns,
            navigation_parts_ns,
            ai_seats_ns,
            population,
            published,
            start_hash,
            end_hash: self.runner.engine().state_hash(),
        })
    }
}

fn open_blackwood(registry: &[u8]) -> io::Result<Probe> {
    let settings = SkeletonMatch {
        seats: 4,
        ..SkeletonMatch::default()
    };
    let ruleset = skeleton_match::skirmish_ruleset(env::var("EMPIRE_RULESET").as_deref())?;
    // The frozen Legacy evidence was created with the base registry and no saved ruleset.
    let benchmark_ruleset = (ruleset == RulesetId::DesktopV1).then_some(ruleset);
    let (registry, config) = skeleton_match::opening_with_ruleset(
        registry,
        PACKAGED_CATALOG,
        &settings,
        benchmark_ruleset,
    )?;
    let (engine, viewer) = match_files::create_engine(registry, config)?;
    let seats = &engine.world().config.players;
    if seats.len() != 4 || seats.iter().any(|seat| !seat.is_ai) {
        return Err(io::Error::other(
            "profile requires four AI seats; set EMPIRE_OBSERVE=1",
        ));
    }
    Probe::new(EngineRunner::new(engine, viewer))
}

/// Drive an unattended desktop skirmish with the same roster, chart and AI as the client.
pub fn desktop_observer(registry: &[u8], settings: &SkeletonMatch) -> io::Result<EngineRunner> {
    let (registry, mut config) = skeleton_match::opening_with_ruleset(
        registry,
        PACKAGED_CATALOG,
        settings,
        Some(RulesetId::DesktopV1),
    )?;
    skeleton_match::chart_opening(&mut config);
    let (engine, viewer) = match_files::create_engine(registry, config)?;
    if engine.world().config.players.iter().any(|seat| !seat.is_ai) {
        return Err(io::Error::other("set EMPIRE_OBSERVE=1 for all-AI play"));
    }
    Ok(EngineRunner::new(engine, viewer))
}

pub fn direct_opening_hash(registry: &[u8]) -> io::Result<u32> {
    let settings = SkeletonMatch::from_env()?;
    let ruleset = skeleton_match::skirmish_ruleset(env::var("EMPIRE_RULESET").as_deref())?;
    let (registry, config) =
        skeleton_match::opening_with_ruleset(registry, PACKAGED_CATALOG, &settings, Some(ruleset))?;
    let (engine, _) = match_files::create_engine(registry, config)?;
    Ok(engine.state_hash())
}

pub fn prepare_blackwood(registry: &[u8], directory: &Path) -> io::Result<u32> {
    let mut probe = open_blackwood(registry)?;
    probe.fast_forward(LATE_START)?;
    let image = probe.runner.capture_save().map_err(io::Error::other)?;
    SaveStore::new(directory.to_owned()).write(CHECKPOINT_SLOT.into(), None, false, &image)?;
    Ok(image.engine.state_hash())
}

pub fn blackwood(
    registry: &[u8],
    windows: &[(u32, u32)],
    profiled: bool,
    checkpoint: Option<&Path>,
) -> io::Result<Report> {
    let mut probe = open_blackwood(registry)?;
    let world = probe.runner.engine().world();
    let seed = world.config.seed;
    let seats = world.config.players.clone();
    let map_tiles = [world.map.width, world.map.height];
    let ruleset = world.config.ruleset;
    let initial_hash = probe.runner.engine().state_hash();
    let mut results = Vec::with_capacity(windows.len());
    let mut boundary = 0;
    for &(start, end) in windows {
        if start < boundary || end <= start {
            return Err(io::Error::other(
                "sample windows must be ordered, nonempty and disjoint",
            ));
        }
        if start == LATE_START
            && let Some(directory) = checkpoint
        {
            let (_, image) = SaveStore::new(directory.to_owned()).read(CHECKPOINT_SLOT)?;
            let opening = &probe.runner.engine().world().config;
            let config = image.engine.config();
            if image.engine.tick() != LATE_START
                || config.seed != seed
                || config.ruleset != ruleset
                || config.players != seats
                || config.map != opening.map
            {
                return Err(io::Error::other(
                    "expected the matching Blackwood profile save at tick 76800",
                ));
            }
            let registry = Arc::clone(&probe.runner.engine().world().registry);
            probe =
                Probe::new(EngineRunner::from_save(registry, image).map_err(io::Error::other)?)?;
        }
        results.push(probe.measure(start, end, profiled)?);
        boundary = end;
    }
    Ok(Report {
        seed,
        ruleset,
        seats,
        map_tiles,
        initial_hash,
        columns: COLUMNS,
        profiled,
        windows: results,
    })
}
