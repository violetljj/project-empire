//! Use a real cooldown reset as the release edge on the player's own
//! infantry and horses. Enemy cooldowns and targets are intentionally absent.
//! This changes only an animation clock, never a hit, projectile or order.
use super::{Frame, WorldView};
use empire_contracts::generated::SIM_TPS;

/// Key 15–16 of a 27-key melee / bow clip.
const CONTACT: f32 = 0.56;

#[derive(Default)]
pub(in crate::actors) struct Release {
    /// Tick of the observed launch, actual (possibly buffed) reload.
    fired: Option<(u32, i32)>,
}

fn reload(view: &WorldView, id: u32) -> Option<i32> {
    let own = &view.player_view.as_deref()?.own_entities;
    let i = own.binary_search_by_key(&id, |e| e.id).ok()?;
    Some(own[i].attack_cooldown_ticks.max(0))
}

impl Release {
    pub(super) fn start(&mut self, frame: &Frame, id: u32, duration: f32) -> Option<f32> {
        let now = frame.current.tick;
        let step = now.saturating_sub(frame.previous.tick);
        let remaining = reload(frame.current, id)?;
        if step > 4 || now < frame.previous.tick {
            self.fired = None;
        } else if step > 0 && reload(frame.previous, id).is_some_and(|old| old < remaining) {
            self.fired = Some((now, remaining));
        }
        let (fired, reload) = self.fired?;
        let age = now.checked_sub(fired)? as f32 - step as f32 * (1. - frame.alpha);
        let seconds = cycle(age, reload, duration);
        Some((frame.clock - seconds).rem_euclid(frame.wrap))
    }
}

/// Recover, rest in guard if reload exceeds a full clip, then wind up.
/// A faster volley compresses **both** halves. Never cross the contact
/// frame a second time if the next attack did not actually fire.
fn cycle(age: f32, reload: i32, clip: f32) -> f32 {
    let delay = reload.max(1) as f32;
    let span = (clip * SIM_TPS as f32).clamp(1., delay);
    let t = age.max(0.);
    // Round the return to guard and the next lift, not the release itself.
    // Match value and slope at both ends of the short ease. Keep more than
    // one 20 ms tag quantum in reserve until a new cooldown edge arrives.
    let ease = |x: f32| {
        let s = (x / 0.14).clamp(0., 1.);
        x * s * (2. - s)
    };
    if t <= span * (1. - CONTACT) {
        clip * (1. - ease((1. - CONTACT - t / span).max(0.)))
    } else {
        let reserve = (0.025 / clip.max(0.1)).clamp(0.02, 0.1);
        clip * ease((CONTACT - (delay - t) / span).clamp(0., CONTACT - reserve))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_reload_has_one_release_not_one_per_animation_loop() {
        for reload in [2, 11, 22, 41, 90] {
            let duration = 1.1;
            assert_eq!(cycle(-0.9, reload, duration), duration * CONTACT);
            assert_eq!(cycle(0., reload, duration), duration * CONTACT);
            let mut left_recovery = false;
            for frame in 1..=reload * 8 {
                let t = frame as f32 / 8.;
                let phase = cycle(t, reload, duration) / duration;
                assert!((0.0..=1.0).contains(&phase));
                left_recovery |= phase < CONTACT;
                if left_recovery {
                    assert!(phase < CONTACT);
                }
            }
            assert!(left_recovery);
            assert!(cycle(1000., reload, duration) < duration * CONTACT);
        }
    }

    #[test]
    fn return_and_lift_settle_at_guard_without_a_second_release() {
        let span = SIM_TPS as f32;
        let rest = span * (1. - CONTACT);
        let lift = 60. - span * CONTACT;
        assert!(1. - cycle(rest - 0.01 * span, 60, 1.) < 0.002);
        assert!(cycle(lift + 0.01 * span, 60, 1.) < 0.002);
        let held = cycle(60., 60, 1.);
        assert!(held + 0.02 < CONTACT && held > CONTACT - 0.03);
    }

    #[test]
    fn slow_bows_rest_between_the_loose_and_the_next_draw() {
        assert!(cycle(2., 52, 1.) > CONTACT);
        assert_eq!(cycle(25., 52, 1.), 0.);
        assert!(cycle(50., 52, 1.) > 0.38);
    }
}
