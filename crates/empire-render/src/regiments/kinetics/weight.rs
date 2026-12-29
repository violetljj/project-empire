//! An observed loss loads the upper body. The angular displacement dies
//! away on the SAME side of rest; there is no knockback at the root.
use super::rise;
use bevy::prelude::*;

#[derive(Default)]
pub(super) struct Wound {
    started: f32,
    last: f32,
    force: f32,
    from: Vec3,
    load: Vec3,
    guard: f32,
}

impl Wound {
    pub fn absorb(&mut self, now: f32, loss: i32, braced: bool, push: Option<Vec2>, id: u32) {
        // HP is in permille. A few points of attrition are not an axe blow.
        let force =
            (0.055 + 0.945 * rise(loss as f32, 0., 225.).sqrt()) * if braced { 0.63 } else { 1. };
        let quiet = now - self.last;
        self.last = now;
        if self.force > 0. && quiet < 0.36 && force <= self.force + 0.17 {
            // A continuous flight of arrows is ONE flinch. Keep the first
            // direction and finish recovery, even under sustained fire.
            return;
        }
        // A heavier hit can deepen the load from the current pose.
        self.from = self.sample(now);
        self.started = now;
        self.guard = 0.;
        self.force = force;
        // No witnessed direction: tuck behind a shoulder instead of
        // implying an attacker in front of a unit shot in the back.
        let direction = push.unwrap_or_else(|| {
            let side = if id.wrapping_mul(0x9e37_79b9) >> 31 == 0 {
                1.
            } else {
                -1.
            };
            Vec2::new(0.36 * side, 0.53)
        });
        self.load = Vec3::new(0.18 * direction.x, 0.034, 0.185 * direction.y) * force;
    }

    // X and Z are rotations at the waist, Y is absolute knee travel in
    // authoring units, NOT a scale. The shoulders give first. The knees
    // remain loaded while the shoulders right themselves.
    pub fn sample(&self, now: f32) -> Vec3 {
        let t = now - self.started;
        let end = 0.41 + 0.21 * self.force;
        if self.force == 0. || !(0.0..end).contains(&t) {
            return Vec3::ZERO;
        }
        let turn = rise(t, 0., 0.102);
        let seat = rise(t, 0.014, 0.152);
        let hold = 0.124 + 0.069 * self.force;
        let recover = 1. - rise(t, hold, end - 0.079);
        let stand = 1. - rise(t, hold + 0.082, end);
        let loaded = self.from + (self.load - self.from) * Vec3::new(turn, seat, turn);
        loaded * Vec3::new(recover, stand, recover)
    }

    pub fn receive(&mut self, load: Vec3, mounted: bool, committed: f32, reduced: bool) -> Vec3 {
        // A blow taken on the guard stays checked. Do not amplify the
        // very same wound as the weapon leaves contact and lowers.
        self.guard = self.guard.max(committed);
        receive(load, mounted, self.guard, reduced)
    }
}

/// A rider gives at the seat. Preserve the issued weapon's contact and any
/// active guard; a stopped charge already has its own full-body animation.
fn receive(load: Vec3, mounted: bool, committed: f32, reduced: bool) -> Vec3 {
    let turn = 1. - 0.87 * committed;
    let pressure = Vec3::new(turn, 1. - 0.59 * committed, turn);
    let effort = if mounted { 0.67 } else { 1. };
    load * pressure * if reduced { 0.23 * effort } else { effort }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_shoulder_never_kicks_back_across_rest_and_the_knees_rise_last() {
        let mut hit = Wound::default();
        assert_eq!(hit.sample(2.), Vec3::ZERO);
        hit.absorb(2., 260, false, Some(Vec2::NEG_Y), 27);
        let peak = hit.sample(2.16);
        assert!(peak.z < -0.17 && peak.y > 0.03);
        assert_eq!(peak, hit.sample(2.16));
        for fps in [30, 60, 144] {
            let mut prior = peak;
            for i in 1..fps {
                let pose = hit.sample(2.16 + i as f32 / fps as f32);
                assert!(pose.z >= prior.z && pose.z <= 0.);
                assert!(pose.y <= prior.y && pose.y >= 0.);
                assert_eq!(pose.x, 0.);
                prior = pose;
            }
            assert_eq!(prior, Vec3::ZERO);
        }
        assert_eq!(hit.sample(2.55).z, 0.);
        assert!(hit.sample(2.55).y > 0.);
    }

    #[test]
    fn lowering_a_weapon_cannot_reopen_a_blow_taken_on_the_guard() {
        let mut hit = Wound::default();
        hit.absorb(1., 320, false, Some(Vec2::NEG_Y), 9);
        let mut last = hit.receive(hit.sample(1.16), false, 1., false);
        for i in 1..=32 {
            let load = hit.sample(1.16 + i as f32 / 60.);
            let guard = 1. - rise(i as f32, 1., 5.);
            let next = hit.receive(load, false, guard, false);
            assert!(next.z >= last.z && next.y <= last.y);
            last = next;
        }
        hit.absorb(2., 320, false, Some(Vec2::NEG_Y), 9);
        assert!(hit.receive(hit.sample(2.16), false, 0., false).z < -0.17);
    }

    #[test]
    fn a_barrage_does_not_keep_resetting_a_body_or_hide_a_heavy_followup() {
        let mut hit = Wound::default();
        hit.absorb(1., 24, false, None, 29);
        let first = hit.sample(1.12);
        assert!(first.y > 0. && first.y < 0.010);
        for i in 1..=20 {
            hit.absorb(1. + i as f32 * 0.055, 27, false, None, 29);
        }
        assert_eq!(hit.sample(2.12), Vec3::ZERO);
        hit.absorb(2.12, 110, false, Some(Vec2::X), 29);
        let carried = hit.sample(2.20);
        hit.absorb(2.20, 330, false, Some(Vec2::X), 29);
        assert_eq!(hit.sample(2.20), carried);
        let flank = hit.sample(2.33);
        assert!(flank.x > carried.x && flank.z == 0.);
        let aimed = receive(flank, false, 1., false);
        assert!(aimed.x < 0.025 && aimed.y < 0.015);
        let riding = receive(flank, true, 0., false);
        assert!(riding.x < flank.x && riding.y < flank.y);
        assert!(receive(flank, true, 0., true).length() < 0.25 * riding.length());
    }
}
