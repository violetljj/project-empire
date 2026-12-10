use std::{env, error::Error, io, path::Path};

use empire_contracts::generated::SIM_TPS;
use empire_host::profile::{LATE_START, blackwood, direct_opening_hash, prepare_blackwood};

const REGISTRY: &[u8] =
    include_bytes!("../../../crates/empire-client/src/host/registry.generated.json");
const MINUTE: u32 = 60 * SIM_TPS;

fn main() -> Result<(), Box<dyn Error>> {
    let flags: Vec<_> = env::args().skip(1).collect();
    if flags.as_slice() == ["--direct-opening"] {
        println!("{}", direct_opening_hash(REGISTRY)?);
        return Ok(());
    }
    if let [flag, path] = flags.as_slice()
        && flag == "--prepare"
    {
        let hash = prepare_blackwood(REGISTRY, Path::new(path))?;
        eprintln!("[sim-profile] saved tick {LATE_START}, state hash {hash}");
        return Ok(());
    }
    let full = [(0, MINUTE), (LATE_START, 72 * MINUTE)];
    let (windows, profiled, checkpoint): (&[(u32, u32)], _, _) = match flags.as_slice() {
        [] => (&full, true, None),
        [flag] if flag == "--quick" => (&[(0, 64)], true, None),
        [flag] if flag == "--control" => (&[(0, 64)], false, None),
        [flag] if flag == "--opening" => (&full[..1], true, None),
        [flag, path] if flag == "--checkpoint" => (&full, true, Some(Path::new(path))),
        [flag, path] if flag == "--late" => (&full[1..], true, Some(Path::new(path))),
        _ => {
            return Err(
                "expected --prepare DIR, --checkpoint DIR, --late DIR, --opening, --quick or --control".into(),
            );
        }
    };
    let report = blackwood(REGISTRY, windows, profiled, checkpoint)?;
    serde_json::to_writer(io::stdout().lock(), &report)?;
    Ok(())
}
