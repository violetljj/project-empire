//! A transverse section has a spine and two independently sprung hems.
//! All corrections live in mounted actor space, on top of the six bends.
use super::{Cage, Drive, Frame, Harness, Palette, ROWS, Sample, pocket::Pocket, pose};
use bevy::prelude::*;

#[derive(Clone, Copy, Default)]
struct Section {
    middle: Vec3,
    rim: [Vec3; 2],
}

#[derive(Default)]
pub(super) struct Weft {
    shape: [Section; 6],
    roll: [[Vec2; 2]; 6],
}

// Identical to pleat() in joints.wesl. Keep both motion-vector samples
// inside the existing 18 joint palette, using only mounted cloth slots.
fn pack(v: Vec3) -> f32 {
    let [x, y, z] = v
        .to_array()
        .map(|x| ((x * 1000.).round().clamp(-127., 127.) as i8) as u8);
    u32::from_le_bytes([x, y, z, 0]) as f32
}

fn unpack(v: f32) -> Vec3 {
    let [x, y, z, _] = (v as u32).to_le_bytes().map(|n| f32::from(n as i8) * 0.001);
    Vec3::new(x, y, z)
}

// Farthest left/right controls, relative to the local spine of
// their own panel. A split train has two distinct panel spines.
pub(super) fn height(out: &Palette, width: usize) -> [f32; 2] {
    [
        unpack(out[ROWS[width - 1]][7]).y,
        unpack(out[14][right(5)]).y,
    ]
    .map(|y| y * 1000. * out[2][7])
}

fn right(i: usize) -> usize {
    i + usize::from(i >= 3)
}

#[derive(Clone, Copy)]
pub(super) struct Stitch {
    end: usize,
    first: bool,
    t: f32,
    side: usize,
    amount: f32,
    lift: f32,
}

impl Stitch {
    pub(super) fn new(i: usize, width: usize, s: &Sample) -> Self {
        let k = (s.u as usize).min(width - 1);
        Self {
            end: i / width * width + k,
            first: k == 0,
            t: s.u - k as f32,
            side: usize::from(s.side > 0.),
            amount: s.side * s.side,
            lift: s.lift,
        }
    }

    fn mix(&self, root: Vec3, at: impl Fn(usize) -> Vec3) -> Vec3 {
        let a = if self.first { root } else { at(self.end - 1) };
        a.lerp(at(self.end), self.t)
    }

    pub(super) fn point(&self, p: Vec3, out: &Palette, curved: bool) -> Vec3 {
        let collar = if curved { self.shoulder() } else { Vec3::ZERO };
        collar
            + self.mix(pose(&out[2], p), |i| {
                let r = &out[ROWS[i]];
                let mut v = pose(r, p);
                if curved {
                    v += unpack(if self.side == 0 {
                        r[7]
                    } else {
                        out[14][right(i)]
                    }) * self.amount;
                }
                v
            })
    }

    fn shoulder(&self) -> Vec3 {
        Vec3::new(0.016, 0.036, -0.022) * self.lift
    }

    fn delta(&self, shape: &[Section; 6]) -> Vec3 {
        self.mix(Vec3::ZERO, |i| {
            shape[i].middle + shape[i].rim[self.side] * self.amount
        })
    }

    // Distribute through the same two longitudinal weights as the
    // shader. A touch on a hem needn't lift the opposite corner.
    fn push(&self, shape: &mut [Section; 6], movement: Vec3) {
        let centre = 1. - 0.85 * self.amount;
        let norm = (self.t * self.t
            + if self.first {
                0.
            } else {
                (1. - self.t).powi(2)
            })
        .max(0.28);
        let v = movement / (norm * (centre + self.amount * self.amount));
        let apply = |s: &mut Section, w: f32| {
            s.middle += v * (w * centre);
            s.rim[self.side] += v * (w * self.amount);
        };
        apply(&mut shape[self.end], self.t);
        if !self.first {
            apply(&mut shape[self.end - 1], 1. - self.t);
        }
    }
}

impl Weft {
    fn ripple(&mut self, drive: Drive, f: &Frame, wind: Vec3, width: usize, cage: &Cage) {
        let dt = f.dt;
        let steps = (dt * 120.).ceil().max(1.) as usize;
        let h = dt / steps as f32;
        let stride = ((drive.tag >> 14) & 1023) as f32 * (std::f32::consts::TAU / 1024.);
        let speed = (wind.z.abs() * 0.56).min(1.);
        let turn = (wind.y * 0.126 - 0.24 * wind.x).clamp(-1., 1.);
        let strike = f.phase.unwrap_or(0.) * std::f32::consts::PI;
        let release = (-dt * 14.).exp();
        for i in 0..6 {
            let j = i % width;
            let t = (j + 1) as f32 / width as f32;
            let strip = &cage.strips[i];
            let span = (strip[4].position - strip[0].position).length() * 0.5;
            let span = span.clamp(0.035, 0.22);
            let freq = 32. - 13. * t;
            self.shape[i].middle *= release;
            for (k, sign) in [-1., 1.].into_iter().enumerate() {
                let wave = (stride - 4.7 * t + sign * 1.36).sin();
                let sweep = sign * turn;
                let contact = strike.sin() * (strike * 1.7 - 3.7 * t + sign).cos();
                let target = (0.44 * speed
                    + 0.40 * wave * speed
                    + 0.37 * contact
                    + 0.76 * sweep
                    + 0.34 * turn.abs())
                    * t.sqrt();
                let goal = if j == 0 {
                    target
                } else {
                    0.78 * target + 0.22 * self.roll[i - 1][k].x
                };
                let state = &mut self.roll[i][k];
                for _ in 0..steps {
                    state.y += ((goal - state.x) * freq * freq - 1.22 * freq * state.y) * h;
                    state.x += state.y * h;
                }
                let (sn, cs) = state.x.clamp(-1.15, 1.15).sin_cos();
                // Circular arc: the rising edge also draws in towards its
                // own spine. Don't just shear the entire cloth sideways.
                let target = Vec3::new(sign * (cs - 1.) * 0.35, sn * 0.55, sn.abs() * 0.18) * span;
                let edge = &mut self.shape[i].rim[k];
                *edge = target.lerp(*edge, release);
            }
        }
    }

    fn limit(&mut self, width: usize, cage: &Cage) {
        let mut prev = Section::default();
        for (i, s) in self.shape.iter_mut().enumerate() {
            if i % width == 0 {
                prev = Section::default();
            }
            let band = &cage.strips[i];
            let half = 0.5 * (band[4].position - band[0].position).length();
            let pull = (half * 0.36).clamp(0.014, 0.075);
            s.middle = (prev.middle + (s.middle - prev.middle).clamp_length_max(0.052))
                .clamp_length_max(0.103);
            for (k, rim) in s.rim.iter_mut().enumerate() {
                *rim = prev.rim[k] + (*rim - prev.rim[k]).clamp_length_max(0.061);
                *rim = rim.clamp_length_max((half * 0.82).clamp(0.033, 0.118));
                rim.x = rim.x.clamp(-pull, pull);
            }
            prev = *s;
        }
    }

    // Project simultaneous contacts on the actually blended surface,
    // not the nearest control row. Release is damped, but do not let
    // a new obstacle pass through while waiting for spring response.
    pub(super) fn play(&mut self, env: &Surface<'_>, out: &mut Palette) {
        let Surface {
            f,
            pocket,
            drive,
            cage,
            harness,
            width,
            wind,
        } = *env;
        if f.dt > 0. {
            self.ripple(drive, f, wind, width, cage);
            let occupied = !f.balls.is_empty() || !f.weapons.is_empty();
            let base = std::array::from_fn::<_, 6, _>(|i| {
                cage.strips[i].map(|s| {
                    let stitch = Stitch::new(i, width, &s);
                    (
                        stitch,
                        stitch.point(s.position, out, false) + stitch.shoulder(),
                    )
                })
            });
            for pass in 0..3 {
                for (i, strip) in base.iter().enumerate() {
                    for &(stitch, p) in strip {
                        let mut v = p + stitch.delta(&self.shape);
                        if occupied && pass < 2 {
                            let hit = pocket.query(v);
                            if hit.depth > 0.0005 {
                                let push = escape(pocket, harness, v, hit);
                                stitch.push(&mut self.shape, push);
                                v = p + stitch.delta(&self.shape);
                            }
                        }
                        // Protect the underside between lattice samples.
                        // A guard band over the cantle matters most when
                        // crowd pressure folds one side down onto it.
                        let mut lift = harness.clearance(v);
                        let extra = harness.clearance(v - Vec3::Y * 0.014);
                        lift.y = lift.y.max(extra.y);
                        if lift != Vec3::ZERO {
                            stitch.push(&mut self.shape, lift);
                        }
                    }
                    if pass == 0 && i % width > 0 {
                        let prev = self.shape[i - 1];
                        for side in 0..2 {
                            let rim = &mut self.shape[i].rim[side];
                            *rim = rim.lerp(prev.rim[side], 0.11);
                        }
                    }
                }
                self.limit(width, cage);
            }
        }
        self.write(out);
    }

    pub(super) fn write(&self, out: &mut Palette) {
        out[14] = [0.; 8];
        for (i, j) in ROWS.into_iter().enumerate() {
            let s = self.shape[i];
            for (x, d) in out[j][4..7].iter_mut().zip(s.middle.to_array()) {
                *x += d;
            }
            out[j][7] = pack(s.rim[0]);
            out[14][right(i)] = pack(s.rim[1]);
        }
    }
}

pub(super) struct Surface<'a> {
    pub f: &'a Frame<'a>,
    pub pocket: &'a Pocket<'a>,
    pub drive: Drive,
    pub cage: &'a Cage,
    pub harness: &'a Harness,
    pub width: usize,
    pub wind: Vec3,
}

fn escape(pocket: &Pocket, h: &Harness, p: Vec3, hit: super::Contact) -> Vec3 {
    let project = |mut d: Vec3| {
        d.y = d.y.max(-0.025);
        d.z = d.z.min(0.065);
        d += h.clearance(p + d);
        d.clamp_length_max(0.088)
    };
    let mut best = project(hit.offset);
    if hit.depth > 0.009 {
        let cost = |d: Vec3| {
            pocket.query(p + d).depth + h.clearance(p + d).length() * 1.5 + 0.034 * d.length()
        };
        let mut price = cost(best);
        if price > 0.005 {
            let step = (hit.depth * 1.6 + 0.016).min(0.087);
            for axis in [Vec3::Y, Vec3::NEG_Z, Vec3::NEG_X, Vec3::X, Vec3::Z] {
                let d = project(axis * step);
                let next = cost(d);
                if next + 0.001 < price {
                    price = next;
                    best = d;
                }
            }
        }
        if price >= hit.depth {
            return Vec3::ZERO;
        }
    }
    best
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_edges_roundtrip_without_a_shift_at_the_centre_or_pin() {
        let mut out = [[0., 0., 0., 1., 0., 0., 0., 1.]; 18];
        let mut w = Weft::default();
        for (i, r) in w.shape.iter_mut().enumerate() {
            r.rim = [
                Vec3::new(0.013, 0.054, -0.021),
                Vec3::new(-0.015, -0.029, 0.012),
            ];
            r.rim[0].z += 0.001 * i as f32;
        }
        w.write(&mut out);
        for (i, j) in ROWS.into_iter().enumerate() {
            let at = |side: f32, u: f32| {
                Stitch::new(
                    i,
                    6,
                    &Sample {
                        side,
                        u,
                        ..default()
                    },
                )
                .point(Vec3::ZERO, &out, true)
            };
            assert_eq!(at(-1., 0.), Vec3::ZERO);
            assert_eq!(at(0., i as f32 + 1.), Vec3::ZERO);
            assert!(at(-1., i as f32 + 1.).distance(w.shape[i].rim[0]) < 1e-6);
            assert!(at(1., i as f32 + 1.).distance(w.shape[i].rim[1]) < 1e-6);
            assert!(out[j][7].is_finite());
        }
    }

    #[test]
    fn outside_contact_primarily_gathers_the_struck_corner() {
        let mut shape = [Section::default(); 6];
        let s = Stitch::new(
            4,
            6,
            &Sample {
                u: 4.5,
                side: -1.,
                ..default()
            },
        );
        let other = Stitch { side: 1, ..s };
        s.push(&mut shape, Vec3::Y * 0.04);
        assert!((s.delta(&shape).y - 0.04).abs() < 1e-6);
        assert!(other.delta(&shape).y < 0.006);
        assert_eq!(shape[2].middle, Vec3::ZERO);
    }
}
