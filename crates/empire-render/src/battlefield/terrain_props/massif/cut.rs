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
}

// Normalised height, width, light absorbed by the cut.
// Uneven retreats between courses; the insets are narrower than the rims.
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
#[derive(Default)]
pub(super) struct Quarry {
    strata: bool,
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

pub(super) fn mineral(kind: Kind, at: Vec2, shade: f32) -> Vec3 {
    // Correlate neighbouring slabs. Beds continue across fractures.
    let u = (0.56 * at.x + 0.23 * at.y).sin() * 0.36 + (0.89 * at.y - 0.28 * at.x).cos() * 0.14 + 0.5;
    let pigment = match kind {
        Kind::Slate => Vec3::new(0.102, 0.204, 0.286).lerp(Vec3::new(0.36, 0.563, 0.696), u),
        Kind::Sandstone => Vec3::new(0.41, 0.142, 0.108).lerp(Vec3::new(0.91, 0.50, 0.34), u),
    };
    pigment * shade
}

impl Corner {
    fn halfway(self, b: Self) -> Self {
        Self {
            at: (self.at + b.at) * 0.5,
            tint: (self.tint + b.tint) * 0.5,
        }
    }

    // Bedding runs continuously through an arch and its abutments. A
    // shallow dip and wandering contact keep it distinct from contour lines.
    fn layer(mut self) -> Self {
        let p = self.at;
        let u = p.y + (p.x * 0.46 + p.z * 0.21).sin() * 0.19 - p.z * 0.038;
        let ledge = (u * 5.83 + 0.76 * (u * 2.5).sin()).sin();
        let clay = (u * 3.31).cos();
        let wear = 0.54 + 0.28 * (p.x * 1.47 - 0.52 * u).sin() + 0.18 * (p.z * 2.16 + 0.68 * u).sin();
        let hard = (ledge * 1.72 + wear * 0.79 - 1.44).clamp(0., 1.);
        self.tint = self.tint.lerp(Vec3::new(1.04, 0.74, 0.49), hard * 0.145)
            * (0.97 + wear * 0.10 * ledge + 0.073 * clay);
        self
    }
}

impl Quarry {
    pub(super) fn ridge(kind: Kind) -> Self {
        Self {
            strata: kind == Kind::Sandstone,
            ..default()
        }
    }

    pub(super) fn face(&mut self, a: Corner, b: Corner, c: Corner, light: f32) {
        if self.strata {
            self.laminate([a, b, c], light, 0);
        } else {
            self.write(a, b, c, light);
        }
    }

    // Linear interpolation alone stretches a stripe into a vertical
    // streak on steep triangles. Refine only the long edges in height;
    // insert coplanar points, never displace or open up the surface.
    fn laminate(&mut self, tri: [Corner; 3], light: f32, depth: u8) {
        let fall = |j: usize| (tri[j].at.y - tri[(j + 1) % 3].at.y).abs();
        let mut i = usize::from(fall(1) > fall(0));
        if fall(2) > fall(i) {
            i = 2;
        }
        if depth < 5 && fall(i) > 0.27 {
            let (a, b, c) = (tri[i], tri[(i + 1) % 3], tri[(i + 2) % 3]);
            let mid = a.halfway(b);
            self.laminate([a, mid, c], light, depth + 1);
            self.laminate([mid, b, c], light, depth + 1);
        } else {
            self.write(tri[0].layer(), tri[1].layer(), tri[2].layer(), light);
        }
    }

    fn write(&mut self, a: Corner, b: Corner, c: Corner, light: f32) {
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
            self.uv.push((uv * 0.38).to_array());
            self.colour.push((vertex.tint * light).extend(1.).to_array());
        }
    }

    pub(super) fn sculpt(&mut self, ridge: &Ridge, rng: &mut Rng, bed: Bed) {
        let coarse = bed.size.x > 1.46;
        let layers = if coarse { BUTTE } else { TOE };
        let sides = if coarse { 12 } else { 8 };
        let dip = -0.064;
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
                let band = if h >= 0.94 {
                    joint.tint.lerp(Vec3::new(1.04, 0.91, 0.68), 0.33)
                } else if (0.60..0.78).contains(&h) {
                    joint.tint * Vec3::new(0.94, 0.84, 0.76)
                } else {
                    joint.tint
                };
                let r = z + 0.13 * (p.x * 0.67).sin() + 0.045 * p.y;
                let iron = 0.74 + 0.15 * h + 0.105 * (r * 8.4).sin() + 0.097 * (r * 3.1).sin();
                ring.push(Corner {
                    at,
                    tint: band * value * iron,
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
            at: Vec3::new(p.x, bed.height + 0.072, p.y),
            tint: Vec3::new(1.11, 0.98, 0.73) * shade,
        };
        for i in 0..sides {
            self.face(summit, previous[(i + 1) % sides], previous[i], 1.);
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
        let mut mesh = Quarry::ridge(kind);
        spine.carve(&ridge, &mut Rng::new(1, 1, 1, 1), &mut mesh);
        assert!(mesh.xyz.iter().any(|p| p[1] > 4.6));
        let mut contacts = 0;
        for &[x, y, z] in &mesh.xyz {
            if !ridge.tile(Vec2::new(x, z)) {
                // Only the toe is free to cross the contour, and it
                // must already be buried at flat walking centres.
                assert!(
                    y < 4. * super::ELEVATION_STEP,
                    "crest outside rock at {x}, {z}: {y}"
                );
                let ground = crate::battlefield::ground_height(&map, x, z);
                if ground <= super::ELEVATION_STEP + 0.01 {
                    assert!(y < ground, "exposed foot at {x}, {z}: {y} >= {ground}");
                }
                contacts += 1;
            }
        }
        // A chord between buried vertices can still bridge the dip in
        // a bend. Check the highest upward-facing triangle over each
        // walking centre, not just the mesh samples either side of it.
        for z in 0..map.height {
            for x in 0..map.width {
                let p = Vec2::new(x as f32 + 0.5, z as f32 + 0.5);
                if !ridge.tile(p)
                    && let Some(y) = super::scrub::ledge(&mesh, p)
                {
                    assert!(y < super::ELEVATION_STEP, "rock above grass at {p}: {y}");
                }
            }
        }
        assert!(contacts > 120);
        assert_eq!(mesh.tangents.len(), mesh.xyz.len());
        assert!(mesh.tangents.iter().all(|v| {
            let tangent = Vec4::from_array(*v);
            tangent.truncate().is_normalized() && tangent.w.abs() == 1.
        }));
    }
}
