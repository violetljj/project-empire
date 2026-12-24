//! Cross the entire watershed from one foot to the other. The divide is
//! offset towards the back of the pass so the player sees a broad face.
//! Strike, dip and the snow line continue through neighbouring summits.
use super::{ELEVATION_STEP, Quarry, Ridge, Spine, cut::Corner};
use bevy::prelude::*;

fn sat(x: f32) -> f32 {
    x.clamp(0., 1.)
}

fn smooth(x: f32) -> f32 {
    let t = sat(x);
    t * t * (3. - 2. * t)
}

// Piecewise linear faults, not independent noise on every vertex.
// Each octave is continuous in both strike and altitude.
fn fault(x: f32, y: f32) -> f32 {
    let value = |i: i32, j: i32| {
        let mut n = (i as u32).wrapping_mul(0x9e3779b9) ^ (j as u32).wrapping_mul(0x517cc1b7);
        n = (n ^ (n >> 16)).wrapping_mul(0x7feb352d);
        n = (n ^ (n >> 15)).wrapping_mul(0x846ca68b);
        ((n ^ (n >> 16)) >> 8) as f32 / 8388608. - 1.
    };
    let (a, b) = (x.floor() as i32, y.floor() as i32);
    let (u, v) = (x - x.floor(), y - y.floor());
    if u + v <= 1. {
        value(a, b) * (1. - u - v) + value(a + 1, b) * u + value(a, b + 1) * v
    } else {
        value(a + 1, b + 1) * (u + v - 1.) + value(a, b + 1) * (1. - u) + value(a + 1, b) * (1. - v)
    }
}

struct Section {
    centre: Vec2,
    across: Vec2,
    extent: Vec2,
    foot: f32,
    rise: f32,
    strike: f32,
}

impl Section {
    fn sample(&self, t: f32) -> Corner {
        let s = self.strike;
        let u = t.abs();
        let z = self.rise * (1. - u);
        // Buttresses follow the dip down to talus. Secondary frost cracks
        // fork off them, but don't break up the large light-catching planes.
        let x = s - z * 0.27 + 0.25 * fault(s * 0.68, z * 0.51);
        let spur = fault(x * 0.76, z * 0.32);
        let pleat = fault(x * 2.14, z * 0.89);
        let cut = fault(x * 4.8, z * 1.65);
        let frost = fault(x * 11.2, z * 5.3);
        let band = z + 0.31 * s + 0.22 * fault(s * 0.83, z * 0.41);
        let bed = band * 1.7 + 0.32 * fault(s * 1.4, z);
        let seam = bed - bed.floor();
        let step = smooth(seam * 6.) - seam;
        let sun = if t > 0. { self.extent.x } else { self.extent.y };
        let split = (0.24 - (pleat + 0.34).abs()).max(0.);
        let roll = 4. * u * (1. - u);
        let jut = 0.31 * spur + 0.127 * pleat + 0.049 * cut + 0.017 * frost - 0.32 * split
            + 0.076 * step
            + 0.048 * (band * 3.11).sin();
        let retreat = u.powf(0.76) + roll * (jut + 0.045);
        let run = sun * sat(retreat) * t.signum();
        let pos = self.centre + self.across * run;
        let crest = 1. - smooth(u * 4.3);
        let y = self.foot + z - 0.72 * u.powi(4)
            + roll * (0.18 * spur + 0.046 * frost)
            + crest * (0.065 * fault(8.2 * s, 4.2 * t) + 0.24 * fault(s * 2.3, 2. * t));
        let oxide = smooth(0.29 + 0.81 * fault(s * 0.27, band * 0.89) + 0.19 * cut);
        let mica = smooth(1. - (seam - 0.27).abs() * 9.) * smooth(0.6 + pleat);
        let vein = Vec3::new(0.47, 0.60, 0.76).lerp(Vec3::new(0.84, 0.71, 0.55), oxide);
        let lichen = smooth((1.91 - z + 0.65 * cut + 0.76 * spur) * 0.86);
        let pigment = vein.lerp(Vec3::new(0.30, 0.423, 0.203), lichen * 0.78);
        let light = (0.88 + 0.19 * spur + 0.17 * pleat + 0.11 * cut + 0.098 * frost + 0.31 * mica
            - split * 1.19
            - 0.18 * smooth(1. - seam * 7.))
        .max(0.25);
        Corner {
            at: Vec3::new(pos.x, y, pos.y),
            tint: pigment * light * (0.64 + 0.48 * smooth(z * 0.5)),
        }
    }
}

// A common station plane prevents rows from crossing at the inside
// of a bend. Sample the edge on either side, not a fixed-width strip.
impl Spine {
    pub(super) fn cirque(
        &self,
        ridge: &Ridge,
        out: &mut Quarry,
        focus: f32,
        echo: f32,
        height: f32,
    ) {
        const FLANK: usize = 68;
        let side = self.axis.perp();
        let across = if side.element_sum() < 0. { -side } else { side };
        let steps = (self.span * 17.).ceil() as usize;
        let phase = self.start + (ridge.map.seed % 997) as f32;
        let mut prev = None;
        let foot = ridge.level as f32 * ELEVATION_STEP;
        let mut sections = Vec::with_capacity(steps + 1);
        for i in 0..=steps {
            let s = self.span * i as f32 / steps as f32;
            let mut centre = self.sample(s);
            centre += self.axis * (self.start + s - self.axis.dot(centre));
            let room = |sign: f32| {
                if ridge.tile(centre) {
                    ridge.limit(centre, across * (sign * 6.)).length()
                } else {
                    0.
                }
            };
            sections.push((s, centre, Vec2::new(room(1.), room(-1.))));
        }
        // A single tile corner can move the raw border by 1.4 tiles
        // between two stations. Cut an inner envelope first: averaging
        // the raw widths alone would cover the road in a concave bend.
        for (i, &(s, centre, raw)) in sections.iter().enumerate() {
            let mut reach = raw;
            for &(at, _, bound) in &sections[i.saturating_sub(22)..=(i + 22).min(steps)] {
                reach = reach.min(bound + (s - at).abs() * 0.56);
            }
            let [front, back] = reach.to_array();
            let width = front + back;
            if width < 0.05 {
                prev = None;
                continue;
            }
            let x = phase + s;
            let lean = 0.64 + 0.075 * fault(x * 0.52, 4.) + 0.038 * fault(x * 1.7, 3.);
            let offset = front - width * lean;
            let divide = centre + across * offset;
            let extent = Vec2::new(front - offset, back + offset) * 0.957;
            let u = s / self.span;
            let k = if echo > focus { 1. } else { -1. };
            let horn = |at: f32, top: f32, slope: f32| {
                let d = (u - at) * k;
                top - d.abs() * slope * if d < 0. { 1.18 } else { 0.81 }
            };
            let profile = horn(focus, 1., 3.07)
                .max(horn(focus - k * 0.154, 0.69, 3.33))
                .max(horn(focus + k * 0.105, 0.845, 4.27))
                .max(horn(echo, 0.635, 3.87))
                .max(0.19);
            let ridgelet = 0.48 * fault(x * 0.82, 2.) + 0.31 * fault(x * 1.79, 6.);
            let gate = smooth(s.min(self.span - s) / 2.4) * smooth(width / 2.84);
            let section = Section {
                centre: divide,
                across,
                extent,
                foot,
                strike: x,
                rise: gate * (profile * height + ridgelet + 0.43).max(0.),
            };
            let row: [_; FLANK * 2 + 1] =
                std::array::from_fn(|j| section.sample(j as f32 / FLANK as f32 - 1.));
            if let Some(last) = prev.as_ref() {
                join(out, last, &row, self.axis.perp_dot(across) > 0., foot);
            }
            prev = Some(row);
        }
    }
}

fn join<const N: usize>(
    out: &mut Quarry,
    last: &[Corner; N],
    row: &[Corner; N],
    forward: bool,
    foot: f32,
) {
    let mut facet = |a: Corner, b: Corner, c: Corner| {
        let (b, c) = if forward { (b, c) } else { (c, b) };
        let norm = (b.at - a.at).cross(c.at - a.at).normalize_or_zero();
        // Snow catches on upward shelves and in steep shaded chutes;
        // the vertical walls below a cornice stay dark.
        let dress = |mut v: Corner| {
            let p = v.at;
            let h = p.y - foot;
            let lee = fault(p.x * 1.37 + h * 0.19, p.z * 1.17);
            let hold = h * 0.23 + norm.y * 0.91 + 0.44 * lee - 1.31;
            let ice = smooth(hold * 2.36) * smooth((h - 2.27) * 0.65);
            v.tint = v.tint.lerp(Vec3::new(2.70, 3.07, 3.52), ice);
            v
        };
        out.face(dress(a), dress(b), dress(c), 1.);
    };
    for j in 1..N {
        let (a, b, c, d) = (last[j - 1], last[j], row[j - 1], row[j]);
        if a.at.distance_squared(d.at) < b.at.distance_squared(c.at) {
            facet(a, b, d);
            facet(a, d, c);
        } else {
            facet(a, b, c);
            facet(b, d, c);
        }
    }
}
