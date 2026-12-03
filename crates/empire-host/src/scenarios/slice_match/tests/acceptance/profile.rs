use std::{
    collections::BTreeMap,
    error::Error,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};

use empire_sim::engine::{Engine, Phase, TickSystem, World, open_replay, play_replay};

use super::{Job, LIMIT, Tape, play};

type Timings = BTreeMap<&'static str, Duration>;

#[derive(Default)]
struct Samples {
    last: Option<(Instant, Phase)>,
    decisions: [Option<(Instant, Instant)>; 3],
    totals: Timings,
    fog_calls: u32,
    fog_samples: u32,
    fog_sample_time: Duration,
}

#[derive(Clone, Default)]
pub(super) struct Profile(Arc<Mutex<Samples>>);

impl Profile {
    pub(super) fn install(&self, engine: &mut Engine) {
        engine.add_system(self.clone());
    }

    pub(super) fn start_tick(&self) {
        self.0.lock().unwrap().last = Some((Instant::now(), Phase::Terms));
    }

    pub(super) fn decision(&self, seat: usize, start: Instant, end: Instant) {
        self.0.lock().unwrap().decisions[seat] = Some((start, end));
    }

    pub(super) fn end_tick(&self) {
        let mut samples = self.0.lock().unwrap();
        let (last, _) = samples.last.take().unwrap();
        *samples.totals.entry("end of step").or_default() += last.elapsed();
    }

    fn print(&self) -> &'static str {
        let samples = self.0.lock().unwrap();
        eprintln!("Slice match live pipeline, seed 1000. Denominator: time in Engine::step.");
        let hottest = print_timings(&samples.totals);
        let total = samples
            .totals
            .values()
            .map(Duration::as_secs_f64)
            .sum::<f64>();
        let fog = samples.fog_sample_time.as_secs_f64() * f64::from(samples.fog_calls)
            / f64::from(samples.fog_samples);
        eprintln!(
            "{fog:9.4} s {:7.3}% World::update_fog estimate from {} samples / {} calls (included in Fog above)",
            100.0 * fog / total,
            samples.fog_samples,
            samples.fog_calls,
        );
        hottest
    }
}

impl TickSystem for Profile {
    fn run(&mut self, phase: Phase, world: &mut World) {
        let now = Instant::now();
        let mut samples = self.0.lock().unwrap();
        let (last, previous) = samples.last.replace((now, phase)).unwrap();
        let mut elapsed = now - last;
        if phase == Phase::Seasons {
            let mut intervals = std::mem::take(&mut samples.decisions);
            intervals.sort_unstable();
            let mut end = last;
            let mut decision = Duration::ZERO;
            for (from, until) in intervals.into_iter().flatten() {
                decision += until.saturating_duration_since(from.max(end));
                end = end.max(until);
            }
            *samples.totals.entry("AI decide").or_default() += decision;
            elapsed = elapsed.saturating_sub(decision);
        }
        let name = phase_name(phase, previous);
        *samples.totals.entry(name).or_default() += elapsed;
        if phase == Phase::Fog {
            samples.fog_calls += 1;
        }
        if phase == Phase::Movement && world.tick.is_multiple_of(80) {
            // The engine calls this outside TickSystem. Time the same function on a disposable
            // fog grid before the real update and exclude the shadow call from the phase totals.
            let fog = world.fog.clone();
            let start = Instant::now();
            world.update_fog();
            samples.fog_sample_time += start.elapsed();
            samples.fog_samples += 1;
            world.fog = fog;
            samples.last = Some((Instant::now(), phase));
        }
    }
}

fn phase_name(phase: Phase, previous: Phase) -> &'static str {
    match phase {
        Phase::Seasons => "Seasons / build AI views / dispatch orders",
        Phase::GarrisonOrders => "GarrisonOrders",
        Phase::BuildingAuras => "BuildingAuras",
        Phase::Influence => "Influence",
        Phase::Economy => "Economy",
        Phase::Depth => "Depth",
        Phase::TradeAndGates => "TradeAndGates",
        Phase::Production => "Production",
        Phase::TurretUpgrades => "TurretUpgrades",
        Phase::CivHooks => "CivHooks",
        Phase::BeforeCombat => "BeforeCombat",
        Phase::Combat => "Combat / before-combat analytics",
        Phase::Relics => "Relics",
        Phase::Regiments => "Regiments",
        Phase::Wildlife => "Wildlife / regiment analytics",
        Phase::Movement => "Movement",
        Phase::Fog => "Fog / update_fog / queued orders",
        Phase::AutoShelter if previous == Phase::Movement => "AutoShelter / queued orders (no Fog)",
        Phase::AutoShelter => "AutoShelter (after Fog)",
        Phase::WarWeariness => "WarWeariness",
        Phase::Victory => "Victory",
        Phase::AbilityEdicts => "AbilityEdicts",
        Phase::Treaty => "Treaty",
        Phase::ObserveTick => "ObserveTick",
        Phase::Terms => "Terms / end-of-tick analytics / checkpoints",
    }
}

fn print_timings(timings: &Timings) -> &'static str {
    let total = timings.values().map(Duration::as_secs_f64).sum::<f64>();
    let mut rows: Vec<_> = timings.iter().collect();
    rows.sort_by_key(|&(_, duration)| std::cmp::Reverse(*duration));
    for (name, duration) in &rows {
        let secs = duration.as_secs_f64();
        eprintln!("{secs:9.4} s {:7.3}% {name}", 100.0 * secs / total);
    }
    eprintln!("{total:9.4} s total");
    rows.first().unwrap().0
}

#[test]
#[ignore = "profiles a 45-minute slice match and splits the hottest phase on its replay"]
fn profile_slice_match_seed_1000() -> Result<(), Box<dyn Error>> {
    let folder = std::env::var_os("EMPIRE_P5_OUT").map_or_else(
        || Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tmp/task-260/profile"),
        PathBuf::from,
    );
    std::fs::create_dir_all(&folder)?;
    empire_sim::batch::single_threaded(|| {
        let profile = Profile::default();
        let (result, tape) = play(&folder, 1000, LIMIT, true, false, true, Some(&profile))?;
        assert_eq!(result.ticks, LIMIT);
        let hottest = profile.print();
        let Some(Job::Replay(tape)) = tape else {
            unreachable!("profiling requested a replay")
        };
        split_phase(*tape, hottest)
    })
}

struct MeasuredSystem<S> {
    inner: S,
    name: &'static str,
    hottest: &'static str,
    totals: Arc<Mutex<Timings>>,
}

impl<S: TickSystem> TickSystem for MeasuredSystem<S> {
    fn run(&mut self, phase: Phase, world: &mut World) {
        if self.hottest != phase_name(phase, Phase::Fog)
            && self.hottest != phase_name(phase, Phase::Movement)
        {
            self.inner.run(phase, world);
            return;
        }
        let start = Instant::now();
        self.inner.run(phase, world);
        let elapsed = start.elapsed();
        *self.totals.lock().unwrap().entry(self.name).or_default() += elapsed;
    }

    fn command(
        &mut self,
        command: &empire_contracts::generated::SimCommand,
        world: &mut World,
    ) -> bool {
        self.inner.command(command, world)
    }
}

fn split_phase(tape: Tape, hottest: &'static str) -> Result<(), Box<dyn Error>> {
    use empire_sim::{
        combat::CombatSystem, economy::EconomySystem, nav::MovementSystem,
        regiments::RegimentSystem, rules::RulesSystem,
    };
    let mut engine = open_replay(tape.registry, (*tape.map).clone(), &tape.doc)?;
    let totals = Arc::new(Mutex::new(Timings::new()));
    fn install<S: TickSystem + 'static>(
        engine: &mut Engine,
        totals: &Arc<Mutex<Timings>>,
        hottest: &'static str,
        inner: S,
        name: &'static str,
    ) {
        engine.add_system(MeasuredSystem {
            inner,
            name,
            hottest,
            totals: Arc::clone(totals),
        });
    }
    if engine.world().regiments.is_some() {
        install(
            &mut engine,
            &totals,
            hottest,
            RegimentSystem,
            "RegimentSystem::run",
        );
    }
    install(
        &mut engine,
        &totals,
        hottest,
        EconomySystem::default(),
        "EconomySystem::run",
    );
    install(
        &mut engine,
        &totals,
        hottest,
        RulesSystem,
        "RulesSystem::run",
    );
    install(
        &mut engine,
        &totals,
        hottest,
        MovementSystem::default(),
        "MovementSystem::run",
    );
    install(
        &mut engine,
        &totals,
        hottest,
        CombatSystem::default(),
        "CombatSystem::run",
    );
    play_replay(&mut engine, &tape.doc, tape.end_tick)?;
    assert_eq!(engine.state_hash(), tape.hash);
    eprintln!(
        "Replay of {:08x}, function timings for {hottest}.",
        tape.hash
    );
    print_timings(&totals.lock().unwrap());
    Ok(())
}
