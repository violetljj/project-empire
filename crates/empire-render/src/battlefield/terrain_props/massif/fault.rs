//! A long cut at the edge of a plateau is not a row of freestanding
//! boulders. Run the strata across the full step and introduce joints at
//! geological intervals instead of exposing the tile pitch to the player.
//! Stay on the steep, connecting half-tiles; neither bank is occupied.
use super::cut::{self, Corner};
use super::{Apron, Ground, Kind, Quarry, Rng};
use crate::battlefield::{ground_height, is_water};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;

fn cell(i: usize, w: usize) -> IVec2 {
    IVec2::new((i % w) as i32, (i / w) as i32)
}

pub(super) fn faces(ground: &Ground, kind: Kind, covered: &mut [bool]) -> Vec<Mesh> {
    let map = ground.field.document.as_ref();
    let w = map.width as usize;
    let mut stone = Apron::default();
    let mut fitted = Vec::new();
    for edge in &ground.field.cliffs {
        let p = cell(edge.upper, w);
        let down = cell(edge.lower, w) - p;
        if down.x.abs() + down.y.abs() != 1 {
            continue;
        }
        let along = IVec2::new(down.y, -down.x);
        // Neighbouring teeth of unequal height share one run. The
        // profile samples the actual terrain on both sides, not a datum.
        let ledge = |a: IVec2| {
            let b = a + down;
            let i = ground.index(a.x, a.y)?;
            let j = ground.index(b.x, b.y)?;
            (!covered[i]
                && !is_water(map.terrain[i])
                && !is_water(map.terrain[j])
                && map.elevation[j] <= map.elevation[i] - 2)
                .then_some(i)
        };
        if ledge(p).is_none() || ledge(p - along).is_some() {
            continue;
        }
        // Only visit each run from its first face. Collect before setting
        // coverage so that two intersecting long faces can share a corner.
        let mut n = 1_i32;
        while ledge(p + along * n).is_some() {
            n += 1;
        }
        // Keep short returns, too. A one-tile gap used to reveal a stock
        // barrel-shaped buttress at either end of a long escarpment.
        for j in 0..n {
            let at = p + along * j;
            fitted.push((at.y * map.width + at.x) as usize);
        }
        let across = along.as_vec2();
        let start = p.as_vec2() + Vec2::splat(0.5) + (down.as_vec2() - across) * 0.5;
        let fault = Fault {
            map,
            kind,
            start,
            across,
            front: down.as_vec2(),
            span: n as f32,
        };
        let mut rng = Rng::new(ground.seed, p.x, p.y, 457 + edge.lower as u64);
        fault.cut_into(&mut stone, &mut rng);
        let tip = p + along * (n - 1);
        let next = tip + along;
        if let Some(j) = ground.index(next.x, next.y)
            && !is_water(map.terrain[j])
            && map.elevation[j] <= map.elevation[(tip.y * map.width + tip.x) as usize] - 2
        {
            fault.shoulder(&mut stone, rng.range(-2., 2.));
        }
    }
    for i in fitted {
        covered[i] = true;
    }
    stone.finish()
}

struct Fault<'a> {
    map: &'a MapDocument,
    kind: Kind,
    start: Vec2,
    across: Vec2,
    front: Vec2,
    span: f32,
}

// Height from toe to crown, relief into the slope, fraction of light
// escaping the bed. Thin dark incisions are backed by a wider apron.
const BANK: [[f32; 3]; 15] = [
    [-0.101, 0.477, 0.46],
    [0.116, 0.492, 0.62],
    [0.264, 0.389, 0.63],
    [0.343, 0.284, 0.59],
    [0.375, 0.315, 0.88],
    [0.516, 0.298, 0.91],
    [0.558, 0.217, 0.68],
    [0.594, 0.268, 0.75],
    [0.788, 0.214, 1.00],
    [0.837, 0.121, 1.13],
    [0.939, -0.010, 1.00],
    [0.969, -0.137, 1.09],
    [0.996, -0.294, 0.96],
    [0.997, -0.412, 0.96],
    [0.894, -0.508, 0.69],
];

impl Fault<'_> {
    fn section(&self, u: f32, grain: f32, breakage: f32, phase: f32) -> [Corner; BANK.len()] {
        let centre = self.start + self.across * u;
        let height = |side: f32| {
            let p = centre + self.front * side;
            ground_height(self.map, p.x, p.y)
        };
        let low = height(0.5);
        let rise = (height(-0.5) - low).max(0.);
        let taper = (u.min(self.span - u) * 2.69).clamp(0., 1.);
        let dip = (u * 1.06 + phase).sin();
        let tint = cut::mineral(self.kind, centre, 0.94 + grain * 0.15);
        let rake = match self.kind {
            Kind::Slate => 0.085,
            Kind::Sandstone => 0.049,
        };
        BANK.map(|[t, d, shade]| {
            // The faults, concave pockets and ledges are continuous. Only
            // their depth changes across an incision, never the sample order.
            let detail = (u * 4.2 + t * 11. + phase).sin();
            let rib = (t * 4.33 + phase + grain).sin();
            let face = (4. * t * (1. - t)).clamp(0., 1.);
            let cut = 0.074 * grain + rib * 0.058 + detail * 0.026 - breakage * 0.139;
            // Rake the fissures, not the tile grid. Adjacent sections
            // follow one continuous shear. The very last ring dives *under*
            // the turf so there is no lit ribbon along the upper edge.
            if d < -0.48 {
                let at = centre + self.front * d;
                return Corner {
                    at: Vec3::new(at.x, height(d) - 0.092, at.y),
                    tint: tint * shade,
                };
            }
            let lip = ((t - 0.815) * 6.).clamp(0., 1.);
            // Keep the two flaking crown layers in order even where the
            // cliff is taller than a town. The last one cuts through turf.
            let crown = d < -0.37;
            let v = if crown {
                (d + 0.056 * dip - 0.041 * detail + 0.036 * breakage).clamp(-0.481, -0.354)
            } else {
                (d + cut * (face.sqrt() + 0.47 * lip) + 0.074 * lip * (dip + 0.61 * detail))
                    .clamp(-0.338, 0.497)
            };
            let shear = taper * face * (0.18 * dip + 0.089 * (phase + 4.8 * t).cos());
            let p = centre + self.front * v + self.across * shear;
            let level = t + (dip * rake + grain * 0.022 + 0.013 * detail) * face;
            let chip = 0.038 + grain * 0.085 + detail * 0.101 - breakage * 0.086;
            let natural = if crown {
                low + rise + 0.064 + 0.071 * detail + 0.05 * grain - 0.098 * breakage
            } else {
                low + rise * level + lip * chip
            };
            let y = if taper < 1. {
                // Sink the seam into the real heightfield, not an imaginary
                // flat end cap. Neighbouring corners may drop twice.
                (ground_height(self.map, p.x, p.y) - 0.117).lerp(natural, taper)
            } else {
                natural
            };
            let colour = tint * (shade + 0.073 * rib - 0.19 * breakage);
            Corner {
                at: Vec3::new(p.x, y, p.y),
                tint: colour,
            }
        })
    }

    // A convex bend otherwise exposes a perfectly straight triangle of
    // ground between two runs. Give the *outgoing* end one shared shoulder.
    // Both wings die inside their own rock; neither touches the lower path.
    fn shoulder(&self, stone: &mut Apron, phase: f32) {
        let root = self.start + self.across * (self.span - 0.5) - self.front * 0.5;
        let height = |p: Vec2| ground_height(self.map, p.x, p.y);
        let top = height(root);
        let bottom = height(root + self.front).min(height(root + self.across));
        let rock = stone.at(root);
        let tint = cut::mineral(self.kind, root, 0.94);
        let rib = |angle: f32, join: f32, fissure: f32| {
            let (s, c) = angle.sin_cos();
            let ray = self.front * c + self.across * s;
            let along = self.across * c - self.front * s;
            BANK.map(|[t, d, shade]| {
                let belly = (t * (1. - t) * 4.).clamp(0., 1.);
                let flake = (angle * 3.76 + phase + t * 8.21).sin();
                let shift = 0.117 * (phase + 2.71 * t).sin();
                let reach = (0.50 + d) * (0.94 + join * (0.131 * flake - 0.165 * fissure));
                let p = root + ray * reach + along * (belly * shift * join);
                let bed = height(p);
                let at = if d < -0.48 {
                    bed - 0.128
                } else {
                    let lift = bottom.lerp(top, t + 0.058 * flake * belly);
                    let natural = lift + t * (0.057 * flake - 0.14 * fissure);
                    (bed - 0.128).lerp(natural.min(top + 0.088), join)
                };
                Corner {
                    at: Vec3::new(p.x, at, p.y),
                    tint: tint * (shade + 0.076 * flake - 0.163 * fissure),
                }
            })
        };
        let mut previous = rib(-0.29, 0., 0.);
        for (angle, blend, split) in [
            (0., 1., 0.),
            (0.48, 1., 0.29),
            (0.83, 1., 0.),
            (1.02, 1., 0.85),
            (1.41, 1., 0.),
            (1.89, 0., 0.),
        ] {
            let points = rib(angle, blend, split);
            for i in 1..points.len() {
                rock.panel([previous[i - 1], points[i - 1], points[i], previous[i]], 1.);
            }
            previous = points;
        }
    }

    fn cut_into(&self, stone: &mut Apron, rng: &mut Rng) {
        let phase = rng.range(-3., 3.);
        let mut before = self.section(0., 0., 0., phase);
        let mut base = 0.0_f32;
        while base < self.span {
            let step = rng.range(0.68, 1.47);
            let next = if base + step + 0.36 > self.span {
                self.span
            } else {
                base + step
            };
            let weight = rng.range(-0.84, 0.92);
            let joint = rng.range(0.37, 1.);
            for (t, g, crack) in [
                (0.118, weight - 0.09, 0.),
                (0.457, weight + 0.17, 0.),
                (0.844, weight, 0.),
                (1., weight * 0.27, joint),
            ] {
                let u = base.lerp(next, t);
                let row = self.section(u, g, crack, phase);
                let mesh: &mut Quarry = stone.at(self.start + u * self.across);
                for j in 1..row.len() {
                    mesh.panel([before[j - 1], row[j - 1], row[j], before[j]], 1.);
                }
                before = row;
            }
            // Flakes in the turf break the ruler-straight junction without
            // another mesh or a tall prop on the walkable bank.
            if joint > 0.53 {
                let u = base.lerp(next, rng.range(0.32, 0.8));
                let p = self.start + self.across * u - self.front * rng.range(0.41, 0.485);
                let size = rng.range(0.097, 0.218);
                super::scree::slab(self.map, rng, stone.at(p), p, self.across, size);
            }
            base = next;
        }
    }
}
