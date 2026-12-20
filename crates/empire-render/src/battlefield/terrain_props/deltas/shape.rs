//! The dark, riven side of a rapid and the longer, sun-bleached tiers
//! on the slow river. Cap and base share the actual shoreline envelope.
use super::{Rng, Sounding};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

#[derive(Default)]
pub(super) struct Carving {
    pub rock: Sheet,
    pub spray: Sheet,
}

#[derive(Default)]
pub(super) struct Sheet {
    points: Vec<[f32; 3]>,
    tints: Vec<[f32; 4]>,
    uv: Vec<[f32; 2]>,
}

#[derive(Clone, Copy, Default)]
struct Vertex {
    p: Vec3,
    c: Vec4,
}

impl Sheet {
    fn face(&mut self, a: Vertex, b: Vertex, c: Vertex) {
        let n = (b.p - a.p).cross(c.p - a.p);
        if n.length_squared() < 1e-12 {
            return;
        }
        let side = n.abs();
        for v in [a, b, c] {
            self.points.push(v.p.to_array());
            self.tints.push(v.c.to_array());
            let p = if side.y > side.x.max(side.z) {
                v.p.xz()
            } else if side.z > side.x {
                v.p.xy()
            } else {
                v.p.zy()
            };
            self.uv.push((p * 0.76).to_array());
        }
    }

    pub(super) fn finish(self) -> Option<Mesh> {
        if self.points.is_empty() {
            return None;
        }
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.tints)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uv);
        mesh.compute_flat_normals();
        Some(mesh)
    }
}

pub(super) struct Rock {
    pub at: Vec3,
    pub along: Vec2,
    pub radii: Vec2,
    pub height: f32,
    pub basalt: bool,
}

// Height, section breadth and reflectance. A dark wet heel, a worn ledge
// at the old high-water mark and the chipped lip catch separate highlights.
const BASALT: &[[f32; 3]] = &[
    [0., 1., 0.28],
    [0.21, 1., 0.45],
    [0.32, 0.83, 0.63],
    [0.79, 0.71, 0.84],
    [0.94, 0.64, 1.02],
    [1., 0.49, 1.25],
];
const SHALE: &[[f32; 3]] = &[
    [0., 1., 0.32],
    [0.30, 0.97, 0.44],
    [0.36, 0.91, 0.76],
    [0.45, 0.72, 0.81],
    [0.49, 0.69, 0.41],
    [0.71, 0.67, 0.68],
    [0.74, 0.72, 0.98],
    [0.84, 0.55, 0.85],
    [0.91, 0.52, 0.67],
    [1., 0.49, 1.06],
];

impl Carving {
    pub(super) fn bluff(&mut self, rock: Rock, rng: &mut Rng) {
        let Rock {
            at,
            along,
            radii,
            height,
            basalt,
        } = rock;
        let beds = if basalt { BASALT } else { SHALE };
        let base = if basalt {
            Vec3::new(0.29, 0.43, 0.53)
        } else {
            Vec3::new(0.96, 0.67, 0.39)
        };
        let shade = base * rng.range(0.58, 1.18);
        let slope = if basalt {
            rng.range(-0.22, 0.23)
        } else {
            rng.range(-0.08, 0.09)
        };
        let turn = rng.range(0., TAU);
        let mut sections = [Vec2::ZERO; 9];
        let mut old = [Vertex::default(); 9];
        for (j, node) in sections.iter_mut().enumerate() {
            let (s, c) = (turn + TAU * (j as f32 + rng.range(-0.26, 0.26)) / 9.).sin_cos();
            *node = Vec2::new(c, s) * rng.range(0.83, 1.);
        }
        for &[u, width, tone] in beds {
            let mut row = [Vertex::default(); 9];
            for (p, &dir) in row.iter_mut().zip(&sections) {
                let offset = dir * width + Vec2::new((1. - width) * 0.6, 0.);
                let a = offset * radii;
                let horizontal = along * a.x + along.perp() * a.y;
                let y = (height + 0.25) * u - 0.25 + height * (dir.x * slope + 0.045 * dir.y) * u;
                p.p = at + Vec3::new(horizontal.x, y, horizontal.y);
                let tint = shade * (tone * rng.range(0.81, 1.12));
                p.c = tint.extend(1.);
            }
            if u > 0. {
                for j in 0..row.len() {
                    let k = (j + 1) % row.len();
                    self.rock.face(old[j], row[j], row[k]);
                    self.rock.face(old[j], row[k], old[k]);
                }
            }
            old = row;
        }
        let apex = Vertex {
            p: at + Vec3::Y * (height + 0.025),
            c: (shade * 1.43).extend(1.),
        };
        for i in 0..old.len() {
            self.rock.face(apex, old[(i + 1) % old.len()], old[i]);
        }
    }

    pub(super) fn traces(
        &mut self,
        rows: &[Sounding],
        along: Vec2,
        inward: Vec2,
        level: f32,
        twin: bool,
        rng: &mut Rng,
    ) {
        let count = rows.len() as f32;
        let phase = rng.range(0., TAU);
        let cool = Vec3::new(0.045, 0.34, 0.31);
        let silt = Vec3::new(0.35, 0.38, 0.22);
        let foam = Vec3::new(0.78, 0.91, 0.78);
        let amount = if twin { 1. } else { 0.75 };
        // All bands belong to one arcing bar. The long pale outside edge
        // narrows to a filament while fragments turn into the counterflow.
        let bend = |t: f32| {
            let loopback = (PI * t).sin().max(0.);
            let tail = 0.89 + 0.31 * (TAU * t + phase).sin();
            0.68 + 1.72 * loopback * tail + 0.18 * (TAU * 1.64 * t + phase).sin()
        };
        let strokes = if twin { 51 } else { 29 };
        for j in 0..strokes {
            let (from, to, offset, size, tint, alpha) = match j {
                0 => (0., 1., -0.34, 1.12, if twin { cool } else { silt }, 0.38),
                1 => (0.07, 0.98, 0.66, 0.52, cool, 0.27),
                2 => (0.01, 0.94, -0.74, 0.56, Vec3::new(0.026, 0.058, 0.055), 0.63),
                3 => (0.04, 0.96, -0.12, 0.17, if twin { cool } else { silt }, 0.39),
                _ => {
                    let start = rng.range(0.02, 0.92);
                    let end = (start + rng.range(0.045, 0.27)).min(0.99);
                    let off = if j % 3 == 0 {
                        rng.range(0.25, 0.83)
                    } else {
                        rng.range(-0.32, 0.17)
                    };
                    (
                        start,
                        end,
                        off,
                        rng.range(0.018, 0.091),
                        foam,
                        amount * rng.range(0.16, 0.63),
                    )
                }
            };
            let n = ((to - from) * count * 4.).ceil().max(4.) as usize;
            let mut last: Option<([Vertex; 3], usize)> = None;
            for i in 0..=n {
                let k = i as f32 / n as f32;
                let t = from + (to - from) * k;
                let u = t * (count - 0.002) + 0.001;
                let id = u as usize;
                let row = rows[id];
                let mut centre = row.lip + along * (u.fract() - 0.5);
                let (mut shifts, mut weight) = (0., 0.);
                for (q, v) in rows.iter().enumerate() {
                    let s = (1. - (q as f32 + 0.5 - u).abs() / 3.4).max(0.);
                    shifts += (v.lip - row.lip).dot(inward) * s;
                    weight += s;
                }
                let target = bend(t) + offset + 0.051 * (u * 3.2 + phase).sin() + shifts / weight;
                let radius = (row.width * 0.48).min(4.5);
                let d = target.clamp(0.25, radius);
                centre += inward * d;
                let envelope = (k * PI).sin().max(0.).sqrt();
                let w = (size * envelope * rng.range(0.61, 1.23))
                    .min(d - 0.11)
                    .min(row.width * 0.49 - d);
                let points = [-1., 0., 1.].map(|s| {
                    let p = centre + inward * (s * w);
                    Vertex {
                        p: Vec3::new(p.x, level + 0.009, p.y),
                        c: tint.extend(if s == 0. { alpha * envelope } else { 0. }),
                    }
                });
                if let Some((prev, before)) = last {
                    // Leave a break at a steep reach rather than dragging
                    // a foam line over a protruding headland.
                    let over_water = |slice: &[Vertex; 3], row: Sounding| {
                        slice.iter().all(|v| {
                            let d = (v.p.xz() - row.lip).dot(inward);
                            (0.0..row.width).contains(&d)
                        })
                    };
                    if (points[1].p - prev[1].p).length_squared() < 0.79
                        && (before == id || over_water(&prev, row) && over_water(&points, rows[before]))
                    {
                        for m in 0..2 {
                            let (a, b) = if along.perp().dot(inward) > 0. {
                                (m, m + 1)
                            } else {
                                (m + 1, m)
                            };
                            self.spray.face(prev[a], prev[b], points[b]);
                            self.spray.face(prev[a], points[b], points[a]);
                        }
                    }
                }
                last = Some((points, id));
            }
        }
    }
}

#[test]
fn rocky_lip_cannot_reach_the_first_shipping_lane() {
    for along in [Vec2::X, -Vec2::X, Vec2::Y, -Vec2::Y] {
        let mut rng = Rng::new(2439, 0, 0, 342);
        for basalt in [true, false] {
            let mut art = Carving::default();
            let axis = along.perp();
            art.bluff(
                Rock {
                    at: Vec3::new(0.246 * axis.x, 0., 0.246 * axis.y),
                    along,
                    radii: Vec2::new(0.49, 0.231),
                    height: 1.,
                    basalt,
                },
                &mut rng,
            );
            let points = &art.rock.points;
            assert!(points.iter().any(|p| p[1] < 0.) && points.iter().any(|p| p[1] > 0.));
            assert!(points.iter().all(|&[x, _, z]| {
                let p = Vec2::new(x, z);
                (0.0..0.5).contains(&p.dot(axis)) && p.dot(along).abs() < 0.5
            }));
        }
    }
}
