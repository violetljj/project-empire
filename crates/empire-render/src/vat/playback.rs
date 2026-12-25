//! Bevy's global clock keeps the camera, UI and water alive while the host is
//! paused. Retain that cheap clock on the GPU, but stop its *action* time and
//! subtract the interval on resume. Never rewrite a MeshTag to hold a pose.
use std::time::Duration;

use super::VatMaterial;
use bevy::prelude::*;

#[derive(Default, Resource)]
pub(crate) struct Playback {
    held_since: Option<Duration>,
    skipped: Duration,
}

impl Playback {
    pub(crate) fn paused(&self) -> bool {
        self.held_since.is_some()
    }

    pub(crate) fn switch(&mut self, now: Duration) {
        if let Some(then) = self.held_since.take() {
            self.skipped += now.saturating_sub(then);
        } else {
            self.held_since = Some(now);
        }
    }

    pub(crate) fn elapsed(&self, now: Duration) -> Duration {
        self.held_since.unwrap_or(now).saturating_sub(self.skipped)
    }

    // (held, held position or negative phase shift). Zero is the identity,
    // including in the standalone lab, which does not have a player clock.
    pub(super) fn uniform(&self, wrap: Duration) -> Vec2 {
        let phase = |d: Duration| d.as_secs_f64().rem_euclid(wrap.as_secs_f64()) as f32;
        if let Some(t) = self.held_since {
            Vec2::new(1., phase(self.elapsed(t)))
        } else {
            Vec2::new(0., -phase(self.skipped))
        }
    }
}

// Material specialization is expensive. Update only on the two clock edges
// and when a unit kind finishes loading into a previously paused match.
pub(super) fn synchronize(
    playback: Res<Playback>,
    time: Res<Time>,
    mut materials: ResMut<Assets<VatMaterial>>,
) {
    if !playback.is_changed() && !materials.is_changed() {
        return;
    }
    let value = playback.uniform(time.wrap_period());
    let pending: Vec<_> = materials
        .iter()
        .filter_map(|(id, m)| (m.extension.params.playback != value).then_some(id))
        .collect();
    for id in pending {
        if let Some(mut material) = materials.get_mut(id) {
            material.extension.params.playback = value;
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
        let mut check = |wall, paused, expected| {
            let now = Duration::from_millis(wall);
            if play.paused() != paused {
                play.switch(now);
            }
            assert_eq!(play.elapsed(now), Duration::from_millis(expected));
            // Same calculation as sample_pose, including a default lab clock.
            let pair = play.uniform(wrap);
            let raw = if pair.x > 0.5 {
                0.
            } else {
                (wall % 3600000) as f32 * 0.001
            } + pair.y;
            let gpu = if raw < 0. { raw + 3600. } else { raw };
            assert!((gpu - (expected % 3600000) as f32 * 0.001).abs() < 0.0005);
        };
        check(100, false, 100);
        check(640, true, 640);
        check(3_600_400, true, 640);
        check(3_600_700, false, 640);
        check(3_600_900, false, 840);
        check(3_601_000, true, 940);
        check(3_601_560, false, 940);
        check(7_200_010, false, 3_599_390);
        check(7_201_010, false, 3_600_390);
    }
}
