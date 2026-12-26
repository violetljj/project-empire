use super::{Checkpoint, GameResult, Header, input_digest, read_row};
use crate::trial::Invalidation;
use std::{
    fs,
    io::{BufReader, Seek, SeekFrom},
    path::Path,
};

impl Checkpoint {
    pub(crate) fn compact(&self) -> bool {
        self.compact
    }

    pub(crate) fn journal_digest(&mut self) -> Result<String, String> {
        self.file.rewind().map_err(|e| e.to_string())?;
        input_digest(&mut self.file)
    }

    /// Import requires a finished batch. A genuine interrupted batch can
    /// still be resumed without timing.json, but an existing receipt must
    /// never be replaced by a new digest for a different journal.
    pub(crate) fn completed(dir: &Path) -> Result<Self, String> {
        let mut source = Self::open_journal(dir, false, super::Access::Completed)?;
        source.verify_receipt(dir, true)?;
        Ok(source)
    }

    pub(super) fn verify_receipt(&mut self, dir: &Path, required: bool) -> Result<(), String> {
        let bytes = match fs::read(dir.join("timing.json")) {
            Ok(bytes) => bytes,
            Err(e) if !required && e.kind() == std::io::ErrorKind::NotFound => return Ok(()),
            Err(e) => return Err(format!("cannot read completed batch timing.json: {e}")),
        };
        let receipt: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
        if receipt["journalDigest"].as_str() != Some(self.journal_digest()?.as_str()) {
            return Err(
                "source journal is incomplete, changed or has no matching completion digest".into(),
            );
        }
        Ok(())
    }

    /// session::open checks the allowed change: more circuits, or a trial
    /// on exactly the same schedule. Validate all imported rows again via resume.
    pub(super) fn import(&mut self, header: &Header, mut source: Self) -> Result<(), String> {
        let mut inherited = source.header.take().ok_or("missing source header")?;
        if inherited.settings.matches == header.settings.matches {
            let pack = header
                .settings
                .trial_pack
                .as_ref()
                .ok_or("missing trial pack")?;
            let changed = Invalidation::between(
                inherited.settings.trial_pack.take(),
                pack,
                &header.civilizations,
            )?;
            eprintln!("trial invalidation: {changed:?}");
            self.invalidation = Some(changed);
            inherited
                .settings
                .trial_pack
                .clone_from(&header.settings.trial_pack);
        } else {
            inherited.settings.matches = header.settings.matches;
        }
        if &inherited != header || source.compact != self.compact {
            return Err(
                "cannot import a different executable, roster, map, registry or format".into(),
            );
        }
        source
            .file
            .seek(SeekFrom::Start(source.header_end))
            .map_err(|e| e.to_string())?;
        self.append(header)?;
        self.header_end = self.position;
        match self.invalidation.as_ref() {
            Some(Invalidation::All) => (),
            Some(Invalidation::Seats(civs)) if !civs.is_empty() => {
                let civs = civs.clone();
                let mut reader = BufReader::new(source.file);
                let mut line = Vec::new();
                while read_row(&mut reader, self.compact, &mut line).map_err(|e| e.to_string())? {
                    let row: GameResult =
                        serde_json::from_slice(&line).map_err(|e| e.to_string())?;
                    if !row.seats.iter().any(|s| civs.contains(&s.civ)) {
                        self.append(&row)?;
                    }
                }
            }
            _ => {
                std::io::copy(&mut source.file, &mut self.file).map_err(|e| e.to_string())?;
            }
        }
        self.sync()?;
        self.header = Some(inherited);
        Ok(())
    }
}
