//! Unit clocks use host seconds. The camera, HUD and lighting stay on Bevy time.
//! Re-anchor only on changes of slope so that toggling speed or pause never
//! resets a stride, a draw or a death, including units still being streamed in.
use std::time::Duration;

use super::VatMaterial;
use bevy::prelude::*;
use empire_host::SimSpeed;

#[derive(Clone, Copy, Default, PartialEq, Resource)]
pub(crate) struct Playback {
    wall: Duration,
    action: Duration,
    speed: SimSpeed,
    held: bool,
}

impl Playback {
    /// Toggle pause in fixtures that drive only elapsed time, using the
    /// same re-anchoring path as the host (no speed change or wrap).
    #[cfg(test)]
    pub(crate) fn switch(&mut self, now: Duration) {
        *self = self.next(now, Duration::MAX, self.speed, !self.held);
    }

    pub(crate) fn paused(&self) -> bool {
        self.held
    }

    pub(crate) fn rate(&self) -> f32 {
        if self.held {
            0.
        } else {
            self.speed.multiplier()
        }
    }

    pub(crate) fn next(&self, now: Duration, wrap: Duration, speed: SimSpeed, held: bool) -> Self {
        // At half speed a whole GPU wall period is only half an action period.
        // The integer multipliers are invariant under wall clock wrapping.
        if self.held == held
            && self.speed == speed
            && (held
                || speed != SimSpeed::Half
                || self.wall.as_nanos() / wrap.as_nanos() == now.as_nanos() / wrap.as_nanos())
        {
            return *self;
        }
        Self {
            wall: now,
            action: self.elapsed(now),
            speed,
            held,
        }
    }

    pub(crate) fn elapsed(&self, now: Duration) -> Duration {
        let delta = now.saturating_sub(self.wall);
        self.action
            + match self.rate() {
                0. => Duration::ZERO,
                1. => delta,
                rate => delta.mul_f64(rate as f64),
            }
    }

    /// All consumers of a strike, including the quiver and banner sockets,
    /// must sample the same side of a 20 ms animation key.
    pub(crate) fn clock(&self, time: &Time) -> (f32, f32) {
        let wrap = time.wrap_period().as_secs_f64();
        let now = self.elapsed(time.elapsed()).as_secs_f64().rem_euclid(wrap);
        (now as f32, wrap as f32)
    }

    // (one minus action rate, phase intercept). A zero-filled material in
    // the standalone lab still denotes the identity clock.
    pub(super) fn uniform(&self, wrap: Duration) -> Vec2 {
        let period = wrap.as_secs_f64();
        let slope = self.rate();
        let offset =
            self.action.as_secs_f64() - self.wall.as_secs_f64().rem_euclid(period) * slope as f64;
        Vec2::new(1. - slope, (offset % period) as f32)
    }
}

// Material specialization is expensive. Update only at clock edges or when
// a unit kind finishes loading into a previously paused match.
pub(super) fn synchronize(
    playback: Res<Playback>,
    time: Res<Time>,
    reduced: Res<crate::ReducedEffects>,
    mut materials: ResMut<Assets<VatMaterial>>,
) {
    if !playback.is_changed() && !materials.is_changed() && !reduced.is_changed() {
        return;
    }
    let value = playback.uniform(time.wrap_period());
    let pending: Vec<_> = materials
        .iter()
        .filter_map(|(id, m)| {
            let p = &m.extension.params;
            let wind = if reduced.0 {
                -p.wind.abs()
            } else {
                p.wind.abs()
            };
            (p.playback != value || p.wind != wind).then_some((id, wind))
        })
        .collect();
    for (id, wind) in pending {
        if let Some(mut material) = materials.get_mut(id) {
            material.extension.params.playback = value;
            material.extension.params.wind = wind;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pose_and_cpu_stay_together_through_wrap_and_multiple_pauses() {
        let mut play = Playback::default();
        let wrap = Duration::from_secs(3600);
        let mut check = |wall, paused, speed, expected| {
            let now = Duration::from_millis(wall);
            play = play.next(now, wrap, speed, paused);
            assert_eq!(play.elapsed(now), Duration::from_millis(expected));
            // Same calculation as sample_pose, including a default lab clock.
            let pair = play.uniform(wrap);
            let raw = (1. - pair.x) * ((wall % 3600000) as f32 * 0.001) + pair.y;
            let gpu = raw.rem_euclid(3600.);
            assert!((gpu - (expected % 3600000) as f32 * 0.001).abs() < 0.001);
        };
        use SimSpeed::*;
        check(100, false, Normal, 100);
        check(640, true, Normal, 640);
        check(3_600_400, true, Normal, 640);
        check(3_600_700, false, Normal, 640);
        check(3_600_900, false, Normal, 840);
        check(3_601_000, true, Normal, 940);
        check(3_601_560, false, Normal, 940);
        check(7_200_010, false, Normal, 3_599_390);
        check(7_201_010, false, Half, 3_600_390);
        check(7_202_010, false, Half, 3_600_890);
        check(10_800_010, false, Double, 5_399_890);
        check(10_800_260, true, Double, 5_400_390);
        check(10_800_500, true, Octuple, 5_400_390);
        check(10_801_010, false, Octuple, 5_400_390);
        check(10_801_510, false, Normal, 5_404_390);
    }
}
