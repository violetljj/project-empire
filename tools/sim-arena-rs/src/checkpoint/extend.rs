use super::{Checkpoint, Header, input_digest};
use std::{
    fs,
    io::{Seek, SeekFrom},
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

    /// Only a finished batch has a digest in timing.json. A partial, edited or
    /// pre-upgrade journal must be recovered with its original --resume first.
    pub(crate) fn completed(dir: &Path) -> Result<Self, String> {
        let mut source = Self::open(dir, false, true)?;
        let bytes = fs::read(dir.join("timing.json"))
            .map_err(|e| format!("missing completed batch timing.json: {e}"))?;
        let receipt: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|e| e.to_string())?;
        if receipt["journalDigest"].as_str() != Some(source.journal_digest()?.as_str()) {
            return Err(
                "source journal is incomplete, changed or has no matching completion digest".into(),
            );
        }
        Ok(source)
    }

    /// Increasing the circuit count does not change any preceding fixture.
    /// Change only the header, keep each member byte-for-byte, then validate
    /// every imported row with the normal resume path before playing new jobs.
    pub(super) fn import(&mut self, header: &Header, mut source: Self) -> Result<(), String> {
        let mut inherited = source.header.take().ok_or("missing source header")?;
        inherited.settings = header.settings.clone(); // Only matches changed (checked in session::open).
        if &inherited != header || source.compact != self.compact {
            return Err(
                "cannot extend a different executable, roster, map, registry or format".into(),
            );
        }
        source
            .file
            .seek(SeekFrom::Start(source.header_end))
            .map_err(|e| e.to_string())?;
        self.append(header)?;
        self.header_end = self.position;
        std::io::copy(&mut source.file, &mut self.file).map_err(|e| e.to_string())?;
        self.sync()?;
        self.header = Some(inherited);
        Ok(())
    }
}
