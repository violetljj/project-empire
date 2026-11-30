use empire_contracts::generated::{
    ProductionQueueItemView, ProductionQueueItemViewKind, ResourceBundle,
};

use crate::math::StateHasher;

/// Building capture or a changed research price can affect who receives the original payment.
pub type ProductionPayment = (i32, ResourceBundle);

pub fn hash_production_payment(
    payment: Option<&ProductionPayment>,
    current_payer: i32,
    current_cost: Option<&ResourceBundle>,
    hasher: &mut StateHasher,
) {
    let Some((payer, cost)) = payment else {
        return;
    };
    if *payer == current_payer && current_cost == Some(cost) {
        return;
    }
    hasher.write_string("productionPayment");
    hasher.write_int(*payer);
    for amount in [cost.food, cost.wood, cost.gold, cost.stone] {
        hasher.write_int(amount);
    }
}

pub fn advance_production(
    item: &mut ProductionQueueItemView,
    population: i32,
    population_cap: i32,
    unit_pop_cost: i32,
) -> bool {
    let blocked = item.kind == ProductionQueueItemViewKind::Unit
        && population + unit_pop_cost > population_cap;
    if item.progress_ticks >= item.total_ticks && blocked {
        return false;
    }
    item.progress_ticks = item.total_ticks.min(item.progress_ticks + 1);
    item.progress_ticks >= item.total_ticks && !blocked
}
