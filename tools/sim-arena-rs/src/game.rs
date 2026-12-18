//! Each job owns a native engine. Workers share the registry and the batch's optional fixed map.
mod assault;
mod fourth_pair;
mod losses;
mod map_document;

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
use std::{path::Path, sync::Arc};

pub fn registry() -> Result<Arc<ContentRegistry>, String> {
    let bytes = include_bytes!("../../../crates/empire-client/src/host/registry.generated.json");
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

fn match_map(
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

fn water_anchor_defs(world: &World, owner: i32) -> Vec<String> {
    let Some(influence) = empire_sim::mechanics::civilization_mechanics(world, owner)
        .and_then(|rules| rules.influence)
        .filter(|rule| {
            rule.terrain_anchors
                .as_ref()
                .is_some_and(|anchors| !anchors.is_empty())
        })
    else {
        return Vec::new();
    };
    influence
        .anchors
        .into_iter()
        .map(|anchor| anchor.building_def_id)
        .collect()
}

fn observe(
    world: &World,
    seats: &mut [SeatResult; 2],
    water_anchors: &[Vec<String>; 2],
    sample: bool,
) {
    for (id, result) in seats.iter_mut().enumerate() {
        let seat = &world.players[&(id as i32)];
        let age = match seat.age {
            AgeId::Dark => "dark",
            AgeId::Feudal => "feudal",
            AgeId::Castle => "castle",
            AgeId::Imperial => "imperial",
        };
        if !result.age_ticks.contains_key(age) {
            result.age_ticks.insert(age.to_owned(), world.tick);
        }
        if sample {
            if let Some(hud) = empire_sim::mechanics::hud(world, id as i32)
                && (hud.wards.is_some()
                    || hud.networks.is_some()
                    || hud.mercenary.is_some()
                    || hud.fame.is_some()
                    || hud.capture_totals.is_some()
                    || hud.temples.is_some()
                    || hud.landing_count.is_some()
                    || hud.subvert.is_some()
                    || hud.chain.is_some()
                    || !water_anchors[id].is_empty())
            {
                let usage = result.mechanics.get_or_insert_with(Default::default);
                fourth_pair::observe(world, id as i32, &hud, usage);
                if let Some(fame) = &hud.fame {
                    usage.fame_earned = fame.earned;
                    usage.raids = fame.raid_count;
                    usage.hero_deeds = fame.hero_deeds;
                }
                if let Some(total) = &hud.capture_totals {
                    usage.captured = total.captured;
                    usage.delivered = total.delivered;
                    usage.rescued = total.rescued;
                    usage.redeemed = total.redeemed;
                    usage.laborers = total.laborers;
                }
                if let Some(count) = hud.landing_count {
                    usage.successful_landings = count;
                }
                if let Some(rank) = hud.veterans.iter().flatten().map(|v| v.rank).max() {
                    usage.peak_veteran_rank = usage.peak_veteran_rank.max(rank);
                }
                if let Some(level) = hud.temples.iter().flatten().map(|t| t.level).max() {
                    usage.peak_temple_level = usage.peak_temple_level.max(level);
                }
                if !water_anchors[id].is_empty() {
                    let count = world
                        .entities
                        .iter()
                        .filter(|e| {
                            e.owner_id == id as i32
                                && e.hp > 0
                                && e.is_complete
                                && water_anchors[id].contains(&e.def_id)
                        })
                        .count();
                    usage.peak_completed_water_anchors =
                        usage.peak_completed_water_anchors.max(count);
                }
                let complete = hud
                    .wards
                    .iter()
                    .flatten()
                    .flat_map(|ward| &ward.combinations)
                    .filter(|combo| combo.required_tags.len() == combo.matched_tags.len())
                    .count();
                usage.peak_ward_combinations = usage.peak_ward_combinations.max(complete);
                if let Some(tax) = hud
                    .officials
                    .iter()
                    .flatten()
                    .map(|o| o.tax_collected)
                    .max()
                {
                    usage.peak_official_tax_collected = usage.peak_official_tax_collected.max(tax);
                }
                if let Some(nodes) = hud
                    .networks
                    .iter()
                    .flatten()
                    .map(|net| net.entity_ids.len())
                    .max()
                {
                    usage.peak_connected_nodes = usage.peak_connected_nodes.max(nodes);
                }
            }
            result.samples.push(Sample {
                tick: world.tick,
                population: seat.population,
                resources: seat.resources.clone(),
            });
        }
    }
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
    verify: bool,
    fixed_map: Option<&MapDocument>,
    profile: Option<&Path>,
) -> Result<GameResult, String> {
    empire_sim::batch::single_threaded(|| {
        let mut timer = profile.map(crate::profile::Profile::new);
        let result = play(job, registry, verify, fixed_map, timer.as_mut())?;
        if let Some(timer) = timer {
            timer.finish(&result)?;
        }
        Ok(result)
    })
}

fn play(
    job: &Job,
    registry: Arc<ContentRegistry>,
    verify: bool,
    fixed_map: Option<&MapDocument>,
    mut profile: Option<&mut crate::profile::Profile<'_>>,
) -> Result<GameResult, String> {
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
            timer.step(&mut engine);
        } else {
            engine.step(&[]);
        }
        let opening_endgame = endgame
            .as_ref()
            .filter(|_| engine.world().tick <= 5 * 60 * empire_contracts::generated::SIM_TPS);
        if verify || opening_endgame.is_some() || assault.is_some() {
            let orders = engine.take_replay_commands();
            if let Some(observer) = opening_endgame {
                observer.opening_orders(engine.world(), &orders);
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
    let replay_check = recording
        .map(|(config, tape)| verify_replay(registry, config, &tape, ticks, state_hash))
        .transpose()?;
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
    Ok(GameResult {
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
    })
}
