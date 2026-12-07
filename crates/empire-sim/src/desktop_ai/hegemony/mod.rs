//! Strategic decisions use the seat's own economy and the public victory announcements.
mod army;
mod expedition;
mod guard;
#[cfg(test)]
mod objective_tests;
mod objectives;
mod opening_raid;
mod preparation;
mod profile;
mod road;
mod scout;
mod strategy;
mod survey;
mod trade;
mod trade_watch;

use std::collections::BTreeSet;

use empire_contracts::generated::{
    DesktopDelegation, EntityKind, ResourceBundle, SIM_TPS, SimCommand, VictoryMode,
};
use serde::{Deserialize, Serialize};

use crate::{
    engine::{PlayerView, VisibleEntityView},
    regiments::config::RegimentRules,
};

use super::Seat;
pub(super) use profile::Profiles;
use profile::{Personality, Route};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Controller {
    personality: Option<Personality>,
    conquest_only: bool,
    strategy: strategy::Strategy,
    army: army::Orders,
    expedition: expedition::Expedition,
    opening_raid: opening_raid::OpeningRaid,
    trade: trade::Routes,
    market_age_cost: Option<ResourceBundle>,
    next_economic_order: u32,
    next_call_up: u32,
    herd_recruits: BTreeSet<String>,
    frontier_settlement: bool,
}

impl Controller {
    pub(super) fn new(
        profiles: &Profiles,
        civilization: &str,
        victory: Option<VictoryMode>,
    ) -> Self {
        Self {
            personality: Some(profiles.for_civilization(civilization)),
            conquest_only: victory.is_some_and(|mode| mode != VictoryMode::Standard),
            market_age_cost: profiles.market_age_cost.clone(),
            ..Self::default()
        }
    }

    pub(super) fn observe_trade<'a>(&mut self, cart_region: impl Fn(u32) -> Option<&'a str>) {
        self.trade.observe_crossings(cart_region);
    }
}

pub(super) fn decide(
    seat: &mut Seat,
    view: &PlayerView,
    rules: &RegimentRules,
    ready: DesktopDelegation,
    release_army: bool,
    visible_blockers: Option<&[u32]>,
    diplomacy_delegated: bool,
) -> Vec<SimCommand> {
    let mut commands = seat.decide(view, rules, ready.clone(), release_army);
    if release_army {
        seat.hegemony.army = army::Orders::default();
        seat.hegemony.expedition = expedition::Expedition::default();
    }
    let Some(policy) = seat.hegemony.personality else {
        return commands;
    };
    if view.regions.is_none() || view.defeated || view.match_ended {
        return commands;
    }
    let hegemony = &mut seat.hegemony;
    if let Some(city) = &view.desktop_city {
        hegemony.frontier_settlement = city
            .rules
            .as_ref()
            .is_some_and(|r| r.district.is_some() || r.rail.is_some());
        if hegemony.herd_recruits.is_empty() {
            hegemony
                .herd_recruits
                .extend(city.livestock_costs.keys().cloned());
        }
        if !hegemony.herd_recruits.is_empty() {
            commands.retain(|order| preparation::within_herd_budget(view, city, order));
        }
    } else if ready.military && !hegemony.herd_recruits.is_empty() {
        // The economy beat has the herd inventory required for mounted orders.
        commands.retain(|order| {
            !matches!(order, SimCommand::Train { unit_def_id, .. }
            if hegemony.herd_recruits.contains(unit_def_id))
        });
    }
    let mut intent =
        hegemony
            .strategy
            .intent(view, policy, hegemony.conquest_only, ready.diplomacy);
    intent.settle_frontier = hegemony.frontier_settlement
        && view.age == empire_contracts::generated::AgeId::Imperial
        && !hegemony.conquest_only;
    if ready.diplomacy
        && let Some(rival) = intent.rival
    {
        if let Some(declaration) = hegemony.strategy.declare(view, rival, intent.intercept) {
            commands.push(declaration);
        }
        if intent.intercept {
            commands.retain(|order| {
                !matches!(order, SimCommand::ProposeTerms { target_player_id, .. }
                    if *target_player_id == rival)
                    && !matches!(order, SimCommand::RespondTerms { offer_id, .. }
                    if view.incoming_offers.iter().any(|offer|
                        offer.id == *offer_id && offer.from_player_id == rival))
            });
        }
    }
    let has_trade_territory = view
        .hegemony_progress
        .as_ref()
        .is_some_and(|progress| progress.diplomacy.controlled_regions >= 2);
    let trade_priority = policy.route == Route::Economy
        && !hegemony.conquest_only
        && has_trade_territory
        && (intent.is_stockpiling() || hegemony.trade.has_lane());
    if trade_priority {
        // The economy deputy runs local commercial loops. Reuse its carts,
        // but give one planner control of trade orders during the route plan.
        commands.retain(|order| match order {
            SimCommand::Trade { .. } => false,
            SimCommand::Train { unit_def_id, .. } => !tagged(view, unit_def_id, "trade"),
            _ => true,
        });
    }
    if ready.military {
        let tactical = if ready.economy && intent.is_stockpiling() && hegemony.army.planned(intent)
        {
            Vec::new()
        } else {
            hegemony.army.decide(
                view,
                rules,
                intent,
                has_trade_territory,
                &hegemony.trade,
                army::Field {
                    blockers: visible_blockers,
                    reserved: seat.home_defense.reserved(),
                    trade_priority,
                },
            )
        };
        let claimed = hegemony.army.claimed();
        if !claimed.is_empty() {
            commands.retain(|order| !army::conflicts(order, claimed));
            seat.military_orders.extend(claimed);
            commands.extend(tactical);
        }
        if let Some(blockers) = visible_blockers
            && !hegemony.conquest_only
            && !(trade_priority && hegemony.trade.has_lane())
        {
            hegemony.expedition.plan(
                view,
                policy.stalemate_ticks,
                &mut commands,
                intent.settle_frontier,
                seat.home_defense.reserved(),
                blockers,
            );
            seat.military_orders.extend(hegemony.expedition.members());
        }
    }
    let reserve = if intent.is_stockpiling() && has_trade_territory {
        policy.caravans * 2
    } else {
        policy.campaign_units
    };
    let safe_to_spend = view.visible_attackers.is_empty()
        || intent.is_stockpiling()
            && view
                .desktop_city
                .as_ref()
                .is_some_and(|city| city.city.resident_counts.sheltered == 0);
    if intent.is_stockpiling() && safe_to_spend {
        trade::protect_stock(view, reserve, &mut commands);
    }
    if ready.economy
        && (safe_to_spend || intent.intercept)
        && view.tick >= hegemony.next_economic_order
    {
        hegemony.next_economic_order = view.tick.saturating_add(120);
        if intent.is_stockpiling() || trade_priority {
            hegemony.trade.plan(
                view,
                policy,
                hegemony.market_age_cost.as_ref(),
                &mut commands,
            );
        }
        if view.military_delegated && (intent.route.is_some() || intent.rival.is_some()) {
            if intent.intercept
                && view.tick >= hegemony.next_call_up
                && let Some(order) = preparation::emergency_militia(view, &commands)
            {
                hegemony.next_call_up = view.tick.saturating_add(30 * SIM_TPS);
                commands.push(order);
            } else {
                let isolated = intent.settle_frontier
                    && hegemony.expedition.isolated(view, policy.stalemate_ticks);
                let home_guard = isolated.then(|| seat.home_defense.reserved());
                if let Some(order) = preparation::mobilize(view, reserve, &commands, home_guard) {
                    commands.push(order);
                }
            }
        }
    }
    hegemony
        .opening_raid
        .orders(view, ready.economy, diplomacy_delegated, &mut commands);
    seat.military_orders.extend(hegemony.opening_raid.members());
    commands
}

fn tagged(view: &PlayerView, def_id: &str, tag: &str) -> bool {
    view.resolved_defs
        .get(def_id)
        .is_some_and(|def| def.tags.iter().any(|name| name == tag))
}

fn soldier(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    actor.hp > 0
        && actor.is_complete
        && actor.garrisoned_in_id.is_none()
        && view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
            def.kind == EntityKind::Unit
                && def.locomotion.is_some()
                && def.tags.iter().any(|name| name == "military")
        })
}
