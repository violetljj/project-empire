//! Equip the visible standard-bearer, not every unit of its type.
//! Keep ordinary dress and the procedural standard until the full kit is ready.
use super::{KindState, Look, UnitLibrary, unit_look, v2_exists};
use bevy::prelude::AssetServer;

fn variant(base: &str) -> Option<&'static str> {
    match base {
        "v2_spearman_west_europe" => Some("v2_standard_bearer_spearman_west_europe"),
        "v2_archer_west_europe" => Some("v2_standard_bearer_archer_west_europe"),
        "v2_knight_west_europe" => Some("v2_standard_bearer_heavy_cavalry_west_europe"),
        _ => None,
    }
}

pub(super) fn ready(
    base: Option<&Look>,
    library: &mut UnitLibrary,
    assets: &AssetServer,
) -> Option<&'static str> {
    let Some(Look::Unit(name, false)) = base else { return None };
    let alt = variant(name)?;
    if !library.0.contains_key(alt) {
        if !v2_exists(&format!("vat/{alt}/vat.json")) || !v2_exists(&format!("models/v2/{alt}.glb")) {
            library.0.insert(alt.to_owned(), KindState::Failed);
            return None;
        }
        unit_look(alt.to_owned(), false, library, assets);
    }
    match library.0.get(alt) {
        Some(KindState::Ready(k)) if k.bake.params.guard_atlas != 0 => Some(alt),
        _ => None,
    }
}

#[test]
fn colours_preserve_the_weapon_and_culture() {
    for (base, role) in [("archer", "archer"), ("spearman", "spearman"), ("knight", "heavy_cavalry")] {
        let kit = variant(&format!("v2_{base}_west_europe")).unwrap();
        assert_eq!(kit, format!("v2_standard_bearer_{role}_west_europe"));
        assert_eq!(variant(kit), None);
        assert_eq!(variant(&format!("v2_{base}_steppe_nomad")), None);
    }
    assert_eq!(variant("v2_royal_longbowman_west_europe"), None);
}
