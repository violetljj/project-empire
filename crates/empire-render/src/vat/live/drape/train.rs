//! Six damped bends. Integrate *angles*, then walk the animated centre
//! line: a hard turn can curl the train without stretching it like rubber.
use super::{
    Contact, Frame, Palette,
    panels::{Cage, Drive, Panel, ROWS, Sample},
    pose, tracing_mantle,
};
use bevy::prelude::*;
use std::f32::consts::TAU;
mod pocket;
#[cfg(test)]
mod tests;
mod weft;

#[derive(Clone, Copy, Default)]
struct Bend {
    angle: Vec3,
    rate: Vec3,
    gather: Vec3,
}

#[derive(Default)]
pub(super) struct Train {
    links: [Bend; 6],
    weft: weft::Weft,
    wind: Vec3,
    last: Option<Vec3>,
    drag: Vec3,
}

fn centre(band: &[Sample; 5]) -> Vec3 {
    band.iter().map(|p| p.position).sum::<Vec3>() * 0.2
}

// The cantle and croup follow three separate points of the actual tack.
// Round off the flanks: an edge hanging down past the saddle is legal.
struct Harness {
    back: Vec3,
    seat: [Vec3; 3],
    rail: Option<[Vec3; 2]>,
}

impl Harness {
    fn new(cage: &Cage, out: &Palette) -> Self {
        let [back, a, b, c] = cage.back;
        Self {
            back: pose(&out[2], back) + Vec3::Z * 0.086,
            seat: [a, b, c].map(|p| pose(&out[1], p.with_x(0.))),
            rail: cage.rail.map(|ab| ab.map(|p| pose(&out[1], p))),
        }
    }

    fn clearance(&self, p: Vec3) -> Vec3 {
        let v = p - self.back;
        let across = (v.x / 0.157).powi(2) + (v.y / 0.185).powi(2);
        let mut shift = Vec3::ZERO;
        if across < 1. && v.z < 0. {
            shift.z = -(0.128 * (1. - across).sqrt() + v.z).max(0.);
        }
        if let Some([a, b]) = self.rail {
            // Keep the loose corner on the same side of the upright even
            // when the tip overshoots on a reversal. Below the foot of the
            // wing, or past the last vane, it may swing underneath/around.
            let r = a.lerp(b, ((p.y - a.y) / (b.y - a.y).max(0.01)).clamp(0., 1.));
            let depth = if p.z > r.z {
                p.z - r.z
            } else {
                (r.z - 0.16 - p.z).max(0.)
            };
            let distance = Vec2::new(p.y - r.y, depth).length();
            let margin = (0.058 - distance).clamp(0., 0.026);
            if margin > 0. {
                shift.x = (r.x + margin - p.x).max(0.);
            }
        }
        let q = p + shift;
        for (j, &top) in self.seat.iter().enumerate() {
            let d = q - top;
            let span = if j == 0 { 0.192 } else { 0.204 };
            let cross = (d.x / span).powi(2) + (d.z / 0.142).powi(2);
            if cross < 1. && d.y > -0.15 {
                let arch = 0.098 * ((1. - cross).sqrt() - 1.);
                let margin = if j == 0 { 0.044 } else { 0.023 };
                shift.y = shift.y.max(arch + margin - d.y);
            }
        }
        shift
    }
}

fn brush(f: &Frame, p: Vec3) -> Contact {
    let mut hit = Contact::default();
    for &(c, r) in f.balls {
        hit.sphere(p - c, r + 0.018, 1.);
    }
    for &(a, b) in f.weapons {
        let ab = b - a;
        let t = ((p - a).dot(ab) / ab.length_squared().max(1e-8)).clamp(0., 1.);
        hit.sphere(p - a - ab * t, 0.052, 1.);
    }
    hit
}

impl Train {
    fn advance(&mut self, panel: &Panel, d: Drive, f: &Frame, cage: &Cage, out: &Palette) {
        let dt = f.dt;
        let width = panel.width();
        let trailing = pose(&out[2], centre(&cage.strips[5]));
        let v = self.last.map_or(Vec3::ZERO, |p| (trailing - p) / dt);
        self.last = Some(trailing);
        // The VAT already supplies the main sweep. Lag the trunk on a
        // lunge, not the selection root or a wall-time oscillation.
        let gust = Vec3::new(d.velocity.x, d.turn, d.velocity.z)
            .clamp(Vec3::new(-3., -11., -3.), Vec3::new(3., 11., 4.));
        let headroom = ((1.18 - trailing.y) * 4.8).clamp(0.18, 1.);
        let step = (dt * 120.).ceil().max(1.) as usize;
        let h = dt / step as f32;
        let alpha = 1. - (-h * 18.).exp();
        let rhythm = ((d.tag >> 14) & 1023) as f32 * (TAU / 1024.);
        let moving = d.tag >= 0xc000_0000;
        let side = f.score.id.wrapping_mul(2654435761) as f32 / u32::MAX as f32 * TAU;
        for _ in 0..step {
            self.wind = self.wind.lerp(gust, alpha);
            self.drag = self.drag.lerp(v.clamp_length_max(2.), alpha);
            let speed = (self.wind.z.abs() * 0.58).min(1.);
            let yaw = self.wind.y * 0.1;
            let lateral =
                (-0.17 * self.wind.x + 0.49 * yaw - 0.23 * self.drag.x).clamp(-0.58, 0.58);
            let mut lead = Vec3::ZERO;
            for (j, b) in self.links.iter_mut().enumerate() {
                let i = j % width;
                let t = (i + 1) as f32 / width as f32;
                let split = if panel.split {
                    if j < 3 { -1. } else { 1. }
                } else {
                    0.
                };
                let wave = if moving {
                    (rhythm - 3.6 * t + split * 0.93).sin() * speed
                } else {
                    0.
                };
                let pulse = (side + 4.8 * t + split) * 1.3;
                let combat = f.phase.map_or(0., |a| {
                    (a * std::f32::consts::PI).sin() * (a * TAU + pulse).sin()
                });
                let lift =
                    (0.29 * speed + 0.114 * yaw.abs()) * headroom + 0.135 * wave + 0.16 * combat
                        - 0.145 * self.drag.y;
                let curl = 0.035 * wave + 0.09 * combat + 0.045 * split * speed;
                let target =
                    Vec3::new(lift, lateral + curl, 0.21 * yaw + curl + 0.09 * wave) * t.sqrt();
                let target = if i == 0 {
                    target
                } else {
                    target.lerp(lead, 0.38)
                };
                let freq = 36. - 16. * t;
                b.rate += (target - b.angle) * (h * freq * freq) - b.rate * (1.27 * freq * h);
                b.angle += h * b.rate;
                lead = b.angle;
            }
        }
    }

    pub fn play(&mut self, panel: &Panel, d: Drive, f: &Frame, out: &mut Palette) {
        let cage = panel.sample(d.keys);
        let harness = Harness::new(&cage, out);
        let pocket = pocket::Pocket::new(f);
        let width = panel.width();
        if f.dt > 0. {
            self.advance(panel, d, f, &cage, out);
        }
        let mut previous = Vec3::ZERO;
        let mut carried = Vec3::ZERO;

        let decay = (-f.dt * 11.).exp();
        let catch = 1. - (-f.dt * 48.).exp();
        let mut last_fold = Vec3::ZERO;
        for (k, j) in ROWS.into_iter().enumerate() {
            let band = &cage.strips[k];
            let b = &mut self.links[k];
            let base = out[j];
            let pivot = centre(band);
            let point = pose(&base, pivot);
            if k % width == 0 {
                last_fold = Vec3::ZERO;
                previous = point + (pivot - centre(&cage.strips[k + 1])).clamp_length_max(0.105);
                carried = previous;
            }
            let a = b.angle;
            let fold = Quat::from_euler(EulerRot::YXZ, -a.y, a.x, a.z);
            let goal = carried + fold * (point - previous);

            let mut gather = b.gather * decay;
            let poise = |p| goal + fold * (pose(&base, p) - point);
            let mut repel = Contact::default();
            for s in band {
                let v = poise(s.position);
                let hit = pocket.query(v + gather);
                if hit.depth > repel.depth {
                    repel = hit;
                }
            }
            if f.dt > 0. {
                if repel.depth > 0. {
                    let mut push = repel.offset;
                    // A caught fold can ride up, but not through the rider.
                    push.y = push.y.max(-0.012);
                    push.z = push.z.min(0.035);
                    gather += catch * push;
                }
                gather = last_fold + (gather - last_fold).clamp_length_max(0.050);
                // Resolve the rider last, not before a neighbour is allowed
                // to push. Contact is one-sided; only release is damped.
                let mut avoid = Vec3::ZERO;
                for s in band {
                    let lift = harness.clearance(poise(s.position) + gather);
                    avoid.x = avoid.x.max(lift.x);
                    avoid.y = avoid.y.max(lift.y);
                    avoid.z = avoid.z.min(lift.z);
                }
                gather += avoid;
                let reach = 0.112 * ((k % width + 1) as f32 * 0.44).min(1.);
                b.gather = gather.clamp_length_max(reach);
            }
            last_fold = b.gather;
            let q = fold * Quat::from_xyzw(base[0], base[1], base[2], base[3]);
            let offset = goal + b.gather - q * pivot;
            out[j][..4].copy_from_slice(&q.to_array());
            out[j][4..7].copy_from_slice(&offset.to_array());
            previous = point;
            carried = goal;
        }
        if super::crosswise() {
            // Only the offline A/B trace needs a copy of the palette.
            let snapshot = if tracing_mantle() { Some(*out) } else { None };
            let surface = weft::Surface {
                f,
                pocket: &pocket,
                drive: d,
                cage: &cage,
                harness: &harness,
                width,
                wind: self.wind,
            };
            self.weft.play(&surface, out);
            if let Some(before) = snapshot {
                audit(panel, &surface, &before, out);
            }
        }
    }
}

// Compare both sets of byte weights on the very same animated points.
// Depth is a proxy-envelope measurement, not a triangle intersection count.
fn audit(panel: &Panel, surface: &weft::Surface<'_>, before: &Palette, out: &Palette) {
    let weft::Surface {
        f,
        drive: d,
        cage,
        harness,
        width,
        ..
    } = *surface;
    let mut own = [0f32; 2];
    let mut other = [0f32; 2];
    // Mean tip position relative to the saddle in thousandths of a tile.
    let mut edge = [Vec3::ZERO; 2];
    for (i, band) in cage.strips.iter().enumerate() {
        for s in band {
            let stitch = weft::Stitch::new(i, width, s);
            let p = s.position;
            let old = stitch.point(p, before, false);
            let new = stitch.point(p, out, true);
            for (index, goal) in [old, new].into_iter().enumerate() {
                let v = p.lerp(goal, out[2][7]);
                own[index] = own[index].max(harness.clearance(v).length());
                other[index] = other[index].max(brush(f, v).depth);
                if i == 5 {
                    edge[index] += (v - harness.seat[1]) * 200.;
                }
            }
        }
    }
    let tip = edge[1] - edge[0];
    let hems = weft::height(out, width);
    trace!(target:"empire_client::render::mantle",
        "{} {} {:.3} {:.3} {:.3} {:.3} {:.3} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2} {:.2}",
        f.score.id,d.tag&7,d.at.x,d.at.y,d.velocity.xz().length(),d.turn,f.phase.unwrap_or(-1.),
        own[0]*1000.,own[1]*1000.,other[0]*1000.,other[1]*1000.,tip.x,tip.y,tip.z,
        edge[0].x,edge[1].x,edge[0].y,edge[1].y,hems[0],hems[1]);
    // Optional exact replay for offline triangle checks on the issued mesh.
    trace!(target:"empire_client::render::lining","[{}, {:?}, {:?}, {:?}, {:?}, {:?}, {:?}, {:?}]",
        f.score.id, panel.name, d.keys, [out[1],out[2],out[14]], ROWS.map(|i|before[i]),ROWS.map(|i|out[i]),
        f.balls.iter().map(|(c,r)| c.extend(*r).to_array()).collect::<Vec<_>>(),
        f.weapons.iter().map(|(a,b)| [a.to_array(),b.to_array()]).collect::<Vec<_>>());
}
