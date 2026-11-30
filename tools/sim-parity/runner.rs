//! Native parity driver. Timing and file I/O live outside the simulation crate.
use empire_contracts::map::MapGeneratorConfig;
use empire_sim::{content::ContentRegistry, mapgen::generate_fair_map};
use serde::Serialize;
use std::{
    env,
    error::Error,
    fs,
    io::{self, BufRead, Write},
    time::Instant,
};

#[derive(Serialize)]
struct ResultLine {
    micros: u128,
    map: empire_contracts::map::MapDocument,
}

fn main() -> Result<(), Box<dyn Error>> {
    let registry_path = env::args_os()
        .nth(1)
        .ok_or("expected compiled registry path")?;
    let registry = ContentRegistry::from_json(&fs::read(registry_path)?)?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let config: MapGeneratorConfig = serde_json::from_str(&line?)?;
        let start = Instant::now();
        let map = generate_fair_map(&registry, &config)
            .map_err(|e| format!("{} seed {}: {e}", config.template_id, config.seed))?;
        let micros = start.elapsed().as_micros();
        serde_json::to_writer(&mut out, &ResultLine { micros, map })?;
        writeln!(out)?;
        out.flush()?;
    }
    Ok(())
}
