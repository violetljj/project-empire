//! Each job owns a native engine. Workers share the registry and the batch's optional fixed map.
mod assault;
mod fourth_pair;
mod losses;
mod map_document;
mod observe;
use observe::{observe, water_anchor_defs};

use crate::cli::Job;
use crate::report::{GameResult, Outcome, ReplayCheck, Sample, SeatResult};
use empire_contracts::{
    generated::{
        AgeId, MapSkeletonDef, ReplayChecksum, ReplayDocument, ReplayPlayer,
        ReplayPlayerAiDifficulty, RulesetId, SimEvent, TickCommandBundle,
    },
    map::{MapDocument, MapGeneratorConfig},
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World, play_replay},
    mapgen::{
        generate_fair_map,
        skeleton::{generate, generate_desktop},
    },
};
use std::{
    path::Path,
    sync::Arc,
    time::{Duration, Instant},
};

pub fn registry() -> Result<Arc<ContentRegistry>, String> {
    registry_for_trial(None)
}

pub fn registry_for_trial(
    trial: Option<&serde_json::Value>,
) -> Result<Arc<ContentRegistry>, String> {
    let bytes = include_bytes!("../../../crates/empire-client/src/host/registry.generated.json");
    if let Some(pack) = trial {
        return ContentRegistry::from_json_with_desktop_pack(bytes, pack.clone())
            .map(Arc::new)
            .map_err(|e| format!("invalid --trial-pack: {e}"));
    }
    ContentRegistry::from_json(bytes)
        .map(Arc::new)
        .map_err(|e| e.to_string())
}

/// Validate exactly the bytes used for the checkpoint's map digest.
pub fn parse_fixed_map(
    bytes: &[u8],
    path: &Path,
    registry: &ContentRegistry,
) -> Result<MapDocument, String> {
    let map = serde_json::from_slice(bytes).map_err(|e| format!("{}: {e}", path.display()))?;
    map_document::validate(&map, registry).map_err(|e| format!("{}: {e}", path.display()))?;
    Ok(map)
}

pub(super) fn skeleton(id: &str) -> Result<MapSkeletonDef, String> {
    let maps: Vec<MapSkeletonDef> = serde_json::from_slice(include_bytes!(concat!(
        env!("OUT_DIR"),
        "/map-skeletons.json"
    )))
    .map_err(|error| format!("invalid desktop skeleton catalogue: {error}"))?;
    maps.into_iter()
        .find(|map| map.id == id)
        .ok_or_else(|| format!("unknown desktop map skeleton: {id}"))
}

pub(crate) fn match_map(
    job: &Job,
    registry: &ContentRegistry,
    fixed_map: Option<&MapDocument>,
) -> Result<MapDocument, String> {
    if let Some(map) = fixed_map {
        return Ok(map.clone());
    }
    if job.desktop || job.ladder {
        let build = if job.desktop {
            generate_desktop
        } else {
            generate
        };
        return build(
            registry,
            &skeleton(&job.map)?,
            i64::from(job.seed),
            2,
            false,
        )
        .map(|generated| generated.map)
        .map_err(|error| error.message);
    }
    // RMS otherwise falls back to open_plains for an unknown template.
    if !registry.map_templates().iter().any(|t| t.id == job.map) {
        return Err(format!(
            "unknown map template or missing map document: {}",
            job.map
        ));
    }
    generate_fair_map(
        registry,
        &MapGeneratorConfig {
            template_id: job.map.clone(),
            seed: i64::from(job.seed),
            width: job.size,
            height: job.size,
            player_count: 2,
        },
    )
    .map_err(|e| e.to_string())
}

pub(crate) fn match_config(
    job: &Job,
    registry: &ContentRegistry,
    fixed_map: Option<&MapDocument>,
) -> Result<MatchConfig, String> {
    let mut players = Vec::with_capacity(2);
    for (player_id, civ) in [(0, &job.civ_a), (1, &job.civ_b)] {
        let difficulty = match job.difficulties[player_id as usize].as_str() {
            "casual" => ReplayPlayerAiDifficulty::Casual,
            "standard" => ReplayPlayerAiDifficulty::Standard,
            "hard" => ReplayPlayerAiDifficulty::Hard,
            "grandmaster" => ReplayPlayerAiDifficulty::Grandmaster,
            level => return Err(format!("unknown AI difficulty: {level}")),
        };
        if !registry
            .table("civilizations")
            .unwrap_or_default()
            .iter()
            .any(|row| row["id"].as_str() == Some(civ.as_str()))
        {
            return Err(format!("unknown civilization: {civ}"));
        }
        players.push(ReplayPlayer {
            player_id,
            team: player_id + i32::from(job.ladder),
            color_index: player_id,
            civ_id: civ.clone(),
            name: format!("AI_{civ}"),
            is_ai: true,
            ai_difficulty: Some(difficulty),
        });
    }
    Ok(MatchConfig {
        ruleset: job.desktop.then_some(RulesetId::DesktopV1),
        seed: i64::from(job.seed),
        map: match_map(job, registry, fixed_map)?,
        players,
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: None,
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(false),
    })
}

fn outcome(world: &World) -> Result<Outcome, String> {
    if let Some(SimEvent::GameOver {
        winner_team,
        reason,
        ..
    }) = &world.game_over
    {
        let seat = world
            .players
            .values()
            .find(|p| p.team == *winner_team)
            .ok_or_else(|| format!("game_over declared an unknown team {winner_team}"))?;
        return Ok(Outcome::Win {
            seat: seat.player_id as u8,
            reason: reason.clone(),
        });
    }
    if world.all_players_defeated {
        return Ok(Outcome::Draw {
            reason: "mutual_elimination".to_owned(),
        });
    }
    Ok(Outcome::Timeout)
}

/// Apply the original tape without installing a second set of AI controllers.
/// Seat flags still participate in setup; play_replay validates every checksum.
pub(crate) fn verify_replay(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    recording: &ReplayDocument,
    end_tick: u32,
    state_hash: u32,
) -> Result<ReplayCheck, String> {
    let mut replay = Engine::new(
        registry,
        MatchConfig {
            retain_history: Some(false),
            ..config
        },
    )
    .map_err(|e| e.to_string())?;
    replay.install_gameplay_systems();
    play_replay(&mut replay, recording, end_tick).map_err(|e| e.to_string())?;
    let actual = replay.state_hash();
    if actual != state_hash {
        return Err(format!(
            "replay final hash mismatch at tick {end_tick}: expected {state_hash}, got {actual}"
        ));
    }
    Ok(ReplayCheck {
        live_final_state_hash: state_hash,
        replay_final_state_hash: actual,
        command_count: recording
            .command_log
            .iter()
            .map(|bundle| bundle.commands.len())
            .sum(),
        checkpoint_count: recording.checksums.len(),
    })
}

pub fn run(
    job: &Job,
    registry: Arc<ContentRegistry>,
    fixed_map: Option<&MapDocument>,
    profile: Option<&Path>,
) -> Result<(GameResult, Duration), String> {
    empire_sim::batch::single_threaded(|| {
        let mut timer = profile.map(crate::profile::Profile::new);
        let (result, replay_time) = play(job, registry, fixed_map, timer.as_mut())?;
        if let Some(timer) = timer {
            timer.finish(&result)?;
        }
        Ok((result, replay_time))
    })
}

fn play(
    job: &Job,
    registry: Arc<ContentRegistry>,
    fixed_map: Option<&MapDocument>,
    mut profile: Option<&mut crate::profile::Profile<'_>>,
) -> Result<(GameResult, Duration), String> {
    let verify = job.verify;
    let config = match_config(job, &registry, fixed_map)?;
    let mut commands = Vec::new();
    let mut checksums = Vec::new();
    let playback = verify.then(|| config.clone());
    let mut engine = Engine::new_live(Arc::clone(&registry), config).map_err(|e| e.to_string())?;
    let (observer, losses) = losses::Observer::new();
    engine.add_system(observer);
    let endgame = job.endgame.then(|| crate::endgame::attach(&mut engine));
    let mut seats = [&job.civ_a, &job.civ_b].map(|civ| SeatResult {
        civ: civ.clone(),
        ..SeatResult::default()
    });
    let mut assault = job
        .ladder
        .then(|| assault::Observer::new(engine.world()))
        .transpose()?;
    for (index, seat) in seats.iter_mut().enumerate() {
        seat.difficulty = job.ladder.then(|| job.difficulties[index].clone());
    }
    let water_anchors = [0, 1].map(|owner| water_anchor_defs(engine.world(), owner));
    observe(engine.world(), &mut seats, &water_anchors, true);
    while engine.world().tick < job.max_ticks
        && engine.world().game_over.is_none()
        && !engine.world().all_players_defeated
    {
        if let Some(timer) = profile.as_deref_mut() {
            timer.step(&mut engine, verify);
        } else if verify {
            engine.step(&[]);
        } else {
            engine.step_for_outcome();
        }
        if verify || endgame.is_some() || assault.is_some() {
            let orders = engine.take_replay_commands();
            if let Some(observer) = &endgame {
                observer.orders(engine.world(), &orders);
            }
            if let Some(observer) = &mut assault {
                observer.record(engine.world(), &orders, &mut seats);
            }
            if verify {
                let tick = engine.world().tick - 1;
                if !orders.is_empty() {
                    commands.push(TickCommandBundle {
                        tick,
                        commands: orders,
                    });
                }
                if tick.is_multiple_of(100) {
                    checksums.push(ReplayChecksum {
                        tick,
                        state_hash: engine.checkpoint_hash(),
                    });
                }
            }
        }
        let world = engine.world();
        observe(
            world,
            &mut seats,
            &water_anchors,
            world.tick.is_multiple_of(600),
        );
    }
    let ticks = engine.world().tick;
    if !ticks.is_multiple_of(600) {
        observe(engine.world(), &mut seats, &water_anchors, true);
    }
    let state_hash = engine.state_hash();
    let outcome = outcome(engine.world())?;
    let final_scores = Some([
        engine.world().players[&0].score,
        engine.world().players[&1].score,
    ]);
    let recording = playback.map(|config| (config, engine.replay_from_tape(commands, checksums)));
    let endgame = endgame.map(|observer| observer.finish(engine.world()));
    // Release the live match's map, history and AI before allocating a fresh world.
    drop(engine);
    if let Some(timer) = profile {
        timer.end_live();
    }
    let start = Instant::now();
    let replay_check = recording
        .map(|(config, tape)| verify_replay(registry, config, &tape, ticks, state_hash))
        .transpose()?;
    let replay_time = if verify {
        start.elapsed()
    } else {
        Duration::ZERO
    };
    for observation in losses {
        match observation {
            losses::Observation::Death(loss) => {
                let seat = &mut seats[loss.seat];
                *seat.deaths.entry(loss.cause.to_owned()).or_default() += 1;
                *seat.losses_by_def.entry(loss.definition).or_default() += 1;
            }
            losses::Observation::MercenaryPurchase { seat, gold_cost } => {
                let usage = seats[seat].mechanics.get_or_insert_with(Default::default);
                usage.mercenary_purchases += 1;
                usage.mercenary_gold_spent += i64::from(gold_cost);
            }
        }
    }
    Ok((
        GameResult {
            index: job.index,
            seed: i64::from(job.seed),
            map: job.map.clone(),
            ticks,
            state_hash,
            replay_check,
            final_scores,
            endgame,
            seats,
            outcome,
        },
        replay_time,
    ))
}
