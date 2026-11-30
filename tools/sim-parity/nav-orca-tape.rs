use std::{error::Error, fs, time::Instant};

use empire_contracts::generated::Vec2i;
use empire_sim::nav::{AgentFrame, OrcaAgent, OrcaSolver};
use serde::Deserialize;

type AgentWire = (i32, i32, i32, i32, i32, i32, i32, bool, Option<i32>);
type Request = (i32, Vec2i, Vec2i);

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Frame {
    agents: Vec<AgentWire>,
    requests: Vec<Request>,
    max_speed: i32,
    max_radius: i32,
}

#[derive(Deserialize)]
struct Sample {
    tick: u32,
    population: u32,
    frames: Vec<Frame>,
}

#[derive(Deserialize)]
struct Trace {
    id: String,
    warmup: usize,
    samples: Vec<Sample>,
}

fn replay(trace: Trace) -> Result<(), Box<dyn Error>> {
    if trace.samples.len() <= trace.warmup {
        return Err("trace has no measured samples".into());
    }
    let first = trace.samples[trace.warmup].tick;
    let last = trace.samples.last().expect("trace has samples").tick + 1;
    let mut stage = AgentFrame::default();
    let mut solvers = Vec::<OrcaSolver>::new();
    let mut measured = Vec::new();
    let mut verified = 0_usize;
    let mut population = (u32::MAX, 0);
    for (index, sample) in trace.samples.into_iter().enumerate() {
        let started = Instant::now();
        for (slot, frame) in sample.frames.into_iter().enumerate() {
            if slot == solvers.len() {
                solvers.push(OrcaSolver::default());
            }
            stage.rebuild(frame.agents.into_iter().map(|(id, x, y, vx, vy, radius, speed, moving, layer)| {
                OrcaAgent { id, x, y, vx, vy, radius, speed, moving, layer }
            }));
            stage.max_speed = frame.max_speed;
            stage.max_radius = frame.max_radius;
            let solver = &mut solvers[slot];
            solver.begin_frame(&stage);
            for (id, preferred, expected) in frame.requests {
                let agent = stage.get(id).ok_or("captured request has no agent")?;
                let actual = solver.solve(agent, &preferred, &stage, None);
                if actual != expected {
                    return Err(format!("{} tick {} agent {id} TS {expected:?}, Rust {actual:?}", trace.id, sample.tick).into());
                }
                verified += 1;
            }
        }
        if index >= trace.warmup {
            measured.push(started.elapsed().as_secs_f64() * 1_000.0);
            population = (population.0.min(sample.population), population.1.max(sample.population));
        }
    }
    let count = measured.len();
    let mean = measured.iter().sum::<f64>() / count as f64;
    let late = measured.iter().filter(|&&ms| ms > 12.5).count();
    measured.sort_by(f64::total_cmp);
    println!(
        "{} tick=[{first},{last}) population={}-{} warmup={} samples={count} verified={verified} stage=spatial_orca target_tps=80 capacity_tps={:.3} mean_ms={mean:.4} p99_ms={:.4} max_ms={:.4} over_budget={late}",
        trace.id, population.0, population.1, trace.warmup, 1_000.0 / mean,
        measured[(99 * count).div_ceil(100) - 1], measured[count - 1],
    );
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let input = std::env::args().nth(1).ok_or("usage: nav-orca-tape <historical-orca.json>")?;
    let traces: Vec<Trace> = serde_json::from_slice(&fs::read(input)?)?;
    for trace in traces {
        replay(trace)?;
    }
    Ok(())
}
