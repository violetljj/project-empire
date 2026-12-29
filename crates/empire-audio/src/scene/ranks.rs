//! Impacts in one publication are a rank, not a race for a shared
//! cooldown. Keep the strongest direct path and the *heard* stereo width.
use crate::{spatial::Listener, voices::Voices};
use bevy::math::Vec2;
use empire_contracts::generated::RegimentState;
use empire_host::runner::WorldView;

const DRY: [&str; 4] = ["weapon.bow", "impact.arrow", "impact.blade", "unit.hit"];

pub(super) fn charging(view: &WorldView, listener: Listener) -> Option<(f32, f32)> {
    let seat = view.player_view.as_deref()?;
    seat.regiments
        .iter()
        .filter(|g| {
            g.state == RegimentState::Charging
                && seat.is_visible(g.center.x.div_euclid(1000), g.center.y.div_euclid(1000))
        })
        .filter_map(|g| listener.point(Vec2::new(g.center.x as f32, g.center.y as f32) * 0.001))
        .max_by(|a, b| a.0.total_cmp(&b.0))
}

#[derive(Clone, Copy, Default)]
struct Row {
    direct: f32,
    power: f32,
    x: f32,
    xx: f32,
}

impl Row {
    fn add(&mut self, gain: f32, pan: f32) {
        let weight = gain * gain;
        self.direct = self.direct.max(gain);
        self.power += weight;
        self.x += weight * pan;
        self.xx += weight * pan * pan;
    }

    fn image(self) -> (f32, f32, usize, f32) {
        let pan = self.x / self.power;
        let scatter = (self.xx / self.power - pan * pan).max(0.).sqrt();
        // A rank on the horizon cannot turn a lone close-up into a
        // massed volley. Interpolate the *width* rather than the volume.
        let density = self.power / self.direct.powi(2);
        let files = if density >= 3.6 {
            4
        } else if density >= 1.35 {
            2
        } else {
            1
        };
        (self.direct, pan, files, (scatter * 2.7).min(1.))
    }
}

#[derive(Default)]
pub(super) struct Ranks([Row; DRY.len()]);

impl Ranks {
    pub fn push(&mut self, id: &str, gain: f32, pan: f32) -> bool {
        let Some(i) = DRY.iter().position(|&name| name == id) else {
            return false;
        };
        self.0[i].add(gain, pan);
        true
    }

    pub fn sound(self, voices: &mut Voices) {
        for (name, row) in DRY.into_iter().zip(self.0) {
            if row.power > 0. {
                let (gain, pan, files, width) = row.image();
                voices.rank(name, gain, pan, files, width);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_loudest_path_bounds_the_rank_and_fog_cannot_widen_it() {
        let mut row = Row::default();
        row.add(0.8, -0.4);
        row.add(0.06, 0.85);
        let (near, pan, count, width) = row.image();
        assert_eq!(near, 0.8);
        assert!(pan < -0.38 && count == 1 && width < 0.3);
        row.add(0.8, 0.4);
        let (_, pan, count, width) = row.image();
        assert!(pan.abs() < 0.005 && count == 2 && width > 0.99);
        for _ in 0..200 {
            row.add(0.8, 0.0);
        }
        let (gain, _, count, width) = row.image();
        assert!(gain == near && count == 4 && width < 0.12);
    }
}
