//! Score deliberately follows the seat, not the camera. Point/bed effects, unlike
//! music, follow the viewport. Panning across a skirmish cannot pump the score.
use crate::{cues::Mood, events::EventFrame};

#[derive(Default)]
pub(super) struct Engagement {
    commitment: f32,
}

impl Engagement {
    pub fn mood(&mut self, events: &EventFrame, withdrawing: bool, dt: f32) -> Mood {
        let own = events.own_fighters;
        // The public attacking stance includes both sides. A lone scout under fire,
        // or two visible foreign armies fighting each other, are not a main battle.
        let rate = if own >= 10 {
            2.6
        } else if own >= 7 || (own >= 3 && events.fighters.len() >= 6) {
            0.9
        } else {
            -0.7
        };
        let retiring = withdrawing && rate < 0.0;
        if retiring {
            self.commitment = 0.0;
        } else {
            self.commitment = (self.commitment + rate * dt.clamp(0.0, 0.25)).clamp(0.0, 1.0);
        }
        if retiring {
            Mood::Recovery
        } else if self.commitment >= 1.0 {
            Mood::Battle
        } else if events.seat_battle || events.seat_tension || self.commitment > 0.0 {
            Mood::Tension
        } else {
            Mood::Peace
        }
    }
}

#[derive(Default)]
pub(super) struct Clicks {
    last: Option<f64>,
}

impl Clicks {
    /// Keep timing and direction changes audible without stacking full-volume
    /// clicks while dragging an army around. Failure and UI sounds are exempt.
    pub fn gain(&mut self, id: &str, now: f64) -> f32 {
        if !matches!(id, "order.move" | "order.attack") {
            return 1.0;
        }
        self.last.replace(now).map_or(1.0, |at| {
            0.36 + 0.64 * (((now - at) as f32 - 0.18) / 0.75).clamp(0.0, 1.0)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::math::Vec2;

    #[test]
    fn a_raid_is_not_an_army_and_another_front_can_sustain_the_score() {
        let mut battle = Engagement::default();
        let mut events = EventFrame {
            own_fighters: 1,
            seat_battle: true,
            fighters: vec![Vec2::ZERO; 15],
            ..Default::default()
        };
        for _ in 0..240 {
            assert!(battle.mood(&events, false, 0.25) == Mood::Tension);
        }
        events.own_fighters = 5;
        assert!(battle.mood(&events, false, 0.1) == Mood::Tension);
        for _ in 0..20 {
            battle.mood(&events, false, 0.1);
        }
        assert!(battle.mood(&events, true, 0.1) == Mood::Battle);
        assert!(battle.mood(&EventFrame::default(), true, 0.1) == Mood::Recovery);
        assert!(battle.mood(&EventFrame::default(), false, 0.1) == Mood::Peace);
    }

    #[test]
    fn quiet_clicks_recover_and_never_reduce_failures() {
        let mut taps = Clicks::default();
        assert_eq!(taps.gain("order.move", 0.0), 1.0);
        for i in 1..300 {
            assert!((0.35..0.4).contains(&taps.gain("order.attack", i as f64 * 0.2)));
        }
        assert_eq!(taps.gain("ui.reject", 59.9), 1.0);
        assert_eq!(taps.gain("order.move", 61.0), 1.0);
    }
}
