use super::{Checkpoint, Flags, Settings, settings};
use std::path::Path;

fn check_reports(out: &Path) -> Result<(), String> {
    for item in std::fs::read_dir(out).map_err(|e| e.to_string())? {
        let file = item.map_err(|e| e.to_string())?;
        let name = file.file_name().to_string_lossy().to_ascii_lowercase();
        let phase = name
            .strip_prefix("phase-")
            .and_then(|s| s.strip_suffix(".json"))
            .is_some_and(|id| !id.is_empty() && id.bytes().all(|b| b.is_ascii_digit()));
        if phase
            || matches!(
                name.as_str(),
                "games.json" | "games.json.gz" | "summary.json" | "timing.json"
            )
        {
            return Err(format!(
                "report already exists at {}; use --resume or a new --out",
                file.path().display()
            ));
        }
    }
    Ok(())
}

pub(super) fn open(
    flags: &Flags,
    out: &Path,
) -> Result<(Checkpoint, Settings, Option<Checkpoint>), String> {
    let reuse = flags.get("--reuse-from");
    if reuse.is_some() && flags.contains_key("--extend-from") {
        return Err("cannot combine --reuse-from and --extend-from".into());
    }
    let Some(dir) = reuse.or_else(|| flags.get("--extend-from")) else {
        let resume = flags.contains_key("--resume");
        if !resume {
            check_reports(out)?;
        }
        let log = Checkpoint::open(out, flags.contains_key("--compact"), resume)?;
        let config = settings(flags, log.saved_settings())?;
        return Ok((log, config, None));
    };
    let mode = if reuse.is_some() {
        "--reuse-from"
    } else {
        "--extend-from"
    };
    if !flags.contains_key("--out") || flags.contains_key("--resume") {
        return Err(format!("{mode} needs a new --out, not --resume"));
    }
    // A directory may still have reports even after its journal was moved.
    if std::fs::read_dir(out)
        .map_err(|e| e.to_string())?
        .next()
        .transpose()
        .map_err(|e| e.to_string())?
        .is_some()
    {
        return Err(format!("{mode} requires an empty --out directory"));
    }
    let base = Checkpoint::completed(Path::new(dir))?;
    let previous = base.saved_settings().ok_or("missing source settings")?;
    let config = settings(flags, Some(previous))?;
    let mut expected = previous.clone();
    if reuse.is_some() {
        expected.trial_pack.clone_from(&config.trial_pack);
        if config.fixture.is_some() || !flags.contains_key("--trial-pack") || config != expected {
            return Err("--reuse-from only changes --trial-pack on a full desktop schedule".into());
        }
    } else {
        expected.matches = config.matches;
        if config.fixture.is_some() || config.matches <= previous.matches || expected != config {
            return Err(
                "extend only a full schedule with larger --matches and otherwise identical settings"
                    .into(),
            );
        }
    }
    if flags.contains_key("--compact") && !base.compact() {
        return Err(format!(
            "{mode} must preserve the original checkpoint format"
        ));
    }
    let log = Checkpoint::open(out, base.compact(), false)?;
    Ok((log, config, Some(base)))
}
