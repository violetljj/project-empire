//! Rein aids and recovery over the original mounted takes. The hand
//! closes first, the neck yields, the poll tucks. The mounted VAT already
//! carries the rider's load; never apply a second torso reaction in close-up.
use super::{Palette, exchange::transform, smooth};
use bevy::prelude::*;

#[derive(Clone, Copy, Default)]
pub(super) struct Frame {
    pub id: u32,
    pub strain: Vec3,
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
    aid: Vec2,
    neck: Vec2,
    jaw: Vec2,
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
    fn advance(&mut self, f: Frame) {
        let Frame {
            id,
            dt,
            opening,
            strain,
            ..
        } = f;
        let edge = opening.map_or(0., |p| (p.x * 4.).clamp(-1., 1.));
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
        // Follow the same witnessed load as the distant silhouette.
        // No HP timer, spring or additional release edge at a LOD change.
        let gather = Vec2::new(0.90 * strain.x, 7. * strain.y);
        let ask = Vec2::new(lateral, load) + gather;
        self.aid = self
            .aid
            .lerp(ask.clamp(Vec2::NEG_X, Vec2::ONE), follow(30.));
        self.neck = self
            .neck
            .lerp(self.aid, follow(if f.pacing { 11. } else { 16. }));
        self.jaw = self.jaw.lerp(self.neck, follow(22.));
    }

    pub fn play(&mut self, f: Frame, out: &mut Palette) {
        if f.reset {
            *self = Self::default();
        } else if f.dt > 0. {
            self.advance(f);
        }

        // Shorten the rein with a closing elbow. Keep a relaxed wrist;
        // the authored hand and the knot share exactly the same transform.
        let pull = self.aid.y;
        let lead = self.aid.x;
        out[9] = out[2];
        let wrist = Quat::from_euler(EulerRot::YXZ, 0.15 * lead, -0.122 * pull, 0.05 * lead);
        let hand = Vec3::new(0.013 * lead, 0.006 * pull, -0.024 * pull);
        swivel(&mut out[9], Vec3::new(0.142, 0.976, 0.062), wrist, hand);

        let reach = if f.pacing { 0.72 } else { 1. };
        let startle = Vec2::new(0.71 * f.strain.x, 5.7 * f.strain.y);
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
                0.196 * self.jaw.y,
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
                f.id, pull, lead, bend.y, bend.x, check.length(), -f.strain.y, f.strain.z);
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
    fn the_reins_follow_a_load_without_striking_the_rider_a_second_time() {
        for fps in [30, 60, 144] {
            let mut r = Reins::default();
            let mut f = Frame {
                id: 7,
                strain: Vec3::new(0.04, 0.022, -0.11),
                dt: 1. / fps as f32,
                ..default()
            };
            let held = sample(&mut r, f);
            assert!(r.aid.y > 0.);
            assert_eq!(held[1], held[2]);
            assert_eq!(held[1][5], 0.);
            assert_eq!(held, sample(&mut r, Frame { dt: 0., ..f }));
            f.strain = Vec3::ZERO;
            for _ in 0..fps {
                let old = r.aid;
                let p = sample(&mut r, f);
                assert!(r.aid.y >= 0. && r.aid.y <= old.y);
                assert_eq!(p[1], p[2]);
            }
            assert!(r.jaw.length() < 0.0001);
        }
    }

    #[test]
    fn half_halt_leads_the_poll_and_gives_back_on_extension() {
        let mut r = Reins::default();
        let mut f = Frame {
            id: 22,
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
