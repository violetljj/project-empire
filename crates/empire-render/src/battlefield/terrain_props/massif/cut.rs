//! Cross sections through two rock families. Slate separates into steep,
//! leaning blades; worn sandstone retreats in shelves below a pale cap.
//! Vertex pigment is linear reflectance relative to the region's rock scan.
use super::{Kind, Ridge, Rng};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;
use std::f32::consts::TAU;

pub(super) struct Bed {
    pub origin: Vec2,
    pub dir: Vec2,
    pub size: Vec2,
    pub height: f32,
    pub lean: Vec2,
    pub form: Kind,
    pub bench: bool,
}

// Normalised height, width, light absorbed by the cut.
// Uneven retreats between courses; the insets are narrower than the rims.
const RIM: &[[f32; 3]] = &[
    [0., 1.17, 0.49],
    [0.39, 1.07, 0.68],
    [0.60, 0.90, 0.96],
    [0.68, 0.89, 1.18],
    [0.74, 0.74, 0.64],
    [0.87, 0.69, 0.88],
    [0.92, 0.72, 1.08],
    [0.98, 0.65, 1.12],
    [1.00, 0.52, 1.10],
];
const BUTTE: &[[f32; 3]] = &[
    [0., 1.14, 0.58],
    [0.53, 0.99, 0.68],
    [0.66, 0.80, 0.95],
    [0.77, 0.71, 0.83],
    [0.83, 0.62, 0.69],
    [0.91, 0.61, 0.98],
    [0.96, 0.65, 1.23],
    [1.00, 0.50, 1.10],
];
const TOE: &[[f32; 3]] = &[
    [0., 1.23, 0.51],
    [0.52, 1.03, 0.68],
    [0.78, 0.90, 0.82],
    [0.88, 0.66, 1.04],
    [1., 0.41, 0.87],
];
const KNIFE: &[[f32; 3]] = &[
    [0., 1.18, 0.40],
    [0.50, 1.02, 0.61],
    [0.72, 0.81, 0.88],
    [0.79, 0.79, 0.95],
    [0.85, 0.65, 1.19],
    [0.96, 0.44, 1.04],
    [1., 0.29, 1.18],
];

#[derive(Default)]
pub(super) struct Quarry {
    pub(super) xyz: Vec<[f32; 3]>,
    uv: Vec<[f32; 2]>,
    colour: Vec<[f32; 4]>,
    tangents: Vec<[f32; 4]>,
}

#[derive(Clone, Copy)]
pub(super) struct Corner {
    pub(super) at: Vec3,
    pub(super) tint: Vec3,
}

struct Joint {
    ray: Vec2,
    split: f32,
    grade: f32,
    tint: Vec3,
}

fn mineral(kind: Kind, at: Vec2, shade: f32) -> Vec3 {
    // Correlate neighbouring slabs. Beds continue across fractures.
    let u = (0.56 * at.x + 0.23 * at.y).sin() * 0.36 + (0.89 * at.y - 0.28 * at.x).cos() * 0.14 + 0.5;
    let pigment = match kind {
        Kind::Slate => Vec3::new(0.102, 0.204, 0.286).lerp(Vec3::new(0.36, 0.563, 0.696), u),
        Kind::Sandstone => Vec3::new(0.58, 0.158, 0.074).lerp(Vec3::new(1.10, 0.57, 0.32), u),
    };
    pigment * shade
}

impl Quarry {
    pub(super) fn face(&mut self, a: Corner, b: Corner, c: Corner, light: f32) {
        let normal = (b.at - a.at).cross(c.at - a.at);
        let plane = normal.abs();
        if plane.max_element() < 0.00001 {
            return;
        }
        // Project each cut on its dominant plane. Surface gradients of
        // the other two axes give a stable tangent even on a sheer cliff.
        let (u, v) = if plane.y > plane.x.max(plane.z) {
            (Vec3::X, Vec3::NEG_Z)
        } else if plane.z > plane.x {
            (Vec3::X, Vec3::Y)
        } else {
            (Vec3::Z, Vec3::Y)
        };
        let sign = normal.dot(u.cross(v)).signum();
        let tangent = v.cross(normal).normalize() * sign;
        self.tangents.extend([tangent.extend(sign).to_array(); 3]);
        for vertex in [a, b, c] {
            let p = vertex.at;
            let uv = Vec2::new(p.dot(u), p.dot(v));
            self.xyz.push(p.to_array());
            self.uv.push((uv * 0.49).to_array());
            self.colour.push((vertex.tint * light).extend(1.).to_array());
        }
    }

    pub(super) fn sculpt(&mut self, ridge: &Ridge, rng: &mut Rng, bed: Bed) {
        let coarse = bed.size.x > 1.46;
        let knife = bed.form == Kind::Slate;
        let layers = match (knife, bed.bench, coarse) {
            (true, _, _) => KNIFE,
            (_, _, false) => TOE,
            (_, true, _) if ridge.kind == Kind::Slate => TOE,
            (_, true, _) => RIM,
            _ => BUTTE,
        };
        let sides = if bed.bench {
            17
        } else if coarse {
            12
        } else {
            8
        };
        let dip = if knife {
            -0.47
        } else if ridge.kind == Kind::Slate {
            -0.29
        } else {
            -0.064
        };
        let rake = rng.range(-0.19, 0.19);
        let shade = rng.range(0.82, 1.04);
        let axis = bed.dir;
        let phase = rng.range(0., TAU);
        let joints: Vec<Joint> = (0..sides)
            .map(|i| {
                let angle = (i as f32 + rng.range(-0.27, 0.27)) * TAU / sides as f32 + phase;
                let planar = Vec2::from_angle(angle) * bed.size;
                let ray = (axis * planar.x + axis.perp() * planar.y) * rng.range(0.77, 1.16);
                let ray = ridge.limit(bed.origin, ray);
                let slot = rng.float() < 0.2;
                let split = if slot { rng.range(0.66, 0.88) } else { 1. };
                let grade =
                    (planar.x * dip + planar.y * rake * 0.41).clamp(-0.83, 0.58) + rng.range(-0.11, 0.09);
                let tint = mineral(
                    ridge.kind,
                    bed.origin + ray,
                    shade * split * rng.range(0.88, 1.08),
                );
                Joint {
                    ray,
                    grade,
                    split,
                    tint,
                }
            })
            .collect();
        let mut previous = Vec::with_capacity(sides);
        let mut ring = Vec::with_capacity(sides);
        for &[h, scale, value] in layers {
            let shoulder = h * (2. - h);
            let radius = if h == 0. {
                scale
            } else {
                scale * rng.range(0.98, 1.03)
            };
            for joint in &joints {
                let shift = bed.lean * h.powi(2);
                let run = joint.ray * radius * joint.split * rng.range(0.95, 1.04) + shift;
                let p = bed.origin + ridge.limit(bed.origin, run);
                let z = bed.height * h + joint.grade * shoulder + rng.range(-0.028, 0.028);
                let at = Vec3::new(p.x, z, p.y);
                let band = if ridge.kind == Kind::Slate {
                    if h > 0.94 {
                        joint.tint.lerp(Vec3::new(0.90, 0.97, 1.07), 0.25)
                    } else {
                        joint.tint
                    }
                } else if h >= 0.94 {
                    joint.tint.lerp(Vec3::new(1.24, 1.03, 0.72), 0.37)
                } else if (0.60..0.78).contains(&h) {
                    joint.tint * Vec3::new(1., 0.73, 0.66)
                } else {
                    joint.tint
                };
                ring.push(Corner {
                    at,
                    tint: band
                        * value
                        * if ridge.kind == Kind::Slate {
                            0.48 + 0.52 * h
                        } else {
                            let r = z + 0.13 * (p.x * 0.67).sin() + 0.045 * p.y;
                            0.78 + 0.19 * h + 0.066 * (r * 8.4).sin() + 0.09 * (r * 3.1).sin()
                        },
                });
            }
            if !previous.is_empty() {
                for i in 0..sides {
                    let j = (i + 1) % sides;
                    let facet = 0.91 + 0.10 * joints[i].split;
                    self.face(previous[i], ring[i], ring[j], facet);
                    self.face(previous[i], ring[j], previous[j], facet * 0.974);
                }
            }
            std::mem::swap(&mut previous, &mut ring);
            ring.clear();
        }

        let p = bed.origin + ridge.limit(bed.origin, bed.lean);
        let summit = Corner {
            at: Vec3::new(p.x, bed.height + if knife { 0.31 } else { 0.072 }, p.y),
            tint: if ridge.kind == Kind::Slate {
                Vec3::new(0.83, 0.91, 1.05) * shade
            } else {
                Vec3::new(1.27, 1.05, 0.71) * shade
            },
        };
        for i in 0..sides {
            self.face(summit, previous[(i + 1) % sides], previous[i], 1.);
        }
    }

    // The terrain connects tile centres with a half-tile slope on either
    // side of the fault. Dress that exposed slope, not the flat approach.
    // The outermost course drops beneath the ground before the low
    // tile centre. Keep all high crests on blocking rock.
    pub(super) fn talus(&mut self, ridge: &Ridge, high: usize, low: usize, rng: &mut Rng) {
        let map = ridge.map;
        let w = map.width as usize;
        let centre = |i: usize| Vec2::new((i % w) as f32, (i / w) as f32) + 0.5;
        let axis = centre(low) - centre(high);
        let edge = centre(high) + axis * 0.5;
        // At a stair in a diagonal ridge each exposed half-cell is a
        // section of the same fault. Turn the bedding along the fault
        // instead of protruding two square teeth at every corner.
        let flank = axis.perp();
        let falls =
            |d: Vec2| i32::from(!ridge.tile(centre(high) + d)) + i32::from(!ridge.tile(centre(low) + d));
        let tilt = (falls(flank) - falls(-flank)) as f32 * 0.5;
        let dir = (axis + flank * tilt).normalize();
        let side = dir.perp();
        let stride = axis.dot(dir);
        let foot = map.elevation[low] as f32 * super::ELEVATION_STEP;
        let rise = (ridge.level - map.elevation[low]) as f32 * super::ELEVATION_STEP;
        let slate = ridge.kind == Kind::Slate;
        let strata = if slate { 6 } else { 4 };
        let mut last: Option<[Corner; 6]> = None;
        let sweep = (edge.dot(Vec2::new(0.87, 1.19))).cos();
        for i in 0..=strata {
            let t = i as f32 / strata as f32;
            let chip = rng.range(0.0, 1.);
            let lift = 0.27 * chip + 0.077 * sweep;
            let cast = if slate {
                rng.range(-0.04, 0.09)
            } else {
                rng.range(-0.04, 0.04)
            };
            // Flare only the lower courses around a convex turn. A chain
            // of equal-width faces leaves a sawtooth hole at every stair.
            let sign = t * 2. - 1.;
            let bend = sign * sign.abs();
            let col = edge + side * (0.57 * stride * sign);
            let rock = mineral(ridge.kind, col, 0.65 + 0.36 * chip);
            let cut = |reach: f32, h: f32, shade: f32| {
                let overlap = (0.17 + 0.78 * reach).clamp(0., 0.42);
                let wear = 0.84 + 0.13 * sweep + 0.08 * chip;
                let width = overlap * (1. - 0.82 * tilt.abs());
                let p = col + dir * (reach * stride * wear) + side * (cast * h + width * bend);
                Corner {
                    at: Vec3::new(p.x, foot + rise * h, p.y),
                    tint: rock * shade,
                }
            };
            let next = [
                cut(0.49, -0.06, 0.34),
                cut(0.45, 0.11 + lift * 0.54, 0.50),
                cut(0.32 + chip * 0.11, 0.30 + lift * 0.83, 0.82),
                cut(0.11 + chip * 0.23, 0.5 + lift, if slate { 0.69 } else { 0.54 }),
                cut(0.08 * chip, 0.77 + lift, 1.02),
                cut(-0.36, 0.81 + lift, 0.86),
            ];
            if let Some(prev) = last {
                for j in 0..5 {
                    self.face(prev[j], prev[j + 1], next[j + 1], 0.97);
                    self.face(prev[j], next[j + 1], next[j], 1.);
                }
            }
            last = Some(next);
        }

        // Flakes broken off the fault gather in uneven fans. They follow
        // the low end of the actual slope, never forming a second wall.
        if sweep < -0.71 {
            return;
        }
        let radius = rng.range(0.19, 0.47);
        let centre = edge + side * rng.range(-0.25, 0.25);
        let tint = mineral(ridge.kind, edge, rng.range(0.74, 1.24));
        for i in 0..5 {
            let scale = if i == 0 {
                radius
            } else {
                radius * rng.range(0.24, 0.68)
            };
            let origin = centre + dir * (0.46 * stride - scale * 0.26) + side * rng.range(-0.59, 0.59);
            let h = foot + scale * rise.min(2.6) * 0.65;
            let top = Corner {
                at: Vec3::new(origin.x, h, origin.y),
                tint: tint * 1.11,
            };
            let mut ring = [top; 7];
            for (index, point) in ring.iter_mut().enumerate() {
                let (s, c) = (TAU * (index as f32 + rng.range(-0.23, 0.23)) / 7.).sin_cos();
                let p = origin + (side * (1.54 * s) + dir * (0.92 * c)) * scale;
                let level = foot + rng.range(-0.057, 0.044);
                *point = Corner {
                    at: Vec3::new(p.x, level, p.y),
                    tint: tint * rng.range(0.32, 0.72),
                };
            }
            for j in 0..7 {
                self.face(top, ring[(j + 1) % 7], ring[j], 0.93);
            }
        }
    }

    pub(super) fn finish(self) -> Option<Mesh> {
        if self.xyz.is_empty() {
            return None;
        }
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.xyz)
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, self.tangents)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colour)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uv);
        mesh.compute_flat_normals();
        Some(mesh)
    }
}

#[test]
fn crests_stay_on_rock_and_their_cliff_texture_has_a_tangent() {
    use super::Spine;
    use empire_contracts::map::{MapDocument, TerrainType};

    let mut map = MapDocument {
        format_version: 1,
        id: "skeleton_test".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 1000,
        width: 22,
        height: 12,
        elevation: vec![1; 264],
        terrain: vec![TerrainType::Grass; 264],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    let mut cells = Vec::new();
    for x in 2..19 {
        for z in 3..8 {
            let i = (z + x / 7) * 22 + x;
            map.terrain[i] = TerrainType::Rock;
            map.elevation[i] = 4;
            cells.push(i);
        }
    }
    let spine = Spine::new(&cells, 22);
    for kind in [Kind::Slate, Kind::Sandstone] {
        let ridge = Ridge {
            map: &map,
            level: 4,
            kind,
        };
        let mut mesh = Quarry::default();
        spine.carve(&ridge, &mut Rng::new(1, 1, 1, 1), &mut mesh);
        assert!(mesh.xyz.iter().any(|p| p[1] > 4.6));
        assert!(mesh.xyz.iter().all(|p| ridge.tile(Vec2::new(p[0], p[2]))));
        assert_eq!(mesh.tangents.len(), mesh.xyz.len());
        assert!(mesh.tangents.iter().all(|v| {
            let tangent = Vec4::from_array(*v);
            tangent.truncate().is_normalized() && tangent.w.abs() == 1.
        }));
    }
}
