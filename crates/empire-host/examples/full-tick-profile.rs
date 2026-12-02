use empire_contracts::generated::{
    AIDifficulty, EntityActionState, EntityKind, SimCommand, StrategicIntent, TickCommandBundle,
};
use empire_host::{
    EngineRunner,
    runner::{SimRunner, WorldView},
};
use empire_sim::ai::{AiCatalog, OpeningController};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, PlayerView, SeatController, World},
};
use serde::Deserialize;
use serde_json::json;
use std::{
    cell::Cell, collections::BTreeMap, error::Error, fs, hint::black_box, sync::Arc, time::Instant,
};
thread_local! {
    static SEAT_TIME: Cell<(u64, u64)> = const { Cell::new((0, 0)) };
}
struct TimedSeat(OpeningController, Cell<Instant>);
fn ns(start: Instant) -> u64 {
    start.elapsed().as_nanos() as u64
}
impl SeatController for TimedSeat {
    fn should_decide(&self, tick: u32, id: i32) -> bool {
        let started = Instant::now();
        let decide = self.0.should_decide(tick, id);
        SEAT_TIME.with(|sum| sum.update(|(view, ai)| (view, ai + ns(started))));
        self.1.set(Instant::now());
        decide
    }
    fn decide(&mut self, view: &PlayerView) -> Vec<SimCommand> {
        SEAT_TIME.with(|sum| sum.update(|(view, ai)| (view + ns(self.1.get()), ai)));
        let started = Instant::now();
        let result = self.0.decide(view);
        SEAT_TIME.with(|sum| sum.update(|(view, ai)| (view, ai + ns(started))));
        result
    }
    fn take_strategic_intent(&mut self) -> Option<StrategicIntent> {
        self.0.take_strategic_intent()
    }
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Scene {
    config: MatchConfig,
    sample_start: u32,
    sample_end: u32,
    command_log: Vec<TickCommandBundle>,
}
fn units(world: &World) -> usize {
    world
        .entities
        .iter()
        .filter(|e| {
            e.action != EntityActionState::Dead
                && world.get_def_for_entity(e).kind == EntityKind::Unit
        })
        .count()
}
fn stats(mut ns: Vec<u64>) -> serde_json::Value {
    ns.sort_unstable();
    let n = ns.len();
    let ms = |value: u64| value as f64 / 1e6;
    json!({
        "mean": ms(ns.iter().sum()) / n as f64, "p50": ms(ns[n.div_ceil(2) - 1]),
        "p99": ms(ns[(n * 99).div_ceil(100) - 1]), "max": ms(ns[n - 1]),
        "over": ns.iter().filter(|&&time| time > 12_500_000).count()
    })
}
fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let registry = Arc::new(ContentRegistry::from_json(&fs::read(
        args.next().ok_or("registry")?,
    )?)?);
    let file = args.next().ok_or("scene")?;
    let profile = args.next().as_deref() == Some("--attach");
    let Scene {
        config,
        sample_start,
        sample_end,
        command_log,
    } = serde_json::from_slice(&fs::read(&file)?)?;
    if sample_end <= sample_start {
        return Err("sample window must contain at least one tick".into());
    }
    let catalog = Arc::new(AiCatalog::from_registry(&registry)?);
    let mut engine = Engine::new_live(registry, config)?;
    engine.set_controller_factory(move |difficulty: AIDifficulty| {
        Box::new(TimedSeat(
            OpeningController::new(Arc::clone(&catalog), difficulty),
            Cell::new(Instant::now()),
        ))
    });
    engine.install_configured_ai();
    let mut host = EngineRunner::new(engine, 0);
    let mut view_buffer = WorldView::default();
    let mut events = Vec::new();
    let commands: BTreeMap<_, _> = command_log
        .into_iter()
        .map(|batch| (batch.tick, batch.commands))
        .collect();
    let mut samples = Vec::with_capacity((sample_end - sample_start) as usize);
    let (mut min, mut max) = (usize::MAX, 0);
    for tick in 0..sample_end {
        let input = commands.get(&tick).map_or(&[][..], Vec::as_slice);
        if tick == sample_start {
            host.write_view(&mut view_buffer);
            eprintln!("sample [{sample_start}, {sample_end})");
            if profile {
                std::io::stdin().read_line(&mut String::new())?;
            }
        }
        if tick >= sample_start {
            let living = units(host.engine().world());
            min = min.min(living);
            max = max.max(living);
        }
        SEAT_TIME.set((0, 0));
        let start = Instant::now();
        let projection = host.tick_with_sim_boundary(input, Instant::now);
        host.take_events(&mut events);
        events.clear();
        if tick >= sample_start && (tick + 1).is_multiple_of(8) {
            host.write_view(&mut view_buffer);
            black_box(&view_buffer);
        }
        let host_ns = ns(projection);
        let total = ns(start);
        let (view, ai) = SEAT_TIME.get();
        if tick >= sample_start {
            samples.push([total, total - view - ai - host_ns, view + host_ns, ai]);
        }
    }
    let stages: Vec<_> = (0..4)
        .map(|col| stats(samples.iter().map(|row| row[col]).collect()))
        .collect();
    println!(
        "{}",
        json!({"file": file, "window": [sample_start, sample_end], "units": [min, max],
        "hash": host.engine().state_hash(), "total": stages[0], "simulation": stages[1],
        "view": stages[2], "ai": stages[3]})
    );
    Ok(())
}
