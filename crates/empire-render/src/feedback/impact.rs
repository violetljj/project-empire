//! Transient contact feedback. Track observed health per *render entity*, not per simulation
//! ID: actors coming into sight, respawning or changing hands establish a fresh baseline.
//! The leading bar edge is always authoritative. Only the exposed sliver lingers.
use bevy::prelude::*;

const GLINT: f32 = 0.32;
const DELAY: f32 = 0.075;
const SHRINK: f32 = 0.37;

pub(crate) struct Impact {
    hp: i32,
    peak: f32,
    pub(crate) last: f32,
    contact: Vec3,
    weight: f32,
    glint_start: f32,
}

impl Impact {
    pub(crate) fn initial(hp: i32) -> Self {
        Self { hp, peak: hp as f32, last: f32::NEG_INFINITY, contact: Vec3::ZERO, weight: 0., glint_start: f32::NEG_INFINITY }
    }

    pub(crate) fn observe(&mut self, hp: i32, hurt_at: f32, at: Vec3) {
        if hp < self.hp {
            // Consecutive strikes strip one continuous sliver; a burst does not
            // rewind an earlier loss or cause a flash on every simulation tick.
            self.peak = self.tail(hurt_at);
            self.last = hurt_at;
            if hurt_at - self.glint_start >= GLINT {
                self.weight = ((self.hp - hp) as f32 / 185.).clamp(0., 1.);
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

    /// Catch the lit edge of armour once, then let a few small fragments
    /// fall in world space. The observed HP delta, not the unit type, sets
    /// the weight; no attacker direction is inferred from hidden orders.
    pub(crate) fn glints(
        &self,
        id: u32,
        now: f32,
        camera: &GlobalTransform,
        mut line: impl FnMut(Vec3, Vec3, Color, Color),
    ) {
        let age = now - self.glint_start;
        if !(0.0..GLINT).contains(&age) {
            return;
        }
        let strength = self.weight;
        let phase = (id.wrapping_mul(2654435761) >> 22) as f32 * 0.00614;
        let side = if phase.cos() < 0. { -1. } else { 1. };
        let across = camera.right().as_vec3() * side;
        let up = camera.up().as_vec3();
        let size = 0.57 + 0.43 * strength;
        let edge = Color::srgb(1., 0.955, 0.78);
        let brass = Color::srgb(0.98, 0.58, 0.23);

        // Just in front of the lit surface. This offset is along the
        // camera ray: the contact point doesn't slide sideways on screen.
        let centre = self.contact + camera.back().as_vec3() * 0.38;
        if age < 0.125 {
            let t = age / 0.125;
            let along = (across * 0.74 + up * 0.67) * size;
            let tip = centre + along * (0.1 + t * 0.16);
            let shine = (1.0 - t * t) * size;
            line(tip - along * 0.42, tip, brass.with_alpha(0.), edge.with_alpha(shine));
            line(tip, tip + along * 0.20, edge.with_alpha(shine), brass.with_alpha(0.));
        }

        let t = age + 0.032;
        let fade = (1. - (age / GLINT).powi(2)).powi(2) * size;
        for (i, (spread, rise)) in [(2.62, 2.17), (-1.94, 1.48), (0.89, 3.34)].into_iter().enumerate() {
            if i == 2 && strength < 0.48 {
                break;
            }
            let skew = (phase + 2.31 * i as f32).sin();
            let velocity = (across * spread + Vec3::Y * (rise + 0.41 * skew)) * size;
            let path = |s: f32| centre + (velocity - Vec3::Y * (10.3 * s)) * s;
            line(
                path((t - 0.088).max(0.)),
                path(t),
                brass.with_alpha(0.12 * fade),
                edge.with_alpha(fade),
            );
        }
    }
}

#[test]
fn partial_health_on_first_sight_is_not_an_impact_and_a_second_hit_does_not_rewind_the_first() {
    let mut hit = Impact::initial(770);
    assert_eq!(hit.tail(0.), 770.);
    hit.glints(1, 0., &GlobalTransform::IDENTITY, |_, _, _, _| panic!("no flash on initial observation"));
    hit.observe(420, 0., Vec3::X);
    let half = hit.tail(0.21);
    assert!(half < 770. && half > 420.);
    hit.observe(320, 0.21, Vec3::Z);
    assert!((hit.tail(0.21) - half).abs() < 0.01);
    assert_eq!(hit.contact, Vec3::X);
    assert_eq!(hit.tail(1.), 320.);
    hit.observe(490, 1., Vec3::ZERO);
    assert_eq!(hit.tail(1.), 490.);
    hit.glints(1, 1., &GlobalTransform::IDENTITY, |_, _, _, _| panic!("no flash on healing"));
}

#[test]
fn a_heavy_contact_reaches_farther_then_settles_even_if_the_unit_moves() {
    let reach = |damage, now| {
        let mut hit = Impact::initial(1000);
        hit.observe(1000 - damage, 2., Vec3::ZERO);
        hit.observe(1000 - damage, 2., Vec3::splat(12.));
        let mut tips = Vec::new();
        hit.glints(34, now, &GlobalTransform::IDENTITY, |_, b, _, _| tips.push(b.truncate().length()));
        tips.into_iter().fold(0.0_f32, f32::max)
    };
    assert!(reach(225, 2.18) > reach(25, 2.18) * 1.4);
    assert!(reach(225, 2.18) < 0.86);
    assert_eq!(reach(225, 2.34), 0.);
}
