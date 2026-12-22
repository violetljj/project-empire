//! The host indexes definitions, but stores their visual fallback in model_ids.
//! Prefer the exact visible (or last-seen) definition only if its assets work.
use super::{KindState, Look, UnitLibrary, placeholder, unit_look, v2_exists};
use bevy::prelude::AssetServer;
use empire_contracts::generated::EntityKind;
use empire_host::{input::frame::Frame, runner::EntityView};

pub(super) fn dedicated<'a>(
    frame: &Frame<'a>,
    entity: &'a EntityView,
    observed: Option<&str>,
    visual: &str,
    style: Option<&str>,
    library: &mut UnitLibrary,
    assets: &AssetServer,
) -> Option<Look> {
    let style = style?;
    let role = observed.unwrap_or_else(|| frame.entity(entity).def_id);
    if role == visual || role.is_empty() {
        return None;
    }
    let building = frame.definition(role).map_or_else(
        || placeholder::definition(visual).is_some_and(|d| d.building),
        |d| d.kind == EntityKind::Building,
    );
    let look = candidate(role, style, building, v2_exists)?;
    match look {
        Look::Unit(name, _) => {
            let requested = unit_look(name.clone(), false, library, assets);
            // A malformed bake, or a missing dependency reported asynchronously.
            (!matches!(library.0.get(&name), Some(KindState::Failed))).then_some(requested)
        }
        _ => Some(look),
    }
}

fn candidate(
    role: &str,
    style: &str,
    building: bool,
    exists: impl Fn(&str) -> bool,
) -> Option<Look> {
    let name = format!("v2_{role}_{style}");
    if !exists(&format!("models/v2/{name}.glb")) {
        return None;
    }
    if building {
        return Some(Look::Scene(role.to_owned()));
    }
    // The unit GLB alone is a bind pose, not a usable scene.
    exists(&format!("vat/{name}/vat.json")).then_some(Look::Unit(name, false))
}

// The address stays put when neighbouring stands are demolished. Shift
// alternate rows so neither the outer treeline nor a diagonal repeats a
// single elevation. The riverside guild keeps one old patina shed in three.
pub(super) fn work_yard(role: &str, style: Option<&str>, x: i32, z: i32) -> Option<String> {
    if !matches!(role, "lumber_camp" | "mining_camp") {
        return None;
    }
    let style = style?;
    let bay = x.div_euclid(2000);
    let row = z.div_euclid(2000);
    if style == "west_europe" && (bay + row * 2).rem_euclid(3) == 1 {
        return None;
    }
    let gable = role == "lumber_camp" && reverse(bay, row);
    if !gable && style != "west_europe" {
        return None; // The primary scene is the default.
    }
    let suffix = if gable { "_v2" } else { "" };
    let path = format!("models/v2/v2_{role}_{style}{suffix}.glb");
    v2_exists(&path).then_some(path)
}

fn reverse(bay: i32, row: i32) -> bool {
    (bay + row + row.div_euclid(3)).rem_euclid(2) != 0
}

/// Prefer a real open hall even if a specific gallery is absent. Never put
/// the solid, compact shop in the gap of a neighbour's modular hall.
pub(super) fn crossing(style: Option<&str>) -> Option<String> {
    [style.unwrap_or("west_europe"), "west_europe", "east_asia"]
        .iter()
        .map(|id| format!("models/v2/v2_market_{id}_through.glb"))
        .find(|path| super::v2_exists(path))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_tree_line_has_both_profiles_along_either_axis_and_diagonal() {
        for z in -2..=3 {
            for (dx, dz) in [(1, 0), (0, 1), (1, 1), (1, -1)] {
                assert!((1..=4).any(|i| reverse(dx * i, z + dz * i) != reverse(0, z)));
            }
        }
    }

    #[test]
    fn styled_buildings_keep_their_role_instead_of_the_shared_scene() {
        for (role, style) in [
            ("ward_workshop", "east_asia"),
            ("ward_drill", "east_asia"),
            ("ward_arsenal", "east_asia"),
            ("oasis_well", "desert_oasis"),
        ] {
            let glb = format!("models/v2/v2_{role}_{style}.glb");
            assert!(matches!(candidate(role, style, true, |p| p == glb),
                Some(Look::Scene(key)) if key == role));
        }
        assert!(candidate("estate_manor", "west_europe", true, |_| false).is_none());
    }

    #[test]
    fn a_specialist_needs_both_the_model_and_motion_or_keeps_the_alias() {
        let official =
            |files: &[&str]| candidate("ward_official", "east_asia", false, |p| files.contains(&p));
        let glb = "models/v2/v2_ward_official_east_asia.glb";
        let vat = "vat/v2_ward_official_east_asia/vat.json";
        assert!(official(&[glb]).is_none());
        assert!(official(&[vat]).is_none());
        assert!(
            matches!(official(&[glb, vat]), Some(Look::Unit(name, false)) if name == "v2_ward_official_east_asia")
        );
    }
}
