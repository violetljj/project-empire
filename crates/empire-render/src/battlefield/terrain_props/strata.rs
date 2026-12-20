//! Rock families share their glTF atlas. Derive the finish from the regional
//! bedrock without recolouring that atlas on mines, roads or buildings.
use super::{Place, Prop};
use crate::fog_material::FoggedMaterial;
use bevy::prelude::*;

pub(super) fn cap(biome: &str, crest: f32, fractured: f32) -> f32 {
    match biome {
        // Slender dark buttresses at the cut, broader ledges in the basin.
        "blackwood_pass" => 1.02 + crest.powi(2) * 0.88 + fractured * 0.16,
        "golden_basin_highlands" => 0.94 + (crest * 2.8).floor() * 0.15,
        _ => 1.,
    }
}

#[derive(Component, Clone, Copy, PartialEq, Eq, Hash)]
pub(in crate::battlefield) enum Stone {
    Slate,
    Schist,
    Iron,
    Ochre,
    River,
}

pub(super) fn bedrock(biome: &str, place: &Place) -> Option<Stone> {
    if !matches!(place.prop, Prop::Cliff | Prop::Rock | Prop::Pebbles) {
        return None;
    }
    let at = place.at.xz();
    let exposed = (at.dot(Vec2::new(0.66, -0.73)) + place.at.y * 0.72).sin() > 0.21;
    Some(match biome {
        "blackwood_pass" => {
            if exposed {
                Stone::Schist
            } else {
                Stone::Slate
            }
        }
        "golden_basin_highlands" => {
            if exposed {
                Stone::Iron
            } else {
                Stone::Ochre
            }
        }
        "longwater_demesne" | "twin_river_crossings" | "grass_sea" => Stone::River,
        _ => return None,
    })
}

// The fog plugin replaces StandardMaterial once loaded. Share derived
// handles within the arriving batch and leave the original fog map intact.
type Quarried = MeshMaterial3d<FoggedMaterial>;

pub(in crate::battlefield) fn weather(
    mut rocks: Query<(&Stone, &mut Quarried), Added<Quarried>>,
    mut materials: ResMut<Assets<FoggedMaterial>>,
) {
    let mut family = std::collections::HashMap::new();
    for (&stone, mut slot) in &mut rocks {
        let key = (stone, slot.id());
        if let Some(handle) = family.get(&key) {
            slot.0 = Handle::clone(handle);
            continue;
        }
        let Some(mut surface) = materials.get(slot.id()).cloned() else {
            continue;
        };
        // Linear multipliers. Even the light face should not approach
        // the value of exposed gold, bright cloth or a sunlit roof.
        let stain = match stone {
            Stone::Slate => Vec3::new(0.19, 0.285, 0.37),
            Stone::Schist => Vec3::new(0.32, 0.43, 0.49),
            Stone::Iron => Vec3::new(0.62, 0.32, 0.20),
            Stone::Ochre => Vec3::new(0.85, 0.60, 0.405),
            Stone::River => Vec3::new(0.55, 0.62, 0.61),
        };
        let rgba = surface.base.base_color.to_linear();
        surface.base.base_color = Color::linear_rgba(
            rgba.red * stain.x,
            rgba.green * stain.y,
            rgba.blue * stain.z,
            rgba.alpha,
        );
        surface.base.reflectance = 0.22;
        let handle = materials.add(surface);
        slot.0 = handle.clone();
        family.insert(key, handle);
    }
}
