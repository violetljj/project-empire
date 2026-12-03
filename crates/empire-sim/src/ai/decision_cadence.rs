use super::{
    WorkerShelter, cadence_phase, difficulty_rules, next_countdown_decision, next_treaty_decision,
};
use crate::engine::PlayerView;
use empire_contracts::generated::AIDifficulty;

/// Offset seats independently while keeping one-tick worker-release alarms
/// immediate. Only the shared public deadlines receive the seat stagger.
#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub struct SeatCadence {
    difficulty: AIDifficulty,
    countdown_wake: Option<u32>,
    treaty_wake: Option<u32>,
}

impl SeatCadence {
    pub fn new(difficulty: AIDifficulty) -> Self {
        Self {
            difficulty,
            countdown_wake: None,
            treaty_wake: None,
        }
    }

    pub fn observe(&mut self, view: &PlayerView) {
        let stagger = i64::from(view.player_id % 8);
        let add_stagger = |tick: u32| u32::try_from(i64::from(tick) + stagger).ok();
        self.countdown_wake = next_countdown_decision(view).and_then(add_stagger);
        self.treaty_wake = next_treaty_decision(view).and_then(add_stagger);
    }

    pub fn should_decide(
        &self,
        tick: u32,
        player_id: i32,
        shelter: &WorkerShelter,
        ally_wake: bool,
    ) -> bool {
        let rules = difficulty_rules(self.difficulty);
        i64::from(tick) % i64::from(rules.cadence) == i64::from(cadence_phase(player_id, rules))
            || self.countdown_wake == Some(tick)
            || self.treaty_wake == Some(tick)
            || shelter.urgent_decision(tick)
            || self.difficulty == AIDifficulty::Casual && ally_wake
    }
}
