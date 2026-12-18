use super::{Engine, EngineError, MatchConfig};
use crate::content::ContentRegistry;
use empire_contracts::{generated::*, map::MapDocument};
use std::sync::Arc;

pub(super) fn version(rules: Option<RulesetId>) -> &'static str {
    match rules {
        Some(RulesetId::DesktopV1) => DESKTOP_REPLAY_SIMULATION_VERSION,
        _ => REPLAY_SIMULATION_VERSION,
    }
}

fn check_version(doc: &ReplayDocument) -> Result<(), EngineError> {
    let expected = version(doc.ruleset);
    // The reference format predates the version field. An old desktop tape
    // has no plot orientation or new victory clocks; never silently resimulate
    // its prefix under different rules.
    if doc.format_version != 1
        || doc
            .simulation_version
            .as_deref()
            .unwrap_or(REPLAY_SIMULATION_VERSION)
            != expected
    {
        return Err(EngineError(format!(
            "录像的模拟版本不兼容（需要 {expected}），请用录制版本播放"
        )));
    }
    Ok(())
}

/// Reconstruct a recording from a supplied map. Ordinary AI seats consume their recorded orders.
/// Register the original gameplay systems (and toggled deputies, if any) before advancing.
pub fn open_replay(
    registry: Arc<ContentRegistry>,
    map: MapDocument,
    doc: &ReplayDocument,
) -> Result<Engine, EngineError> {
    check_version(doc)?;
    if registry.pack_ids() != doc.pack_ids
        || map.template_id != doc.map_template_id
        || map.width != doc.map_size_tiles
    {
        return Err(EngineError(
            "map or content packs differ from the recording".into(),
        ));
    }
    Engine::new(
        registry,
        MatchConfig {
            ruleset: doc.ruleset,
            seed: doc.seed,
            map,
            players: doc.players.clone(),
            max_population_cap: doc.max_population_cap,
            victory_mode: doc.victory_mode,
            diplomacy_locked: doc.diplomacy_locked,
            starting_age: doc.starting_age,
            starting_resources_mode: doc.starting_resources_mode,
            reveal_mode: doc.reveal_mode,
            treaty_minutes: doc.treaty_minutes,
            seasons_enabled: doc.seasons_enabled,
            retain_history: Some(true),
        },
    )
}
pub fn play_replay(
    engine: &mut Engine,
    doc: &ReplayDocument,
    end_tick: u32,
) -> Result<(), EngineError> {
    check_version(doc)?;
    if doc.ruleset != engine.world().config.ruleset
        || version(doc.ruleset) != engine.recording_version
    {
        return Err(EngineError(
            "replay rules differ from the active match".into(),
        ));
    }
    if doc.final_tick.is_some_and(|t| end_tick > t) || end_tick < engine.world().tick {
        return Err(EngineError(format!("invalid replay boundary {end_tick}")));
    }
    if doc.command_log.windows(2).any(|b| b[0].tick >= b[1].tick)
        || doc.checksums.windows(2).any(|b| b[0].tick >= b[1].tick)
    {
        return Err(EngineError("replay records are out of order".into()));
    }
    let mut cmd = doc
        .command_log
        .partition_point(|b| b.tick < engine.world().tick);
    let mut checksum = doc
        .checksums
        .partition_point(|b| b.tick < engine.world().tick);
    while engine.world().tick < end_tick {
        let tick = engine.world().tick;
        let batch = doc.command_log.get(cmd).filter(|b| b.tick == tick);
        if batch.is_some() {
            cmd += 1
        }
        engine.step(batch.map_or(&[], |b| &b.commands));
        if let Some(expected) = doc.checksums.get(checksum).filter(|c| c.tick == tick) {
            if !tick.is_multiple_of(100) {
                return Err(EngineError(format!("unexpected checksum at tick {tick}")));
            }
            let actual = engine.checkpoint_hash();
            if actual != expected.state_hash {
                return Err(EngineError(format!(
                    "replay diverged at tick {tick}: expected {:08x}, got {actual:08x}",
                    expected.state_hash
                )));
            }
            checksum += 1;
        }
    }
    Ok(())
}
