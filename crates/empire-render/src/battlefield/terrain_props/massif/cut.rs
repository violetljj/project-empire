//! Cross sections through two rock families. Slate separates into steep,
//! leaning blades; worn sandstone retreats in shelves below a pale cap.
//! Vertex pigment is linear reflectance relative to the region's rock scan.
use super::super::polish;
use super::{Kind, Ridge, Rng};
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
    [0.46, 1.02, 0.78],
    [0.61, 0.86, 1.04],
    [0.69, 0.72, 0.79],
    [0.77, 0.74, 0.96],
    [0.88, 0.61, 0.86],
    [0.95, 0.602, 1.013],
    [1.00, 0.47, 1.05],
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
    pub(super) xyz: Vec<[f32; 3]>,
    colour: Vec<[f32; 4]>,
    tangents: Vec<[f32; 4]>,
    planes: Vec<polish::Plane>,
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
    let u =
        (0.56 * at.x + 0.23 * at.y).sin() * 0.36 + (0.89 * at.y - 0.28 * at.x).cos() * 0.14 + 0.5;
    let pigment = match kind {
        Kind::Slate => Vec3::new(0.102, 0.204, 0.286).lerp(Vec3::new(0.36, 0.563, 0.696), u),
        Kind::Sandstone => Vec3::new(0.41, 0.142, 0.108).lerp(Vec3::new(0.91, 0.50, 0.34), u),
    };
    pigment * shade
}

impl Quarry {
    pub(super) fn face(&mut self, a: Corner, b: Corner, c: Corner, light: f32) {
        let normal = (b.at - a.at).cross(c.at - a.at);
        self.project([a, b, c], normal, normal, light);
    }

    // The diagonal is a tessellation decision, not a fault in the rock.
    // Keep the same UV plane across it except where the rock folds back.
    pub(super) fn panel(&mut self, ring: [Corner; 4], light: f32) {
        self.dressed(ring, light, |v, _| v);
    }

    pub(super) fn dressed(
        &mut self,
        ring: [Corner; 4],
        light: f32,
        coat: impl Fn(Corner, f32) -> Corner,
    ) {
        let [a, b, c, d] = ring;
        let u = (b.at - a.at).cross(c.at - a.at);
        let v = (c.at - a.at).cross(d.at - a.at);
        let p = u.normalize_or_zero();
        let q = v.normalize_or_zero();
        if p.dot(q) > 0.83 {
            let direction = p + q;
            let up = direction.normalize().y;
            let [a, b, c, d] = ring.map(|point| coat(point, up));
            self.project([a, b, c], u, direction, light);
            self.project([a, c, d], v, direction, light);
        } else {
            self.project([a, b, c].map(|point| coat(point, p.y)), u, p, light);
            self.project([a, c, d].map(|point| coat(point, q.y)), v, q, light);
        }
    }

    fn project(&mut self, points: [Corner; 3], normal: Vec3, chart: Vec3, light: f32) {
        if normal.abs().max_element() < 0.00001 {
            return;
        }
        let plane = polish::Plane::new(normal, chart);
        self.tangents.extend([plane.tangent(); 3]);
        self.planes.push(plane);
        for vertex in points {
            self.xyz.push(vertex.at.to_array());
            self.colour
                .push((vertex.tint * light).extend(1.).to_array());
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
                let grade = (planar.x * dip + planar.y * rake * 0.41).clamp(-0.83, 0.58)
                    + rng.range(-0.11, 0.09);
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
                let band = if h >= 0.88 {
                    // Bleach the most exposed ribs, not a white lid at a
                    // fixed height around every sandstone pillar.
                    let crown = ((h - 0.87) * 1.94 + joint.grade * 0.38).clamp(0.03, 0.34);
                    joint.tint.lerp(Vec3::new(1.04, 0.91, 0.68), crown)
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
                    self.panel([previous[i], ring[i], ring[j], previous[j]], facet);
                }
            }
            std::mem::swap(&mut previous, &mut ring);
            ring.clear();
        }

        let p = bed.origin + ridge.limit(bed.origin, bed.lean);
        let summit = Corner {
            at: Vec3::new(p.x, bed.height + 0.072, p.y),
            tint: mineral(ridge.kind, p, shade).lerp(Vec3::new(1.06, 0.81, 0.58) * shade, 0.43),
        };
        for i in 0..sides {
            self.face(summit, previous[(i + 1) % sides], previous[i], 1.);
        }
    }

    // The sculpted ridge can stand several metres above the gameplay
    // plane. Cut seats for masonry and timber *before* dropping brush onto
    // the outcrop. Keep all XZ coordinates, fault order and buried edges.
    pub(super) fn recess(&mut self, site: &Transform, kind: Kind) {
        let forward = (site.rotation * Vec3::Z).xz();
        let (centre, half, runout) = match kind {
            // Lightly expose the plinth and the main buttress root.
            // Leave the high slate horns behind the broken springers.
            Kind::Slate => (0.58, Vec2::new(0.78, 0.50) * site.scale.x, 0.72),
            Kind::Sandstone => (0.26, Vec2::new(1.31, 0.83), 0.59),
        };
        for (i, face) in self.xyz.as_chunks_mut::<3>().0.iter_mut().enumerate() {
            let mut altered = false;
            for v in &mut *face {
                let d = Vec3::from(*v) - site.translation;
                if d.y <= 0. || d.x.abs() > 3.31 || d.z.abs() > 3.05 {
                    continue;
                }
                let front = d.xz().dot(forward);
                let side = d.xz().perp_dot(forward);
                // Rounded, asymmetrical tool cut. Leave a buttress behind
                // the lifting drum, dip in front of the ladder and tub.
                let edge = (Vec2::new(side, front - centre).abs() - half).max(Vec2::ZERO);
                let t = edge.length() * runout;
                if t >= 1. {
                    continue;
                }
                let blend = t * t * (3. - 2. * t);
                let grade = match kind {
                    Kind::Slate => {
                        (0.917 + front * 0.98 + (side * 4.4).sin() * 0.129).clamp(0.16, 2.4)
                    }
                    Kind::Sandstone => {
                        (1.17 + front * 0.65 + 0.136 * (side * 4.7).sin()).clamp(0.46, 2.2)
                    }
                };
                let shelf = d.y / (1. + grade * d.y);
                v[1] = site.translation.y + shelf.lerp(d.y, blend);
                altered = true;
            }
            if altered {
                let [a, b, c] = face.map(Vec3::from);
                let n = (b - a).cross(c - a);
                if n.abs().max_element() > 0.00001 {
                    let plane = polish::Plane::new(n, n);
                    self.tangents[i * 3..i * 3 + 3].fill(plane.tangent());
                    self.planes[i] = plane;
                }
            }
        }
    }

    pub(super) fn finish(self) -> Option<Mesh> {
        (!self.xyz.is_empty()).then(|| {
            polish::index(
                &self.xyz,
                &self.colour,
                &self.planes,
                polish::Grain::Mountain(&self.tangents),
            )
        })
    }
}

#[test]
fn high_cuts_keep_one_face_and_a_consistent_tangent_frame() {
    let mut mesh = Quarry::default();
    let positions = [Vec3::ZERO, 4. * Vec3::Y, 2. * Vec3::X];
    let [a, b, c] = positions.map(|at| Corner {
        at,
        tint: Vec3::ONE,
    });
    mesh.face(a, b, c, 0.75);
    assert_eq!(mesh.xyz, positions.map(|p| p.to_array()));
    assert_eq!(mesh.tangents.len(), 3);
    assert!(mesh.tangents.iter().all(|t| *t == mesh.tangents[0]));
    assert_eq!(mesh.colour, [[0.75, 0.75, 0.75, 1.]; 3]);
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
