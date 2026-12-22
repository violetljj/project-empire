//! Bridges over the rivers (audit §五 P0-1): the map's crossings, built from the bridge props in bays
//! laid end to end at bank height, and the deck height that units on a crossing walk at. Ported in
//! simplified form from the browser client's `map-scenery.ts`.
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use empire_client_core::BattlefieldMap;
use empire_contracts::map::{MapBridge, MapBridgeStyle, MapDocument};

use super::{BattlefieldSurface, ground_height};

mod planks;
mod vault;

/// Model path and its measured bounds: length along x, width across, height.
fn model(style: &MapBridgeStyle) -> (&'static str, Vec3) {
    match style {
        MapBridgeStyle::Stone => ("models/props/prop_stone_arch_bridge.glb", Vec3::new(2.66, 0.54, 0.98)),
        MapBridgeStyle::Wood => ("models/props/prop_bridge_wood.glb", Vec3::new(1.98, 0.42, 0.78)),
        MapBridgeStyle::EastAsia => ("models/props/prop_bamboo_bridge.glb", Vec3::new(2.86, 0.60, 1.04)),
    }
}

struct Span {
    across_x: bool,
    /// Tile bounds, inclusive (`bridgeTileBounds` in the contracts).
    min: IVec2,
    max: IVec2,
}

fn span(b: &MapBridge) -> Span {
    let across_x = b.start_tile_y == b.end_tile_y;
    let left = (b.width_tiles - 1) / 2;
    let right = b.width_tiles - 1 - left;
    let (lx, rx, ly, ry) = if across_x { (0, 0, left, right) } else { (left, right, 0, 0) };
    Span {
        across_x,
        min: IVec2::new(b.start_tile_x.min(b.end_tile_x) - lx, b.start_tile_y.min(b.end_tile_y) - ly),
        max: IVec2::new(b.start_tile_x.max(b.end_tile_x) + rx, b.start_tile_y.max(b.end_tile_y) + ry),
    }
}

/// First row of tiles off either end. The far shoulder of an even-width
/// bridge is offset by one, so use the same inclusive bounds as its deck.
pub(super) fn mouths(b: &MapBridge) -> impl Iterator<Item = (IVec2, IVec2)> {
    let s = span(b);
    let along = if s.across_x { IVec2::X } else { IVec2::Y };
    let across = IVec2::ONE - along;
    (0..b.width_tiles).flat_map(move |i| [
        (s.min - along + across * i, -along),
        (s.max + along - across * i, along),
    ])
}

/// The deck: level with the higher bank plus the bridge's own rise.
fn deck(map: &MapDocument, b: &MapBridge, s: &Span) -> f32 {
    let cross = if s.across_x { (s.min.y + s.max.y + 1) as f32 / 2.0 } else { (s.min.x + s.max.x + 1) as f32 / 2.0 };
    let (near, far) = if s.across_x { (s.min.x as f32 - 0.5, s.max.x as f32 + 1.5) } else { (s.min.y as f32 - 0.5, s.max.y as f32 + 1.5) };
    let bank = |along: f32| if s.across_x { ground_height(map, along, cross) } else { ground_height(map, cross, along) };
    bank(near).max(bank(far)) + b.deck_height_offset as f32
}

/// Actors, standards, order marks and wakes share this surface, including the two ramps.
pub fn deck_height(map: &MapDocument, x: f32, z: f32) -> Option<f32> {
    map.bridges.iter().flatten().find_map(|b| {
        let s = span(b);
        let inside = x >= s.min.x as f32 && x < (s.max.x + 1) as f32 && z >= s.min.y as f32 && z < (s.max.y + 1) as f32;
        inside.then(|| {
            if let Some(walk) = planks::Planks::fit(map, b, &s) {
                return walk.height(x, z);
            }
            vault::Vault::fit(map, b, &s).map_or_else(|| deck(map, b, &s), |v| v.height(x, z))
        })
    })
}

pub(super) fn spawn(commands: &mut Commands, field: &BattlefieldMap, assets: &AssetServer) {
    let map = &field.document;
    for b in map.bridges.iter().flatten() {
        let s = span(b);
        let (path, size) = model(&b.style);
        let scene = assets.load(GltfAssetLabel::Scene(0).from_asset(path));
        if let Some(walk) = planks::Planks::fit(map, b, &s) {
            walk.spawn(commands, WorldAssetRoot(scene));
            continue;
        }
        if let Some(vault) = vault::Vault::fit(map, b, &s) {
            vault.spawn(commands, WorldAssetRoot(scene));
            continue;
        }
        let width = b.width_tiles as f32 / size.z;
        let (first, last) = if s.across_x { (s.min.x as f32, (s.max.x + 1) as f32) } else { (s.min.y as f32, (s.max.y + 1) as f32) };
        // Reach a little onto each bank so the bays sit on land at both ends.
        let (first, last) = (first - 0.35, last + 0.35);
        let bays = ((last - first) / (size.x * width)).round().max(1.0);
        let bay = (last - first) / bays;
        let cross = if s.across_x { (s.min.y + s.max.y + 1) as f32 / 2.0 } else { (s.min.x + s.max.x + 1) as f32 / 2.0 };
        // The walkway sits a little below the model's top (rails and parapets rise above it).
        let y = deck(map, b, &s) - 0.8 * size.y * width;
        let yaw = if s.across_x { 0.0 } else { std::f32::consts::FRAC_PI_2 };
        for i in 0..bays as usize {
            let along = first + (i as f32 + 0.5) * bay;
            let at = if s.across_x { Vec3::new(along, y, cross) } else { Vec3::new(cross, y, along) };
            let transform = Transform::from_translation(at)
                .with_rotation(Quat::from_rotation_y(yaw))
                .with_scale(Vec3::new(bay / size.x, width, width));
            commands.spawn((BattlefieldSurface, WorldAssetRoot(scene.clone()), transform));
        }
    }
}
