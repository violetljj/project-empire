//! The dark, riven side of a rapid and the longer, sun-bleached tiers
//! on the slow river. Cap and base share the actual shoreline envelope.
use super::super::polish;
use super::Rng;
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

#[derive(Default)]
pub(super) struct Carving {
    pub rock: Sheet<true>,
    pub spray: Sheet<false>,
}

#[derive(Default)]
pub(super) struct Sheet<const STONE: bool> {
    points: Vec<[f32; 3]>,
    tints: Vec<[f32; 4]>,
    planes: Vec<polish::Plane>,
}

#[derive(Clone, Copy, Default)]
struct Vertex {
    p: Vec3,
    c: Vec4,
}

impl<const STONE: bool> Sheet<STONE> {
    fn face(&mut self, a: Vertex, b: Vertex, c: Vertex) {
        let n = (b.p - a.p).cross(c.p - a.p);
        if n.length_squared() < 1e-12 {
            return;
        }
        if STONE {
            self.planes.push(polish::Plane::new(n, n));
        }
        for v in [a, b, c] {
            self.points.push(v.p.to_array());
            self.tints.push(v.c.to_array());
        }
    }

    pub(super) fn finish(self) -> Option<Mesh> {
        if self.points.is_empty() {
            return None;
        }
        if STONE {
            return Some(polish::index(
                &self.points,
                &self.tints,
                &self.planes,
                polish::Grain::River,
            ));
        }
        // Foam is horizontal. Keep its tapered vertex alpha intact;
        // neighbouring eddies must never share opacity with one another.
        let uv: Vec<_> = self
            .points
            .iter()
            .map(|&[x, _, z]| [x * 0.76, z * 0.76])
            .collect();
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.tints)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv);
        mesh.compute_flat_normals();
        Some(mesh)
    }
}

pub(super) struct Rock {
    pub at: Vec3,
    pub along: Vec2,
    pub inward: Vec2,
    pub radii: Vec2,
    pub height: f32,
    pub basalt: bool,
}

// From drowned apron to crest: height relative to the water, width and
// albedo. The upper lip retreats toward the bank as it rises, never
// standing vertically on the submerged perimeter.
const BASALT: &[[f32; 3]] = &[
    [0., 1., 0.57],
    [0.09, 0.92, 0.69],
    [0.36, 0.77, 0.84],
    [0.73, 0.52, 1.01],
    [0.94, 0.34, 1.18],
];
const SHALE: &[[f32; 3]] = &[
    [0., 1., 0.57],
    [0.14, 0.96, 0.71],
    [0.32, 0.79, 0.95],
    [0.41, 0.62, 0.86],
    [0.56, 0.59, 0.73],
    [0.85, 0.47, 1.03],
    [0.94, 0.35, 1.13],
];

impl Rock {
    fn point(&self, along: f32, across: f32, rise: f32) -> Vec3 {
        let offset = self.along * along + self.inward * across;
        self.at + Vec3::new(offset.x, rise, offset.y)
    }
}

impl Carving {
    pub(super) fn bluff(&mut self, rock: Rock, rng: &mut Rng) {
        let beds = if rock.basalt { BASALT } else { SHALE };
        let base = if rock.basalt {
            Vec3::new(0.66, 0.76, 0.81)
        } else {
            Vec3::new(0.96, 0.85, 0.68)
        };
        let shade = base * rng.range(0.82, 1.21);
        let hand = rock.along.perp().dot(rock.inward);
        let tilt = if rng.float() < 0.5 { -1. } else { 1. };
        // Keep the crest inside the innermost possible rim, even on a chipped edge.
        let summit = Vec2::new(tilt * rng.range(0.09, 0.25) - 0.14, -rng.range(0.41, 0.58));
        let turn = rng.range(0., TAU);
        let mut sections = [Vec2::ZERO; 9];
        let mut old = [Vertex::default(); 9];
        for (j, node) in sections.iter_mut().enumerate() {
            let (s, c) = (turn + TAU * (j as f32 + rng.range(-0.25, 0.25)) / 9.).sin_cos();
            // An oblique strike in plan view. The ledge widens toward
            // the water, but remains inside its surveyed half-tile.
            *node = Vec2::new(c * 0.94 + hand * s * 0.28, hand * s * 0.98) * rng.range(0.79, 1.);
        }
        for (layer, &[u, width, tone]) in beds.iter().enumerate() {
            let mut row = [Vertex::default(); 9];
            for (p, &dir) in row.iter_mut().zip(&sections) {
                let a = summit.lerp(dir, width) * rock.radii;
                let heel = (0.44 * dir.y - 0.21 * dir.x * tilt) * (1. - u);
                let y = rock.height * (u - heel).max(-0.06);
                p.p = rock.point(a.x, a.y, if layer == 0 { -0.15 } else { y });
                let tint = shade * (tone * rng.range(0.90, 1.07));
                p.c = tint.extend(1.);
            }
            if layer > 0 {
                for j in 0..row.len() {
                    let k = (j + 1) % row.len();
                    self.rock.face(old[j], row[j], row[k]);
                    self.rock.face(old[j], row[k], old[k]);
                }
            }
            old = row;
        }
        let crest = summit * rock.radii;
        let apex = Vertex {
            p: rock.point(crest.x, crest.y, rock.height),
            c: (shade * 1.21).extend(1.),
        };
        for i in 0..old.len() {
            self.rock.face(apex, old[(i + 1) % old.len()], old[i]);
        }
    }

    // A handful of broken, wind-stretched whitecaps per exposed shoulder.
    // Everything is local to the slab that sheds it. No continuous stroke,
    // parallel bank contour or colour pass across the river.
    pub(super) fn breakers(&mut self, rock: &Rock, rng: &mut Rng) {
        let hand = rock.along.perp().dot(rock.inward);
        let push = if rock.basalt { 1. } else { 0.65 };
        let scatter = if rock.basalt { 12 } else { 7 };
        let eddy = rng.range(-0.39, 0.34);
        for j in 0..scatter {
            let froth = j > 1;
            let centre = (eddy + rng.range(-0.46, 0.46)).clamp(-0.6, 0.6);
            let half = if froth { rng.range(0.04, 0.31) } else { 0.38 };
            let width = if froth { rng.range(0.012, 0.056) } else { 0.19 };
            let drift = rng.range(0.02, 0.33) * push;
            let lead = if froth { rng.range(0.13, 0.4) } else { 0.21 };
            let tint = if froth {
                Vec3::new(0.70, 0.81, 0.79)
            } else {
                Vec3::new(0.19, 0.32, 0.32)
            };
            let opacity = push * if froth { rng.range(0.14, 0.49) } else { 0.16 };
            let mut prev = [Vertex::default(); 3];
            for k in 0..=6 {
                let t = k as f32 / 6.;
                let taper = (PI * t).sin().max(0.);
                let x = rock.radii.x * (centre + (t * 2. - 1.) * half);
                let y = lead + drift * (0.69 * t + 0.44 * taper) + rng.range(-0.02, 0.02);
                let w = width * taper * rng.range(0.60, 1.20);
                let alpha = opacity * taper * rng.range(0.66, 1.15);
                let next = [-1., 0., 1.].map(|s| Vertex {
                    p: rock.point(x, y + s * w * hand, 0.009),
                    c: tint.extend(if s == 0. { alpha } else { 0. }),
                });
                if k > 0 {
                    for i in 0..2 {
                        self.spray.face(prev[i], prev[i + 1], next[i + 1]);
                        self.spray.face(prev[i], next[i + 1], next[i]);
                    }
                }
                prev = next;
            }
        }
    }
}

#[test]
fn rocky_lip_leans_back_from_the_lane_and_foam_stays_in_its_reach() {
    for along in [Vec2::X, -Vec2::X, Vec2::Y, -Vec2::Y] {
        let mut rng = Rng::new(2439, 0, 0, 342);
        for inward in [along.perp(), -along.perp()] {
            for basalt in [true, false] {
                let mut art = Carving::default();
                let rock = Rock {
                    at: Vec3::new(0.246 * inward.x, 0., 0.246 * inward.y),
                    along,
                    inward,
                    radii: Vec2::new(0.49, 0.231),
                    height: 0.38,
                    basalt,
                };
                art.breakers(&rock, &mut rng);
                art.bluff(rock, &mut rng);
                let points = &art.rock.points;
                assert!(points.iter().any(|p| p[1] < 0.));
                assert!(points.iter().any(|p| p[1] > 0.36));
                assert!(points.iter().all(|&[x, y, z]| {
                    let p = Vec2::new(x, z);
                    let d = p.dot(inward);
                    (0.0..0.5).contains(&d) && p.dot(along).abs() < 0.5 && (y <= 0.36 || d < 0.26)
                }));
                assert!(!art.spray.points.is_empty());
                assert!(art.spray.points.iter().all(|&[x, _, z]| {
                    let p = Vec2::new(x, z);
                    (0.0..1.2).contains(&p.dot(inward)) && p.dot(along).abs() < 0.5
                }));
                for t in art.spray.points.as_chunks::<3>().0 {
                    let [a, b, c] = t.map(Vec3::from_array);
                    assert!((b - a).cross(c - a).y > 0.);
                }
            }
        }
    }
}
