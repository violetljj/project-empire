use std::{env, fs, io, path::Path, sync::Arc};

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
    let config = read_json(config_path, |bytes| serde_json::from_slice(bytes))?;
    spawn_engine(registry, config, speed, paused)
}

pub(super) fn spawn_engine(
    registry: ContentRegistry,
    mut config: MatchConfig,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    // The live host publishes replay checkpoints and records incoming orders.
    config.retain_history = Some(true);
    let viewer = config.players.first().map_or(-1, |player| player.player_id);
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    let map = BattlefieldMap::from_opening(engine.world());
    let replay = engine.export_replay().map_err(io::Error::other)?;
    HostRuntime::spawn(EngineRunner::new(engine, viewer), replay, speed, paused)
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
