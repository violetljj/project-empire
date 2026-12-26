use crate::{checkpoint::Checkpoint, game, report};
use empire_contracts::map::MapDocument;
use empire_sim::content::ContentRegistry;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::{sync::Arc, thread, time::Instant};
mod encounters;
mod worker;
use worker::play_batch;

mod schedule;
mod session;

const BLACKWOOD: &str = "blackwood_pass";
const TWIN_RIVER: &str = "twin_river_crossings";

const HELP: &str = "Usage: pnpm sim:arena:rs [--matches N] [--workers N] [--seed N] [--out DIR]
  --matches N          Number of duels (default 2); with --round-robin, full circuits (default 1)
  --workers N          Independent single-threaded games; default available CPUs, capped at 8
  --civA ID --civB ID  Pin either or both civilizations; return legs swap seats on the same seed
  --desktop            Play desktop_v1 on a desktop map skeleton (default blackwood_pass) or map file
  --encounters FILE    Desktop tactical suite: mirrored attack-moves, default 500 ticks, seed 241;
                       writes encounters.json with a replay receipt per fight, not league wins
  --endgame            Record regional victory routes and treaty evidence in games.json
  --registry FILE      Use a compiled content registry instead of the bundled registry
  --trial-pack PATH    Load a full desktop content.json or a completed trial's directory;
                       checkpoint the data, not a path to a mutable file
  --reuse-from DIR     Apply --trial-pack to a completed desktop schedule in a fresh --out;
                       reuse only provably unaffected seats (shared changes replay all)
  --round-robin        Play each civilization against every other in both seats
  --cycle-maps A,B     Rotate desktop skeletons across round-robin circuits in one worker pool;
                       --matches counts circuits. Check a replay at the start of every circuit
  --map ID|FILE        Registry template ID or existing MapDocument JSON (default open_plains)
  --template ID        Alias for --map
  --size N             Square RMS map width/height, 48..256 tiles (default 64)
  --difficulty LEVEL   Both AI seats: casual, standard, hard or grandmaster (default standard)
  --ladder LOW,HIGH    Mirror each civilization vs itself; --matches counts map seeds (default 3).
                     Alternates the stronger seat. Uses lobby map generation (Legacy unless --desktop).
  --mixed-ladder       Split each seed evenly between Blackwood Pass and Twin River Crossings;
                      requires --desktop --ladder and replaces --map.
  --max-ticks N        Stop a game at this tick if victory has not occurred (default 600)
  --seed N             First 32-bit map seed (default 1000); successive seeds increase by 97
  --out DIR            Write games.json, summary.json, timing.json and checkpoint.jsonl
                       (default tmp/sim-arena-rs)
  --fixture INDEX      Run and replay-verify just one zero-based fixture from the same schedule
  --profile            Time live engine stages; write phase-INDEX.json per new game
  --verify-all         Verify the command replay of every newly played game
  --compact            Store journal and games as gzip; automatically detected on resume
  --resume             Continue checkpoint.jsonl in --out; omitted settings are restored
  --extend-from DIR    Copy a completed league to a fresh --out, with a larger --matches
  --compare DIR|FILE   Compare against a previous report directory or summary.json
  --help, -h           Print this help
Game 0 and every 1000th index are replay-verified before committing their result.";

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct Settings {
    pub(crate) matches: usize,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    cycle_maps: Vec<String>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    verify_all: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(super) fixture: Option<usize>,
    round_robin: bool,
    #[serde(default)]
    desktop: bool,
    #[serde(default)]
    endgame: bool,
    #[serde(default)]
    registry: Option<PathBuf>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub(crate) trial_pack: Option<serde_json::Value>,
    seed: i32,
    civ_a: Option<String>,
    civ_b: Option<String>,
    map: String,
    difficulty: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    ladder: Option<[String; 2]>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    mixed_ladder: bool,
    max_ticks: u32,
    size: i32,
}

#[derive(Debug)]
pub struct Job {
    pub verify: bool,
    pub desktop: bool,
    pub endgame: bool,
    pub index: usize,
    pub seed: i32,
    pub civ_a: String,
    pub civ_b: String,
    pub map: String,
    pub difficulties: [String; 2],
    pub ladder: bool,
    pub max_ticks: u32,
    pub size: i32,
}

type Flags = BTreeMap<String, String>;

fn parse(args: impl Iterator<Item = String>) -> Result<Flags, String> {
    let mut flags = Flags::new();
    let mut args = args.peekable();
    while let Some(word) = args.next() {
        let (name, inline) = word
            .split_once('=')
            .map_or((word.as_str(), None), |(k, v)| (k, Some(v)));
        let name = match name {
            "-h" => "--help",
            "--template" => "--map",
            other => other,
        };
        let value = match name {
            "--help" | "--round-robin" | "--resume" | "--desktop" | "--endgame"
            | "--mixed-ladder" | "--compact" | "--profile" | "--verify-all" => {
                if inline.is_some() {
                    return Err(format!("{name} does not take a value"));
                }
                String::new()
            }
            "--extend-from" | "--fixture" | "--matches" | "--workers" | "--seed" | "--civA"
            | "--civB" | "--size" | "--difficulty" | "--ladder" | "--map" | "--max-ticks"
            | "--out" | "--compare" | "--registry" | "--trial-pack" | "--reuse-from"
            | "--cycle-maps" | "--encounters" => {
                let value = inline.map(str::to_owned).or_else(|| args.next());
                value
                    .filter(|s| !s.is_empty() && !s.starts_with("--"))
                    .ok_or_else(|| format!("{name} requires a value (see --help)"))?
            }
            _ => return Err(format!("unknown argument {word:?}; see --help")),
        };
        if flags.insert(name.to_owned(), value).is_some() {
            return Err(format!("duplicate {name}; use one value per option"));
        }
    }
    Ok(flags)
}

fn number<T: std::str::FromStr + Copy>(flags: &Flags, key: &str, default: T) -> Result<T, String> {
    match flags.get(key) {
        Some(s) => s
            .parse::<T>()
            .map_err(|_| format!("invalid {key} {s:?}; expected an integer in range")),
        None => Ok(default),
    }
}

fn settings(flags: &Flags, previous: Option<&Settings>) -> Result<Settings, String> {
    let round_robin =
        flags.contains_key("--round-robin") || previous.is_some_and(|s| s.round_robin);
    let desktop = flags.contains_key("--desktop") || previous.is_some_and(|s| s.desktop);
    let mut s = previous.cloned().unwrap_or_else(|| Settings {
        fixture: None,
        cycle_maps: Vec::new(),
        verify_all: false,
        matches: if flags.contains_key("--ladder") {
            3
        } else if round_robin {
            1
        } else {
            2
        },
        round_robin,
        desktop,
        endgame: false,
        registry: None,
        trial_pack: None,
        seed: 1000,
        civ_a: None,
        civ_b: None,
        size: 64,
        difficulty: "standard".into(),
        ladder: None,
        mixed_ladder: false,
        map: if desktop || flags.contains_key("--ladder") {
            BLACKWOOD
        } else {
            "open_plains"
        }
        .into(),
        max_ticks: 600,
    });
    s.round_robin = round_robin;
    s.verify_all |= flags.contains_key("--verify-all");
    if let Some(maps) = flags.get("--cycle-maps") {
        s.cycle_maps = maps.split(',').map(|m| m.trim().to_owned()).collect();
    }
    if let Some(first) = s.cycle_maps.first() {
        if !round_robin
            || !desktop
            || flags.contains_key("--map")
            || s.cycle_maps.iter().any(String::is_empty)
        {
            return Err("--cycle-maps requires --desktop --round-robin and a list of map IDs instead of --map".into());
        }
        s.map.clone_from(first);
    }
    s.desktop = desktop;
    s.endgame |= flags.contains_key("--endgame");
    if let Some(path) = flags.get("--registry") {
        s.registry = Some(fs::canonicalize(path).map_err(|error| format!("{path}: {error}"))?);
    }
    if let Some(path) = flags.get("--trial-pack") {
        s.trial_pack = Some(crate::trial::read(Path::new(path))?);
    }
    if s.trial_pack.is_some() && (!desktop || s.registry.is_some()) {
        return Err("--trial-pack requires --desktop without --registry".into());
    }
    if let Some(pair) = flags.get("--ladder") {
        let tiers = ["casual", "standard", "hard", "grandmaster"];
        s.ladder = Some(
            tiers
                .windows(2)
                .find(|levels| levels.join(",") == *pair)
                .map(|levels| [levels[0].to_owned(), levels[1].to_owned()])
                .ok_or("--ladder expects adjacent levels in ascending order, e.g. standard,hard")?,
        );
    }
    if s.ladder.is_some()
        && (round_robin
            || flags.contains_key("--difficulty")
            || flags.contains_key("--civA")
            || flags.contains_key("--civB"))
    {
        return Err(
            "--ladder chooses both seats; omit --round-robin, --difficulty, --civA and --civB"
                .into(),
        );
    }
    s.mixed_ladder |= flags.contains_key("--mixed-ladder");
    if s.mixed_ladder && (!desktop || s.ladder.is_none() || flags.contains_key("--map")) {
        return Err("--mixed-ladder requires --desktop and --ladder; omit --map".into());
    }
    if (desktop || s.ladder.is_some()) && flags.contains_key("--size") {
        return Err("--desktop uses the map's authored dimensions; omit --size".into());
    }
    if flags.contains_key("--fixture") {
        s.fixture = Some(number(flags, "--fixture", 0)?);
    }
    s.matches = number(flags, "--matches", s.matches)?;
    s.seed = number(flags, "--seed", s.seed)?;
    s.size = number(flags, "--size", s.size)?;
    s.max_ticks = number(flags, "--max-ticks", s.max_ticks)?;
    s.civ_a = flags.get("--civA").cloned().or(s.civ_a);
    s.civ_b = flags.get("--civB").cloned().or(s.civ_b);
    if let Some(map) = flags.get("--map") {
        s.map.clone_from(map);
    }
    if s.cycle_maps.is_empty() && Path::new(&s.map).is_file() {
        s.map = fs::canonicalize(&s.map)
            .map_err(|e| e.to_string())?
            .to_string_lossy()
            .into_owned();
    }
    if let Some(difficulty) = flags.get("--difficulty") {
        s.difficulty.clone_from(difficulty);
    }
    if !matches!(
        s.difficulty.as_str(),
        "casual" | "standard" | "hard" | "grandmaster"
    ) {
        return Err("--difficulty expects casual, standard, hard or grandmaster".into());
    }
    if s.matches == 0 || s.max_ticks == 0 || !(48..=256).contains(&s.size) {
        return Err("--matches and --max-ticks must be positive; --size must be in 48..256".into());
    }
    Ok(s)
}

// Timing metadata comes from the launcher, never from match configuration.
fn runner() -> Option<serde_json::Value> {
    std::env::var("EMPIRE_ARENA_RUNNER")
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
}

pub fn run(args: impl Iterator<Item = String>) -> Result<(), String> {
    let wall = Instant::now();
    let flags = parse(args)?;
    if flags.contains_key("--help") {
        println!("{HELP}");
        return Ok(());
    }
    let out = flags
        .get("--out")
        .map_or_else(|| PathBuf::from("tmp/sim-arena-rs"), PathBuf::from);
    let workers: usize = match flags.get("--workers") {
        Some(_) => number(&flags, "--workers", 1)?,
        None => thread::available_parallelism()
            .map_or(1, usize::from)
            .min(8),
    };
    if workers == 0 {
        return Err("--workers must be at least 1".into());
    }
    fs::create_dir_all(&out).map_err(|e| format!("{}: {e}", out.display()))?;
    if let Some(path) = flags.get("--encounters") {
        return encounters::run(&flags, path, &out, workers);
    }
    let baseline = flags.get("--compare").map(PathBuf::from);
    if let Some(reference) = &baseline {
        let summary = if reference.is_dir() {
            reference.join("summary.json")
        } else {
            reference.clone()
        };
        let input = fs::canonicalize(&summary)
            .map_err(|e| format!("baseline {}: {e}", summary.display()))?;
        if fs::canonicalize(out.join("summary.json")).ok().as_ref() == Some(&input) {
            return Err(
                "--compare baseline would be overwritten by --out; choose another output directory"
                    .into(),
            );
        }
    }
    let (mut checkpoint, s, source) = session::open(&flags, &out)?;
    let (registry, registry_hash) = if let Some(path) = &s.registry {
        let bytes = fs::read(path).map_err(|error| format!("{}: {error}", path.display()))?;
        (
            Arc::new(
                ContentRegistry::from_json(&bytes)
                    .map_err(|e| format!("{}: {e}", path.display()))?,
            ),
            Some(crate::checkpoint::input_digest(bytes.as_slice())?),
        )
    } else {
        (game::registry_for_trial(s.trial_pack.as_ref())?, None)
    };
    // Both arenas schedule opponents in content-pack order, including tournaments.
    let civs: Vec<String> = registry
        .table("civilizations")
        .ok_or("no civilization table")?
        .iter()
        .filter_map(|v| v["id"].as_str().map(str::to_owned))
        .collect();
    if s.mixed_ladder {
        game::skeleton(TWIN_RIVER)?;
    }
    let path = Path::new(&s.map);
    let (fixed_map, map_file_hash) = if !s.cycle_maps.is_empty() {
        for id in &s.cycle_maps {
            game::skeleton(id)?;
        }
        (None, None)
    } else if path.is_file() {
        // Every game and the checkpoint refer to the same validated input,
        // even if the user edits the original file during a long batch.
        let bytes = fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
        let map = game::parse_fixed_map(&bytes, path, &registry)?;
        (
            Some(map),
            Some(crate::checkpoint::input_digest(bytes.as_slice())?),
        )
    } else if s.desktop || s.ladder.is_some() {
        game::skeleton(&s.map)?;
        (None, None)
    } else if registry
        .map_templates()
        .iter()
        .any(|template| template.id == s.map)
    {
        (None, None)
    } else {
        return Err(format!(
            "unknown map template or missing MapDocument JSON: {:?}",
            s.map
        ));
    };
    let jobs = schedule::fixtures(&s, &civs)?;
    let mut results = checkpoint.prepare(&s, &civs, &jobs, map_file_hash, registry_hash, source)?;
    let resumed = results.iter().filter(|r| r.is_some()).count();
    let fresh = jobs.len() - resumed;
    let active_workers = workers.min(8).min(fresh);
    let setup_seconds = wall.elapsed().as_secs_f64();
    eprintln!(
        "{} fixtures, {resumed} resumed, {active_workers} workers",
        jobs.len()
    );
    let start = Instant::now();
    let times = play_batch(
        &jobs,
        &registry,
        fixed_map.as_ref(),
        active_workers,
        &mut checkpoint,
        &mut results,
        flags.contains_key("--profile").then_some(out.as_path()),
    )?;
    let ticks = times.ticks;
    let seconds = start.elapsed().as_secs_f64();
    checkpoint.publish(&out, &results)?;
    if let Some(path) = &baseline {
        report::compare(path, &out)?;
    }
    let digest = checkpoint.journal_digest()?;
    let timing = serde_json::json!({"workers":active_workers,"requestedWorkers":workers,"resumedGames":resumed,
        "runner":runner(), "replaysThisRun":times.games_verified, "replayTicksThisRun":times.replay_ticks,
        "liveWorkerSeconds":times.live.as_secs_f64(), "replayWorkerSeconds":times.replay.as_secs_f64(),
        "journalDigest":digest, "extendedFrom": flags.get("--extend-from"),
        "reusedFrom":flags.get("--reuse-from"), "invalidation":checkpoint.invalidation,
        "reusedGames":if flags.contains_key("--reuse-from") {resumed} else {0},
        "setupSeconds":setup_seconds, "wallSeconds":wall.elapsed().as_secs_f64(),
        "completedThisRun":fresh,"ticksThisRun":ticks,"elapsedSeconds":seconds,
        "gamesPerSecond":if seconds>0.0 {fresh as f64/seconds} else {0.0},
        "ticksPerSecond":if seconds>0.0 {ticks as f64/seconds} else {0.0}});
    report::write_json(&out.join("timing.json"), &timing, true)?;
    println!(
        "{} fixtures; {fresh} completed in {seconds:.3}s; {}",
        results.len(),
        out.display()
    );
    Ok(())
}
