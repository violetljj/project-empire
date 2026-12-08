use empire_contracts::generated::{AgeId, CivAIProfileEcoPriorityWeights, ResourceBundle};
use std::cmp::Reverse;

pub struct SpendingGoal<'a> {
    pub cost: Option<&'a ResourceBundle>,
    pub copies: i32,
    pub priority: i32,
    pub investment: bool,
}

#[derive(Debug, PartialEq, Eq)]
pub struct OreShortfall {
    pub gold: i64,
    pub stone: i64,
}

#[derive(Debug, PartialEq)]
pub struct GatherDemand {
    pub weights: ResourceBundle,
    pub ore_shortfall: Option<OreShortfall>,
}

pub(super) fn resource_parts(bundle: &ResourceBundle) -> [i64; 4] {
    [bundle.food, bundle.wood, bundle.gold, bundle.stone].map(i64::from)
}

// TS uses Math.ceil, including for negative values.
pub(super) fn ceil_quotient(num: i64, den: i64) -> i64 {
    num.div_euclid(den) + i64::from(num.rem_euclid(den) != 0)
}

fn round_quotient(num: i64, den: i64) -> i64 {
    (2 * num + den).div_euclid(2 * den)
}

/// Spend the available stock on bills in stable priority order. The unpaid
/// remainder of each bill contributes to gathering demand.
pub fn resource_priorities(
    age: AgeId,
    worker_count: usize,
    stockpile: &ResourceBundle,
    opening: &ResourceBundle,
    priorities: Option<&CivAIProfileEcoPriorityWeights>,
    goals: &mut [SpendingGoal<'_>],
) -> GatherDemand {
    let mut stock = resource_parts(stockpile);
    let mut demand = resource_parts(opening);
    let weights = priorities.map(|w| [w.food, w.wood, w.gold, w.stone].map(i64::from));
    let total = weights.map_or(0, |weights| weights.into_iter().sum());
    let share = if age == AgeId::Dark || worker_count < 6 {
        1
    } else {
        3
    };
    for i in 0..4 {
        if age == AgeId::Dark && i >= 2 {
            demand[i] = 0;
            continue;
        }
        if let Some(weights) = weights
            && total > 0
        {
            let normalized = round_quotient(100 * weights[i], total);
            demand[i] = round_quotient(demand[i] * (4 - share) + normalized * share, 4);
        }
        demand[i] = ceil_quotient(demand[i], if stock[i] >= 240 { 5 } else { 2 });
    }
    let mut ore_shortfall = None;
    goals.sort_by_key(|goal| Reverse(goal.priority));
    for goal in goals {
        let Some(cost) = goal.cost else { continue };
        let cost = resource_parts(cost);
        for i in 0..4 {
            let bill = cost[i] * i64::from(goal.copies);
            if bill == 0 {
                continue;
            }
            let paid = stock[i].min(bill);
            stock[i] -= paid;
            let missing = bill - paid;
            demand[i] += ceil_quotient(i64::from(goal.priority) * missing.min(400), 400);
            if goal.investment && missing != 0 && i >= 2 {
                let ore = ore_shortfall.get_or_insert(OreShortfall { gold: 0, stone: 0 });
                if i == 2 {
                    ore.gold += missing;
                } else {
                    ore.stone += missing;
                }
            }
        }
    }
    GatherDemand {
        weights: ResourceBundle {
            food: demand[0] as i32,
            wood: demand[1] as i32,
            gold: demand[2] as i32,
            stone: demand[3] as i32,
        },
        ore_shortfall,
    }
}
use super::{TacticalFrame, WildlifeRoutes, can_harvest_on_land, scout_memory::position};
use empire_contracts::generated::{EntityActionState as Action, ResourceType};

pub(super) fn has_income(frame: &TacticalFrame<'_>, kind: ResourceType) -> bool {
    if kind == ResourceType::Gold
        && (frame.view.prosperity_tier > 0
            || frame
                .view
                .visible_objectives
                .iter()
                .any(|site| site.sacred_owner_id == Some(frame.view.player_id)))
    {
        return true;
    }
    if frame.own.items().iter().any(|e| {
        (e.action == Action::Trading
            && e.trade_cargo_resource.unwrap_or(ResourceType::Gold) == kind)
            || (e.action == Action::Returning && e.carry_type == Some(kind) && e.carry_amount > 0)
    }) {
        return true;
    }
    let Some(home) = frame.home else {
        return false;
    };
    let from = position(home);
    let routes = WildlifeRoutes::observe(frame);
    let workable = |e: &crate::engine::VisibleEntityView| {
        e.resource_remaining.unwrap_or(0) > 0
            && frame.definition(e).is_some_and(|d| {
                d.resource_node
                    .as_ref()
                    .is_some_and(|node| node.resource_type == kind)
                    && can_harvest_on_land(d, e, frame.view.player_id)
            })
            && frame.safe_leg(&from, &position(e))
            && routes.lane_open(&from, &position(e), 600)
    };
    frame.resources.reports().any(workable)
        || kind == ResourceType::Food && frame.own.items().iter().copied().any(workable)
}

/// Reservations apply only to paid orders. Placement and price forecasts still see all funds.
#[derive(Default)]
pub(super) struct Investment {
    building: Option<(String, ResourceBundle)>,
    age: Option<(AgeId, ResourceBundle)>,
    livelihood: std::collections::BTreeSet<String>,
}

impl Investment {
    pub(super) fn new<'a>(
        building: Option<&empire_contracts::generated::EntityDef>,
        timber_only: bool,
        age: Option<&empire_contracts::generated::AgeDef>,
        definitions: impl Iterator<Item = &'a empire_contracts::generated::EntityDef>,
    ) -> Self {
        let building = building.and_then(|d| {
            let mut bill = d.cost.clone()?;
            if timber_only {
                bill.food = 0;
                bill.gold = 0;
                bill.stone = 0;
            }
            Some((d.id.clone(), bill))
        });
        if building.is_none() && age.is_none() {
            return Self::default();
        }
        Self {
            building,
            age: age.map(|a| (a.id, a.advance_cost.clone())),
            livelihood: definitions
                .filter(|d| {
                    super::has_tag(d, "house")
                        || !timber_only && super::has_tag(d, "drop_off")
                        || d.resource_node.as_ref().is_some_and(|r| r.is_farm)
                })
                .map(|d| d.id.clone())
                .collect(),
        }
    }

    pub(super) fn blocks(
        &self,
        command: &empire_contracts::generated::SimCommand,
        cost: &ResourceBundle,
        funds: &ResourceBundle,
    ) -> bool {
        use empire_contracts::generated::SimCommand;
        if self.building.is_none() && self.age.is_none() {
            return false;
        }
        match command {
            SimCommand::Build {
                building_def_id, ..
            } if self
                .building
                .as_ref()
                .is_some_and(|(id, _)| id == building_def_id)
                || cost.stone == 0
                    && cost.gold == 0
                    && self.livelihood.contains(building_def_id) =>
            {
                return false;
            }
            SimCommand::AdvanceAge { target_age, .. }
                if self.age.as_ref().is_some_and(|(age, _)| age == target_age) =>
            {
                return false;
            }
            _ => {}
        }
        self.building
            .iter()
            .map(|(_, bill)| bill)
            .chain(self.age.iter().map(|(_, bill)| bill))
            .any(|bill| {
                resource_parts(bill)
                    .into_iter()
                    .zip(resource_parts(cost))
                    .zip(resource_parts(funds))
                    .any(|((reserve, price), stock)| {
                        reserve > 0 && price > 0 && stock - price < reserve
                    })
            })
    }

    pub(super) fn purchased(&mut self, command: &empire_contracts::generated::SimCommand) {
        use empire_contracts::generated::SimCommand;
        match command {
            SimCommand::Build {
                building_def_id, ..
            } if self
                .building
                .as_ref()
                .is_some_and(|(id, _)| id == building_def_id) =>
            {
                self.building = None
            }
            SimCommand::AdvanceAge { target_age, .. }
                if self.age.as_ref().is_some_and(|(age, _)| age == target_age) =>
            {
                self.age = None
            }
            _ => {}
        }
    }
}
