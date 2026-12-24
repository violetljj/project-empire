//! Root-space easing and the much slower transfer of a load to the hips.
use super::{Momentum, Response, Style, smooth};
use bevy::prelude::*;
use empire_contracts::generated::ResourceType;

impl Momentum {
    pub(in crate::actors::motion) fn coasting(&self) -> bool {
        self.velocity != Vec3::ZERO
    }

    // Track the interpolated target, not the next simulation tick. Exact
    // damped response to a ramp, with a bounded catch-up on a reversal.
    pub(in crate::actors::motion) fn approach(
        &mut self,
        delta: Vec3,
        alignment: f32,
        dt: f32,
        loaded: bool,
    ) -> Vec3 {
        if dt <= 0. {
            return Vec3::ZERO;
        }
        let mass = if loaded { 0.78 } else { 1. };
        let frequency = (22. + 16. * alignment * alignment) * mass;
        let x = frequency * dt;
        let decay = (-x).exp();
        // The raw delta includes our lag from the last frame. Remove it
        // before measuring the incoming target velocity.
        let speed = (delta - self.lag) / dt;
        let impulse = frequency * self.lag - self.velocity;
        let mut lag =
            (self.lag + impulse * dt) * decay + speed * ((2. - (2. + x) * decay) / frequency);
        self.velocity = (self.velocity + impulse * x) * decay + speed * (1. - (1. + x) * decay);
        // A reversal starts with a pivot over the outside foot, not a
        // translation backwards with the shoulders still facing the old goal.
        // Retain this displacement in the same tracking spring so it can be
        // paid back without a jump on the first forward frame.
        let release = ((alignment * alignment - 0.46) / 0.50).clamp(0., 1.);
        if release < 1. {
            let advance = (delta - lag) * release;
            lag = delta - advance;
            self.velocity *= release;
        }
        lag = lag.clamp_length_max(0.175);
        if delta.length_squared() < 0.00000036 && self.velocity.length_squared() < 0.000144 {
            self.velocity = Vec3::ZERO;
            lag = Vec3::ZERO;
        }
        self.lag = lag;
        delta - lag
    }

    // Catch the load, take a short compression, rise under it. Releasing
    // a pack should not immediately snap the worker upright. A paused
    // frame reads (but never integrates) the saved counterweight.
    pub(in crate::actors::motion) fn counterweight(
        &mut self,
        response: &mut Response,
        load: Option<ResourceType>,
        dt: f32,
    ) {
        if load.is_none()
            && self.burden == 0.
            && self.catch == 0.
            && self.trim == 0.
            && self.press == 0.
        {
            return;
        }
        let mass = match load {
            Some(ResourceType::Food) => 0.56,
            Some(ResourceType::Wood) => 0.86,
            Some(ResourceType::Gold | ResourceType::Stone) => 1.,
            None => 0.,
        };
        let pitch = response.pitch - self.output.pitch;
        let sink = response.sink - self.output.sink;
        if dt > 0. {
            let rate = if load.is_some() { 20. } else { 12. };
            self.catch = smooth(self.catch, mass, dt, rate * 1.8);
            self.burden = smooth(self.burden, self.catch, dt, rate * 0.62);
            // Includes the fill-dependent part on a fitted back socket.
            self.trim = smooth(self.trim, pitch, dt, rate);
            self.press = smooth(self.press, sink, dt, rate);
        }
        response.load = self.burden;
        let impulse = self.catch - self.burden;
        response.pitch =
            self.output.pitch + self.trim * 0.58 + self.burden * 0.111 + impulse * 0.078;
        response.sink =
            self.output.sink + self.press + self.burden * 0.007 + 0.055 * impulse.max(0.);
    }

    pub(in crate::actors::motion) fn landing(&self, phase: f32, style: Style) -> f32 {
        // A high passing boot gets longer to settle than a foot at touchdown.
        let mid = if style.direct { 0.177 } else { 0. };
        let passing = ((phase - mid) * std::f32::consts::TAU).sin().abs();
        0.038 + 0.049 * passing + 0.024 * self.burden
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_turn_stores_then_releases_the_braking_distance() {
        let mut m = Momentum::default();
        let dt = 1. / 60.;
        let mut p = Vec3::ZERO;
        for i in 1..=5 {
            p += m.approach(Vec3::Z * (0.03 * i as f32) - p, 0., dt, false);
        }
        assert_eq!(p, Vec3::ZERO);
        for _ in 0..60 {
            let step = m.approach(Vec3::Z * 0.15 - p, 1., dt, false);
            assert!(step.z >= -0.00001 && step.z < 0.05);
            p += step;
        }
        assert!((p.z - 0.15).abs() < 0.0001);
    }

    #[test]
    fn a_loaded_brake_catches_up_without_crossing_the_endpoint() {
        for fps in [30, 60, 144, 240] {
            let dt = 1. / fps as f32;
            let mut motion = Momentum::default();
            let mut p = Vec3::ZERO;
            let mut peak: f32 = 0.;
            for i in 1..=2 * fps {
                let target = Vec3::X * (i as f32 * dt).min(1.) * 1.7;
                p += motion.approach(target - p, 1., dt, true);
                peak = peak.max(target.x - p.x);
                assert!(p.x <= target.x + 0.00001);
            }
            assert!((0.10..0.12).contains(&peak));
            assert_eq!(p, Vec3::X * 1.7);
            assert!(!motion.coasting());
        }
    }

    #[test]
    fn a_load_settles_pauses_and_unloads_without_a_pop() {
        let mut m = Momentum::default();
        let mut sample = |load, dt| {
            let mut r = Response::default();
            m.counterweight(&mut r, load, dt);
            r
        };
        let ore = Some(ResourceType::Stone);
        let first = sample(ore, 0.016);
        for _ in 0..45 {
            sample(ore, 0.016);
        }
        let held = sample(ore, 0.);
        assert!(held.pitch > first.pitch && first.sink > held.sink);
        assert_eq!(sample(None, 0.).pitch, held.pitch);
        let released = sample(None, 0.016);
        assert!(released.pitch > 0.05 && released.pitch < held.pitch);
        for _ in 0..90 {
            sample(None, 0.016);
        }
        assert_eq!(sample(None, 0.016).pitch, 0.);
    }
}
