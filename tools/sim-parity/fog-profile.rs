use std::{error::Error, fs, time::Instant};

use empire_contracts::generated::RevealMode;
use empire_sim::{
    math::StateHasher,
    rules::{FogOfWar, SightSeat, SightSource},
};
use serde::Deserialize;

#[derive(Deserialize)]
struct Frame {
    tick: i32,
    seats: Vec<(i32, i32, bool, Vec<i32>)>,
    sources: Vec<(u32, i32, i32, i32, i32)>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Trace {
    scene: String,
    seed: i64,
    width: i32,
    height: i32,
    mode: RevealMode,
    first: i32,
    last: i32,
    min_units: usize,
    max_units: usize,
    state_hash: u32,
    frames: Vec<Frame>,
    final_hashes: Vec<(i32, u32)>,
}

fn run(trace: Trace) -> Result<(), Box<dyn Error>> {
    let count = usize::try_from(trace.last - trace.first)?;
    if count == 0 || trace.frames.is_empty() {
        return Err("need a window and visibility updates".into());
    }
    let mut fog = FogOfWar::new(trace.width, trace.height, trace.mode);
    let mut samples = vec![0_u64; count];
    for frame in trace.frames {
        let seats: Vec<_> = frame
            .seats
            .into_iter()
            .map(|(id, team, defeated, mutual_allies)| SightSeat {
                id,
                team,
                defeated,
                mutual_allies,
            })
            .collect();
        let sources: Vec<_> = frame
            .sources
            .into_iter()
            .map(|(id, owner_id, tile_x, tile_y, radius)| SightSource {
                id,
                owner_id,
                tile_x,
                tile_y,
                radius,
            })
            .collect();
        let start = Instant::now();
        fog.update(&seats, &sources);
        let elapsed = start.elapsed().as_nanos() as u64;
        if (trace.first..trace.last).contains(&frame.tick) {
            samples[(frame.tick - trace.first) as usize] += elapsed;
        }
    }
    for (seat, expected) in trace.final_hashes {
        let mut hash = StateHasher::default();
        for &cell in fog.grid(seat) {
            hash.write_int(i32::from(cell));
        }
        let actual = hash.digest();
        if actual != expected {
            return Err(format!(
                "{} seat {seat} final grid mismatch: TS={expected}, Rust={actual}",
                trace.scene
            )
            .into());
        }
    }
    let mean = samples.iter().sum::<u64>() as f64 / count as f64;
    samples.sort_unstable();
    let p99 = samples[(count * 99).div_ceil(100) - 1] as f64 / 1_000_000.0;
    let max = samples[count - 1] as f64 / 1_000_000.0;
    println!(
        "{} seed={} window=[{},{}) units={}..{} tsStateHash={} finalFog=match target_tps=80 mean_ms={:.4} p99_ms={p99:.4} max_ms={max:.4} work_tps={:.1}",
        trace.scene,
        trace.seed,
        trace.first,
        trace.last,
        trace.min_units,
        trace.max_units,
        trace.state_hash,
        mean / 1_000_000.0,
        1e9 / mean
    );
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let first = args
        .next()
        .ok_or("usage: fog-profile <fog-scene.json>...")?;
    for path in std::iter::once(first).chain(args) {
        run(serde_json::from_slice(&fs::read(path)?)?)?;
    }
    Ok(())
}
