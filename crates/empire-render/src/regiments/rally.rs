//! One opportunity to save the colours. The sim supplies the actual axis
//! and the deadline; neither a soldier's yaw nor the nearest hostile does.
use super::{Frame, PreviewGizmos, on_ground};
use bevy::prelude::*;
use empire_host::runner::Withdrawal;

#[derive(Default)]
pub(super) struct Priority(Option<Warning>);

struct Warning {
    rank: (u32, bool, i32),
    anchor: Vec2,
    cue: Withdrawal,
}

impl Priority {
    pub(super) fn consider(&mut self, id: i32, anchor: Vec2, selected: bool, cue: Withdrawal) {
        // A company can waver before it faces an actual break. Unless it
        // is the player's focus, leave this lesser warning to the flag.
        if cue.remaining_ticks.is_none() && !selected {
            return;
        }
        let rank = (cue.remaining_ticks.unwrap_or(u32::MAX), !selected, id);
        if self.0.as_ref().is_none_or(|prior| rank < prior.rank) {
            self.0 = Some(Warning { rank, anchor, cue });
        }
    }

    pub(super) fn draw(self, ink: &mut Gizmos<PreviewGizmos>, frame: &Frame) {
        let Some(Warning { anchor, cue, .. }) = self.0 else {
            return;
        };
        let rear = Vec2::new(cue.rear.0 as f32, cue.rear.1 as f32).normalize_or_zero();
        if rear == Vec2::ZERO || !frame.visible(anchor) {
            return;
        }
        let point = |along, side| anchor + rear * along + rear.perp() * side;
        let tip = point(1.34, 0.);
        // A bearing, not a waypoint or a promise of a navigable lane. Keep
        // this tucked against a live bearer even on a split or bent front.
        let colour = if cue.withdrawing {
            Color::linear_rgb(0.46, 1.81, 1.53)
        } else if cue.remaining_ticks.is_some() {
            Color::linear_rgb(2.41, 0.99, 0.18)
        } else {
            super::WARM
        };
        let shadow = Color::srgba(0.12, 0.07, 0.05, 0.86);
        let place = |p| on_ground(frame.field, p);
        let wings = [point(0.92, -0.47), tip, point(0.92, 0.47)];
        if wings.iter().all(|&p| frame.visible(p)) {
            ink.linestrip(wings.map(|p| place(p + rear * 0.075)), shadow);
            ink.linestrip(wings.map(place), colour);
        }
        // The rail contracts **from both ends** so that camera rotation
        // can't reverse it. It records actual remaining time, never a local
        // stopwatch. A held rank has an extra rail; a stunned one saturates.
        if let Some(left) = cue.remaining_ticks {
            let fraction = left as f32 / cue.warning_ticks.max(1) as f32;
            for (row, ratio) in [(0.68, fraction), (0.52, fraction - 1.)] {
                if ratio <= 0. {
                    continue;
                }
                let edge = 0.46;
                let [a, b] = [-edge, edge].map(|x| point(row, x));
                if !frame.visible(a) || !frame.visible(b) {
                    continue;
                }
                let fill = ratio.min(1.) * edge;
                let [lo, hi] = [-fill, fill].map(|x| place(point(row, x)));
                ink.line(place(a), lo, shadow);
                ink.line(lo, hi, colour);
                ink.line(hi, place(b), shadow);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn warning(remaining_ticks: Option<u32>) -> Withdrawal {
        Withdrawal {
            rear: (-1000, 0),
            remaining_ticks,
            warning_ticks: 48,
            rally_milli: 900,
            remaining_milli: 900,
            withdrawing: false,
        }
    }

    #[test]
    fn one_on_screen_deadline_wins_then_focus_then_stable_id() {
        let mut cue = Priority::default();
        cue.consider(8, Vec2::ZERO, false, warning(None));
        assert!(cue.0.is_none());
        cue.consider(1, Vec2::ZERO, true, warning(None));
        cue.consider(4, Vec2::ZERO, true, warning(Some(48)));
        cue.consider(9, Vec2::ZERO, false, warning(Some(7)));
        cue.consider(10, Vec2::ZERO, true, warning(Some(7)));
        cue.consider(11, Vec2::ZERO, true, warning(Some(7)));
        assert_eq!(cue.0.unwrap().rank, (7, false, 10));
    }
}
