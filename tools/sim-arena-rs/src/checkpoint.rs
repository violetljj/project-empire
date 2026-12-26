//! Single-writer JSONL journal. A newline commits a record; a torn final
//! record is retried. A complete but invalid record is an error.
use crate::cli::{Job, Settings};
use crate::report::{self, GameResult, Outcome, Tally};
use flate2::{Compression, bufread::GzDecoder, write::GzEncoder};
use serde::{Deserialize, Serialize};
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Seek, SeekFrom, Write};
use std::path::Path;

mod extend;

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

const LIMIT: u64 = 64 << 20;

/// One member per record: gzip -dc still produces the original JSONL stream.
/// The trailer CRC commits a compressed row; never discard a corrupt complete row.
fn read_row<R: BufRead>(input: &mut R, compact: bool, line: &mut Vec<u8>) -> std::io::Result<bool> {
    line.clear();

    if compact {
        if input.fill_buf()?.is_empty() {
            return Ok(false);
        }
        match GzDecoder::new(input).take(LIMIT + 1).read_to_end(line) {
            Err(e) if e.kind() == std::io::ErrorKind::UnexpectedEof => return Ok(false),
            result => {
                result?;
            }
        }
    } else {
        input.take(LIMIT + 1).read_until(b'\n', line)?;
    }
    if line.len() > LIMIT as usize || compact && !line.ends_with(b"\n") {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "invalid checkpoint row length or missing terminator",
        ));
    }
    Ok(line.ends_with(b"\n"))
}

#[derive(Clone, Copy)]
pub struct Span(u64, u64);

pub struct Checkpoint {
    pub(crate) invalidation: Option<crate::trial::Invalidation>,
    compact: bool,
    tally: Tally,
    position: u64,
    file: File,
    header: Option<Header>,
    header_end: u64,
}

enum Access {
    New,
    Resume,
    Completed,
}

impl Checkpoint {
    pub fn open(out: &Path, requested: bool, resume: bool) -> Result<Self, String> {
        let mode = if resume { Access::Resume } else { Access::New };
        let mut checkpoint = Self::open_journal(out, requested, mode)?;
        if resume {
            // Check under the exclusive journal lock, before interpreting
            // saved trial settings or truncating an uncommitted tail.
            checkpoint.verify_receipt(out, false)?;
        }
        Ok(checkpoint)
    }

    fn open_journal(out: &Path, requested: bool, mode: Access) -> Result<Self, String> {
        let resume = !matches!(mode, Access::New);
        let read_only = matches!(mode, Access::Completed);
        let plain = out.join("checkpoint.jsonl");
        let compressed = out.join("checkpoint.jsonl.gz");
        let compact = requested || resume && compressed.try_exists().map_err(|e| e.to_string())?;
        let (path, other) = if compact {
            (&compressed, &plain)
        } else {
            (&plain, &compressed)
        };
        let reject_other = || {
            if other.try_exists().map_err(|e| e.to_string())? {
                return Err(format!(
                    "conflicting checkpoint format at {}; use a separate --out",
                    other.display()
                ));
            }
            Ok(())
        };
        reject_other()?;
        let mut file = OpenOptions::new()
            .create(!resume)
            .truncate(false)
            .read(true)
            .write(!read_only)
            .open(path)
            .map_err(|e| format!("cannot open checkpoint {}: {e}", path.display()))?;
        // Multiple trial runners may copy the same frozen journal. Keep
        // the shared lock while checking its receipt and importing rows.
        let lock = if read_only {
            file.try_lock_shared()
        } else {
            file.try_lock()
        };
        lock.map_err(|e| {
            format!(
                "cannot lock {}; another arena may be running: {e}",
                path.display()
            )
        })?;
        reject_other()?;
        if !resume && file.metadata().map_err(|e| e.to_string())?.len() != 0 {
            return Err(format!(
                "checkpoint already exists at {}; continue with --resume or choose a new --out directory",
                path.display()
            ));
        }
        let mut line = Vec::new();
        let mut header_end = 0;
        let header = if resume {
            let mut reader = BufReader::new(&mut file);
            if !read_row(&mut reader, compact, &mut line).map_err(|e| e.to_string())? {
                return Err("checkpoint has no complete header".into());
            }
            header_end = reader.stream_position().map_err(|e| e.to_string())?;
            Some(
                serde_json::from_slice(&line)
                    .map_err(|e| format!("invalid checkpoint header: {e}"))?,
            )
        } else {
            None
        };
        Ok(Self {
            invalidation: None,
            file,
            header,
            header_end,
            compact,
            position: 0,
            tally: Tally::default(),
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
        source: Option<Self>,
    ) -> Result<Vec<Option<Span>>, String> {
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
        let mut results = vec![None; jobs.len()];
        if let Some(previous) = source {
            self.import(&header, previous)?;
        }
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
                if !read_row(&mut reader, self.compact, &mut line)
                    .map_err(|e| format!("invalid checkpoint at byte {committed}: {e}"))?
                {
                    break;
                }
                let end = if self.compact {
                    reader.stream_position().map_err(|e| e.to_string())?
                } else {
                    committed + line.len() as u64
                };
                let result: GameResult = serde_json::from_slice(&line)
                    .map_err(|e| format!("invalid checkpoint record at byte {committed}: {e}"))?;
                let index = if settings.fixture.is_some() {
                    0
                } else {
                    result.index
                };
                let job = jobs
                    .get(index)
                    .ok_or_else(|| format!("unknown checkpoint index {index}"))?;
                if result.index != job.index
                    || result.seed != i64::from(job.seed)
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
                if !job.verify || result.replay_check.is_some() {
                    self.tally.add(&result)?;
                    results[index] = Some(Span(committed, end));
                }
                committed = end;
            }
            self.position = committed;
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

    fn append(&mut self, value: &impl Serialize) -> Result<Span, String> {
        let mut line = serde_json::to_vec(value).map_err(|e| e.to_string())?;
        line.push(b'\n');
        if line.len() > LIMIT as usize {
            return Err("checkpoint row exceeds 64 MiB".into());
        }
        if self.compact {
            let mut encoder = GzEncoder::new(Vec::new(), Compression::fast());
            encoder.write_all(&line).map_err(|e| e.to_string())?;
            line = encoder.finish().map_err(|e| e.to_string())?;
        }
        self.file
            .write_all(&line)
            .map_err(|e| format!("could not write checkpoint: {e}"))?;
        let start = self.position;
        self.position += line.len() as u64;
        Ok(Span(start, self.position))
    }

    pub fn record(&mut self, game: &GameResult) -> Result<Span, String> {
        self.tally.add(game)?;
        self.append(game)
    }

    pub fn publish(&mut self, out: &Path, rows: &[Option<Span>]) -> Result<(), String> {
        if rows.iter().any(Option::is_none) {
            return Err("incomplete batch; rerun with --resume".into());
        }
        let name = if self.compact {
            "games.json.gz"
        } else {
            "games.json"
        };
        report::publish(&out.join(name), |writer| {
            if self.compact {
                let mut gz = GzEncoder::new(writer, Compression::fast());
                self.games(rows, &mut gz)?;
                gz.finish()?;
                Ok(())
            } else {
                self.games(rows, writer)
            }
        })?;
        std::mem::take(&mut self.tally).publish(out)
    }

    /// Preserve fixture order even when workers finished out of order. Only a
    /// pair of offsets per game and one decompressed result are resident.
    fn games(&mut self, rows: &[Option<Span>], writer: &mut dyn Write) -> std::io::Result<()> {
        let mut line = Vec::new();
        let mut reader = BufReader::with_capacity(65536, &mut self.file);
        writer.write_all(b"[")?;
        for (index, &Span(start, end)) in rows.iter().flatten().enumerate() {
            if index != 0 {
                writer.write_all(b",")?;
            }
            let offset = reader.stream_position()?;
            if offset != start {
                reader.seek_relative(start as i64 - offset as i64)?;
            }
            if !read_row(&mut reader, self.compact, &mut line)? || reader.stream_position()? != end
            {
                return Err(std::io::Error::other(
                    "checkpoint changed during publication",
                ));
            }
            writer.write_all(&line[..line.len() - 1])?;
        }
        writer.write_all(b"]\n")
    }

    pub fn sync(&self) -> Result<(), String> {
        self.file
            .sync_data()
            .map_err(|e| format!("could not flush checkpoint: {e}"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn member(line: &[u8]) -> Vec<u8> {
        let mut encoder = GzEncoder::new(Vec::new(), Compression::fast());
        encoder.write_all(line).unwrap();
        encoder.finish().unwrap()
    }

    #[test]
    fn compressed_journal_retries_only_an_incomplete_tail() {
        let mut row = Vec::new();
        let a = member(b"1\n");
        let b = member(b"2\n");
        let all = [a.as_slice(), b.as_slice()].concat();
        for n in 0..=b.len() {
            let mut input = &all[..a.len() + n];
            assert!(read_row(&mut input, true, &mut row).unwrap());
            assert_eq!(row, b"1\n");
            assert_eq!(read_row(&mut input, true, &mut row).unwrap(), n == b.len());
        }
        let mut bad = b.clone();
        bad[b.len() - 8] ^= 1;
        assert!(read_row(&mut bad.as_slice(), true, &mut row).is_err());
        assert!(read_row(&mut member(b"2").as_slice(), true, &mut row).is_err());
        assert!(!read_row(&mut b"2".as_slice(), false, &mut row).unwrap());
    }
}
