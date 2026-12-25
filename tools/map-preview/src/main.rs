//! Each seed is an independent simulation. Only one RGB tile per map tile crosses to Pillow.
#![forbid(unsafe_code)]

mod thumbnail;

use empire_contracts::generated::{MapSkeletonDef, PlayerStartSlot};
use empire_sim::content::ContentRegistry;
use empire_sim::mapgen::skeleton::{GenerationReport, generate, generate_desktop};
use serde::{Deserialize, Serialize};
use std::{
    error::Error,
    fs,
    io::{self, Write},
    path::PathBuf,
    thread,
    time::Instant,
};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Job {
    skeleton: MapSkeletonDef,
    registry: PathBuf,
    scratch: PathBuf,
    from: i64,
    to: i64,
    seats: i32,
    competitive: bool,
    #[serde(default)]
    desktop: bool,
    #[serde(default)]
    verify_determinism: bool,
    /// Single interactive survey; return the actual document instead of writing a batch.
    #[serde(default)]
    document: bool,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Row {
    seed: i64,
    generation_ms: f64,
    starts: Vec<PlayerStartSlot>,
    objectives: Vec<[i32; 2]>,
    #[serde(flatten)]
    report: GenerationReport,
    #[serde(skip_serializing_if = "Option::is_none")]
    error: Option<String>,
}

fn generate_row(job: &Job, registry: &ContentRegistry, seed: i64) -> io::Result<Row> {
    let clock = Instant::now();
    let generate = if job.desktop {
        generate_desktop
    } else {
        generate
    };
    let run = || generate(registry, &job.skeleton, seed, job.seats, job.competitive);
    let generated = run();
    let generation_ms = clock.elapsed().as_secs_f64() * 1000.0;
    let (report, starts, objectives, error) = match generated {
        Ok(generated) => {
            if job.verify_determinism {
                let second = run().map_err(io::Error::other)?;
                let bytes = serde_json::to_vec(&generated.map)?;
                if serde_json::to_vec(&second.map)? != bytes {
                    return Err(io::Error::other(format!(
                        "seed {seed}: generated documents differ"
                    )));
                }
                fs::write(job.scratch.join(format!("{seed}.json")), bytes)?;
            }
            let objectives = thumbnail::write(&job.scratch, seed, &generated.map, registry)?;
            (
                generated.report,
                generated.map.player_starts,
                objectives,
                None,
            )
        }
        Err(failure) => (failure.report, vec![], vec![], Some(failure.message)),
    };
    Ok(Row {
        seed,
        generation_ms,
        starts,
        objectives,
        report,
        error,
    })
}

fn main() -> Result<(), Box<dyn Error>> {
    let job: Job = serde_json::from_reader(io::stdin().lock())?;
    let registry = ContentRegistry::from_json(&fs::read(&job.registry)?)?;
    if job.document {
        if job.from != job.to || !job.desktop {
            return Err("expected a single desktop seed".into());
        }
        let result = generate_desktop(
            &registry,
            &job.skeleton,
            job.from,
            job.seats,
            job.competitive,
        )?;
        serde_json::to_writer(io::stdout().lock(), &(&result.map, &result.report))?;
        return Ok(());
    }
    let count = usize::try_from(
        job.to
            .checked_sub(job.from)
            .and_then(|d| d.checked_add(1))
            .ok_or("invalid seed range")?,
    )?;
    if count == 0 {
        return Err("empty seed range".into());
    }
    let workers = thread::available_parallelism()?.get().min(count).min(6);
    let rows = thread::scope(|scope| -> io::Result<Vec<Row>> {
        let mut handles = Vec::with_capacity(workers);
        for first in (0..count).step_by(count.div_ceil(workers)) {
            let last = count.min(first + count.div_ceil(workers));
            let (job, registry) = (&job, &registry);
            handles.push(scope.spawn(move || {
                (first..last)
                    .map(|i| generate_row(job, registry, job.from + i as i64))
                    .collect::<io::Result<Vec<_>>>()
            }));
        }
        let mut rows = Vec::with_capacity(count);
        for handle in handles {
            rows.extend(
                handle
                    .join()
                    .map_err(|_| io::Error::other("preview worker panicked"))??,
            );
        }
        Ok(rows)
    })?;
    let mut file = io::BufWriter::new(fs::File::create(job.scratch.join("rows.json"))?);
    serde_json::to_writer(&mut file, &rows)?;
    file.flush()?;
    Ok(())
}
