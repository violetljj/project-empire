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

impl Span {
    fn contains(&self, at: Vec2) -> bool {
        at.cmpge(self.min.as_vec2()).all() && at.cmplt((self.max + IVec2::ONE).as_vec2()).all()
    }

    // The walkable tiles include the stone coping. Reserve a strip for
    // the rail and the outer shoulder, never shorten the road at its ends.
    fn lane(&self, mut to: Vec2, radius: f32) -> Vec2 {
        let i = usize::from(self.across_x);
        let first = self.min[i] as f32;
        let end = (self.max[i] + 1) as f32;
        let width = end - first;
        let margin = (0.072 * width + radius.max(0.23)).min(0.5 * width);
        to[i] = to[i].clamp(first + margin, end - margin);
        to
    }
}

/// Use the unshifted contact to identify the span: a recoil that would
/// go through the parapet must not switch to the river bed mid-step.
pub(crate) fn deck_lane(map: &MapDocument, at: Vec2, to: Vec2, radius: f32) -> Vec2 {
    map.bridges.iter().flatten().map(span).find(|s| s.contains(at))
        .map_or(to, |s| s.lane(to, radius))
}

// Do this on the *root* after ordinary interpolation, not just on the
// VAT pieces that have a waist and a death clip on the damage frame.
// The outstretched hand and spear need room even on a late mesh swap.
pub(crate) fn deck_fall(map: &MapDocument, at: Vec3, ticks: f32) -> Vec3 {
    let Some(s) = map.bridges.iter().flatten().map(span).find(|s| s.contains(at.xz())) else {
        return at;
    };
    s.fall(at, ticks / empire_contracts::generated::SIM_TPS as f32)
}

impl Span {
    fn fall(&self, at: Vec3, age: f32) -> Vec3 {
        // Step away from the coping as the supporting knee folds, before
        // the shoulders hit. Sampling by age keeps a paused fall still.
        let t = ((age - 0.045) / 0.39).clamp(0., 1.);
        let p = at.xz().lerp(self.lane(at.xz(), 1.13), t * t * (3. - 2. * t));
        Vec3::new(p.x, at.y, p.y)
    }
}

#[test]
fn a_falling_shield_arm_clears_the_outer_face_before_touchdown() {
    let span = Span { across_x: false, min: IVec2::new(47, 28), max: IVec2::new(49, 39) };
    let at = Vec3::new(49.50, 1.3, 34.5);
    assert_eq!(span.fall(at, 0.), at);
    let rest = span.fall(at, 0.45);
    assert!(rest.x + 1.1 < 49.78 && rest.x > 48.5);
    assert_eq!(rest.yz(), at.yz());
    assert_eq!(rest, span.fall(at, 2.));
    assert!(span.fall(at, 0.2).x > rest.x && span.fall(at, 0.2).x < at.x);
}

#[test]
fn riders_and_recoil_keep_the_road_axis_and_stay_inside_both_rails() {
    for across_x in [true, false] {
        let i = usize::from(across_x);
        let mut s = Span { across_x, min: IVec2::splat(10), max: IVec2::splat(20) };
        for width in 1..=4 {
            s.max[i] = 9 + width;
            let mut at = Vec2::splat(10.31);
            for (outer, side) in [(10., -1.), (10. + width as f32, 1.)] {
                at[i] = outer - 0.01 * side;
                assert!(s.contains(at));
                let mut to = at;
                to[i] += 0.225 * side;
                to[1-i] -= 0.13;
                let p = s.lane(to, 0.38);
                assert_eq!(p[1-i], to[1-i]);
                assert!(s.contains(p) && (p[i] - outer).abs() >= 0.45);
                assert_eq!(s.lane(p, 0.38), p);
            }
        }
    }
}

/// Actors, standards, order marks and wakes share this surface, including the two ramps.
pub fn deck_height(map: &MapDocument, x: f32, z: f32) -> Option<f32> {
    map.bridges.iter().flatten().find_map(|b| {
        let s = span(b);
        s.contains(Vec2::new(x, z)).then(|| {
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
