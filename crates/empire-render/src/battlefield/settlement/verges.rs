//! Small groups of workaday objects at the quiet edges of plots. Leave the threshold,
//! the route through the yard and the neighbouring plot free. Props have no collision.
use super::{DENSITY, Lot, Paint};
use crate::actors::v2_exists;
use crate::battlefield::{ground_height, is_water};
use crate::wind::Sway;
use bevy::{light::NotShadowCaster, prelude::*, world_serialization::WorldAssetRoot};
use std::collections::BTreeMap;

type Key = (Entity, u32);

#[derive(Default)]
pub(in crate::battlefield) struct Scenery {
    placed: BTreeMap<Key, Entity>,
}

fn rand(id: u32, salt: u32) -> f32 {
    let h = id.wrapping_mul(0x9e37_79b9) ^ salt.wrapping_mul(0xb529_7a4d);
    let h = (h ^ (h >> 16)).wrapping_mul(0x68e3_1da4);
    (h ^ (h >> 15)) as f32 / u32::MAX as f32
}

fn furnishing(role: &str) -> (&'static str, f32) {
    match role {
        "farm" | "mill" | "granary" => ("haystack", 0.52),
        "lumber_camp" | "house" | "siege_workshop" => ("cargo_logs", 0.95),
        "mining_camp" => ("cargo_stone", 0.72),
        "blacksmith" | "castle" => ("barrel", 0.59),
        "town_center" | "market" | "guild_hall" => ("cart", 0.53),
        _ => ("barrel", 0.58),
    }
}

fn free(paint: &Paint, lots: &[Lot], here: Lot, p: Vec2, extent: f32) -> bool {
    let map = paint.map;
    if p.min_element() < extent || p.x + extent >= map.width as f32 || p.y + extent >= map.height as f32 {
        return false;
    }
    let index = p.y as usize * map.width as usize + p.x as usize;
    if is_water(map.terrain[index]) {
        return false;
    }
    let c = (p * DENSITY as f32).as_uvec2();
    let i = ((c.y * DENSITY * map.width as u32 + c.x) * 4) as usize;
    if paint.pixels[i] > 176 || paint.pixels[i + 3] > 24 {
        return false;
    }
    if lots.iter().any(|lot| lot.plot.id != here.plot.id && lot.distance(p) < extent + 0.12) {
        return false;
    }
    (ground_height(map, p.x + extent, p.y) - ground_height(map, p.x - extent, p.y)).abs() < 0.17
        && (ground_height(map, p.x, p.y + extent) - ground_height(map, p.x, p.y - extent)).abs() < 0.17
}

impl Scenery {
    pub(super) fn update(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        paint: &Paint,
        lots: &[Lot],
        winter: bool,
    ) {
        let mut old = std::mem::take(&mut self.placed);
        for &lot in lots.iter().filter(|l| l.connects() && l.complete) {
            let id = lot.plot.id;
            let role = lot.plot.role.as_str();
            let side = if rand(id, 29) < 0.5 { -1.0 } else { 1.0 };
            let across = lot.front.perp() * side;
            let half = lot.plot.half;
            let angle = lot.front.x.atan2(lot.front.y);
            if winter && matches!(role, "town_center" | "market" | "guild_hall" | "house" | "inn") {
                let key = (lot.root, 10);
                let lamp = old.remove(&key).unwrap_or_else(|| {
                    let p = lot.door() + lot.front * 0.31;
                    let y = ground_height(paint.map, p.x, p.y);
                    let civic = lot.plot.civic();
                    commands
                        .spawn((
                            PointLight {
                                color: Color::srgb(1.0, 0.64, 0.28),
                                intensity: if civic { 12500.0 } else { 5600.0 },
                                range: if civic { 4.9 } else { 3.1 },
                                shadow_maps_enabled: false,
                                ..default()
                            },
                            Transform::from_xyz(p.x, y + 1.18, p.y),
                        ))
                        .id()
                });
                self.placed.insert(key, lamp);
            }
            let mut put = |slot, name: &str, p: Vec2, scale: f32, yaw: f32, radius: f32| {
                if !free(paint, lots, lot, p, radius) {
                    return;
                }
                let key = (lot.root, slot);
                let entity = if let Some(entity) = old.remove(&key) {
                    entity
                } else {
                    let path = format!("models/v2/v2_{name}.glb");
                    if !v2_exists(&path) {
                        return;
                    }
                    let y = ground_height(paint.map, p.x, p.y) - 0.014;
                    let frame = Transform::from_xyz(p.x, y, p.y)
                        .with_rotation(Quat::from_rotation_y(yaw))
                        .with_scale(Vec3::splat(scale));
                    if name.starts_with("tall_grass_clump") {
                        let mesh =
                            assets.load(GltfAssetLabel::Primitive { mesh: 0, primitive: 0 }.from_asset(path.clone()));
                        let label = GltfAssetLabel::Material { index: 0, is_scale_inverted: false };
                        let mat: Handle<StandardMaterial> = assets.load(format!("{path}#{label}/std"));
                        commands.spawn((frame, Mesh3d(mesh), MeshMaterial3d(mat), NotShadowCaster, Sway)).id()
                    } else {
                        commands
                            .spawn((frame, WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path)))))
                            .id()
                    }
                };
                self.placed.insert(key, entity);
            };
            // A cart parked obliquely by the hall, sheaves beyond a field, timber behind a home.
            let (name, scale) = furnishing(role);
            let store = lot.centre + across * (half.x + 0.37) + lot.front * (half.y * 0.48);
            put(0, name, store, scale, angle + (rand(id, 77) - 0.5) * 0.67, 0.36);
            if lot.plot.civic() || role == "mill" {
                put(1, "barrel", store - lot.front * 0.74, 0.53, angle + 0.7, 0.2);
                put(2, "barrel", store - lot.front * 1.08 + across * 0.12, 0.44, angle, 0.17);
            }
            if matches!(role, "farm" | "stable" | "mill" | "house") {
                let back = lot.centre - lot.front * (half.y + 0.19);
                put(3, "fence", back + across * (half.x - 0.63), 0.77, angle, 0.31);
                if half.x > 1.2 {
                    put(4, "fence", back + across * (half.x - 1.85), 0.77, angle, 0.31);
                }
            }
            // A loose wedge, not the same border traced around every foundation.
            let corner = lot.centre - across * (half.x + 0.11) + lot.front * (half.y * (rand(id, 30) - 0.63));
            if rand(id, 13) > 0.28 {
                put(5, "shrub", corner - lot.front * 0.26 - across * 0.12, 0.32 + 0.22 * rand(id, 8), angle, 0.23);
            }
            for slot in 6..10 {
                let p = corner + lot.front * (rand(id, slot) * 1.22 - 0.26) - across * (rand(id, slot + 39) * 0.53);
                let grass = ["tall_grass_clump", "tall_grass_clump_v2", "tall_grass_clump_v3"]
                    [(id.wrapping_add(slot) % 3) as usize];
                put(
                    slot,
                    grass,
                    p,
                    0.40 + 0.45 * rand(id, slot + 18),
                    rand(id, slot + 25) * std::f32::consts::TAU,
                    0.13,
                );
            }
        }
        for (_, entity) in old {
            commands.entity(entity).despawn();
        }
    }
}
