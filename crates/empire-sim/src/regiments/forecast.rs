use empire_contracts::generated::{
    CombatStance, EngagementForecast, EngagementReason, EngagementVerdict, FormationType,
    RegimentState, RegimentView,
};

use super::config::RegimentRules;
use crate::combat::{approach_angle, flanking_percent};

/// Estimates the open-field matchup from the two disclosed rosters. No world or hidden members.
pub fn forecast(
    rules: &RegimentRules,
    ours: &RegimentView,
    theirs: &RegimentView,
) -> EngagementForecast {
    let force =
        |r: &RegimentView| (r.members.len() as i128) * i128::from(rules.member_value(r.archetype));
    let condition = |r: &RegimentView, foe: &RegimentView| {
        let alertness = if r.stance == CombatStance::NoAttack && r.state != RegimentState::Engaged
            || matches!(r.state, RegimentState::Routing | RegimentState::Withdrawing)
        {
            0
        } else if r.state == RegimentState::ChargeBlocked {
            rules.blocked_strength_permille
        } else {
            1000
        };
        let angle = approach_angle(&r.center, &foe.center, foe.facing);
        i128::from(alertness)
            * i128::from(flanking_percent(angle, r.formation == FormationType::Flank))
    };
    let raw = [force(ours), force(theirs)];
    let counter = [
        rules.counter_permille(ours.archetype, theirs.archetype),
        rules.counter_permille(theirs.archetype, ours.archetype),
    ];
    let adjusted = [
        raw[0] * i128::from(counter[0]),
        raw[1] * i128::from(counter[1]),
    ];
    let final_force = [
        adjusted[0] * condition(ours, theirs),
        adjusted[1] * condition(theirs, ours),
    ];
    let compare = |[a, b]: [i128; 2]| {
        if (a - b).abs() * 1000 <= a.max(b) * i128::from(rules.forecast_even_permille) {
            EngagementVerdict::Even
        } else if a > b {
            EngagementVerdict::Advantage
        } else {
            EngagementVerdict::Disadvantage
        }
    };
    let verdict = compare(final_force);
    let reason = if verdict == EngagementVerdict::Even {
        EngagementReason::Even
    } else if compare(adjusted) != verdict {
        EngagementReason::Condition
    } else if compare(raw) != verdict {
        EngagementReason::Counter
    } else {
        EngagementReason::Numbers
    };
    EngagementForecast {
        verdict,
        reason,
        our_archetype: Some(ours.archetype),
        their_archetype: Some(theirs.archetype),
    }
}
