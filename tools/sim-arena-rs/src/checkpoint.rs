//! Exclusively owned JSONL journal. A newline commits a record; a torn final
//! record is retried. A complete but invalid record is an error.
use crate::cli::{Job, Settings};
use crate::report::{GameResult, Outcome};
use serde::{Deserialize, Serialize};
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Seek, SeekFrom, Write};
use std::path::Path;

#[derive(Serialize, Deserialize, PartialEq, Eq)]
struct Header {
    version: u32,
    settings: Settings,
    civilizations: Vec<String>,
    executable_hash: String,
    map_file_hash: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    registry_hash: Option<String>,
}

pub(crate) fn input_digest(mut stream: impl Read) -> Result<String, String> {
    // Build and map identity keep partially completed batches from mixing
    // simulation revisions. This digest protects against accidental changes.
    let mut hash = 0xcbf29ce484222325u64;
    let mut chunk = [0u8; 32768];
    loop {
        let n = stream.read(&mut chunk).map_err(|e| e.to_string())?;
        if n == 0 {
            break;
        }
        for byte in &chunk[..n] {
            hash = (hash ^ u64::from(*byte)).wrapping_mul(0x100000001b3);
        }
    }
    Ok(format!("{hash:016x}"))
}

pub struct Checkpoint {
    file: File,
    header: Option<Header>,
    header_end: u64,
}

impl Checkpoint {
    pub fn open(path: &Path, resume: bool) -> Result<Self, String> {
        let mut file = OpenOptions::new()
            .create(!resume)
            .truncate(false)
            .read(true)
            .write(true)
            .open(path)
            .map_err(|e| format!("cannot open checkpoint {}: {e}", path.display()))?;
        file.try_lock().map_err(|e| {
            format!(
                "cannot lock {}; another arena may be running: {e}",
                path.display()
            )
        })?;
        if !resume && file.metadata().map_err(|e| e.to_string())?.len() != 0 {
            return Err(format!(
                "checkpoint already exists at {}; continue with --resume or choose a new --out directory",
                path.display()
            ));
        }
        let mut line = Vec::new();
        let header = if resume {
            BufReader::new(&mut file)
                .read_until(b'\n', &mut line)
                .map_err(|e| e.to_string())?;
            if !line.ends_with(b"\n") {
                return Err("checkpoint has no complete header".into());
            }
            Some(
                serde_json::from_slice(&line)
                    .map_err(|e| format!("invalid checkpoint header: {e}"))?,
            )
        } else {
            None
        };
        Ok(Self {
            file,
            header,
            header_end: line.len() as u64,
        })
    }

    pub fn saved_settings(&self) -> Option<&Settings> {
        self.header.as_ref().map(|h| &h.settings)
    }

    pub fn prepare(
        &mut self,
        settings: &Settings,
        civs: &[String],
        jobs: &[Job],
        map_file_hash: Option<String>,
        registry_hash: Option<String>,
    ) -> Result<Vec<Option<GameResult>>, String> {
        let executable = std::env::current_exe().map_err(|e| e.to_string())?;
        let archive =
            File::open(&executable).map_err(|e| format!("{}: {e}", executable.display()))?;
        let header = Header {
            version: 1,
            settings: settings.clone(),
            civilizations: civs.to_vec(),
            executable_hash: input_digest(archive)?,
            map_file_hash,
            registry_hash,
        };
        let mut results: Vec<Option<GameResult>> = (0..jobs.len()).map(|_| None).collect();
        if let Some(saved) = &self.header {
            if saved != &header {
                return Err("--resume checkpoint differs in configuration, roster, executable, map or registry contents; use its original inputs or choose a new --out directory".into());
            }
            self.file
                .seek(SeekFrom::Start(self.header_end))
                .map_err(|e| e.to_string())?;
            let mut reader = BufReader::new(&mut self.file);
            let mut committed = self.header_end;
            let mut line = Vec::new();
            loop {
                line.clear();
                let n = reader
                    .read_until(b'\n', &mut line)
                    .map_err(|e| e.to_string())?;
                if n == 0 || !line.ends_with(b"\n") {
                    break;
                }
                let result: GameResult = serde_json::from_slice(&line)
                    .map_err(|e| format!("invalid checkpoint record at byte {committed}: {e}"))?;
                let index = result.index;
                let job = jobs
                    .get(index)
                    .ok_or_else(|| format!("unknown checkpoint index {index}"))?;
                if result.seed != i64::from(job.seed)
                    || result.map != job.map
                    || result.seats[0].civ != job.civ_a
                    || result.seats[1].civ != job.civ_b
                    || (job.ladder
                        && !result
                            .seats
                            .iter()
                            .zip(&job.difficulties)
                            .all(|(seat, level)| {
                                seat.difficulty.as_deref() == Some(level.as_str())
                            }))
                    || result.ticks > job.max_ticks
                    || matches!(result.outcome, Outcome::Win { seat: 2.., .. })
                    || results[index].is_some()
                {
                    return Err(format!(
                        "checkpoint index {index} is duplicated or does not match its fixture"
                    ));
                }
                // Older results may lack a replay receipt. Repeat a sampled
                // fixture until a complete verified row supersedes its legacy row.
                if !index.is_multiple_of(1000) || result.replay_check.is_some() {
                    results[index] = Some(result);
                }
                committed += n as u64;
            }
            self.file.set_len(committed).map_err(|e| e.to_string())?;
            self.file
                .seek(SeekFrom::End(0))
                .map_err(|e| e.to_string())?;
        } else {
            self.file.rewind().map_err(|e| e.to_string())?;
            self.file.set_len(0).map_err(|e| e.to_string())?;
            self.append(&header)?;
            self.sync()?;
        }
        Ok(results)
    }

    pub fn append(&mut self, value: &impl Serialize) -> Result<(), String> {
        let mut line = serde_json::to_vec(value).map_err(|e| e.to_string())?;
        line.push(b'\n');
        self.file
            .write_all(&line)
            .map_err(|e| format!("could not write checkpoint: {e}"))
    }

    pub fn sync(&self) -> Result<(), String> {
        self.file
            .sync_data()
            .map_err(|e| format!("could not flush checkpoint: {e}"))
    }
}
