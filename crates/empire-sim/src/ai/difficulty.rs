use super::age_rank;
use empire_contracts::generated::{
    AIDifficulty, AgeId, ResourceBundle, SIM_TPS, StartingResourcesMode,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(test, derive(serde::Deserialize), serde(rename_all = "camelCase"))]
pub struct DifficultyRules {
    pub cadence: i32,
    pub apm: usize,
    pub burst: usize,
    pub counter_weight: i32,
    pub micro_depth: i32,
    pub attack_size: i32,
    pub target_workers: i32,
    pub camp_distance: i32,
}

pub const fn difficulty_rules(level: AIDifficulty) -> DifficultyRules {
    match level {
        AIDifficulty::Casual => DifficultyRules {
            cadence: 60,
            apm: 30,
            burst: 3,
            counter_weight: 0,
            micro_depth: 0,
            attack_size: 7,
            target_workers: 12,
            camp_distance: 9000,
        },
        AIDifficulty::Standard => DifficultyRules {
            cadence: 30,
            apm: 72,
            burst: 7,
            counter_weight: 2,
            micro_depth: 1,
            attack_size: 4,
            target_workers: 24,
            camp_distance: 7000,
        },
        AIDifficulty::Hard => DifficultyRules {
            cadence: 12,
            apm: 180,
            burst: 13,
            counter_weight: 4,
            micro_depth: 1,
            attack_size: 2,
            target_workers: 18,
            camp_distance: 6000,
        },
        AIDifficulty::Grandmaster => DifficultyRules {
            cadence: 10,
            apm: 200,
            burst: 12,
            counter_weight: 7,
            micro_depth: 3,
            attack_size: 3,
            target_workers: 32,
            camp_distance: 5500,
        },
    }
}

pub fn cadence_phase(player_id: i32, rules: DifficultyRules) -> i32 {
    (player_id % 8 * rules.cadence).div_euclid(8)
}

/// A grace period for the player's opening, not a pause on the AI's economy or home defense.
pub(super) const fn first_main_attack_tick(level: AIDifficulty) -> u32 {
    match level {
        AIDifficulty::Casual => 12 * 60 * SIM_TPS,
        _ => 0,
    }
}

/// Earliest timber reservation for a first monk producer, and the target monk count.
pub(super) const fn sacred_objective(level: AIDifficulty) -> Option<(u32, usize)> {
    match level {
        AIDifficulty::Hard => Some((9 * 60 * SIM_TPS, 2)),
        AIDifficulty::Grandmaster => Some((6 * 60 * SIM_TPS, 3)),
        _ => None,
    }
}

pub fn combat_interval(rules: DifficultyRules) -> i32 {
    90.min(40 + (3 - rules.micro_depth) * 16)
}

pub fn advance_interval(rules: DifficultyRules) -> i32 {
    180.min(140 + (3 - rules.micro_depth) * 20)
}

pub fn accelerated_opening(
    tick: i32,
    starting_mode: Option<StartingResourcesMode>,
    starting_age: Option<AgeId>,
    age: AgeId,
    resources: &ResourceBundle,
) -> bool {
    tick < 180 * SIM_TPS as i32
        && (matches!(
            starting_mode,
            Some(StartingResourcesMode::Deathmatch | StartingResourcesMode::High)
        ) || starting_age.is_some_and(|start| age_rank(start) >= age_rank(AgeId::Castle))
            || age != AgeId::Dark && resources.food >= 3000 && resources.wood >= 3000)
}
