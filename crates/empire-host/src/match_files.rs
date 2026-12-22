use std::{env, fs, io, path::Path, sync::Arc};

use empire_contracts::generated::ReplayPlayerAiDifficulty;
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

use super::{
    battlefield::BattlefieldMap, clock::SimSpeed, engine_runner::EngineRunner, runtime::HostRuntime,
};

/// Starts a file-backed match from the pair of desktop configuration variables.
pub fn spawn_from_env(
    speed: SimSpeed,
    paused: bool,
) -> Option<io::Result<(HostRuntime, BattlefieldMap)>> {
    match (
        env::var_os("EMPIRE_CONTENT_REGISTRY"),
        env::var_os("EMPIRE_MATCH_CONFIG"),
    ) {
        (None, None) => None,
        (Some(registry), Some(config)) => Some(spawn(
            Path::new(&registry),
            Path::new(&config),
            speed,
            paused,
        )),
        _ => Some(Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Set both EMPIRE_CONTENT_REGISTRY and EMPIRE_MATCH_CONFIG to start an engine match",
        ))),
    }
}

pub fn spawn(
    registry_path: &Path,
    config_path: &Path,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let registry = read_json(registry_path, ContentRegistry::from_json)?;
    if config_path
        .extension()
        .is_some_and(|ext| ext == "empire-lab")
    {
        // Reuse the same reader type as the normal save path. Instantiating
        // the whole world decoder per I/O adapter is expensive to compile.
        let bytes = fs::read(config_path)?;
        let mut decoded = io::Cursor::new(bytes.as_slice());
        let image = rmp_serde::from_read(&mut decoded).map_err(io::Error::other)?;
        if decoded.position() != bytes.len() as u64 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "Trailing lab data",
            ));
        }
        let view = env::var_os("EMPIRE_LAB_PLAYER");
        return inspect_image(registry, image, speed, view.as_deref());
    }
    let config = read_json(config_path, |bytes| serde_json::from_slice(bytes))?;
    spawn_engine(registry, config, speed, paused)
}

fn lab_viewer(config: &MatchConfig, requested: Option<&std::ffi::OsStr>) -> io::Result<i32> {
    let Some(value) = requested else {
        return config
            .players
            .first()
            .map(|seat| seat.player_id)
            .ok_or_else(|| {
                io::Error::new(io::ErrorKind::InvalidData, "No viewing seat in lab image")
            });
    };
    // A viewpoint, not a controller. Never hand a human commands for another seat.
    if !config.players.iter().all(|seat| seat.is_ai) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "EMPIRE_LAB_PLAYER requires an all-AI offline lab image",
        ));
    }
    value
        .to_str()
        .and_then(|s| s.parse().ok())
        .filter(|id| config.players.iter().any(|p| p.player_id == *id))
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "Unknown EMPIRE_LAB_PLAYER in offline lab image",
            )
        })
}

/// Enter an opt-in offline experiment on the exact completed tick, paused.
fn inspect_image(
    registry: ContentRegistry,
    image: empire_sim::engine::EngineSave,
    speed: SimSpeed,
    requested: Option<&std::ffi::OsStr>,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let viewer = lab_viewer(image.config(), requested)?;
    let observing = image.config().players.iter().all(|seat| seat.is_ai);
    let tick = image.tick();
    let digest = image.state_hash();
    let replay = image.replay().clone();
    let saved = super::engine_runner::SavedMatch::lab_image(image, viewer);
    let runner = EngineRunner::from_save(Arc::new(registry), saved).map_err(io::Error::other)?;
    let map = BattlefieldMap::from_opening(runner.engine().world());
    let runtime = HostRuntime::spawn_at(runner, replay, speed, true, None, observing, tick)?;
    println!("EMPIRE_LAB_READY tick={tick} hash={digest}");
    Ok((runtime, map))
}

pub(super) fn spawn_engine(
    registry: ContentRegistry,
    config: MatchConfig,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let (engine, viewer) = create_engine(registry, config)?;
    spawn_runner(EngineRunner::new(engine, viewer), speed, paused)
}

pub(super) fn create_engine(
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<(Engine, i32)> {
    // The live host publishes replay checkpoints and records incoming orders.
    config.retain_history = Some(true);
    let viewer = config.players.first().map_or(-1, |player| player.player_id);
    let observing = observe_from_env()?;
    if observing {
        for player in &mut config.players {
            player.is_ai = true;
            player
                .ai_difficulty
                .get_or_insert(ReplayPlayerAiDifficulty::Standard);
        }
    }
    let disabled_seats = match env::var("EMPIRE_AI").as_deref() {
        Err(env::VarError::NotPresent) | Ok("on") => Vec::new(),
        Ok("off") if observing => Vec::new(),
        Ok("off") => config
            .players
            .iter()
            .filter(|p| p.is_ai)
            .map(|p| p.player_id)
            .collect(),
        _ => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "EMPIRE_AI must be on or off",
            ));
        }
    };
    let mut engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    for seat in disabled_seats {
        // Keep the seat's settings, fog, economy and replay identity. Only its controller stops.
        engine.disable_controller(seat);
    }
    Ok((engine, viewer))
}

fn observe_from_env() -> io::Result<bool> {
    match env::var("EMPIRE_OBSERVE").as_deref() {
        Ok("1") => Ok(true),
        Ok("0") | Err(env::VarError::NotPresent) => Ok(false),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "EMPIRE_OBSERVE must be 0 or 1",
        )),
    }
}

pub(super) fn spawn_runner(
    runner: EngineRunner,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let map = BattlefieldMap::from_opening(runner.engine().world());
    let replay = runner.engine().export_replay().map_err(io::Error::other)?;
    HostRuntime::spawn_engine(runner, replay, speed, paused, observe_from_env()?)
        .map(|runtime| (runtime, map))
}

fn read_json<T>(path: &Path, parse: impl FnOnce(&[u8]) -> serde_json::Result<T>) -> io::Result<T> {
    fs::read(path)
        .and_then(|bytes| parse(&bytes).map_err(io::Error::other))
        .map_err(|error| io::Error::new(error.kind(), format!("{}: {error}", path.display())))
}

#[cfg(test)]
mod tests {
    use std::{
        thread,
        time::{Duration, Instant},
    };

    use super::*;

    #[test]
    fn offline_view_must_be_an_actual_observer_seat() {
        let (_, mut config) = crate::blackwood::opening(crate::blackwood::TEST_REGISTRY).unwrap();
        for p in &mut config.players {
            p.is_ai = true;
        }
        let view = Some(std::ffi::OsStr::new("17"));
        config.players[1].player_id = 17;
        assert_eq!(
            lab_viewer(&config, None).unwrap(),
            config.players[0].player_id
        );
        assert_eq!(lab_viewer(&config, view).unwrap(), 17);
        for bad in ["1", "02x", "", "-1", "2147483648"] {
            assert!(lab_viewer(&config, Some(std::ffi::OsStr::new(bad))).is_err());
        }
        config.players[0].is_ai = false;
        assert!(lab_viewer(&config, view).is_err());
        assert_eq!(
            lab_viewer(&config, None).unwrap(),
            config.players[0].player_id
        );
    }

    #[test]
    fn lab_image_preserves_tick_and_tape_across_manual_step() {
        let (registry, mut config) =
            crate::blackwood::opening(crate::blackwood::TEST_REGISTRY).unwrap();
        config.retain_history = Some(true);
        config.ruleset = Some(empire_contracts::generated::RulesetId::DesktopV1);
        let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
        for _ in 0..101 {
            engine.step(&[]);
            engine.world_mut().events.clear();
        }
        let image = engine.capture_save().unwrap();
        let before = image.replay().checksums.clone();
        assert_eq!(before.len(), 2);
        let (registry, _) = crate::blackwood::opening(crate::blackwood::TEST_REGISTRY).unwrap();
        let (host, _) = inspect_image(registry, image, SimSpeed::Normal, None).unwrap();
        let views = host.subscribe_views().unwrap();
        let next = || views.recv_timeout(Duration::from_secs(2)).unwrap();
        assert_eq!(next().tick, 101);
        assert!(host.sample_view().current.paused);
        host.step().unwrap();
        assert_eq!(next().tick, 102);
        let replay = host
            .request_replay()
            .unwrap()
            .recv_timeout(Duration::from_secs(2))
            .unwrap();
        assert_eq!(replay.final_tick, Some(102));
        assert_eq!(replay.checksums, before);
    }

    #[test]
    #[ignore = "generate the match files with tools/sim-parity/engine-empty.mjs"]
    fn native_match_publishes_consecutive_ticks_on_the_host_clock() {
        let fixtures = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tools/sim-parity/out");
        let (host, map) = spawn(
            &fixtures.join("registry.json"),
            &fixtures.join("engine-config.json"),
            SimSpeed::Normal,
            false,
        )
        .expect("start the real engine on a host thread");
        let start = Instant::now();
        let sample = loop {
            let view = host.sample_view();
            if view.current.tick >= 4 {
                break view;
            }
            assert!(
                start.elapsed() < Duration::from_secs(2),
                "simulation host stalled"
            );
            thread::sleep(Duration::from_millis(5));
        };
        assert!(start.elapsed() >= Duration::from_millis(120));
        assert_eq!(sample.current.tick, sample.previous.tick + 1);
        assert!(!sample.current.entities.is_empty());
        assert!(Arc::ptr_eq(
            &map.document,
            sample.current.native_map.as_ref().expect("current terrain")
        ));
        assert!(Arc::ptr_eq(
            sample
                .previous
                .native_map
                .as_ref()
                .expect("previous terrain"),
            sample.current.native_map.as_ref().expect("current terrain")
        ));
        assert!(sample.current.local_civilization.is_some());
        assert_eq!(
            sample
                .current
                .player_view
                .as_ref()
                .expect("first seat view")
                .tick,
            sample.current.tick
        );
        let replay = host
            .request_replay()
            .expect("live host")
            .recv_timeout(Duration::from_secs(1))
            .expect("replay checkpoint reply");
        assert_eq!(replay.map_template_id, "open_plains");
        assert!(
            replay
                .final_tick
                .is_some_and(|tick| tick >= sample.current.tick)
        );
        assert_eq!(
            replay.checksums.first().expect("initial checkpoint").tick,
            0
        );
    }
}
