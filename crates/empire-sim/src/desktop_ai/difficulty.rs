use std::collections::VecDeque;

use empire_contracts::generated::{AIDifficulty, ReplayPlayer, ReplayPlayerAiDifficulty, SIM_TPS};
use serde::{Deserialize, Serialize};

use super::{diplomacy, economy, military};

#[derive(Clone, Copy)]
pub(super) struct Profile {
    pub economy_ticks: u32,
    pub military_ticks: u32,
    pub diplomacy_ticks: u32,
    pub commands_per_minute: u32,
    pub recruit_cycles: u32,
    pub recruit_limit: usize,
    pub recruit_reserve_percent: i32,
    pub mobilize_percent: u32,
    pub minimum_campaign_units: usize,
    pub hegemony_lead_delta: i32,
    pub order_retry_ticks: u32,
    pub retarget_distance: i64,
    pub main_force_at: u32,
}

impl Profile {
    pub(super) const fn for_level(level: AIDifficulty) -> Self {
        use AIDifficulty::{Casual, Grandmaster, Hard, Standard};

        match level {
            Casual => Self {
                economy_ticks: 48,
                military_ticks: 16,
                diplomacy_ticks: 96,
                commands_per_minute: 48,
                recruit_cycles: 20,
                recruit_limit: 12,
                recruit_reserve_percent: 135,
                mobilize_percent: 145,
                minimum_campaign_units: 6,
                hegemony_lead_delta: 180,
                order_retry_ticks: 220,
                retarget_distance: 3000,
                main_force_at: 12 * 60 * SIM_TPS,
            },
            Standard => Self {
                economy_ticks: economy::DECISION_TICKS,
                military_ticks: military::DECISION_TICKS,
                diplomacy_ticks: diplomacy::DECISION_TICKS,
                commands_per_minute: 150,
                recruit_cycles: 20,
                recruit_limit: 20,
                recruit_reserve_percent: 100,
                mobilize_percent: 100,
                minimum_campaign_units: 3,
                hegemony_lead_delta: 0,
                order_retry_ticks: 160,
                retarget_distance: 2400,
                main_force_at: 0,
            },
            Hard => Self {
                economy_ticks: 16,
                military_ticks: 4,
                diplomacy_ticks: 48,
                commands_per_minute: 270,
                recruit_cycles: 26,
                recruit_limit: 32,
                recruit_reserve_percent: 85,
                mobilize_percent: 85,
                minimum_campaign_units: 3,
                hegemony_lead_delta: -75,
                order_retry_ticks: 120,
                retarget_distance: 1800,
                main_force_at: 0,
            },
            Grandmaster => Self {
                economy_ticks: 12,
                military_ticks: 4,
                diplomacy_ticks: 32,
                commands_per_minute: 480,
                recruit_cycles: 19,
                recruit_limit: 56,
                recruit_reserve_percent: 60,
                mobilize_percent: 65,
                minimum_campaign_units: 3,
                hegemony_lead_delta: -145,
                order_retry_ticks: 90,
                retarget_distance: 1200,
                main_force_at: 0,
            },
        }
    }

    pub(super) fn for_seat(players: &[ReplayPlayer], owner: i32) -> Self {
        let level = players
            .iter()
            .find(|seat| seat.player_id == owner && seat.is_ai)
            .and_then(|seat| seat.ai_difficulty);
        Self::for_level(match level {
            Some(ReplayPlayerAiDifficulty::Casual) => AIDifficulty::Casual,
            Some(ReplayPlayerAiDifficulty::Hard) => AIDifficulty::Hard,
            Some(ReplayPlayerAiDifficulty::Grandmaster) => AIDifficulty::Grandmaster,
            Some(ReplayPlayerAiDifficulty::Standard) | None => AIDifficulty::Standard,
        })
    }

    pub(super) fn protect_home(self, tick: u32) -> bool {
        tick < self.main_force_at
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
        }
        seat.is_ai = false;
        assert_eq!(
            Profile::for_seat(&[seat], 2).military_ticks,
            military::DECISION_TICKS
        );
    }
}
