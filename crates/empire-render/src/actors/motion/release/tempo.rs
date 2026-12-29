//! Timing *within* one observed weapon interval. Never accelerate a walk,
//! change a reload or let a long wind-up masquerade as several attacks.
use super::{CONTACT, SIM_TPS};

#[derive(Clone, Copy)]
pub(super) struct Tempo {
    draw: f32,
    return_to_guard: f32,
    aim: f32,
}

fn recover(from: f32, to: f32, t: f32) -> f32 {
    from + (to - from) * (t * (1.42 - 0.42 * t)).clamp(0., 1.)
}

impl Tempo {
    pub fn new(action: u32, mounted: bool, clip: f32, id: u32) -> Self {
        // Seconds of purposeful movement. A heavy stock still needs time to
        // load, but its recoil is not a two-second slow-motion gunshot.
        // Codes are the visual families used by vat/clock.rs.
        let (lift, settle) = match action {
            10 => (0.77, 0.41),      // nock, draw, loose
            11 | 12 => (1.18, 0.65), // arbalest and powder
            13 => (0.57, 0.43),      // thrown arm
            _ if mounted => (0.50, 0.38),
            14 | 15 => (0.51, 0.39), // axe or long point
            _ => (0.42, 0.34),       // short edge
        };
        let habit = super::super::hash01(id, 31) - 0.5;
        let span = (clip / (lift + settle)).min(1.) * SIM_TPS as f32;
        Self {
            draw: lift * span * (1. + 0.13 * habit),
            return_to_guard: settle * span * (1. - 0.15 * habit),
            aim: if matches!(action, 10..=12) {
                0.505
            } else {
                0.445
            },
        }
    }

    fn span(self, interval: u32) -> (f32, f32) {
        let fit = (interval.max(1) as f32 / (self.draw + self.return_to_guard)).min(1.);
        (self.draw * fit, self.return_to_guard * fit)
    }

    /// A *witnessed* projectile is shared by two drawings. Pass the exact
    /// hand keys to both VAT paths: the tag's 20 ms quantum alone can span
    /// the entire loose, and the actor's individual score can stretch it.
    pub fn flight(
        self,
        age: f32,
        interval: u32,
        action: u32,
        mounted: bool,
        last_key: f32,
    ) -> Option<f32> {
        let (_, back) = self.span(interval);
        if age > back {
            return None;
        }
        // (nocked, first empty hand). Index the two different crossbow
        // takes in authored keys: 40/72 and 44/78, not a shared percentage.
        let (held, clear) = match action {
            10 if !mounted => {
                // The walking bow carries the shaft through keys 28-30
                // before the external arrow takes over at 15 ms.
                let guide = 0.015 * SIM_TPS as f32;
                if age < guide {
                    return Some(CONTACT + (0.60 - CONTACT) * (age / guide).max(0.));
                }
                return Some(recover(0.62, 1., (age - guide) / (back - guide)));
            }
            10 => (25. / 45., 0.62), // last full arrow before the saddle string returns
            11 => {
                let n = last_key.max(1.);
                let loaded = (CONTACT * n).round();
                (loaded / n, ((loaded + 1.) / n).min(1.))
            }
            13 if mounted => (24. / 45., 25. / 45.), // overhead dart folds into the palm on key 25
            13 => (CONTACT, 0.58),                   // release the dart; no lingering staff
            _ => (CONTACT, CONTACT),                 // powder has no bolt on the stock
        };
        Some(if age <= 0. {
            held
        } else {
            recover(clear, 1., age / back)
        })
    }

    /// An unusually fast reload shortens both motions. A slow one spends
    /// the difference in the breathing guard clip, not at attack key 0.
    pub fn phase(self, since: Option<f32>, until: f32, interval: u32, pike: bool) -> Option<f32> {
        let (draw, back) = self.span(interval);
        if let Some(age) = since
            && age <= back
        {
            if age < 0. {
                // Sweep the last two or three attacking keys during the
                // simulation interpolation, not in one display frame.
                let ready = if pike { 0.495 } else { self.aim };
                return Some(ready + (CONTACT - ready) * (1. + age).max(0.));
            }
            // Clear the meeting point promptly, ease out into the guard.
            // A braced pikeman stops with both hands still on the staff.
            let rested = if pike { 0.68 } else { 1. };
            return Some(recover(CONTACT, rested, age / back));
        }
        if until > draw || until < -0.35 * SIM_TPS as f32 {
            return None;
        }
        // Neither the 20 ms tag quantum nor the individual motion score
        // may loose a second arrow on a missed / postponed release.
        let t = (1. - until / draw).clamp(0., 1.);
        let lifted = t * (0.69 + 0.31 * t);
        Some(if pike {
            0.43 + 0.065 * lifted
        } else {
            (CONTACT * lifted).min(self.aim)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_slow_bow_has_one_release_and_returns_to_guard_between_shots() {
        let bow = Tempo::new(10, false, 50. / 30., 31);
        for interval in [3, 12, 22, 34, 60, 99] {
            let at = |age| bow.phase(Some(age), interval as f32 - age, interval, false);
            assert_eq!(at(0.), Some(CONTACT));
            let mut recovered = false;
            for step in 1..interval * 12 {
                let sample = at(step as f32 / 12.);
                if sample.is_none_or(|p| p < CONTACT) {
                    recovered = true;
                }
                if let Some(p) = sample {
                    assert!((0.0..=1.0).contains(&p));
                    if recovered {
                        assert!(p <= 0.505);
                    }
                }
            }
            assert!(recovered);
            assert!(at(interval as f32).unwrap() < CONTACT);
            assert_eq!(at(interval as f32 + 9.), None);
        }
        assert!(bow.phase(Some(1.), 33., 34, false).unwrap() >= 0.60);
        assert_eq!(bow.phase(Some(11.), 23., 34, false), None);
    }

    #[test]
    fn loose_and_handoff_never_return_a_spent_missile_to_the_string() {
        let bow = Tempo::new(10, false, 50. / 30., 44);
        let shot = |ms: f32| {
            bow.flight(ms * 0.001 * SIM_TPS as f32, 34, 10, false, 50.)
                .unwrap()
        };
        assert_eq!(shot(-20.), CONTACT);
        assert_eq!(shot(0.), CONTACT);
        assert!((shot(7.5) - 0.58).abs() < 0.0001);
        assert!((shot(14.99) - 0.60).abs() < 0.0001);
        assert!(shot(15.) >= 0.62);
        let mut last = shot(15.);
        for ms in 16..=300 {
            let now = shot(ms as f32);
            assert!(now >= last && now <= 1.);
            last = now;
        }
        for keys in [72., 78.] {
            let bolt = |tick| bow.flight(tick, 48, 11, false, keys).unwrap() * keys;
            let last = if keys == 72. { 40. } else { 44. };
            assert!((bolt(0.) - last).abs() < 0.001);
            assert!(bolt(0.001) >= last + 1.);
        }
        // Horse bows have no extra carried segment, but powder weapons
        // should not teleport from the aiming key to full recoil.
        assert!(bow.flight(0.001, 34, 10, true, 45.).unwrap() >= 0.62);
        assert!(bow.flight(0.001, 34, 12, true, 45.).unwrap() < 0.57);
        assert!(bow.flight(0.001, 34, 13, false, 50.).unwrap() >= 0.58);
        assert_eq!(bow.flight(0., 34, 10, true, 45.), Some(25. / 45.));
        assert_eq!(bow.flight(0., 34, 13, true, 45.), Some(24. / 45.));
        assert!(bow.flight(0.001, 34, 13, true, 45.).unwrap() >= 25. / 45.);
    }

    #[test]
    fn the_shield_is_reset_before_the_next_cut_but_a_braced_pike_stays_level() {
        let sword = Tempo::new(1, false, 38. / 30., 28);
        let lance = Tempo::new(15, false, 40. / 30., 27);
        assert_eq!(sword.phase(Some(9.), 29., 38, false), None);
        assert_eq!(sword.phase(None, 12., 38, false), None);
        assert!(sword.phase(None, 2., 38, false).unwrap() > 0.30);
        for tick in 0..50 {
            if let Some(p) = lance.phase(Some(tick as f32), (50 - tick) as f32, 50, true) {
                assert!((0.43..=0.68).contains(&p));
            }
        }
    }
}
