//! Price only what this seat can actually enlist. The common resources
//! determine preference; fame and armaments are separate, non-fungible gates.
use empire_contracts::generated::{EntityDef, SimCommand};

use crate::{
    desktop_ai::economy::{CityView, expeditions::muster_quote},
    engine::PlayerView,
};

pub(super) fn enlistment_price(
    view: &PlayerView,
    city: &CityView,
    unit: &EntityDef,
) -> Option<i32> {
    let (beds, price) = muster_quote(view, city, unit)?;
    (view.population + beds <= view.population_cap).then_some(price)
}

pub(super) fn committing_resources(orders: &[SimCommand]) -> bool {
    // Earlier deputies have already quoted the pre-command stock and beds.
    orders.iter().any(|order| {
        matches!(
            order,
            SimCommand::AdvanceAge { .. }
                | SimCommand::Build { .. }
                | SimCommand::Train { .. }
                | SimCommand::HireMercenaries { .. }
                | SimCommand::Reinforce { .. }
                | SimCommand::Research { .. }
                | SimCommand::RefitUnit { .. }
                | SimCommand::MarketTrade { .. }
        )
    })
}
