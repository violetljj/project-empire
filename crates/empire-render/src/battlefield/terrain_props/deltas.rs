//! River bends, from public bank geometry. Seek into each reach from a
//! surveyed crossing. Only the waterline can carry mass: ships can pass
//! through every deep tile centre. Long overlapping water colours give
//! those thin shelves broad, tapering wakes without closing the channel.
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
            rng.range(1.32, 1.96)
        } else {
            rng.range(0.65, 1.05)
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
                    rng.range(0.56, 1.53)
                } else {
                    rng.range(1.07, 2.05)
                });
                let t = (i as f32 + u + 0.5 * len) / count;
                let swell = (1. - (t - t0).abs() * 3.52).max(0.);
                let echo = (1. - (t - t0 - 0.31).abs() * 6.).max(0.);
                let height = (0.09 + swell + 0.34 * echo) * scale * rng.range(0.71, 1.12);
                let at = |offset: f32, d: f32| {
                    let p = along * (offset - 0.5) + inward * d;
                    ledge + Vec3::new(p.x, 0., p.y)
                };
                if swell > 0.01 || echo > 0.06 {
                    art.bluff(
                        Rock {
                            at: at(u + 0.5 * len, 0.246),
                            along,
                            radii: Vec2::new(len * 0.49, 0.231),
                            height,
                            basalt: self.twin,
                        },
                        rng,
                    );
                }
                // Short windward skerries only at the shoulders. Avoid
                // filling the whole shore with evenly spaced stones.
                if swell > 0.1 || rng.float() < 0.26 {
                    let slot = len / 3.;
                    for j in 0..3 {
                        let p = at(u + (j as f32 + 0.5) * slot, 0.39);
                        art.bluff(
                            Rock {
                                at: p,
                                along,
                                radii: Vec2::new(slot * 0.48, 0.088),
                                height: rng.range(0.06, 0.24) + 0.17 * height,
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
        art.traces(&rows, along, inward, level, self.twin, rng);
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
