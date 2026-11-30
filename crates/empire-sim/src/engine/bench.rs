//! Explicit fixture microbenchmark. Timing is outside the authoritative simulation path.
use super::{Engine, MatchConfig, Phase, TickSystem, World};
use crate::content::ContentRegistry;
use std::{
    fs,
    path::PathBuf,
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
    },
    time::Instant,
};

const WARM_UP: u32 = 200;
const SAMPLES: u32 = 2400;
const STAGES: [&str; 6] = [
    "garrison",
    "before_combat_analytics",
    "regiment_analytics",
    "queued_orders_on_odd_ticks",
    "queued_orders_and_fog_on_even_ticks",
    "end_of_tick_analytics_and_replay",
];

type Totals = [AtomicU64; STAGES.len()];

struct PhaseProbe {
    started: Instant,
    sample_tick: u32,
    totals: Arc<Totals>,
}

impl TickSystem for PhaseProbe {
    fn run(&mut self, phase: Phase, world: &mut World) {
        if phase == Phase::Seasons {
            self.sample_tick = world.tick;
        }
        if self.sample_tick < WARM_UP {
            return;
        }
        let index = match phase {
            Phase::Seasons
            | Phase::BeforeCombat
            | Phase::Regiments
            | Phase::Movement
            | Phase::ObserveTick => {
                self.started = Instant::now();
                return;
            }
            Phase::GarrisonOrders => 0,
            Phase::Combat => 1,
            Phase::Wildlife => 2,
            Phase::AutoShelter if !self.sample_tick.is_multiple_of(2) => 3,
            Phase::Fog => 4,
            Phase::Terms => 5,
            _ => return,
        };
        self.totals[index].fetch_add(self.started.elapsed().as_nanos() as u64, Ordering::Relaxed);
    }
}

#[test]
#[ignore = "requires the TS engine-empty oracle; run separately from other benchmarks"]
fn opening_80_tps_budget() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../tools/sim-parity/out");
    let registry = Arc::new(
        ContentRegistry::from_json(&fs::read(dir.join("registry.json")).unwrap()).unwrap(),
    );
    let raw: serde_json::Value =
        serde_json::from_slice(&fs::read(dir.join("engine-empty.json")).unwrap()).unwrap();
    let config: MatchConfig = serde_json::from_value(raw["config"].clone()).unwrap();
    let mut e = Engine::new(Arc::clone(&registry), config.clone()).unwrap();
    for _ in 0..WARM_UP {
        e.step(&[])
    }
    let entities = e.world().entities.len();
    let population = e
        .world()
        .players
        .values()
        .map(|p| p.population)
        .sum::<i32>();
    let mut samples = Vec::with_capacity(SAMPLES as usize);
    let start = Instant::now();
    for _ in 0..SAMPLES {
        let before = Instant::now();
        e.step(&[]);
        samples.push(before.elapsed().as_nanos());
    }
    let duration = start.elapsed();
    let max_index = samples
        .iter()
        .enumerate()
        .max_by_key(|(_, ns)| *ns)
        .map(|(i, _)| i)
        .unwrap();
    samples.sort_unstable();
    let hash = e.state_hash();
    println!(
        "open_plains 2 human seats, {entities} entities, {population} population, tick {WARM_UP}..{}, TPS {:.2}, P99 {:.3} ms, max {:.3} ms at tick {}, over 12.5 ms {}/{SAMPLES}, final hash {hash}",
        WARM_UP + SAMPLES,
        f64::from(SAMPLES) / duration.as_secs_f64(),
        samples[(SAMPLES as usize * 99).div_ceil(100) - 1] as f64 / 1e6,
        samples[SAMPLES as usize - 1] as f64 / 1e6,
        WARM_UP + max_index as u32,
        samples.iter().filter(|&&n| n > 12_500_000).count()
    );
    assert_eq!(e.world().tick, WARM_UP + SAMPLES);

    let totals = Arc::new(Totals::default());
    let mut profiled = Engine::new(registry, config).unwrap();
    profiled.add_system(PhaseProbe {
        started: Instant::now(),
        sample_tick: 0,
        totals: Arc::clone(&totals),
    });
    for _ in 0..WARM_UP + SAMPLES {
        profiled.step(&[]);
    }
    assert_eq!(profiled.state_hash(), hash);
    for (name, sample) in STAGES.iter().zip(totals.iter()) {
        println!(
            "{name} mean_ms_per_tick={:.6}",
            sample.load(Ordering::Relaxed) as f64 / f64::from(SAMPLES) / 1e6
        );
    }
}
