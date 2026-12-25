//! Rein aids and recovery over the original mounted takes. The hand
//! closes first, the neck yields, the poll tucks. The rider absorbs a
//! witnessed loss of health at the seat, not at the weapon or hooves.
use super::{Palette, exchange::transform, smooth};
use bevy::prelude::*;

#[derive(Clone, Copy, Default)]
pub(super) struct Frame {
    pub id: u32,
    pub health: Option<i32>,
    pub phase: Option<f32>,
    pub opening: Option<Vec3>,
    pub turn: f32,
    pub dt: f32,
    pub reset: bool,
    pub steel: bool,
    pub pacing: bool,
}

#[derive(Default)]
pub(super) struct Reins {
    hp: Option<i32>,
    aid: Vec2,
    neck: Vec2,
    jaw: Vec2,
    blow: Vec2,
    brace: Vec2,
    rider: Vec2,
    settle: Vec2,
}

// Apply a rotation around a point already transported by the parent.
// Authored vertex motion stays inside that frame.
fn swivel(row: &mut [f32; 8], pivot: Vec3, q: Quat, delta: Vec3) {
    let hinge = point(row, pivot);
    transform(row, q, hinge - q * hinge + delta);
}

fn point(row: &[f32; 8], p: Vec3) -> Vec3 {
    Quat::from_xyzw(row[0], row[1], row[2], row[3]) * p + Vec3::from_slice(&row[4..])
}

fn take(t: f32) -> f32 {
    // Half-halt before the strike, offer the hand at reach, then gather.
    let set = smooth(0.02, 0.23, t) - smooth(0.31, 0.54, t);
    let gather = smooth(0.56, 0.70, t) - smooth(0.76, 0.99, t);
    set * 0.56 + gather * 0.94
}

impl Reins {
    pub fn hurt(&self, hp: Option<i32>) -> bool {
        matches!((self.hp, hp), (Some(old), Some(new)) if new < old)
    }

    fn advance(&mut self, f: Frame) {
        let Frame {
            id,
            dt,
            opening,
            health,
            ..
        } = f;
        // Only actors in the visible guard query can bias the deflection.
        // This is a cue, not knowledge of who dealt damage.
        let edge = opening.map_or(0., |p| (p.x * 4.).clamp(-1., 1.));
        let loss = self.hp.unwrap_or_default() - health.unwrap_or_default();
        if self.hurt(health) {
            let hit = 0.42 + 0.58 * smooth(0., 140., loss as f32);
            // Keep the previous pulse under sustained fire. Don't replay
            // the first frame of a flinch on every damage tick.
            self.blow = (self.blow + Vec2::new(-edge * hit, hit)).clamp(Vec2::NEG_X, Vec2::ONE);
            trace!(target:"empire_client::render::bridle", "hit {id} {loss} {edge}");
        }
        self.hp = health;
        let pressure = opening.map_or(0., |p| {
            smooth(1.14, 0.59, p.z - p.y) * smooth(0.43, 0.15, p.x.abs())
        });
        let prefer = if id.wrapping_mul(0x9e37_79b9) >> 31 == 0 {
            1.
        } else {
            -1.
        };
        let steer = (f.turn * 0.22).clamp(-1., 1.);
        let pull = f.phase.filter(|_| f.steel).map_or(0., take);
        let load = (0.38 * pressure + 0.37 * steer.abs() + 0.70 * pull).min(1.);
        let lateral = steer + pressure * (0.21 * prefer - 0.74 * edge) + 0.23 * pull * prefer;
        let follow = |rate: f32| 1. - (-rate * dt).exp();
        // Fast seat compression, slower torso lag, then a small forward
        // counter-movement. Filter all of them in seconds, not frames.
        let (last_brace, last_rider) = (self.brace, self.rider);
        // Integrate the decaying impulse through the first spring exactly:
        // a long display frame must not deliver a bigger blow.
        let fade = (-dt * 10.8).exp();
        let hold = (-dt * 24.).exp();
        self.brace = self.brace * hold + self.blow * ((fade - hold) * (24. / 13.2));
        self.blow *= fade;
        self.rider = self
            .rider
            .lerp((last_brace + self.brace) * 0.5, follow(19.));
        self.settle = self
            .settle
            .lerp((last_rider + self.rider) * 0.5, follow(8.));
        let ask = Vec2::new(lateral, load) + 0.66 * self.brace;
        self.aid = self
            .aid
            .lerp(ask.clamp(Vec2::NEG_X, Vec2::ONE), follow(30.));
        self.neck = self
            .neck
            .lerp(self.aid, follow(if f.pacing { 11. } else { 16. }));
        self.jaw = self.jaw.lerp(self.neck, follow(22.));
    }

    pub fn play(&mut self, f: Frame, out: &mut Palette) {
        let Frame {
            health, reset, dt, ..
        } = f;
        if reset || health.is_none() || self.hp.is_none() {
            *self = Self {
                hp: health,
                ..default()
            };
        } else if dt > 0. {
            self.advance(f);
        }
        let compression = self.brace - self.settle * 0.38;
        let lag = self.rider - self.settle * 0.87;
        let sink = Vec3::new(
            0.031 * compression.x,
            -0.043 * compression.y,
            -0.038 * compression.y,
        );
        let seat = Vec3::from_slice(&out[1][4..]) + Vec3::Y * 0.866;
        let torso = Quat::from_euler(EulerRot::YXZ, lag.x * 0.14, -lag.y * 0.40, -lag.x * 0.31);
        let d = seat - torso * seat + sink;
        for i in [2, 3, 14, 15] {
            transform(&mut out[i], torso, d);
        }
        // The eyes return to the line before the shoulders unwind.
        swivel(
            &mut out[3],
            Vec3::Y * 1.10,
            Quat::from_rotation_x(0.20 * lag.y),
            Vec3::ZERO,
        );
        transform(&mut out[1], Quat::IDENTITY, sink);

        // Shorten the rein with a closing elbow. Keep a relaxed wrist;
        // the authored hand and the knot share exactly the same transform.
        let pull = self.aid.y;
        let lead = self.aid.x;
        out[9] = out[2];
        let wrist = Quat::from_euler(EulerRot::YXZ, 0.15 * lead, -0.122 * pull, 0.05 * lead);
        let hand = Vec3::new(0.013 * lead, 0.006 * pull, -0.024 * pull);
        swivel(&mut out[9], Vec3::new(0.142, 0.976, 0.062), wrist, hand);

        let reach = if f.pacing { 0.72 } else { 1. };
        let startle = self.brace - 0.85 * self.settle;
        let bend = Vec3::new(
            -0.086 * self.neck.y - 0.23 * startle.y,
            0.176 * self.neck.x + 0.13 * startle.x,
            -0.052 * self.neck.x,
        ) * reach;
        out[7] = out[1];
        swivel(
            &mut out[7],
            Vec3::new(0., 0.736, 0.262),
            Quat::from_euler(EulerRot::YXZ, bend.y, bend.x, bend.z),
            Vec3::ZERO,
        );
        out[8] = out[7];
        let poll = if f.pacing {
            Vec3::new(0., 1.015, 0.786)
        } else {
            Vec3::new(0., 1.012, 0.558)
        };
        swivel(
            &mut out[8],
            poll,
            Quat::from_euler(
                EulerRot::YXZ,
                self.jaw.x * 0.063,
                0.196 * self.jaw.y + 0.14 * lag.y,
                -0.034 * self.jaw.x,
            ),
            Vec3::ZERO,
        );
        // Midspan slack comes out under tension, never at the bit or fist.
        let a = out[8];
        let b = out[9];
        let q = |v: [f32; 8]| Quat::from_xyzw(v[0], v[1], v[2], v[3]);
        let mid = Vec3::new(0., 0.876, 0.394);
        let rot = q(a).lerp(q(b), 0.5);
        let offset = (point(&a, mid) + point(&b, mid)) * 0.5 - rot * mid + Vec3::Y * (0.022 * pull);
        out[13][..4].copy_from_slice(&rot.to_array());
        out[13][4..7].copy_from_slice(&offset.to_array());
        if bevy::log::tracing::enabled!(target:"empire_client::render::bridle", bevy::log::Level::TRACE)
        {
            let fist = Vec3::new(0.073, 0.952, 0.202);
            let check = point(&out[9], fist) - point(&out[2], fist);
            trace!(target:"empire_client::render::bridle", "aid {} {} {} {} {} {} {} {}",
                f.id, pull, lead, bend.y, bend.x, check.length(), sink.y, -lag.y * 0.40);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample(r: &mut Reins, frame: Frame) -> Palette {
        let mut p = Palette::default();
        for row in &mut p[..16] {
            row[3] = 1.;
            row[7] = 1.;
        }
        p[16][0] = 0.032;
        p[17][6] = -0.052;
        r.play(frame, &mut p);
        assert_eq!(p[16][0], 0.032);
        assert_eq!(p[17][6], -0.052);
        for i in [1, 2, 3, 7, 8, 9, 13, 15] {
            let q = p[i];
            assert!(q.iter().all(|v| v.is_finite()));
            assert!((Vec4::from_slice(&q).length_squared() - 1.).abs() < 0.00001);
        }
        assert_eq!(p[2], p[15], "the weapon must stay on its hand");
        let hip = Vec3::Y * 0.866;
        assert!(point(&p[2], hip).distance(point(&p[1], hip)) < 1e-5);
        p
    }

    #[test]
    fn rider_absorbs_only_observed_loss_then_recovers_without_replaying_it() {
        let mut peaks = vec![];
        for fps in [30, 60, 144] {
            let mut r = Reins::default();
            let mut f = Frame {
                id: 7,
                health: Some(900),
                dt: 1. / fps as f32,
                ..default()
            };
            sample(&mut r, f);
            f.health = Some(940);
            assert_eq!(sample(&mut r, f)[1][5], 0.);
            f.health = Some(800);
            let mut deepest = 0.;
            let mut tilt = 0.;
            let (mut at_seat, mut at_shoulder) = (0, 0);
            for i in 0..fps {
                let p = sample(&mut r, f);
                if -p[1][5] > deepest {
                    deepest = -p[1][5];
                    at_seat = i;
                }
                if -p[2][0] > tilt {
                    tilt = -p[2][0];
                    at_shoulder = i;
                }
                let again = sample(&mut r, Frame { dt: 0., ..f });
                assert_eq!(again, p);
            }
            assert!(at_shoulder > at_seat);
            assert!((0.015..0.03).contains(&deepest));
            assert!((0.033..0.10).contains(&tilt));
            assert!(sample(&mut r, f)[1][5].abs() < 0.0001);
            peaks.push(deepest);
            f.health = Some(630);
            sample(&mut r, f);
            f.health = None;
            assert_eq!(sample(&mut r, f)[1][5], 0.);
            f.health = Some(210);
            assert_eq!(sample(&mut r, f)[1][5], 0.);
        }
        assert!((peaks[0] - peaks[2]).abs() < 0.0015);
    }

    #[test]
    fn half_halt_leads_the_poll_and_gives_back_on_extension() {
        let mut r = Reins::default();
        let mut f = Frame {
            id: 22,
            health: Some(1000),
            dt: 1. / 60.,
            steel: true,
            phase: Some(0.73),
            opening: Some(Vec3::new(0.18, 0.14, 0.76)),
            ..default()
        };
        sample(&mut r, f);
        sample(&mut r, f);
        assert!(r.aid.y > r.neck.y && r.neck.y > r.jaw.y);
        let mut p = Palette::default();
        for _ in 0..20 {
            p = sample(&mut r, f);
        }
        let knot = Vec3::new(0.074, 0.95, 0.21);
        let bit = Vec3::new(0.04, 0.82, 0.66);
        assert!(point(&p[9], knot).z < knot.z - 0.012);
        assert!(point(&p[8], bit).x < bit.x - 0.016);
        assert!(point(&p[8], bit).z < bit.z - 0.02);
        f.phase = Some(0.56);
        f.opening = None;
        for _ in 0..30 {
            sample(&mut r, f);
        }
        assert!(r.aid.length() < 1e-4 && r.jaw.length() < 0.004);
    }
}
