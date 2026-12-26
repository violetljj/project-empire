pub(in crate::desktop_ai) mod arsenal;
mod civilization;
pub(super) mod expeditions;
pub(crate) mod garrison;
mod network;
pub(super) mod placement;
mod provisions;
mod recovery;
mod repair;
mod settlement;
#[cfg(test)]
mod signature_tests;
mod study;
mod timber;
mod vanguard;
mod view;
pub(super) mod ward;
mod water_market;

use empire_contracts::generated::{AdvancingAge, AgeId, SimCommand};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, VisibleEntityView};

pub(super) use self::network::queued_caravans;
pub(crate) use self::view::{CityView, MenuCache, observe};
use self::{civilization::Relocation, placement::Sites, recovery::Recovery, view::tagged};

pub const DECISION_TICKS: u32 = 24;

pub(super) fn decision_beat(tick: u32, owner: i32) -> bool {
    decision_beat_at(tick, owner, DECISION_TICKS)
}

pub(super) fn decision_beat_at(tick: u32, owner: i32, period: u32) -> bool {
    (tick + (owner.max(0) as u32 % period) * 4).is_multiple_of(period)
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Controller {
    relocation: Relocation,
    #[serde(default)]
    recovery: Recovery,
    #[serde(default)]
    repair: repair::Crew,
    #[serde(default)]
    timber: timber::Relief,
    #[serde(default)]
    provisions: provisions::Provisions,
}

impl Controller {
    pub fn should_decide(&self, tick: u32, owner: i32) -> bool {
        decision_beat(tick, owner)
    }

    pub fn decide(&mut self, view: &PlayerView) -> Vec<SimCommand> {
        self.decide_at(view, false, super::Persona::Native)
    }

    pub(super) fn decide_at(
        &mut self,
        view: &PlayerView,
        protect_home: bool,
        persona: super::Persona,
    ) -> Vec<SimCommand> {
        let Some(city) = &view.desktop_city else {
            return Vec::new();
        };
        let Some(center) = town(view).or_else(|| {
            let temple = &city
                .rules
                .as_ref()?
                .staged_building
                .as_ref()?
                .building_def_id;
            view.own_entities
                .iter()
                .find(|e| e.hp > 0 && e.is_complete && e.def_id == *temple)
        }) else {
            return Vec::new();
        };
        if view.defeated || view.match_ended {
            return Vec::new();
        }
        let mut sites = Sites::observe(view, city);
        if let Some(order) = self.timber.rebuild(&sites, center) {
            // Never add another market bid to the rescue order. Construction
            // follows on an observation of the settled stock, not a promise.
            return vec![order];
        }
        sites.commercial = persona == super::Persona::Merchant
            && view.military_delegated
            && !protect_home
            && view.visible_attackers.is_empty();
        let mut orders = Vec::with_capacity(3);
        if let Some(age) = advance(city, view, center) {
            orders.push(age);
        }
        if let Some(order) = civilization::raiding(&sites, center, protect_home) {
            orders.push(order);
        }
        if orders
            .iter()
            .any(|order| matches!(order, SimCommand::AdvanceAge { .. }))
        {
            return orders;
        }
        if let Some(bid) = self.provisions.order(&sites) {
            orders.push(bid);
            return orders;
        }
        if let Some(order) = study::order(&sites) {
            orders.push(order);
        }
        if let Some(order) = expeditions::redeem(&sites) {
            orders.push(order);
        }
        if let Some(order) = expeditions::stone(&sites) {
            orders.push(order);
        }
        if view.military_delegated
            && let Some(order) = expeditions::train(&sites)
        {
            orders.push(order);
        }
        if let Some(order) = ward::official(&sites) {
            orders.push(order);
        }
        if let Some(order) = ward::timber(&sites) {
            orders.push(order);
        }
        orders.extend(self.timber.orders(&sites));
        if let Some(order) = water_market::finance(&sites) {
            orders.push(order);
        }
        if view.military_delegated
            && let Some(order) = water_market::hire(&sites)
        {
            orders.push(order);
        }
        if let Some(order) = network::caravan(&sites) {
            orders.push(order);
        }
        if let Some(order) = civilization::slaughter(&sites) {
            orders.push(order);
        } else if let Some(order) = civilization::mounted_training(&sites) {
            orders.push(order);
        }
        // A completed outpost should see use before the next optional
        // building spends the lumber. Do not bid against a prior order.
        if orders.is_empty()
            && let Some(order) = vanguard::train(&sites)
        {
            return vec![order];
        }
        let recovery = self.recovery.orders(&sites, center);
        if !recovery.is_empty() {
            orders.extend(recovery);
        } else if let Some(order) = settlement::staff_gold(&sites) {
            orders.push(order);
        } else if city.city.resident_counts.idle >= 4
            && let Some(order) = settlement::work_slots(&sites)
        {
            orders.push(order);
        } else if let Some(order) = settlement::build(&sites, center) {
            orders.push(order);
        } else if let Some(order) = self.relocation.order(&sites, center) {
            orders.push(order);
        } else if let Some(order) = settlement::work_slots(&sites) {
            orders.push(order);
        }
        if orders.is_empty()
            && let Some(order) = self.repair.order(&sites)
        {
            orders.push(order);
        }
        orders
    }
}

fn town(view: &PlayerView) -> Option<&VisibleEntityView> {
    view.own_entities.iter().find(|e| {
        e.hp > 0
            && e.is_complete
            && view
                .resolved_defs
                .get(&e.def_id)
                .is_some_and(|def| tagged(def, "town_center"))
    })
}

fn advance(city: &CityView, view: &PlayerView, town: &VisibleEntityView) -> Option<SimCommand> {
    if city
        .rules
        .as_ref()
        .is_some_and(|rules| rules.staged_building.is_some())
    {
        return expeditions::offering(city, view);
    }
    if let Some((target_age, cost)) = &city.standard_age {
        return (crate::economy::contains(&view.resources, cost)
            && !town
                .production_queue
                .iter()
                .any(|q| q.kind == empire_contracts::generated::ProductionQueueItemViewKind::Age))
        .then_some(SimCommand::AdvanceAge {
            player_id: view.player_id,
            queued: None,
            building_id: town.id,
            target_age: *target_age,
            branch_id: None,
            landmark_tile: None,
            builder_ids: None,
        });
    }
    let mechanics = city.mechanics.as_ref()?;
    let progress = mechanics.age_progress.as_ref()?;
    if progress.current < progress.threshold {
        return None;
    }
    if let Some(cost) = city
        .rules
        .as_ref()
        .and_then(|rules| rules.plunder.as_ref())
        .and_then(|plunder| {
            plunder
                .age_costs
                .iter()
                .find(|cost| cost.target_age == progress.target_age)
        })
        && (cost.plunder > mechanics.plunder_balance
            || !crate::economy::contains(&view.resources, &cost.resources))
    {
        return None;
    }
    let target_age = match progress.target_age {
        AdvancingAge::Feudal => AgeId::Feudal,
        AdvancingAge::Castle => AgeId::Castle,
        AdvancingAge::Imperial => AgeId::Imperial,
    };
    let branch_id = mechanics
        .pending_age_branch
        .as_ref()
        .and_then(|branch| branch.choices.first())
        .map(|choice| choice.id.clone());
    Some(SimCommand::AdvanceAge {
        player_id: view.player_id,
        queued: None,
        building_id: town.id,
        target_age,
        branch_id,
        landmark_tile: None,
        builder_ids: None,
    })
}
