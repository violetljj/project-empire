//! Collected work. Support is defined in world space. A planted hoof
//! cannot move just because the lance, the swing key or the rider turns.
//! The animator supplies a desired footprint; only a free leg can take it.
use super::super::exchange;
use super::{Palette, Stance, axes, smooth};
use bevy::prelude::*;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Beat {
    Yield,    // lateral: near fore opens, diagonal crosses after it
    ReinBack, // reverse: hind leads, fore follows without dragging
    Change,   // pivot: replace the long outside diagonal under the body
    Bind,     // close forward, load the forehand and check
}

#[derive(Clone, Copy)]
struct Swing {
    beat: Beat,
    lead: usize,
    age: f32,
    span: f32,
    from: [Vec2; 2],
    toe: [Vec2; 2],
}

#[derive(Default)]
pub(super) struct School {
    pub(super) active: bool,
    next: usize,
    swing: Option<Swing>,
    speed: Vec2,
    turn: f32,
    weight: Vec3,
    tilt: Vec2,
}

pub(super) struct Contact {
    pub id: u32,
    pub phase: Option<f32>,
    pub melee: bool,
    pub right: Vec2,
    pub delta: Vec2,
    pub dt: f32,
    pub home: [Vec3; 4],
    pub feet: [Vec3; 4],
}

fn local(right: Vec2, v: Vec2) -> Vec2 {
    Vec2::new(v.dot(right), v.dot(right.perp()))
}

// Offsets from the individual's actual four contact marks. Separate
// anticipation, meet, give and collect; don't loop a reversed walk.
fn intent(c: &Contact) -> Vec2 {
    let Some(t) = c.phase.filter(|_| c.melee) else {
        return Vec2::ZERO;
    };
    let side = if c.id.wrapping_mul(0x9e37_79b9) >> 31 == 0 {
        1.
    } else {
        -1.
    };
    let feint = smooth(0.06, 0.24, t) - smooth(0.29, 0.53, t);
    let meet = smooth(0.28, 0.46, t) - smooth(0.57, 0.72, t);
    let give = smooth(0.57, 0.73, t) - smooth(0.81, 0.98, t);
    Vec2::new(
        side * (0.066 * feint - 0.027 * give),
        0.080 * meet - 0.064 * give,
    )
}

impl School {
    fn lift(&mut self, c: &Contact, error: [Vec2; 4], drift: [Vec2; 4]) {
        // Pre-load the opposite pair before the current support runs out
        // of reach. Use actual angular velocity, not just actor velocity.
        let mut best = 0.039_f32.powi(2);
        let mut toe = None;
        for i in 0..4 {
            let pair = i.min(3 - i);
            let projected = error[i] + (drift[i] * 0.048).clamp_length_max(0.066);
            let cost = projected.length_squared() * if pair == self.next { 1.45 } else { 1. };
            if cost > best {
                best = cost;
                toe = Some(i);
            }
        }
        let Some(i) = toe else { return };
        let pair = i.min(3 - i);
        let d = local(c.right, error[i] + drift[i] * 0.044);
        let beat = if self.turn.abs() > 0.78 {
            Beat::Change
        } else if d.x.abs() > d.y.abs() * 1.05 {
            Beat::Yield
        } else if d.y < -0.02 {
            Beat::ReinBack
        } else {
            Beat::Bind
        };
        let lead = match beat {
            Beat::ReinBack => 3 - pair,
            Beat::Yield if (pair == 0) != (d.x > 0.) => 3 - pair,
            Beat::Change => i,
            _ => pair,
        };
        let tempo = match beat {
            Beat::Yield => 0.158,
            Beat::ReinBack => 0.173,
            Beat::Bind => 0.140,
            Beat::Change => 0.126,
        };
        let rate = self.speed.length() + 0.38 * self.turn.abs();
        let span = (tempo / (1. + rate * 1.48)).max(0.064);
        self.next = 1 - pair;
        self.swing = Some(Swing {
            beat,
            lead,
            span,
            age: 0.,
            from: [Vec2::ZERO; 2],
            toe: [lead, 3 - lead].map(|j| {
                // Lead the next support in world axes. At high speed
                // leave room for a whole diagonal transfer after landing.
                (drift[j] * (0.84 * span)).clamp_length_max(0.113)
            }),
        });
        trace!(target:"empire_client::render::riding","step {} {:?} {} {}", c.id, beat, lead, span);
    }

    fn balance(&mut self, c: &Contact, stance: Vec2, body: Vec2, pulse: f32, out: &mut Palette) {
        let dt = c.dt;
        let pressure = body * 0.45 + stance * 0.26;
        let sink = -0.012 * pulse - 0.010 * (self.speed.length() * 2.).min(1.);
        let seat = Vec3::new(pressure.x, sink, pressure.y);
        self.weight = self.weight.lerp(seat, 1. - (-dt * 24.).exp());
        // The saddle and pelvis follow the trunk. The rider balances
        // from the hip, with the rein hand, weapon and wrists kept rigid.
        let v = local(c.right, self.speed);
        let target = Vec2::new(
            (-0.74 * body.y + 0.046 * v.y + pulse * 0.016).clamp(-0.074, 0.074),
            (0.65 * stance.x - 0.036 * v.x + 0.009 * self.turn).clamp(-0.072, 0.072),
        );
        self.tilt = self.tilt.lerp(target, 1. - (-dt * 17.).exp());
        let q = Quat::from_euler(
            EulerRot::YXZ,
            (self.turn * 0.018).clamp(-0.09, 0.09),
            self.tilt.x,
            self.tilt.y,
        );
        let hip = Vec3::Y * 0.866;
        let shift = self.weight + hip - q * hip;
        for i in [2, 3, 7, 8, 9, 13, 14, 15] {
            exchange::transform(&mut out[i], q, shift);
        }
        out[1][4..7].copy_from_slice(&self.weight.to_array());
    }
}

impl Stance {
    pub(super) fn collect(&mut self, c: Contact, rows: &mut Palette) {
        let Contact {
            dt,
            right,
            delta,
            home,
            feet,
            ..
        } = c;
        let turn = right - self.right;
        let school = &mut self.school;
        let first = !school.active;
        if first {
            school.active = true;
            school.next = (c.id & 1) as usize;
            self.step = None;
            self.lift = [0.; 4];
            // Do not bring full canter reach into the first collected step.
            for d in &mut self.offsets {
                *d = d.clamp_length_max(0.064);
            }
        }
        let filt = if first { 1. } else { 1. - (-dt * 48.).exp() };
        school.speed = school.speed.lerp((delta / dt).clamp_length_max(3.8), filt);
        school.turn = school
            .turn
            .lerp((right.perp_dot(self.right) / dt).clamp(-13., 13.), filt);
        let drift = home.map(|p| school.speed + axes(right, Vec2::new(p.z, -p.x)) * school.turn);
        // Real displacement wins over a flourish when being crowded.
        let pressure = school.speed.length() + 0.38 * school.turn.abs();
        let body = intent(&c) * (1. - smooth(0.25, 1.0, pressure));
        let targets = std::array::from_fn::<_, 4, _>(|i| {
            let fore = i < 2;
            let step = if fore {
                body
            } else {
                body * Vec2::new(0.84, 0.64)
            };
            axes(right, step)
        });
        let travel = home.map(|p| delta + axes(turn, p.xz()));
        let old = self.offsets;
        let was_up = self.lift;
        for (i, d) in self.offsets.iter_mut().enumerate() {
            *d = (*d - travel[i]).clamp_length_max(0.155);
        }
        if school.swing.is_none() {
            let error = std::array::from_fn(|i| targets[i] - self.offsets[i]);
            school.lift(&c, error, drift);
            if let Some(s) = &mut school.swing {
                s.from = [self.offsets[s.lead], self.offsets[3 - s.lead]];
            }
        }
        self.lift = [0.; 4];
        let mut pulse = 0_f32;
        if let Some(s) = &mut school.swing {
            let prior = s.age;
            let lag = if s.beat == Beat::Yield { 0.19 } else { 0.085 };
            s.age += dt;
            for (j, i) in [s.lead, 3 - s.lead].into_iter().enumerate() {
                // Once the lead lands it is a support, even during the
                // last part of its partner's swing. Never re-aim it.
                if j == 0 && prior >= s.span * (1. - lag) {
                    continue;
                }
                if prior > 0. {
                    s.from[j] -= travel[i];
                }
                let u = ((s.age / s.span - j as f32 * lag) / (1. - lag)).clamp(0., 1.);
                let roll = smooth(0., 1., u);
                let arc = 4. * roll * (1. - roll);
                let sign = if i % 2 == 0 { 1. } else { -1. };
                let (out, sweep, high) = match s.beat {
                    Beat::Yield => (0.032 * sign, 0.012, 0.056),
                    Beat::ReinBack => (0.011 * sign, -0.026, 0.043),
                    Beat::Change => (0.017 * sign, if i < 2 { 0.020 } else { -0.009 }, 0.064),
                    Beat::Bind => (0.009 * sign, 0.028, 0.051),
                };
                let aim = targets[i] + s.toe[j];
                self.offsets[i] = (s.from[j].lerp(aim, roll)
                    + axes(right, Vec2::new(out, sweep)) * arc)
                    .clamp_length_max(0.155);
                self.lift[i] = arc * high * if i < 2 { 1. } else { 0.79 };
                pulse = pulse.max(arc);
            }
            if s.age >= s.span {
                school.swing = None;
            }
        }
        let stance = local(right, self.offsets.iter().copied().sum::<Vec2>()) * 0.25;
        school.balance(&c, stance, body, pulse, rows);
        if c.phase.is_some()
            && !first
            && bevy::log::tracing::enabled!(target:"empire_client::render::foot",bevy::log::Level::TRACE)
        {
            for i in 0..4 {
                if was_up[i] == 0. && self.lift[i] == 0. {
                    // Track contact motion, excluding the swing inside
                    // the source animation, just as the legacy probe did.
                    let kept = travel[i] + self.offsets[i] - old[i];
                    trace!(target:"empire_client::render::foot","plant true {} {}",travel[i].length(),kept.length());
                }
            }
        }
        // Remove the baked displacement only from the lower limb. This
        // includes the vertical component: never play both lifts at once.
        for i in 0..4 {
            let d = local(right, self.offsets[i]);
            let correction = home[i] - feet[i] + Vec3::new(d.x, self.lift[i], d.y);
            let k = 4 * (i % 2);
            rows[16 + i / 2][k..k + 3].copy_from_slice(&correction.to_array());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::{PoseClock, score};
    use bevy::mesh::MeshTag;

    #[test]
    fn four_takes_are_selected_from_foot_errors_not_unit_types() {
        for (dir, turn, want) in [
            (Vec2::X, 0., Beat::Yield),
            (-Vec2::Y, 0., Beat::ReinBack),
            (Vec2::Y, 0., Beat::Bind),
            (Vec2::X, 2., Beat::Change),
        ] {
            let mut school = School { turn, ..default() };
            let c = Contact {
                id: 3,
                phase: Some(0.5),
                melee: true,
                right: Vec2::X,
                delta: Vec2::ZERO,
                dt: 1. / 60.,
                home: default(),
                feet: default(),
            };
            school.lift(&c, [dir * 0.08; 4], [Vec2::ZERO; 4]);
            let s = school.swing.expect("beat");
            assert_eq!(s.beat, want);
            if want == Beat::ReinBack {
                assert!(s.lead >= 2);
            }
        }
    }

    #[test]
    fn four_shoes_keep_two_contacts_and_the_grip_stays_on_the_saddle_frame() {
        for fps in [30, 60, 144] {
            for name in ["v2_knight_west_europe", "v2_camel_rider_desert_oasis"] {
                let mut clock = PoseClock::new(MeshTag::new(3));
                clock.score.marks = score::guide(name);
                clock.score.steel = true;
                let mut stance = Stance::default();
                let mut old = [Vec3::ZERO; 4];
                let mut high = [true; 4];
                let mut moved = [false; 4];
                let mut loss = 0.;
                let dt = 1. / fps as f32;
                for frame in 0..=3 * fps {
                    let t = frame as f32 * dt;
                    let phase = (t / 1.5).fract();
                    let foot = super::super::super::hooves::read(&clock, 3, phase).expect("marks");
                    let gait = super::super::Gait {
                        mounted: true,
                        attack: 3,
                        strike: Some(phase),
                        ..default()
                    };
                    let mut rows = Palette::default();
                    for r in &mut rows[..16] {
                        r[3] = 1.;
                        r[7] = 1.;
                    }
                    let at =
                        Transform::from_xyz(0.096 * (3.9 * t).sin(), 0., 0.092 * (5. * t).sin())
                            .with_rotation(Quat::from_rotation_y(0.50 * (2.4 * t).sin()));
                    stance.update(&at, gait, &clock, dt, frame == 0, &mut rows);
                    let mut count = 0;
                    for i in 0..4 {
                        let d = Vec3::from_slice(&rows[16 + i / 2][(i % 2) * 4..]);
                        let p = at.transform_point(foot[i] + d);
                        let up = stance.lift[i] > 0.;
                        if !up {
                            count += 1;
                            if !high[i] {
                                loss += p.xz().distance(old[i].xz());
                            }
                            assert!(p.y.abs() < 0.014);
                        }
                        moved[i] |= p.y > 0.033;
                        old[i] = p;
                        high[i] = up;
                    }
                    assert!(count >= 2);
                    let hip = Vec3::Y * 0.866;
                    let seat = hip + Vec3::from_slice(&rows[1][4..]);
                    for joint in [2, 7, 8, 9, 13, 14, 15] {
                        let r = rows[joint];
                        let q = Quat::from_xyzw(r[0], r[1], r[2], r[3]);
                        assert!((q * hip + Vec3::from_slice(&r[4..])).distance(seat) < 1e-5);
                        assert_eq!(r, rows[2]);
                    }
                    let saved = rows;
                    stance.update(&at, gait, &clock, 0., false, &mut rows);
                    assert_eq!(rows, saved);
                }
                assert!(moved.iter().all(|m| *m));
                assert!(loss < 0.01, "{name} {fps} {loss}");
            }
        }
    }
}
