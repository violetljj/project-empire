use super::{Checkpoint, Flags, Settings, settings};
use std::path::Path;

pub(super) fn open(
    flags: &Flags,
    out: &Path,
) -> Result<(Checkpoint, Settings, Option<Checkpoint>), String> {
    let Some(dir) = flags.get("--extend-from") else {
        let log = Checkpoint::open(
            out,
            flags.contains_key("--compact"),
            flags.contains_key("--resume"),
        )?;
        let config = settings(flags, log.saved_settings())?;
        return Ok((log, config, None));
    };
    if !flags.contains_key("--out") || flags.contains_key("--resume") {
        return Err("--extend-from needs a new --out, not --resume".into());
    }
    // A directory may still have reports even after its journal was moved.
    if std::fs::read_dir(out)
        .map_err(|e| e.to_string())?
        .next()
        .transpose()
        .map_err(|e| e.to_string())?
        .is_some()
    {
        return Err("--extend-from requires an empty --out directory".into());
    }
    let base = Checkpoint::completed(Path::new(dir))?;
    let previous = base.saved_settings().ok_or("missing source settings")?;
    let config = settings(flags, Some(previous))?;
    let mut expected = previous.clone();
    expected.matches = config.matches;
    if config.fixture.is_some() || config.matches <= previous.matches || expected != config {
        return Err(
            "extend only a full schedule with larger --matches and otherwise identical settings"
                .into(),
        );
    }
    if flags.contains_key("--compact") && !base.compact() {
        return Err("extension must preserve the original checkpoint format".into());
    }
    let log = Checkpoint::open(out, base.compact(), false)?;
    Ok((log, config, Some(base)))
}
