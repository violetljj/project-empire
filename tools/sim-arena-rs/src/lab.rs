//! One deterministic desktop experiment, invoked by lab/run.mjs over stdin.
//! Use the real seat coordinator. Only the report can see both sides.
mod observe;
mod reentry;
mod signals;
mod trial_image;
use trial_image::TrialStamp;

use crate::{cli::Job, game};
use empire_contracts::generated::{RulesetId, SIM_TPS, TickCommandBundle};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    fs,
    io::{self, BufWriter, Write},
    path::PathBuf,
    sync::Arc,
    time::Instant,
};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Duel {
    seed: i32,
    map: String,
    civs: [String; 2],
    levels: [String; 2],
}

impl Duel {
    fn config(&self, registry: &ContentRegistry, ticks: u32) -> Result<MatchConfig, String> {
        let [left, right] = self
            .civs
            .each_ref()
            .map(|s| s.split('+').collect::<Vec<_>>());
        let job = |i: usize| Job {
            verify: false,
            desktop: true,
            endgame: true,
            index: 0,
            seed: self.seed,
            map: self.map.clone(),
            civ_a: left[i].into(),
            civ_b: right[i].into(),
            difficulties: self.levels.clone(),
            ladder: false,
            max_ticks: ticks,
            size: 64,
        };
        if (left.len(), right.len()) == (1, 1) {
            return game::match_config(&job(0), registry, None);
        }
        use empire_sim::mapgen::skeleton::{cell_count, generate_desktop};
        let def = game::skeleton(&self.map)?;
        if (left.len(), right.len()) != (2, 2) || cell_count(&def) != 2 {
            return Err("Team scrimmages require A+B,C+D and two symmetric cells".into());
        }
        let terrain = generate_desktop(registry, &def, i64::from(self.seed), 4, false)
            .map_err(|e| e.message)?
            .map;
        let mut config = game::match_config(&job(0), registry, Some(&terrain))?;
        let partners = game::match_config(&job(1), registry, Some(&terrain))?;
        // Match the host: adjacent seats occupy one cell and form one team.
        config.players = config
            .players
            .into_iter()
            .zip(partners.players)
            .flat_map(|(a, b)| [a, b])
            .enumerate()
            .map(|(i, mut player)| {
                player.player_id = i as i32;
                player.color_index = player.player_id;
                player.team = player.player_id / 2 + 1;
                player
            })
            .collect();
        Ok(config)
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Request {
    duel: Option<Duel>,
    /// Optional seat-order overrides. No effect on the ordinary league.
    #[serde(default)]
    personas: Vec<empire_sim::desktop_ai::Persona>,
    config: Option<PathBuf>,
    registry: Option<PathBuf>,
    trial_pack: Option<Value>,
    ticks: u32,
    interval: u32,
    #[serde(default)]
    tape: Vec<TickCommandBundle>,
    #[serde(default)]
    fixed: bool,
    #[serde(default)]
    profile: bool,
    #[serde(default)]
    verify: bool,
    #[serde(default)]
    trace: bool,
    #[serde(default)]
    endgame: bool,
    image: Option<PathBuf>,
    resume: Option<PathBuf>,
}

fn read(path: &PathBuf) -> Result<Vec<u8>, String> {
    fs::read(path).map_err(|e| format!("{}: {e}", path.display()))
}

impl Request {
    fn config(&self, registry: &ContentRegistry) -> Result<MatchConfig, String> {
        let mut config = match (&self.config, &self.duel) {
            (Some(path), None) => serde_json::from_slice::<MatchConfig>(&read(path)?)
                .map_err(|e| format!("{}: {e}", path.display()))?,
            (None, Some(duel)) => duel.config(registry, self.ticks)?,
            _ => return Err("Specify exactly one of duel or config".into()),
        };
        if config.ruleset != Some(RulesetId::DesktopV1) || config.players.is_empty() {
            return Err("The lab requires a desktop_v1 match with at least one seat".into());
        }
        // Same recording policy as the desktop host; do not retain an event history.
        config.retain_history = Some(true);
        validate_tape(&self.tape, &config)?;
        Ok(config)
    }
}

fn validate_tape(tape: &[TickCommandBundle], config: &MatchConfig) -> Result<(), String> {
    if !tape.windows(2).all(|w| w[0].tick < w[1].tick) {
        return Err("Group commands by tick in strictly increasing order".into());
    }
    for bundle in tape {
        for cmd in &bundle.commands {
            if !config
                .players
                .iter()
                .any(|s| s.player_id == cmd.player_id())
                || cmd.wire_type().starts_with("debug_")
            {
                return Err(format!(
                    "Invalid external order at {}: {}",
                    bundle.tick,
                    cmd.wire_type()
                ));
            }
        }
    }
    Ok(())
}

pub(crate) fn run() -> Result<(), String> {
    let request: Request =
        serde_json::from_reader(io::stdin().lock()).map_err(|e| e.to_string())?;
    let report = empire_sim::batch::single_threaded(|| play(request))?;
    serde_json::to_writer(io::stdout().lock(), &report).map_err(|e| e.to_string())
}

fn snapshot(engine: &Engine, path: &std::path::Path, stamp: &TrialStamp) -> Result<(), String> {
    let save = engine.capture_save().map_err(|e| e.to_string())?;
    let file = fs::File::create_new(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let mut writer = BufWriter::new(file);
    stamp.write(&mut writer)?;
    save.serialize(&mut rmp_serde::Serializer::new(&mut writer).with_struct_map())
        .map_err(|e| e.to_string())?;
    writer.flush().map_err(|e| e.to_string())
}

fn play(mut request: Request) -> Result<Value, String> {
    if let Some(Value::String(path)) = &request.trial_pack {
        request.trial_pack = Some(crate::trial::read(path.as_ref())?);
    }
    let registry = if let Some(pack) = &request.trial_pack {
        if request.registry.is_some() {
            return Err("trialPack and registry are mutually exclusive".into());
        }
        game::registry_for_trial(Some(pack))?
    } else if let Some(path) = &request.registry {
        Arc::new(ContentRegistry::from_json(&read(path)?).map_err(|e| e.to_string())?)
    } else {
        game::registry()?
    };
    let stamp = if request.image.is_some() || request.resume.is_some() {
        TrialStamp::new(request.trial_pack.as_ref())?
    } else {
        TrialStamp::default()
    };
    if let Some(path) = &request.resume {
        if request.duel.is_some()
            || request.config.is_some()
            || !request.personas.is_empty()
            || request.fixed
            || request.verify
            || request.endgame
            || request.profile
            || !request.tape.is_empty()
            || !(2..=2_000_000).contains(&request.ticks)
        {
            return Err("Resume needs only a snapshot and a continuation horizon".into());
        }
        return reentry::check(
            &registry,
            stamp.payload(&read(path)?)?,
            request.ticks,
            request.image.as_deref(),
            request.trace.then_some(request.interval),
            &stamp,
        );
    }
    let config = request.config(&registry)?;
    if !request.personas.is_empty()
        && (request.duel.is_none()
            || request.fixed
            || request.personas.len() != config.players.len())
    {
        return Err("Persona overrides require one choice per live duel seat".into());
    }
    if request.endgame && (config.players.len() != 2 || request.duel.is_none()) {
        return Err("Endgame ledgers require a two-seat desktop duel".into());
    }
    // A captured order stream already includes every AI seat. Keep the
    // original player flags for setup, but do not run a second set of brains.
    let mut engine = if request.fixed {
        let mut replay =
            Engine::new(Arc::clone(&registry), config.clone()).map_err(|e| e.to_string())?;
        replay.install_gameplay_systems();
        replay
    } else {
        Engine::new_live(Arc::clone(&registry), config.clone()).map_err(|e| e.to_string())?
    };
    if !request.personas.is_empty() {
        let choices: Vec<_> = config
            .players
            .iter()
            .zip(&request.personas)
            .map(|(player, &persona)| (player.player_id, persona))
            .collect();
        engine
            .set_desktop_ai_personas(&choices)
            .map_err(|e| e.to_string())?;
    }
    let personas = engine.desktop_ai_personas();
    let ledger = request.endgame.then(|| crate::endgame::attach(&mut engine));
    let start = engine.state_hash();
    let mut log = observe::Log::new(engine.world(), request.interval, request.ticks == 0);
    let mut cursor = 0;
    let mut measurements = request.profile.then(crate::profile::Timings::default);
    let mut monitor_ns = 0_u64;
    let timer = Instant::now();
    while engine.world().tick < request.ticks
        && engine.world().game_over.is_none()
        && !engine.world().all_players_defeated
    {
        let batch = request
            .tape
            .get(cursor)
            .filter(|b| b.tick == engine.world().tick);
        if batch.is_some() {
            cursor += 1;
        }
        let inputs = batch.map_or(&[][..], |b| b.commands.as_slice());
        if let Some(sample) = &mut measurements {
            sample.step(&mut engine, Some(inputs));
        } else {
            engine.step(inputs);
        }
        let monitor = request.profile.then(Instant::now);
        let orders = engine.take_replay_commands();
        if let Some(ledger) = &ledger {
            ledger.orders(engine.world(), &orders);
            ledger.drain(engine.world());
        }
        log.observe(engine.world(), &orders);
        engine.world_mut().events.clear();
        if let Some(started) = monitor {
            monitor_ns += started.elapsed().as_nanos() as u64;
        }
    }
    let millis = timer.elapsed().as_millis();
    log.finish(engine.world());
    let ticks = engine.world().tick;
    let profile = measurements.map(|raw| {
        let (ns, stages, windows, ai) = raw.report(ticks);
        json!({"engineNs":ns,"observationNs":monitor_ns,"stages":stages,"windows":windows,"aiSpans":ai})
    });
    let hash = engine.state_hash();
    let replay = engine.export_replay().map_err(|e| e.to_string())?;
    if let Some(path) = request.image {
        snapshot(&engine, &path, &stamp)?;
    }
    let result = engine.world().game_over.clone();
    let endgame = ledger.map(|ledger| ledger.finish(engine.world()));
    let draw = engine.world().all_players_defeated;
    let mut summary = engine.match_analytics().players;
    for player in &mut summary {
        player.timeline.clear();
    }
    drop(engine);
    let checked = if request.verify {
        Some(game::verify_replay(
            registry,
            config.clone(),
            &replay,
            ticks,
            hash,
        )?)
    } else {
        None
    };
    Ok(json!({
        "version":1, "tps":SIM_TPS, "seed":config.seed, "players":config.players,
        "personas":personas,
        "opening":start, "hash":hash, "ticks":ticks, "millis":millis, "appliedBatches":cursor,
        "result":result,"draw":draw, "verification":checked, "log":log,
        "orders":request.trace.then_some(replay.command_log),
        "checksums": replay.checksums,
        "totals":summary, "profile":profile,"endgame":endgame,
    }))
}
