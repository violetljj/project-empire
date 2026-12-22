pub(crate) mod review;

use std::{
    fs::{self, OpenOptions},
    io::{self, Write},
    path::Path,
    sync::atomic::{AtomicU64, Ordering},
};

use empire_contracts::generated::{
    MapDocument, ReplayChecksum, ReplayDocument, SimCommand, TickCommandBundle,
};

const REPLAY_CHECKSUM_INTERVAL: u32 = 100;
static TEMP_FILE_ID: AtomicU64 = AtomicU64::new(0);

/// A recorded match and the exact map required to replay it.
#[derive(Debug)]
pub struct SavedReplay {
    pub document: ReplayDocument,
    pub map: MapDocument,
}

pub(super) struct ReplayRecorder(ReplayDocument);

impl ReplayRecorder {
    pub(super) fn resume(document: ReplayDocument) -> Self {
        Self(document)
    }

    pub(super) fn new(mut header: ReplayDocument) -> Self {
        header.final_tick = Some(0);
        header.command_log.clear();
        header.checksums.clear();
        Self(header)
    }

    pub(super) fn record(&mut self, tick: u32, commands: Vec<SimCommand>, state_hash: u32) {
        if !commands.is_empty() {
            self.0
                .command_log
                .push(TickCommandBundle { tick, commands });
        }
        if tick.is_multiple_of(REPLAY_CHECKSUM_INTERVAL) {
            self.0.checksums.push(ReplayChecksum { tick, state_hash });
        }
        self.0.final_tick = Some(tick + 1);
    }

    pub(super) fn snapshot(&self) -> ReplayDocument {
        self.0.clone()
    }
}

/// Persistence at the host boundary. The engine adapter defines the save payload.
pub struct FileSaves;

impl FileSaves {
    pub fn read(path: &Path) -> io::Result<Vec<u8>> {
        fs::read(path)
    }

    pub fn write(path: &Path, bytes: &[u8]) -> io::Result<()> {
        let name = path.file_name().ok_or_else(|| {
            io::Error::new(io::ErrorKind::InvalidInput, "Expected a save filename")
        })?;
        let id = TEMP_FILE_ID.fetch_add(1, Ordering::Relaxed);
        let suffix = format!(".{}.{id}.tmp", std::process::id());
        let mut temporary_name = name.to_os_string();
        temporary_name.push(suffix);
        let temporary = path.with_file_name(temporary_name);

        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&temporary)?;
        let written = file.write_all(bytes).and_then(|()| file.sync_all());
        drop(file);
        let published = written.and_then(|()| fs::rename(&temporary, path));
        if published.is_err() {
            let _ = fs::remove_file(temporary);
        }
        published
    }

    pub fn read_replay(path: &Path) -> io::Result<ReplayDocument> {
        serde_json::from_slice(&Self::read(path)?).map_err(io::Error::other)
    }

    pub fn write_replay(path: &Path, document: &ReplayDocument) -> io::Result<()> {
        Self::write(
            path,
            &serde_json::to_vec(document).map_err(io::Error::other)?,
        )
    }
}
