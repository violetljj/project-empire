//! Diplomacy, visibility and match rules.

mod abilities;
mod civ;
mod diplomacy;
mod fog;
mod regional_terms;
mod sacred;
mod terms;
mod territory;
mod victory;
mod weariness;

#[cfg(test)]
mod tests;

use empire_contracts::generated::{SimCommand, SimEvent};

use crate::engine::{Phase, TickSystem, World};

pub use abilities::{
    ability_effects, add_prestige, apply_age_branch, edict_effects, edict_gold_income,
};
pub use civ::{
    construction_power, match_param, on_civ_age_up, on_civ_building_complete, on_civ_kill,
    on_civ_unit_spawn, player_has_ballistics, research_cost,
};
pub use diplomacy::{allowed_gate_teams, has_truce, market_fee, received_tributes};
pub(crate) use diplomacy::{hostile, market_fee_percent, release_vassal, set_realm_stance};
pub use fog::{EXPLORED, FogOfWar, FogSnapshot, SightSeat, SightSource, UNEXPLORED, VISIBLE};
pub use terms::{TreatyBrief, TreatyReceipt};
pub use territory::HegemonyTargets;
pub use territory::TrialReading;
pub use territory::{BattleReport, BattleRule, HegemonyStatus};
pub use territory::{FlagObservation, RaceReading, TradeBreak};
pub(crate) use territory::{SavedTerritory, Territory, limited_war_params};
pub use weariness::{credit_harvest, note_war_contact, record_war_loss};

/// Only regional games whose content opts in orient their openings and training exits.
pub(crate) fn inward_muster(world: &World) -> bool {
    world
        .territory
        .as_ref()
        .is_some_and(|t| t.config.inward_muster)
}

pub struct RulesSystem;

impl TickSystem for RulesSystem {
    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::rules())
    }

    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            Phase::CivHooks => civ::step(world),
            Phase::WarWeariness => weariness::step(world),
            Phase::Victory => victory::step(world),
            Phase::AbilityEdicts => abilities::step(world),
            Phase::Treaty if world.treaty_remaining_ticks > 0 => {
                world.treaty_remaining_ticks -= 1;
                if world.treaty_remaining_ticks == 0 {
                    world
                        .events
                        .push(SimEvent::TreatyEnded { tick: world.tick });
                }
            }
            Phase::Terms => {
                territory::step(world);
                terms::step(world);
                diplomacy::expire_flares(world);
            }
            _ => {}
        }
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        diplomacy::command(world, command)
            || terms::command(world, command)
            || abilities::command(world, command)
    }
}
