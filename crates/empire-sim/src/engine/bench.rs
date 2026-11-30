//! Explicit fixture microbenchmark. Timing is outside the authoritative simulation path.
use super::{Engine, MatchConfig};
use crate::content::ContentRegistry;
use std::{fs, path::PathBuf, sync::Arc, time::Instant};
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
    let mut e = Engine::new(registry, config).unwrap();
    for _ in 0..200 {
        e.step(&[])
    }
    let entities = e.world().entities.len();
    let population = e
        .world()
        .players
        .values()
        .map(|p| p.population)
        .sum::<i32>();
    let mut samples = Vec::with_capacity(2400);
    let start = Instant::now();
    for _ in 0..2400 {
        let before = Instant::now();
        e.step(&[]);
        samples.push(before.elapsed().as_nanos());
    }
    let duration = start.elapsed();
    samples.sort_unstable();
    println!(
        "open_plains 2 human seats, {} entities, {} population, tick 200..2600, TPS {:.2}, P99 {:.3} ms, max {:.3} ms, over 12.5 ms {}/2400",
        entities,
        population,
        2400. / duration.as_secs_f64(),
        samples[2375] as f64 / 1e6,
        samples[2399] as f64 / 1e6,
        samples.iter().filter(|&&n| n > 12500000).count()
    );
    assert_eq!(e.world().tick, 2600);
}
