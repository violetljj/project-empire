use std::collections::VecDeque;

use empire_contracts::generated::{AIDifficulty, ReplayPlayer, ReplayPlayerAiDifficulty, SIM_TPS};
use serde::{Deserialize, Serialize};

use super::{diplomacy, economy, military};
use crate::engine::PlayerView;

#[derive(Clone, Copy)]
enum FieldCouncil {
    Off,
    Opening,
    Full,
}

#[derive(Clone, Copy)]
pub(super) struct Profile {
    field_council: FieldCouncil,
    pub economy_ticks: u32,
    pub military_ticks: u32,
    pub diplomacy_ticks: u32,
    pub commands_per_minute: u32,
    pub recruit_cycles: u32,
    pub recruit_limit: usize,
    pub recruit_reserve_percent: i32,
    pub mobilize_percent: u32,
    pub minimum_campaign_units: usize,
    pub reserve_columns: usize,
    pub review_peace: bool,
    pub rally_crowd: Option<usize>,
    pub hegemony_lead_delta: i32,
    pub order_retry_ticks: u32,
    pub retarget_distance: i64,
    pub main_force_at: u32,
    pub patrol_delay: Option<u32>,
}

impl Profile {
    pub(super) const fn for_level(level: AIDifficulty) -> Self {
        use AIDifficulty::{Casual, Grandmaster, Hard, Standard};

        match level {
            Casual => Self {
                field_council: FieldCouncil::Off,
                economy_ticks: 48,
                military_ticks: 16,
                diplomacy_ticks: 96,
                commands_per_minute: 48,
                recruit_cycles: 20,
                recruit_limit: 12,
                reserve_columns: 0,
                review_peace: false,
                rally_crowd: None,
                recruit_reserve_percent: 135,
                mobilize_percent: 145,
                minimum_campaign_units: 6,
                hegemony_lead_delta: 180,
                order_retry_ticks: 220,
                retarget_distance: 3000,
                main_force_at: 12 * 60 * SIM_TPS,
                patrol_delay: None,
            },
            Standard => Self {
                field_council: FieldCouncil::Off,
                economy_ticks: economy::DECISION_TICKS,
                military_ticks: military::DECISION_TICKS,
                diplomacy_ticks: diplomacy::DECISION_TICKS,
                commands_per_minute: 150,
                recruit_cycles: 20,
                recruit_limit: 20,
                reserve_columns: 1,
                review_peace: true,
                rally_crowd: None,
                recruit_reserve_percent: 100,
                mobilize_percent: 100,
                minimum_campaign_units: 3,
                hegemony_lead_delta: 0,
                order_retry_ticks: 160,
                retarget_distance: 2400,
                main_force_at: 0,
                patrol_delay: Some(90 * SIM_TPS),
            },
            Hard => Self {
                field_council: FieldCouncil::Opening,
                economy_ticks: 16,
                military_ticks: 4,
                diplomacy_ticks: 48,
                commands_per_minute: 270,
                recruit_cycles: 26,
                recruit_limit: 32,
                reserve_columns: 2,
                review_peace: true,
                rally_crowd: Some(12),
                recruit_reserve_percent: 85,
                mobilize_percent: 85,
                minimum_campaign_units: 3,
                hegemony_lead_delta: -75,
                order_retry_ticks: 120,
                retarget_distance: 1800,
                main_force_at: 0,
                patrol_delay: Some(30 * SIM_TPS),
            },
            Grandmaster => Self {
                field_council: FieldCouncil::Full,
                economy_ticks: 12,
                military_ticks: 4,
                diplomacy_ticks: 32,
                commands_per_minute: 480,
                recruit_cycles: 19,
                recruit_limit: 56,
                reserve_columns: 3,
                review_peace: true,
                rally_crowd: Some(6),
                recruit_reserve_percent: 60,
                mobilize_percent: 65,
                minimum_campaign_units: 3,
                hegemony_lead_delta: -145,
                order_retry_ticks: 90,
                retarget_distance: 1200,
                main_force_at: 0,
                patrol_delay: Some(8 * SIM_TPS),
            },
        }
    }

    pub(super) fn for_seat(players: &[ReplayPlayer], owner: i32) -> Self {
        let cpu = players
            .iter()
            .find(|seat| seat.player_id == owner && seat.is_ai);
        let mut profile = Self::for_level(match cpu.and_then(|seat| seat.ai_difficulty) {
            Some(ReplayPlayerAiDifficulty::Casual) => AIDifficulty::Casual,
            Some(ReplayPlayerAiDifficulty::Hard) => AIDifficulty::Hard,
            Some(ReplayPlayerAiDifficulty::Grandmaster) => AIDifficulty::Grandmaster,
            Some(ReplayPlayerAiDifficulty::Standard) | None => AIDifficulty::Standard,
        });
        profile.review_peace &= cpu.is_some();
        profile
    }

    pub(super) fn protect_home(self, tick: u32) -> bool {
        tick < self.main_force_at
    }

    /// Hard coordinates its starting columns until normal mobilization.
    /// Only Grandmaster keeps replanning the entire campaign after that.
    pub(super) fn convene_council(self, tick: u32, mobilize_ticks: u32) -> bool {
        match self.field_council {
            FieldCouncil::Off => false,
            FieldCouncil::Opening => tick < mobilize_ticks,
            FieldCouncil::Full => true,
        }
    }

    pub(super) fn patrol_active(self, view: &PlayerView) -> bool {
        self.patrol_delay.is_some()
            && view.military_delegated
            && view.age != empire_contracts::generated::AgeId::Dark
            && view.hegemony_countdowns.is_empty()
            && view.hegemony_progress.is_some()
    }

    /// Never spend the same treasury twice on a city beat. A collision
    /// defers this muster by one military beat instead of dropping it.
    pub(super) fn muster_due(self, tick: u32, owner: i32, economy_active: bool) -> bool {
        let city_beat =
            |at| economy_active && economy::decision_beat_at(at, owner, self.economy_ticks);
        let due = |at| military::recruitment::should_recruit(at, owner, self);
        !city_beat(tick)
            && (due(tick)
                || tick
                    .checked_sub(self.military_ticks)
                    .is_some_and(|prev| city_beat(prev) && due(prev)))
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Budget {
    batches: VecDeque<(u32, u32)>,
    used: u32,
}

impl Budget {
    pub(super) fn remaining(&mut self, tick: u32, limit: u32) -> u32 {
        while let Some(&(at, count)) = self.batches.front() {
            if tick - at < 60 * SIM_TPS {
                break;
            }
            self.batches.pop_front();
            self.used -= count;
        }
        limit.saturating_sub(self.used)
    }

    pub(super) fn record(&mut self, tick: u32, count: u32) {
        if count != 0 {
            self.batches.push_back((tick, count));
            self.used += count;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_city_beat_cannot_starve_one_seat_of_recruitment() {
        for level in [
            AIDifficulty::Casual,
            AIDifficulty::Standard,
            AIDifficulty::Hard,
            AIDifficulty::Grandmaster,
        ] {
            let p = Profile::for_level(level);
            for seat in 0..8 {
                for active in [false, true] {
                    let period = p.military_ticks * p.recruit_cycles;
                    // Include a full cycle of carry-in collisions for every phase.
                    let count = (period..period * 7)
                        .filter(|&tick| {
                            military::decision_beat_at(tick, seat, p.military_ticks)
                                && p.muster_due(tick, seat, active)
                        })
                        .count();
                    assert_eq!(count, 6, "{level:?} seat {seat}, economy enabled: {active}");
                }
            }
        }
    }

    #[test]
    fn desktop_difficulty_comes_from_the_configured_cpu_seat() {
        let mut seat = ReplayPlayer {
            player_id: 2,
            name: "test".into(),
            civ_id: "test".into(),
            team: 0,
            color_index: 0,
            is_ai: true,
            ai_difficulty: None,
        };
        for (configured, expected, grace) in [
            (None, AIDifficulty::Standard, false),
            (
                Some(ReplayPlayerAiDifficulty::Casual),
                AIDifficulty::Casual,
                true,
            ),
            (
                Some(ReplayPlayerAiDifficulty::Hard),
                AIDifficulty::Hard,
                false,
            ),
            (
                Some(ReplayPlayerAiDifficulty::Grandmaster),
                AIDifficulty::Grandmaster,
                false,
            ),
        ] {
            seat.ai_difficulty = configured;
            let profile = Profile::for_seat(std::slice::from_ref(&seat), seat.player_id);
            assert_eq!(
                profile.commands_per_minute,
                Profile::for_level(expected).commands_per_minute
            );
            assert_eq!(profile.protect_home(12 * 60 * SIM_TPS - 1), grace);
            assert!(!profile.protect_home(12 * 60 * SIM_TPS));
            assert_eq!(
                profile.convene_council(999, 1000),
                matches!(expected, AIDifficulty::Hard | AIDifficulty::Grandmaster)
            );
            assert_eq!(
                profile.convene_council(1000, 1000),
                expected == AIDifficulty::Grandmaster
            );
        }
        seat.is_ai = false;
        assert!(!Profile::for_seat(std::slice::from_ref(&seat), 2).review_peace);
        assert_eq!(
            Profile::for_seat(&[seat], 2).military_ticks,
            military::DECISION_TICKS
        );
    }
}
