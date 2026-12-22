use super::{DifficultyRules, resource_priorities::Investment};
use empire_contracts::generated::{ResourceBundle, SIM_TPS, SimCommand};
use std::collections::{BTreeSet, VecDeque};

#[cfg(test)]
#[path = "tests/budget.rs"]
mod tests;

#[derive(Debug, Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct OrderHistory {
    minute: VecDeque<i32>,
    tactical: VecDeque<i32>,
}

pub struct BudgetObservation<'a> {
    pub tick: i32,
    pub resources: &'a ResourceBundle,
    pub victory_countdown: bool,
    pub enemy_contact: bool,
}

/// A new budget is built for each decision. The seat's accepted orders remain in
/// history for one minute, including orders whose actors later become unavailable.
pub struct OrderBudget<'a> {
    commands: Vec<SimCommand>,
    funds: ResourceBundle,
    busy: BTreeSet<i64>,
    limit: usize,
    emergency_reserve: usize,
    investment: Investment,
    mobilizing: bool,
    tactical: bool,
    reserved: usize,
    tick: i32,
    rules: DifficultyRules,
    history: &'a mut OrderHistory,
}

impl<'a> OrderBudget<'a> {
    pub fn new(
        observation: BudgetObservation<'_>,
        rules: DifficultyRules,
        history: &'a mut OrderHistory,
    ) -> Self {
        let cutoff = observation.tick - SIM_TPS as i32 * 60;
        while history.minute.front().is_some_and(|&tick| tick <= cutoff) {
            history.minute.pop_front();
        }
        while history.tactical.front().is_some_and(|&tick| tick <= cutoff) {
            history.tactical.pop_front();
        }
        let emergency_reserve = if observation.victory_countdown
            || rules.micro_depth == 2 && observation.enemy_contact
        {
            rules.apm.min(4)
        } else {
            0
        };
        let limit = rules
            .burst
            .max(emergency_reserve)
            .min(rules.apm.saturating_sub(history.minute.len()));
        Self {
            commands: Vec::new(),
            funds: observation.resources.clone(),
            busy: BTreeSet::new(),
            limit,
            emergency_reserve,
            investment: Investment::default(),
            mobilizing: false,
            tactical: false,
            reserved: 0,
            tick: observation.tick,
            rules,
            history,
        }
    }

    pub fn commands(&self) -> &[SimCommand] {
        &self.commands
    }

    pub fn into_commands(self) -> Vec<SimCommand> {
        self.commands
    }

    pub(super) fn protect(&mut self, investment: Investment) {
        self.investment = investment;
    }

    pub fn funds(&self) -> &ResourceBundle {
        &self.funds
    }

    pub fn spend_emergency_reserve(&mut self, active: bool) {
        self.mobilizing = active;
    }

    pub fn use_tactical_lane(&mut self, reserve: usize) {
        self.tactical = true;
        self.reserved = reserve;
    }

    pub fn use_economic_lane(&mut self) {
        self.tactical = false;
        self.reserved = 0;
    }

    pub fn available(&self, id: u32) -> bool {
        !self.busy.contains(&i64::from(id))
    }

    pub fn hold(&mut self, ids: &[u32]) {
        self.busy.extend(ids.iter().copied().map(i64::from));
    }

    pub fn can_afford(&self, cost: &ResourceBundle) -> bool {
        can_afford(&self.funds, cost)
    }

    pub fn can_issue_order(&self) -> bool {
        let burst = if self.mobilizing {
            self.limit
        } else {
            self.rules.burst.min(self.limit)
        };
        self.commands.len() < burst.saturating_sub(self.reserved)
            && (self.mobilizing
                || self.history.minute.len() < self.rules.apm - self.emergency_reserve)
            && (self.mobilizing
                || !self.tactical
                || self.rules.micro_depth == 0
                || self.history.tactical.len() < (self.rules.apm * 2).div_ceil(3))
    }

    pub fn issue(&mut self, command: SimCommand, cost: Option<&ResourceBundle>) -> bool {
        if cost.is_some_and(|price| {
            !self.can_afford(price) || self.investment.blocks(&command, price, self.funds())
        }) {
            return false;
        }
        if actor_ids(&command).any(|id| self.busy.contains(&id)) {
            return false;
        }
        if cost.is_none()
            && let SimCommand::Gather {
                player_id,
                resource_entity_id,
                ref entity_ids,
                ..
            } = command
            && let Some(group) = self
                .commands
                .iter_mut()
                .find_map(|previous| match previous {
                    SimCommand::Gather {
                        player_id: previous_player,
                        resource_entity_id: previous_resource,
                        entity_ids,
                        ..
                    } if *previous_player == player_id
                        && *previous_resource == resource_entity_id =>
                    {
                        Some(entity_ids)
                    }
                    _ => None,
                })
        {
            group.extend_from_slice(entity_ids);
            self.hold(entity_ids);
            return true;
        }
        if !self.can_issue_order() {
            return false;
        }
        self.busy.extend(actor_ids(&command));
        if let Some(price) = cost {
            self.investment.purchased(&command);
            self.funds.food -= price.food;
            self.funds.wood -= price.wood;
            self.funds.gold -= price.gold;
            self.funds.stone -= price.stone;
        }
        self.commands.push(command);
        self.history.minute.push_back(self.tick);
        if self.tactical {
            self.history.tactical.push_back(self.tick);
        }
        true
    }
}

pub(super) fn can_afford(funds: &ResourceBundle, cost: &ResourceBundle) -> bool {
    funds.food >= cost.food
        && funds.wood >= cost.wood
        && funds.gold >= cost.gold
        && funds.stone >= cost.stone
}

// The TS budget holds actors, not targets. Garrison uses its units but not the
// building; an age-up reserves the producer as well as any landmark builders.
fn actor_ids(command: &SimCommand) -> impl Iterator<Item = i64> + '_ {
    use SimCommand::*;
    let (unsigned, producer, signed): (&[u32], Option<u32>, &[i32]) = match command {
        Move { entity_ids, .. }
        | AttackMove { entity_ids, .. }
        | AttackTarget { entity_ids, .. }
        | Gather { entity_ids, .. }
        | SetStance { entity_ids, .. }
        | SetFormation { entity_ids, .. }
        | Garrison { entity_ids, .. }
        | Guard { entity_ids, .. }
        | Stop { entity_ids, .. }
        | DeleteEntity { entity_ids, .. }
        | Repair { entity_ids, .. }
        | Trade { entity_ids, .. }
        | AttackGround { entity_ids, .. }
        | UseAbility { entity_ids, .. }
        | SetTradeCargo { entity_ids, .. }
        | DebugKillEntities { entity_ids, .. } => (entity_ids, None, &[]),
        Build { builder_ids, .. } => (builder_ids, None, &[]),
        AdvanceAge {
            building_id,
            builder_ids,
            ..
        } => (
            builder_ids.as_deref().unwrap_or_default(),
            Some(*building_id),
            &[],
        ),
        Train { building_id, .. }
        | LevyDistrict { building_id, .. }
        | HireMercenaries { building_id, .. }
        | SetWorkerSlots { building_id, .. }
        | SetWorkPriority { building_id, .. }
        | CancelTrain { building_id, .. }
        | Research { building_id, .. }
        | Ungarrison { building_id, .. }
        | TownBell { building_id, .. }
        | ToggleGateLock { building_id, .. }
        | UpgradeTurret { building_id, .. } => (&[], Some(*building_id), &[]),
        RefitUnit { entity_id, .. } | RedeemCaptive { entity_id, .. } => (&[], Some(*entity_id), &[]),
        SetRally { building_ids, .. } => (&[], None, building_ids),
        MarketTrade { .. }
        | Subvert { .. }
        | PackBuilding { .. }
        | UnpackBuilding { .. }
        | SlaughterHerd { .. }
        | SelectAgeBranch { .. }
        | Draft { .. }
        | Disband { .. }
        | Reinforce { .. }
        | SetDiplomacy { .. }
        | ProposeTerms { .. }
        | RespondTerms { .. }
        | DeclareIndependence { .. }
        | Resign { .. }
        | Tribute { .. }
        | ToggleAutoReseed { .. }
        | ToggleAutoShelter { .. }
        | MapFlare { .. }
        | SetPlayerAutopilot { .. }
        | SetDelegation { .. }
        | SetCampaignDirective { .. }
        | EnactEdict { .. }
        | SetEconomicPolicy { .. }
        | AdoptDoctrine { .. }
        | DebugGrantResources { .. }
        | DebugSetAge { .. }
        | DebugSpawnEntity { .. }
        | DebugSetFlags { .. } => (&[], None, &[]),
    };
    producer
        .into_iter()
        .chain(unsigned.iter().copied())
        .map(i64::from)
        .chain(signed.iter().copied().map(i64::from))
}
