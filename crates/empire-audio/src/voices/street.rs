//! Short environmental one-shots reuse existing dry takes. They belong
//! to ambience, never consume a collapse slot or duck an alert/the score.
use super::Manifest;

pub(super) fn install(manifest: &mut Manifest) {
    manifest.category_caps.entry("street".into()).or_insert(2);
    for (id, dry, volume, cooldown) in [
        ("street.passage", "building.beam", 0.36, 2800),
        ("street.receipt", "building.complete", 0.43, 6400),
        ("street.shut", "building.frame", 0.53, 1500),
        ("street.open", "building.masonry", 0.48, 1500),
    ] {
        let Some(mut take) = manifest.events.get(dry).cloned() else {
            continue;
        };
        take.bus = "ambience".into();
        take.category = "street".into();
        take.volume = volume;
        take.cooldown_ms = cooldown;
        take.max_instances = 1;
        manifest.events.entry(id.into()).or_insert(take);
    }
}

pub(super) fn pitch(id: &str) -> f32 {
    match id {
        "ui.reject" => 0.65,
        "street.passage" => 0.72,
        "street.receipt" => 1.34,
        "street.shut" => 0.73,
        "street.open" => 1.2,
        _ => 1.,
    }
}
