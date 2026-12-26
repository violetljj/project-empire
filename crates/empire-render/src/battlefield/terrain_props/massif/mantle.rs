//! One fractured, continuous flank per watershed. Never extrude the
//! perimeter of a cell: the silhouette of that wall would survive even
//! under the tree line. Keep the outer apron below the travelled surface.
use super::{
    Kind, Quarry, Ridge, Rng, Spine,
    cut::{Corner, mineral},
};
use crate::battlefield::{
    ground_height,
    landforms::runout::{fans, fold},
};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};
use std::f32::consts::TAU;

fn ramp(t: f32) -> f32 {
    let x = t.clamp(0., 1.);
    x * x * (3. - 2. * x)
}

impl Ridge<'_> {
    // Sample both the fault and a wider shoulder. Only the former may
    // lift rock above the ground; the latter steers gullies around bends.
    fn section(&self, p: Vec2) -> Vec2 {
        let mut relief = Vec2::ZERO;
        let centre = p.floor() + 0.5;
        for i in -2..=2 {
            for j in -2..=2 {
                let q = centre + Vec2::new(i as f32, j as f32);
                if self.tile(q) {
                    let d = (q - p).abs();
                    let foot = (Vec2::ONE - d).max(Vec2::ZERO);
                    relief.x += foot.x * foot.y;
                    relief.y += (1. - d.length_squared() * 0.24).max(0.).powi(2) * 0.231;
                }
            }
        }
        relief
    }
}

impl Spine {
    pub(super) fn mantle(&self, ridge: &Ridge, out: &mut Quarry, focus: f32, window: Option<f32>) {
        let min = self.points.iter().copied().reduce(Vec2::min).unwrap_or_default() - 1.45;
        let max = self.points.iter().copied().reduce(Vec2::max).unwrap_or_default() + 1.45;
        let grid = ((max - min) * 3.8).ceil().as_uvec2() + 1;
        let mut rng = Rng::new(ridge.map.seed as u64, min.x as i32, min.y as i32, 301);
        let mut lattice = Vec::with_capacity((grid.x * grid.y) as usize);
        let slate = ridge.kind == Kind::Slate;
        for j in 0..grid.y {
            for i in 0..grid.x {
                let jitter = Vec2::new(rng.range(-0.21, 0.21), rng.range(-0.22, 0.22));
                let p = min + (Vec2::new(i as f32 + 0.39 * (j % 2) as f32, j as f32) + jitter) / 3.8;
                let v = ridge.section(p);
                if v.y < 0.022 {
                    lattice.push(None);
                    continue;
                }
                let s = p.dot(self.axis) - self.start;
                let strike = p.dot(self.axis.perp());
                let spur = fold(p);
                let cut = (1.81 * s + 0.38 * strike + spur * 3.9).sin();
                let shale = (3.17 * s - 0.83 * strike + 1.57 * cut).sin();
                let ribs = 0.45 * spur + 0.20 * cut + 0.098 * shale + 0.25;
                let back = (1. - (s / self.span - focus).abs() * 1.78).max(0.);
                let notch = window.map_or(1., |u| ramp(((u - s).abs() - 1.7) / 2.4));
                let worn = ramp((v.y + 0.18 * cut + 0.32 * (spur - 0.5) - 0.19) * 1.24);
                let inside = ramp((v.x - 0.36) / 0.68);
                let mass = if slate {
                    (0.11 + ribs * 1.54 + back * 0.76) * worn.powi(2)
                } else {
                    let bed = (1.44 * worn + 0.92 * ribs + 0.25 * back) * notch * worn;
                    // Hard beds shed a ledge above softer iron-rich clay.
                    bed * 0.27 + 0.57 * ramp((bed - 0.78) * 5.) + 0.58 * ramp((bed - 1.95) * 8.)
                };
                let knee = v.x * (0.40 + ribs * 0.52 + rng.range(-0.13, 0.12));
                let ground = ground_height(ridge.map, p.x, p.y);
                // A triangle can bridge a hollow between its samples.
                // Bury the thin edge before it reaches a walking centre;
                // also taper tall ribs at re-entrant corners, where the
                // bilinear rock weight can reach 0.75 outside the wall.
                let crest = ridge.level as f32 * super::ELEVATION_STEP;
                let ceiling = crest - ground - 0.45 + 4.2 * ramp((v.x - 0.76) / 0.24);
                let apron = 0.74 * (1. - ramp(v.x / 0.42));
                let raise = (inside * mass + knee - 0.093 - apron).min(if ridge.tile(p) {
                    ceiling
                } else {
                    ceiling.min(0.32)
                });
                let height = ground + raise;
                let wash = ramp(0.86 * v.x + 0.40 * worn + 0.31 * ribs);
                let stone = mineral(ridge.kind, p, 0.91 + 0.16 * shale);
                let soil = if slate {
                    Vec3::new(0.155, 0.301, 0.176)
                } else {
                    Vec3::new(0.56, 0.315, 0.206)
                };
                let seam = height + 0.13 * (p.x * 0.67).sin() + 0.045 * p.y;
                let stain = if slate {
                    0.65 + 0.24 * cut + 0.121 * shale
                } else {
                    0.77 + 0.16 * (seam * 8.4).sin() + 0.18 * (seam * 3.1).sin() + cut * 0.09
                };
                let band = if slate {
                    // Moss climbs the seam between damp ribs; leave
                    // the dry tips untouched.
                    let moss = ramp(0.41 - cut * 0.62 - 0.32 * (height - 3.));
                    stone.lerp(Vec3::new(0.10, 0.226, 0.092), moss * 0.62)
                } else {
                    stone
                };
                let tint = soil.lerp(band, wash) * stain * (0.51 + 0.59 * wash);
                lattice.push(Some((
                    Corner {
                        at: Vec3::new(p.x, height, p.y),
                        tint,
                    },
                    raise,
                )));
            }
        }
        for j in 1..grid.y {
            for i in 1..grid.x {
                let d = (j * grid.x + i) as usize;
                let b = d - grid.x as usize;
                let (Some(a), Some(b), Some(c), Some(d)) =
                    (lattice[b - 1], lattice[b], lattice[d - 1], lattice[d])
                else {
                    continue;
                };
                if a.1.max(b.1).max(c.1).max(d.1) <= 0. {
                    continue;
                }
                // Connect the shorter diagonals. Winding stays up even
                // on the alternate rows of the sheared lattice.
                if a.0.at.distance_squared(d.0.at) < b.0.at.distance_squared(c.0.at) {
                    out.face(a.0, c.0, d.0, 1.);
                    out.face(a.0, d.0, b.0, 1.);
                } else {
                    out.face(a.0, c.0, b.0, 1.);
                    out.face(b.0, c.0, d.0, 1.);
                }
            }
        }
    }
}

// Shallow, canted flakes collecting under exposed ribs. No freestanding
// props on the travel lane; their crests get lower the further they roll.
pub(super) fn debris(map: &MapDocument, kind: Kind) -> super::Apron {
    let mut shards = super::Apron::default();
    for fan in fans(map) {
        let mut rng = Rng::new(
            map.seed as u64,
            (fan.head.x * 10.) as i32,
            (fan.head.y * 10.) as i32,
            544,
        );
        if rng.float() > 0.19 + 0.54 * fold(fan.head) {
            continue;
        }
        let pieces = (fan.length * rng.range(2.8, 5.1)) as i32;
        for _ in 0..pieces {
            let t = rng.range(0.06, 0.97).powi(2);
            let p = fan.station(t, rng.range(-0.75, 0.75));
            let cell = p.floor().as_ivec2();
            if !(0..map.width).contains(&cell.x) || !(0..map.height).contains(&cell.y) {
                continue;
            }
            let i = (cell.y * map.width + cell.x) as usize;
            if !matches!(map.terrain[i], TerrainType::Grass | TerrainType::Meadow) {
                continue;
            }
            let length = rng.range(0.13, 0.71) * (1. - 0.76 * t);
            let axis = fan.axis.rotate(Vec2::from_angle(rng.range(-0.53, 0.53)));
            let height = ground_height(map, p.x, p.y);
            let lift = length * rng.range(0.32, 0.86);
            let tint = mineral(kind, p, rng.range(0.42, 1.09));
            let top = Corner {
                at: Vec3::new(p.x, height + lift.min(0.15), p.y),
                tint,
            };
            let mut ring = [top; 6];
            for (k, vertex) in ring.iter_mut().enumerate() {
                let (s, c) = ((k as f32 + rng.range(-0.18, 0.18)) * TAU / 6.).sin_cos();
                let q = p + (axis * c + axis.perp() * (0.61 * s)) * length * rng.range(0.68, 1.36);
                *vertex = Corner {
                    at: Vec3::new(q.x, ground_height(map, q.x, q.y) - 0.036, q.y),
                    tint: tint * rng.range(0.25, 0.70),
                };
            }
            let out = shards.at(p);
            for k in 0..6 {
                out.face(top, ring[(k + 1) % 6], ring[k], 1.);
            }
        }
    }
    shards
}
