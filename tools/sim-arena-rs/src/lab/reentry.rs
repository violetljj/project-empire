//! Validate and advance a lab image without replaying the campaign from tick zero.
//! A scenario image is not a player .empiresave (that has a separate header).
use super::*;
use empire_contracts::generated::{SimCommand, SimEvent};

fn decode(registry: &Arc<ContentRegistry>, bytes: &[u8]) -> Result<Engine, String> {
    let mut cursor = io::Cursor::new(bytes);
    let image: empire_sim::engine::EngineSave =
        rmp_serde::from_read(&mut cursor).map_err(|e| e.to_string())?;
    if cursor.position() != bytes.len() as u64 {
        return Err("Trailing data in the lab snapshot".into());
    }
    Engine::from_save(Arc::clone(registry), image).map_err(|e| e.to_string())
}

fn finished(engine: &Engine) -> bool {
    engine.world().game_over.is_some() || engine.world().all_players_defeated
}

#[derive(Default)]
struct Probe {
    // Observe only the uninterrupted branch. Deserializing midway does
    // not count as an arrival or restart the sample cadence.
    log: Option<observe::Log>,
    first: Option<Value>,
    rejections: Vec<Value>,
    rejected: usize,
}

impl Probe {
    fn advance(&mut self, engine: &mut Engine) -> Vec<SimCommand> {
        let at = engine.world().tick;
        engine.step(&[]);
        let orders = engine.take_replay_commands();
        if self.first.is_none() && !orders.is_empty() {
            self.first = Some(json!({"tick":at,"commands":orders}));
        }
        for event in &engine.world().events {
            if let SimEvent::CommandRejected {
                player_id, reason, ..
            } = event
            {
                self.rejected += 1;
                if self.rejections.len() < 8 {
                    self.rejections
                        .push(json!({"tick":at, "seat":player_id, "reason":reason}));
                }
            }
        }
        if let Some(log) = &mut self.log {
            log.observe(engine.world(), &orders);
        }
        engine.world_mut().events.clear();
        orders
    }
}

pub(super) fn check(
    registry: &Arc<ContentRegistry>,
    bytes: &[u8],
    ticks: u32,
    image: Option<&std::path::Path>,
    trace_interval: Option<u32>,
    stamp: &TrialStamp,
) -> Result<Value, String> {
    let mut live = decode(registry, bytes)?;
    let mut probe = Probe {
        log: trace_interval.map(|n| observe::Log::new(live.world(), n, false)),
        ..Probe::default()
    };
    let first = live.world().tick;
    let end = first.checked_add(ticks).ok_or("Tick limit overflows")?;
    let hash = live.state_hash();
    let halfway = first + ticks / 2;
    while live.world().tick < halfway && !finished(&live) {
        probe.advance(&mut live);
    }

    let save = live.capture_save().map_err(|e| e.to_string())?;
    let mut encoded = Vec::new();
    save.serialize(&mut rmp_serde::Serializer::new(&mut encoded).with_struct_map())
        .map_err(|e| e.to_string())?;
    let mut resumed = decode(registry, &encoded)?;
    let second = resumed.world().tick;
    if second != live.world().tick || resumed.state_hash() != live.state_hash() {
        return Err(format!("Changed state after reloading at tick {second}"));
    }
    while live.world().tick < end && !finished(&live) {
        let commands = probe.advance(&mut live);
        resumed.step(&[]);
        let restored = resumed.take_replay_commands();
        resumed.world_mut().events.clear();
        if commands != restored
            || live.world().tick != resumed.world().tick
            || live.state_hash() != resumed.state_hash()
            || finished(&live) != finished(&resumed)
        {
            return Err(format!(
                "Saved branch diverged at tick {}",
                live.world().tick
            ));
        }
    }
    let tape = resumed.export_replay().map_err(|e| e.to_string())?;
    if tape.simulation_version != save.replay().simulation_version {
        return Err("Resaving changed the recording version".into());
    }
    // Never rewrite the input image. An optional branch is captured only
    // after agreement of the live and mid-save command streams and hashes.
    if let Some(path) = image {
        snapshot(&resumed, path, stamp)?;
    }
    let world = resumed.world();
    let rules = world.hegemony_targets();
    let mut result = json!({
        "map":world.map.template_id, "version":tape.simulation_version,
        "initialTick":first, "initialHash":hash, "resavedTick":second,
        "tick":world.tick, "hash":resumed.state_hash(), "checkedTicks":world.tick-second,
        "complete":finished(&resumed), "result":world.game_over, "draw":world.all_players_defeated, "firstOrders":probe.first,
        "rejected":probe.rejected, "rejections":probe.rejections,
        "holdTicks":rules.as_ref().and_then(|r|r.diplomacy_hold_ticks),
        "councilTick":rules.as_ref().and_then(|r|r.council_tick),
    });
    if let Some(mut log) = probe.log {
        log.finish(world);
        result["log"] = json!(log);
        result["orders"] = json!(
            tape.command_log
                .iter()
                .filter(|b| b.tick >= first)
                .collect::<Vec<_>>()
        );
    }
    Ok(result)
}
