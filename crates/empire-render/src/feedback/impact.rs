//! Transient contact feedback. Track observed health per *render entity*, not per simulation
//! ID: actors coming into sight, respawning or changing hands establish a fresh baseline.
//! The leading bar edge is always authoritative. Only the exposed sliver lingers.
use bevy::prelude::*;

const GLINT: f32 = 0.235;
const DELAY: f32 = 0.075;
const SHRINK: f32 = 0.37;

pub(crate) struct Impact {
    hp: i32,
    peak: f32,
    pub(crate) last: f32,
    contact: Vec3,
    glint_start: f32,
}

impl Impact {
    pub(crate) fn initial(hp: i32) -> Self {
        Self { hp, peak: hp as f32, last: f32::NEG_INFINITY, contact: Vec3::ZERO, glint_start: f32::NEG_INFINITY }
    }

    pub(crate) fn observe(&mut self, hp: i32, hurt_at: f32, at: Vec3) {
        if hp < self.hp {
            // Consecutive strikes strip one continuous sliver; a burst does not
            // rewind an earlier loss or cause a flash on every simulation tick.
            self.peak = self.tail(hurt_at);
            self.last = hurt_at;
            if hurt_at - self.glint_start >= GLINT {
                self.contact = at;
                self.glint_start = hurt_at;
            }
        } else if hp > self.hp {
            self.peak = hp as f32;
        }
        self.hp = hp;
    }

    /// Displayed trailing edge, in permille. It cannot cross the actual HP edge.
    pub(crate) fn tail(&self, now: f32) -> f32 {
        let x = ((now - self.last - DELAY) / SHRINK).clamp(0., 1.);
        self.hp as f32 + (self.peak - self.hp as f32) * (1. - x * x * (3. - 2. * x))
    }

    /// Three flecks of warm light, briefly catching at the contact and falling away.
    /// Ballistic paths are evaluated at absolute age; a moving actor cannot drag them.
    pub(crate) fn glints(&self, id: u32, now: f32, mut line: impl FnMut(Vec3, Vec3, Color, Color)) {
        let age = now - self.glint_start;
        if !(0.0..GLINT).contains(&age) {
            return;
        }
        let phase = id.wrapping_mul(2654435761) >> 22;
        for (i, rise) in [1.25, 0.53, 1.73].into_iter().enumerate() {
            let t = age + 0.029;
            let dir = Vec2::from_angle(phase as f32 * 0.00614 + 2.21 * i as f32);
            let velocity = Vec3::new(dir.x * 1.75, rise, dir.y * 1.75);
            let path = |s: f32| self.contact + (velocity - Vec3::Y * (10.8 * s)) * s;
            let fade = (1. - age / GLINT).powi(2);
            line(
                path((t - 0.068).max(0.)),
                path(t),
                Color::srgba(0.93, 0.43, 0.11, 0.14 * fade),
                Color::srgba(1., 0.87, 0.55, fade),
            );
        }
    }
}

#[test]
fn partial_health_on_first_sight_is_not_an_impact_and_a_second_hit_does_not_rewind_the_first() {
    let mut hit = Impact::initial(770);
    assert_eq!(hit.tail(0.), 770.);
    hit.glints(1, 0., |_, _, _, _| panic!("no flash on initial observation"));
    hit.observe(420, 0., Vec3::X);
    let half = hit.tail(0.21);
    assert!(half < 770. && half > 420.);
    hit.observe(320, 0.21, Vec3::Z);
    assert!((hit.tail(0.21) - half).abs() < 0.01);
    assert_eq!(hit.contact, Vec3::X);
    assert_eq!(hit.tail(1.), 320.);
    hit.observe(490, 1., Vec3::ZERO);
    assert_eq!(hit.tail(1.), 490.);
    hit.glints(1, 1., |_, _, _, _| panic!("no flash on healing"));
}
