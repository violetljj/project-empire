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
