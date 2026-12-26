use empire_contracts::generated::SimCommand;

use crate::engine::{EconomyStage, Phase, TickStage, TickSystem, World};

use super::{
    AuraEffect, AuraFrame, InfluenceFrame,
    city::{assign_gather_command, build},
    production_world::{cancel, queue_age, research, step_production, train},
    season_world::step_seasons,
    shelter,
    trade::{
        assign_repair, assign_trade, market_trade, set_trade_cargo, step_trade_and_gates,
        toggle_gate,
    },
    workers::Workers,
};

#[derive(Default)]
pub struct EconomySystem {
    auras: AuraFrame,
    influence: InfluenceFrame,
    workers: Workers,
    shelter_threats: Vec<u32>,
    herd_threats: Vec<u32>,
    rally_topology: Option<u64>,
}

impl EconomySystem {
    fn economy(&mut self, world: &mut World, mut mark: impl FnMut(EconomyStage)) {
        mark(EconomyStage::Workers);
        self.workers
            .step(world, &self.auras, &self.influence.bonuses);
        mark(EconomyStage::Residents);
        super::residents::step(world);
        mark(EconomyStage::Mechanics);
        crate::mechanics::step(world, &mut self.herd_threats);
    }

    fn shelter(&mut self, world: &mut World, mut mark: impl FnMut(EconomyStage)) {
        mark(EconomyStage::Shelter);
        shelter::step(world, &mut self.workers, &mut self.shelter_threats);
        mark(EconomyStage::Attendance);
        super::residents::after_shelter(world);
    }

    pub(crate) fn restore(rally_topology: Option<u64>) -> Self {
        Self {
            rally_topology,
            ..Self::default()
        }
    }
}

impl TickSystem for EconomySystem {
    fn run_profiled(
        &mut self,
        phase: Phase,
        world: &mut World,
        observe: &mut dyn FnMut(TickStage),
    ) {
        let mark = |s| observe(TickStage::Economy(s));
        match phase {
            Phase::Economy => self.economy(world, mark),
            Phase::AutoShelter => self.shelter(world, mark),
            _ => self.run(phase, world),
        }
    }

    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::economy(self.rally_topology))
    }

    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            Phase::Seasons => step_seasons(world),
            Phase::BuildingAuras => self.auras.step(world),
            Phase::Influence => {
                self.influence.refresh(world, &self.auras);
                if world.influence_bonuses != self.influence.bonuses {
                    world.influence_bonuses.clone_from(&self.influence.bonuses);
                }
            }
            Phase::Economy => self.economy(world, |_| {}),
            Phase::TradeAndGates => step_trade_and_gates(world, &self.influence.bonuses),
            Phase::Production => {
                let topology = world.building_topology_version;
                let refresh_defaults = self.rally_topology.replace(topology) != Some(topology);
                step_production(world, &self.influence.bonuses, refresh_defaults);
            }
            Phase::BeforeCombat => {
                world.unit_attack_bonuses.clear();
                if self.auras.has_attack_bonus() {
                    world
                        .unit_attack_bonuses
                        .extend(world.entities.owned().filter_map(|entity| {
                            let bonus = self.auras.bonus(entity, AuraEffect::Attack);
                            (bonus != 0).then_some((entity.id, bonus))
                        }));
                }
            }
            Phase::AutoShelter => self.shelter(world, |_| {}),
            _ => {}
        }
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        let owner = command.player_id();
        if !world.players.contains_key(&owner) {
            return false;
        }
        if super::residents::command(world, command) {
            return true;
        }
        if crate::mechanics::command(world, command) {
            return true;
        }
        match command {
            SimCommand::Gather {
                entity_ids,
                resource_entity_id,
                ..
            } => {
                if let Some(city) = &world.residents
                    && world
                        .entities
                        .get(*resource_entity_id)
                        .is_some_and(|target| target.is_complete)
                    && entity_ids.iter().any(|&id| {
                        world
                            .entities
                            .get(id)
                            .is_some_and(|actor| city.manages(actor))
                    })
                {
                    // A mixed selection may still contain fishers or religious units.
                    let other: Vec<_> = entity_ids
                        .iter()
                        .copied()
                        .filter(|&id| {
                            world
                                .entities
                                .get(id)
                                .is_some_and(|actor| !city.manages(actor))
                        })
                        .collect();
                    if other.is_empty() {
                        super::city::reject(
                            world,
                            owner,
                            "Residents work and deliver through their workplaces",
                        );
                        return true;
                    }
                    return assign_gather_command(
                        world,
                        &mut self.workers,
                        owner,
                        &other,
                        *resource_entity_id,
                    );
                }
                return assign_gather_command(
                    world,
                    &mut self.workers,
                    owner,
                    entity_ids,
                    *resource_entity_id,
                );
            }
            SimCommand::Build { .. } => build(world, &mut self.workers, command),
            SimCommand::Train {
                building_id,
                unit_def_id,
                count,
                ..
            } => train(world, owner, *building_id, unit_def_id, *count),
            SimCommand::CancelTrain {
                building_id,
                queue_index,
                ..
            } => cancel(world, owner, *building_id, *queue_index),
            SimCommand::Research {
                building_id,
                tech_id,
                ..
            } => research(world, owner, *building_id, tech_id),
            SimCommand::AdvanceAge { .. } => queue_age(world, command),
            SimCommand::SelectAgeBranch { .. } => {
                if let Some(order) = crate::mechanics::select_branch(world, command) {
                    queue_age(world, &order);
                }
            }
            SimCommand::Repair {
                entity_ids,
                target_entity_id,
                ..
            } => assign_repair(world, owner, entity_ids, *target_entity_id),
            SimCommand::MarketTrade {
                resource,
                action,
                amount,
                ..
            } => market_trade(world, owner, *resource, *action, *amount),
            SimCommand::Trade {
                entity_ids,
                target_market_id,
                ..
            } => {
                if let Ok(target) = u32::try_from(*target_market_id) {
                    assign_trade(world, owner, entity_ids, target);
                }
            }
            SimCommand::TownBell {
                building_id, ring, ..
            } => shelter::town_bell(world, &mut self.workers, owner, *building_id, *ring),
            SimCommand::ToggleAutoShelter { enabled, .. } => {
                shelter::toggle(world, &mut self.workers, owner, *enabled)
            }
            SimCommand::ToggleAutoReseed { enabled, .. } => {
                world
                    .players
                    .get_mut(&owner)
                    .expect("owner exists")
                    .auto_reseed_farms = *enabled;
            }
            SimCommand::ToggleGateLock {
                building_id,
                locked,
                ..
            } => toggle_gate(world, owner, *building_id, *locked),
            SimCommand::SetTradeCargo { .. } => return set_trade_cargo(world, command),
            _ => return false,
        }
        true
    }
}
