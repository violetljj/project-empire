//! River bends, from public bank geometry. Seek into each reach from a
//! surveyed crossing. Only the waterline can carry mass: ships can pass
//! through every deep tile centre. Short broken wakes hug
//! the shoulders of individual skerries, not the entire shoreline.
use super::{BattlefieldSurface, Rng};
use crate::battlefield::water_surface;
use crate::terrain::{TerrainKit, TerrainMaterial};
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::map::{MapBridge, MapDocument, TerrainType};
mod shape;
use shape::{Carving, Rock};

struct Channel<'a> {
    map: &'a MapDocument,
    twin: bool,
    along: IVec2,
    bank: IVec2,
}

#[derive(Clone, Copy)]
struct Sounding {
    lip: Vec2,
    width: f32,
}

impl Channel<'_> {
    fn surface(&self, at: IVec2) -> Option<TerrainType> {
        if at.min_element() < 0 || at.x >= self.map.width || at.y >= self.map.height {
            return None;
        }
        Some(self.map.terrain[(at.x + at.y * self.map.width) as usize])
    }

    // Follow the channel rather than extending the bridge's heading. Stop
    // when the stream narrows, changes level or runs into a real ford.
    fn sound(&self, from: IVec2, depth: f32) -> Option<Sounding> {
        let water = |p: IVec2| {
            self.surface(p) == Some(TerrainType::DeepWater)
                && water_surface(self.map, p.x as f32, p.y as f32) == Some(depth)
        };
        if !water(from) {
            return None;
        }
        let mut left = from;
        while water(left - self.bank) {
            left -= self.bank;
        }
        let mut right = from;
        while water(right + self.bank) {
            right += self.bank;
        }
        let edge = self.surface(left - self.bank)?;
        if !matches!(
            edge,
            TerrainType::Grass | TerrainType::Meadow | TerrainType::Sand | TerrainType::Rock
        ) || self.surface(right + self.bank) == Some(TerrainType::ShallowWater)
        {
            return None;
        }
        let width = (right - left).dot(self.bank) + 1;
        (width >= 5).then_some(Sounding {
            lip: left.as_vec2() + 0.5 - self.bank.as_vec2() * 0.5,
            width: width as f32,
        })
    }

    fn reach(&self, b: &MapBridge, rng: &mut Rng, art: &mut Carving) -> bool {
        let start = IVec2::new(b.start_tile_x, b.start_tile_y);
        let end = IVec2::new(b.end_tile_x, b.end_tile_y);
        let origin = (start + end) / 2;
        let skip = b.width_tiles / 2 + 3;
        let first = origin + self.along * skip;
        let Some(level) = water_surface(self.map, first.x as f32, first.y as f32) else {
            return false;
        };
        let mut at = first;
        let mut rows = Vec::new();
        let n = if self.twin { 17 } else { 27 };
        for _ in 0..n {
            let Some(row) = self.sound(at, level) else { break };
            let centre = row.lip + self.bank.as_vec2() * (row.width * 0.5);
            at = centre.floor().as_ivec2() + self.along;
            rows.push(row);
        }
        // A quiet lead-in on both ends, including the far crossing.
        if rows.len() < 8 {
            return false;
        }
        rows.truncate(rows.len() - 2);
        let along = self.along.as_vec2();
        let inward = self.bank.as_vec2();
        let count = rows.len() as f32;
        let t0 = rng.range(0.25, 0.66);
        let scale = if self.twin {
            rng.range(0.43, 0.59)
        } else {
            rng.range(0.30, 0.42)
        };
        let lip = |row: Sounding| Vec3::new(row.lip.x, level, row.lip.y);
        let mut i = 0;
        while i < rows.len() {
            // One fracture can span several tiles. Its envelope, including
            // the top bevel, remains in the first 0.49 tile of deep water.
            let mut span = 1;
            while span < 4
                && i + span < rows.len()
                && (rows[i + span].lip - rows[i].lip).dot(inward).abs() < 0.001
            {
                span += 1;
            }
            let length = span as f32;
            let ledge = lip(rows[i]);
            let mut u = 0.;
            while u < length - 0.08 {
                let len = (length - u).min(if self.twin {
                    rng.range(1.05, 2.36)
                } else {
                    rng.range(1.45, 2.88)
                });
                let t = (i as f32 + u + 0.5 * len) / count;
                let swell = (1. - (t - t0).abs() * 3.52).max(0.);
                let echo = (1. - (t - t0 - 0.31).abs() * 6.).max(0.);
                let height = (0.22 + 0.84 * swell + 0.48 * echo) * scale * rng.range(0.68, 1.06);
                let at = |offset: f32, d: f32| {
                    let p = along * (offset - 0.5) + inward * d;
                    ledge + Vec3::new(p.x, 0., p.y)
                };
                // The shoulder with the most exposed stone takes the foam.
                // The other fragments sit lower in its lee, never in a row.
                if len > 0.35 && (swell > 0.18 || echo > 0.30) {
                    let rock = Rock {
                        at: at(u + 0.5 * len, 0.246),
                        along,
                        inward,
                        radii: Vec2::new(len * rng.range(0.36, 0.49), 0.231),
                        height: height.min(len * 0.38),
                        basalt: self.twin,
                    };
                    if swell > 0.52 || rng.float() < 0.49 {
                        art.breakers(&rock, rng);
                    }
                    art.bluff(rock, rng);
                    let shoulder = rng.range(0.18, 0.82);
                    for _ in 0..rng.range(1., 5.) as usize {
                        let offset = (shoulder + rng.range(-0.31, 0.31)).clamp(0.14, 0.86);
                        let d = rng.range(0.24, 0.435);
                        let width = rng.range(0.055, 0.16).min(0.49 - d);
                        art.bluff(
                            Rock {
                                at: at(u + offset * len, d),
                                along,
                                inward,
                                radii: Vec2::new(len * rng.range(0.045, 0.136), width),
                                height: width * rng.range(0.43, 1.28),
                                basalt: self.twin,
                            },
                            rng,
                        );
                    }
                }
                u += len;
            }
            i += span;
        }

        true
    }
}

pub(super) fn spawn(commands: &mut Commands, field: &BattlefieldMap) {
    let map = field.document.as_ref();
    if !map.id.starts_with("skeleton_") {
        return;
    }
    let twin = match map.template_id.as_str() {
        "twin_river_crossings" => true,
        "longwater_demesne" => false,
        _ => return,
    };
    let mut art = Carving::default();
    let mut reaches = 0;
    for b in map.bridges.iter().flatten() {
        let across = b.start_tile_x != b.end_tile_x;
        let (axis, bank) = if across {
            (IVec2::Y, IVec2::X)
        } else {
            (IVec2::X, IVec2::Y)
        };
        for sign in [-1, 1] {
            // Opposite promontories answer one another across the bridge.
            // Favour the river plain over the harbours on the outer bends.
            let outer = if b.start_tile_y + b.end_tile_y < map.height {
                -1
            } else {
                1
            };
            let side = if twin { outer } else { sign };
            let mut rng = Rng::new(
                map.seed as u64,
                b.start_tile_x,
                b.start_tile_y,
                if sign > 0 { 341 } else { 342 },
            );
            for face in [side, -side] {
                let channel = Channel {
                    map,
                    twin,
                    along: axis * sign,
                    bank: bank * face,
                };
                if channel.reach(b, &mut rng, &mut art) {
                    reaches += 1;
                    break;
                }
            }
        }
    }
    if reaches == 0 {
        return;
    }
    info!(target:"empire_client::render::battlefield","battlefield: {reaches} river promontories");
    commands.queue(move |world: &mut World| {
        let kit = world.resource::<TerrainKit>();
        let gravel = world
            .resource::<Assets<TerrainMaterial>>()
            .get(kit.material.id())
            .map(|m| m.extension.gravel_c.clone());
        let stone = StandardMaterial {
            base_color_texture: gravel,
            perceptual_roughness: 0.91,
            reflectance: 0.21,
            ..default()
        };
        let spray = StandardMaterial {
            alpha_mode: AlphaMode::Blend,
            perceptual_roughness: 0.56,
            reflectance: 0.19,
            ..default()
        };
        for (mesh, material, shadow) in [
            (art.rock.finish(), stone, true),
            (art.spray.finish(), spray, false),
        ] {
            let Some(mesh) = mesh else { continue };
            let geo = world.resource_mut::<Assets<Mesh>>().add(mesh);
            let colour = world.resource_mut::<Assets<StandardMaterial>>().add(material);
            let mut entity = world.spawn((BattlefieldSurface, Mesh3d(geo), MeshMaterial3d(colour)));
            if !shadow {
                entity.insert(NotShadowCaster);
            }
        }
    });
}
