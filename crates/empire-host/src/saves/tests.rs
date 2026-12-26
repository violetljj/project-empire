use std::{
    error::Error,
    io,
    path::{Path, PathBuf},
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
    },
    time::Instant,
};

use empire_contracts::generated::{RulesetId, SimCommand};
use empire_sim::engine::{Engine, open_replay, play_replay};

use crate::{EngineRunner, runner::SimRunner};

use super::{MAGIC, SaveStore, read_header};

mod benchmark;
mod compatibility;
pub(crate) mod recovery;

#[test]
fn practice_quickload_keeps_both_the_last_step_and_the_source_match() {
    use crate::{
        SimSpeed,
        runtime::{HostRuntime, ReviewAction},
    };
    use recovery::wait;

    let dir = TempDirectory::new().unwrap();
    let runner = recovery::game();
    let replay = runner.engine().export_replay().unwrap();
    let host = HostRuntime::spawn(runner, replay, SimSpeed::Double, true).unwrap();
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.save_game("quick".into(), None).unwrap();
    wait(|| host.archive_status().write.is_some());
    host.step().unwrap();
    wait(|| host.sample_view().current.tick == 1);
    host.review_action(ReviewAction::Practice {
        slot: "quick".into(),
    })
    .unwrap();
    wait(|| host.archive_status().practice);
    host.set_speed(SimSpeed::Quadruple).unwrap();
    host.save_game("quick".into(), None).unwrap();
    let step = || {
        host.step().unwrap();
        host.step().unwrap();
        wait(|| host.sample_view().current.tick == 2);
        host.load_game("practice-quick".into()).unwrap();
        wait(|| host.sample_view().current.tick == 0);
    };
    step();
    host.set_speed(SimSpeed::Normal).unwrap();
    host.load_game("before-load".into()).unwrap();
    wait(|| host.sample_view().current.tick == 2);
    assert!(host.archive_status().practice);
    assert!(host.archive_status().can_undo);
    assert_eq!(host.sample_view().current.speed, SimSpeed::Quadruple);
    host.load_game("practice-quick".into()).unwrap();
    wait(|| host.sample_view().current.tick == 0);
    step();
    host.set_speed(SimSpeed::Octuple).unwrap();
    host.set_paused(false).unwrap();
    wait(|| host.sample_view().current.tick > 3);
    host.review_action(ReviewAction::Undo).unwrap();
    wait(|| host.sample_view().current.tick == 1);
    assert!(host.sample_view().current.paused);
    assert_eq!(host.sample_view().current.speed, SimSpeed::Double);
    assert!(!host.archive_status().practice);
    assert!(!host.archive_status().can_undo);
}

pub(crate) struct TempDirectory(PathBuf);

impl TempDirectory {
    pub(crate) fn new() -> io::Result<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let directory = std::env::temp_dir().join(format!(
            "empire-save-tests-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir(&directory)?;
        Ok(Self(directory))
    }

    pub(crate) fn path(&self) -> &Path {
        &self.0
    }
}

impl Drop for TempDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn incompatible_save_version_has_a_localized_error() {
    let mut bytes = MAGIC.to_vec();
    bytes.extend_from_slice(&0_u16.to_le_bytes());
    let error = read_header(bytes.as_slice()).err().expect("old format");
    assert_eq!(error.to_string(), "存档格式版本不兼容");
}

#[test]
#[ignore = "regular desktop map with the built-in standard opponent and 1200 continued ticks"]
fn legacy_save_restores_standard_opponent() -> Result<(), Box<dyn Error>> {
    use crate::{
        blackwood::TEST_REGISTRY,
        skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
    };

    let (registry, config) = skeleton_match::opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::Legacy),
    )?;
    let live = EngineRunner::new(Engine::new_live(Arc::new(registry), config)?, 0);
    verify_continuation(live, 1200, |_| Vec::new())
}

pub(crate) fn verify_continuation(
    mut live: EngineRunner,
    boundary: u32,
    external: impl Fn(u32) -> Vec<SimCommand>,
) -> Result<(), Box<dyn Error>> {
    let directory = TempDirectory::new()?;
    let storage = SaveStore::new(directory.path().to_owned());
    while live.engine().world().tick < boundary {
        live.tick(&external(live.engine().world().tick));
    }
    let registry = Arc::clone(&live.engine().world().registry);
    let map = Arc::clone(&live.engine().world().map);
    let expected = live.engine().state_hash();
    let capture = Instant::now();
    let image = live.capture_save()?;
    let capture = capture.elapsed();
    assert_eq!(image.engine.tick(), boundary);
    assert_eq!(image.engine.state_hash(), expected);

    let slot = "验收/quick";
    let write = Instant::now();
    let receipt = storage.write(slot.into(), Some("恢复测试".into()), false, &image)?;
    let write = write.elapsed();
    assert_eq!(storage.list()?, vec![receipt.clone()]);
    let size = storage.size(slot)?;
    let load = Instant::now();
    let (_, snapshot) = storage.read(slot)?;
    let replay = snapshot.engine.replay().clone();
    let mut restored = EngineRunner::from_save(Arc::clone(&registry), snapshot)?;
    let load = load.elapsed();
    assert_eq!(restored.engine().world().tick, boundary);
    assert_eq!(restored.engine().state_hash(), expected);

    let mut playback = open_replay(registry, (*map).clone(), &replay)?;
    playback.install_gameplay_systems();
    play_replay(&mut playback, &replay, boundary)?;
    assert_eq!(playback.state_hash(), expected, "exported replay at save");
    eprintln!(
        "snapshot {boundary} {expected:08x} {size} bytes capture={capture:?} write={write:?} load={load:?}"
    );

    for tick in boundary..boundary + 1200 {
        let commands = external(tick);
        live.tick(&commands);
        restored.tick(&commands);
        assert_eq!(
            live.engine().state_hash(),
            restored.engine().state_hash(),
            "continued state diverged at {}",
            tick + 1
        );
    }
    assert_eq!(restored.engine().world().tick, boundary + 1200);
    assert_eq!(
        restored.engine().export_replay()?.command_log,
        live.engine().export_replay()?.command_log
    );
    storage.delete(slot)?;
    assert!(storage.list()?.is_empty());
    Ok(())
}

#[test]
fn audit_ii_p0_3_save_reader_has_a_bounded_inflated_stream() {
    use flate2::{Compression, write::ZlibEncoder};
    use std::io::Write;
    let data = b"saved turn";
    let limit = data.len() as u64;
    let mut stream = ZlibEncoder::new(Vec::new(), Compression::fast());
    stream.write_all(data).unwrap();
    let mut bytes = stream.finish().unwrap();
    assert_eq!(super::read_save_payload(&bytes, limit).unwrap(), data);
    assert_eq!(
        super::read_save_payload(&bytes, limit - 1)
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::InvalidData
    );
    assert!(super::read_save_payload(&bytes[..bytes.len() - 1], limit).is_err());
    bytes.push(0);
    assert!(super::read_save_payload(&bytes, limit).is_err());
}

#[test]
fn oversized_compressible_save_preserves_the_previous_slot() -> io::Result<()> {
    use flate2::{Compression, write::ZlibEncoder};
    use std::io::Write;

    let directory = TempDirectory::new()?;
    let storage = SaveStore::new(directory.path().to_owned());
    let path = storage.path("quick")?;
    let payload = |bytes: &[u8]| -> io::Result<_> {
        let mut stream = ZlibEncoder::new(MAGIC.to_vec(), Compression::fast());
        stream.write_all(bytes)?;
        Ok(stream)
    };
    let original = [1; 1024];
    let limit = original.len() as u64;
    storage.publish(&path, payload(&original)?, limit)?;
    let previous = std::fs::read(&path)?;
    let error = storage
        .publish(&path, payload(&[2; 1025])?, limit)
        .unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    let current = std::fs::read(&path)?;
    assert_eq!(current, previous);
    let compressed = &super::checked_body(&current)?[MAGIC.len()..];
    assert_eq!(super::read_save_payload(compressed, limit)?, original);
    Ok(())
}

/// Run on snapshots made by older binaries. The archive goes through the
/// same slot, header and compressed payload I/O as the menu. No player files.
#[test]
#[ignore = "EMPIRE_ARCHIVE_CASES: path list of desktop lab images"]
fn archive_versions_survive_quickslot_round_trip() -> Result<(), Box<dyn Error>> {
    use crate::{blackwood::TEST_REGISTRY, engine_runner::SavedMatch};
    use empire_contracts::generated::DESKTOP_REPLAY_SIMULATION_VERSION;
    use empire_sim::content::ContentRegistry;

    let directory = TempDirectory::new()?;
    let storage = SaveStore::new(directory.path().to_owned());
    let files = std::env::var_os("EMPIRE_ARCHIVE_CASES").ok_or("set EMPIRE_ARCHIVE_CASES")?;
    let registry = Arc::new(ContentRegistry::from_json(TEST_REGISTRY)?);
    let slot = "验收/旧局";
    for path in std::env::split_paths(&files) {
        let bytes = std::fs::read(&path)?;
        let mut cursor = io::Cursor::new(bytes.as_slice());
        let snapshot = rmp_serde::from_read(&mut cursor)?;
        assert_eq!(cursor.position(), bytes.len() as u64);
        let archive = SavedMatch::lab_image(snapshot, 0);
        let expected = archive.engine.state_hash();
        let first = storage.write(slot.into(), None, true, &archive)?;
        assert_eq!(storage.list()?, vec![first.clone()]);
        let (head, saved) = storage.read(slot)?;
        let mut active = EngineRunner::from_save(registry.clone(), saved)?;
        assert_eq!(active.engine().state_hash(), expected);
        for _ in 0..120 {
            active.tick(&[]);
        }
        let next = active.capture_save()?;
        let last = storage.write(slot.into(), None, true, &next)?;
        assert_eq!(storage.list()?, vec![last.clone()]);
        let (now, saved) = storage.read(slot)?;
        assert_eq!(now.simulation_version, head.simulation_version);
        if now.simulation_version != DESKTOP_REPLAY_SIMULATION_VERSION {
            assert!(
                open_replay(
                    registry.clone(),
                    saved.engine.config().map.clone(),
                    saved.engine.replay()
                )
                .is_err()
            );
        }
        let mut restored = EngineRunner::from_save(registry.clone(), saved)?;
        assert_eq!(active.engine().state_hash(), restored.engine().state_hash());
        for _ in 0..120 {
            active.tick(&[]);
            restored.tick(&[]);
            assert_eq!(active.engine().state_hash(), restored.engine().state_hash());
        }
        eprintln!(
            "slot {} {}: {} -> {} -> {} hash={}",
            path.display(),
            head.simulation_version,
            first.tick,
            last.tick,
            restored.engine().world().tick,
            restored.engine().state_hash()
        );
        storage.delete(slot)?;
        assert!(storage.list()?.is_empty());
    }
    Ok(())
}
