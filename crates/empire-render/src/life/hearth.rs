//! Chimney mouths, in the exported Y-up building frame. Follow the actual house path:
//! e.g. the second western cottage is a quarter turn, not an instance of the first.
use bevy::asset::RenderAssetUsages;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

pub(super) fn home(style: &str, path: &str) -> Option<Vec3> {
    // Some shops have no flue; never borrow the default house's chimney.
    if let Some(extra) = crate::houses::neighbour(style, path) {
        return extra.flue;
    }
    let first = path.ends_with("_tier1.glb");
    let rich = path.ends_with("_tier3.glb");
    let second = path.ends_with("_v2.glb");
    let third = path.ends_with("_v3.glb");
    Some(match style {
        "west_europe" if rich => Vec3::new(0.271, 2.942, -0.392),
        "west_europe" if second => Vec3::new(-0.401, 2.131, 0.475),
        "west_europe" if third => Vec3::new(0.225, 2.201, -0.397),
        "west_europe" if !first => Vec3::new(0.241, 2.049, -0.415),
        "ironforge_guild" if rich => Vec3::new(-0.34, 2.24, -0.31),
        "ironforge_guild" if second => Vec3::new(-0.49, 1.76, -0.31),
        "ironforge_guild" if third => Vec3::new(-0.49, 2.00, -0.31),
        "ironforge_guild" if !first => Vec3::new(-0.34, 1.78, -0.31),
        "steppe_nomad" if second => Vec3::new(0.624, 0.431, 0.648),
        "steppe_nomad" if third => Vec3::new(0.371, 1.148, -0.412),
        "steppe_nomad" if !rich => Vec3::new(-0.695, 0.39, 0.583),
        "east_asia" if first => Vec3::new(-0.704, 1.191, 0.393),
        "east_asia" if !rich && !second && !third => Vec3::new(0.396, 1.672, -0.463),
        "desert_oasis" if first => Vec3::new(0.591, 0.960, 0.384),
        "meso_sun" if first => Vec3::new(0.199, 1.637, -0.043),
        "meso_sun" if !rich && !second && !third => Vec3::new(0.547, 1.682, -0.307),
        "nordic_viking" if first => Vec3::new(0.532, 1.374, -0.247),
        "nordic_viking" if second => Vec3::new(-0.491, 1.395, 0.466),
        "nordic_viking" if third => Vec3::new(-0.389, 1.781, -0.395),
        "nordic_viking" if rich => Vec3::new(0.489, 1.95, -0.286),
        "nordic_viking" => Vec3::new(0.404, 1.664, -0.431),
        _ => return None,
    })
}

pub(super) fn hall(style: &str, path: &str) -> Option<Vec3> {
    let feudal = path.ends_with("_feudal.glb");
    let castle = path.ends_with("_castle.glb");
    Some(match style {
        "west_europe" if !castle => Vec3::new(-1.249, if feudal { 2.88 } else { 2.662 }, -0.948),
        "ironforge_guild" => Vec3::new(-0.98, if castle { 3.64 } else if feudal { 3.15 } else { 2.69 }, -0.74),
        _ => return None,
    })
}

pub(super) fn workshop(role: &str, style: &str) -> Option<Vec3> {
    Some(match (role, style) {
        ("mining_camp", "nordic_viking") => Vec3::new(0.148, 1.874, -0.327),
        ("barracks", "ironforge_guild") => Vec3::new(0.714, 3.334, -0.687),
        ("blacksmith", "ironforge_guild") => Vec3::new(-0.827, 2.79, 0.01),
        ("blacksmith", "east_asia") => Vec3::new(0.74, 1.455, -0.23),
        ("blacksmith", "desert_oasis") => Vec3::new(0.65, 2.19, -0.48),
        ("blacksmith", "steppe_nomad" | "west_europe") => Vec3::new(0.647, 2.08, -0.53),
        ("blacksmith" | "steam_foundry", "byzantine_med") => Vec3::new(0.699, 1., -0.45),
        ("blacksmith" | "steam_foundry", "nordic_viking" | "meso_sun") => Vec3::new(0.84, 0.77, -0.42),
        ("bellows_foundry", "ironforge_guild") => Vec3::new(-0.399, 1.38, -0.29),
        _ => return None,
    })
}

/// A soft, torn edge without a hard particle disc. The same small mask serves every wisp;
/// the shader rolls successive impressions of it in different directions.
pub(super) fn brush() -> Image {
    const N: u32 = 64;
    let mut pixels = Vec::with_capacity((N * N * 4) as usize);
    for y in 0..N {
        for x in 0..N {
            let p = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) * (2.0 / N as f32) - 1.0;
            let fold = (p.x * 8.0 + p.y * 3.4).sin() * (p.y * 6.0 - p.x * 2.0).cos();
            let curl = (p.x * 15.0 - p.y * 7.0).cos() * (p.y * 11.0).sin();
            let r = (p.length() + 0.092 * fold + 0.036 * curl).max(0.);
            let edge = (1. - p.length_squared()).max(0.);
            let density = edge * (1. - r * r).max(0.).powi(2) * (0.86 + 0.14 * fold);
            pixels.extend_from_slice(&[255, 255, 255, (density * 255.) as u8]);
        }
    }
    Image::new(
        Extent3d { width: N, height: N, depth_or_array_layers: 1 },
        TextureDimension::D2,
        pixels,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    )
}

#[test]
fn no_roof_smoke_on_a_cottage_without_a_flue_or_a_rebuilt_hall() {
    assert_eq!(home("west_europe", "house_west_europe_tier1.glb"), None);
    assert_eq!(hall("west_europe", "town_center_west_europe_castle.glb"), None);
    let across = home("west_europe", "house_west_europe_v2.glb").expect("side-on stack");
    assert!(across.z > 0.4 && across.x < -0.39);
    assert!(home("west_europe", "house_west_europe.glb").expect("main stack").z < 0.);
}
