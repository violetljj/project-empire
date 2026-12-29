//! Strategic decisions use the seat's own economy and the public victory announcements.
mod army;
mod egress;
mod expedition;
mod guard;
mod levy;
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
mod treasury;

use std::collections::BTreeSet;

use empire_contracts::generated::{EntityKind, ResourceBundle, SIM_TPS, SimCommand, VictoryMode};
use serde::{Deserialize, Serialize};

use crate::{
    desktop_ai::Persona,
    engine::{PlayerView, VisibleEntityView},
    regiments::config::RegimentRules,
};

use super::{DecisionBeat, Seat};
pub(super) use egress::field_rally;
pub(super) use profile::Profiles;
use profile::{Personality, Route};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Controller {
    personality: Option<Personality>,
    pub(super) conquest_only: bool,
    strategy: strategy::Strategy,
    army: army::Orders,
    expedition: expedition::Expedition,
    egress: egress::Egress,
    watch: levy::Watch,
    opening_raid: opening_raid::OpeningRaid,
    trade: trade::Routes,
    treasury: treasury::Treasury,
    market_age_cost: Option<ResourceBundle>,
    next_economic_order: u32,
    next_call_up: u32,
    home_alert_until: u32,
    herd_recruits: BTreeSet<String>,
    frontier_settlement: bool,
}

impl Controller {
    pub(super) fn new(
        profiles: &Profiles,
        civilization: &str,
        victory: Option<VictoryMode>,
        persona: Persona,
        targets: Option<crate::rules::HegemonyTargets>,
    ) -> Self {
        Self {
            personality: Some(profiles.for_civilization(civilization).styled(persona)),
            conquest_only: victory.is_some_and(|mode| mode != VictoryMode::Standard),
            market_age_cost: profiles.market_age_cost.clone(),
            treasury: treasury::Treasury::new(targets),
            ..Self::default()
        }
    }

    pub(super) fn observe_trade<'a>(&mut self, cart_region: impl Fn(u32) -> Option<&'a str>) {
        self.trade.observe_crossings(cart_region);
    }

    pub(super) fn review_watch(
        &mut self,
        view: &PlayerView,
        economy_beat: bool,
        orders: &mut Vec<SimCommand>,
    ) {
        if self.conquest_only || view.defeated || view.match_ended || view.regions.is_none() {
            return;
        }
        if economy_beat {
            self.watch.review(view, orders, &mut self.next_call_up);
        } else if !self.watch.members().is_empty() {
            orders.retain_mut(|cmd| army::keep_unclaimed(cmd, self.watch.members()));
        }
    }

    pub(super) fn keep_exit(&mut self, view: &PlayerView, orders: &mut Vec<SimCommand>) {
        self.egress
            .keep_open(view, orders, self.strategy.stalled(view));
        self.army.clear_lane(view, orders);
    }

    pub(super) fn needs_late_reconnaissance(&self, view: &PlayerView) -> bool {
        self.strategy.stalled(view)
    }

    // Visible attackers include arrows fired at our scout across the map.
    // Keep the existing warning window only after seeing danger at home.
    fn hold_patrol(&mut self, view: &PlayerView) -> bool {
        if !view.military_delegated {
            return true;
        }
        if view.visible_attackers.is_empty() {
            self.home_alert_until = 0;
        } else if army::threatened_town(view).is_some()
            || view.regions.iter().flatten().any(|r| {
                r.owner_player_id == Some(view.player_id)
                    && r.capture.as_ref().is_some_and(|c| {
                        c.contested
                            || c.player_id
                                .is_some_and(|id| view.visible_attackers.contains(&id))
                    })
            })
        {
            self.home_alert_until = view.tick.saturating_add(180 * SIM_TPS);
        }
        view.tick < self.home_alert_until
    }

    /// A post can be held without issuing a command on this beat. Conversely,
    /// the deputy's hand-back ledger contains units whose mission ended long ago.
    pub(super) fn field_claims(&self, view: &PlayerView, orders: &[SimCommand]) -> BTreeSet<u32> {
        let mut field = guard::withdrawals(view, orders);
        field.extend(self.army.claimed());
        field.extend(self.opening_raid.members());
        field.extend(self.watch.members());
        // A stance or march addressed to one soldier affects the whole regiment.
        for group in &view.regiments {
            if group.members.iter().any(|&id| field.contains(&(id as u32))) {
                field.extend(group.members.iter().map(|&id| id as u32));
            }
        }
        field
    }
}

pub(super) fn decide(
    seat: &mut Seat,
    view: &PlayerView,
    rules: &RegimentRules,
    beat: &DecisionBeat,
    visible_blockers: Option<&[u32]>,
    diplomacy_delegated: bool,
) -> Vec<SimCommand> {
    let mut commands = seat.decide(view, rules, beat);
    let DecisionBeat {
        ready,
        release_army,
        profile,
    } = beat;
    let protect_home = profile.protect_home(view.tick);
    if *release_army {
        seat.hegemony.army = army::Orders::default();
        seat.hegemony.expedition = expedition::Expedition::default();
        seat.hegemony.home_alert_until = 0;
    }
    let Some(mut policy) = seat.hegemony.personality else {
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
    // These are a seat's planning preferences, not any of the victory thresholds.
    policy.mobilize_ticks = policy.mobilize_ticks * profile.mobilize_percent / 100;
    policy.stalemate_ticks = policy.stalemate_ticks * profile.mobilize_percent / 100;
    policy.lead_permille += profile.hegemony_lead_delta;
    policy.war_lead_permille += profile.hegemony_lead_delta;
    let field_command =
        !hegemony.conquest_only && view.military_delegated && view.hegemony_progress.is_some();
    // Coordinating multiple detachments is a post-mobilization skill. Hard
    // retains its ordinary strategic planner, not the full council.
    let coordinated =
        field_command && profile.reserve_columns > 1 && view.tick >= policy.mobilize_ticks;
    let mut intent = if field_command && profile.convene_council(view.tick, policy.mobilize_ticks) {
        hegemony.strategy.council(view, policy, ready.diplomacy)
    } else {
        hegemony
            .strategy
            .intent(view, policy, hegemony.conquest_only, ready.diplomacy)
    };
    if coordinated {
        hegemony
            .strategy
            .reassess(view, &mut intent, ready.diplomacy);
    }
    if field_command && !protect_home && !seat.persona.is_native() {
        intent.prioritize(view, seat.persona, policy, profile.minimum_campaign_units);
    }
    if field_command && profile.review_peace && diplomacy_delegated && !protect_home {
        if ready.diplomacy && strategy::Intent::multipolar(view) {
            seat.diplomacy.keep_fronts_open(view, &mut commands);
        }
        if let Some(neighbor) = intent.counterweight(view, policy, ready.diplomacy) {
            seat.diplomacy.secure_flank(view, neighbor, &mut commands);
        }
    }
    if intent.operation == Some(strategy::Operation::Bank) {
        policy.route = Route::Economy;
    }
    if ready.diplomacy
        && intent.stalled
        && view.military_delegated
        && let Some((rival, offer)) = strategy::exhausted_submission(view)
    {
        commands.retain(|order| {
            !matches!(order, SimCommand::ProposeTerms { target_player_id, .. }
                if *target_player_id == rival)
        });
        commands.push(offer);
    }
    intent.settle_frontier = hegemony.frontier_settlement
        && view.age == empire_contracts::generated::AgeId::Imperial
        && !hegemony.conquest_only;
    if ready.diplomacy
        && let Some(rival) = intent.rival
    {
        if !protect_home
            && let Some(declaration) = hegemony.strategy.declare(
                view,
                rival,
                intent.intercept,
                profile.minimum_campaign_units,
            )
        {
            commands.push(declaration);
        }
        if intent.intercept {
            commands.retain_mut(|order| strategy::intercept_terms(view, rival, order));
        }
    }
    if ready.diplomacy && view.military_delegated {
        commands.retain(|order| hegemony.strategy.worth_retrying(view, order));
    }
    let has_trade_territory = view
        .hegemony_progress
        .as_ref()
        .is_some_and(|progress| progress.diplomacy.controlled_regions >= 2);
    // A territorial race need not abandon a working road. The field planner
    // keeps a mobile group for interception; an unbuilt road claims nobody.
    let race_dispatch = coordinated && intent.intercept && intent.route == Some(Route::Economy);
    let public_trade = policy.route == Route::Diplomacy
        && !hegemony.conquest_only
        && !protect_home
        && view.tick >= policy.mobilize_ticks
        && view.treaty_remaining_ticks <= 0
        && view.military_delegated
        && (!intent.intercept
            || intent.route == Some(Route::Diplomacy)
            || race_dispatch && hegemony.trade.can_resume(view))
        && has_trade_territory
        && (view.visible_attackers.is_empty() || army::threatened_town(view).is_none());
    if ready.economy
        && policy.route == Route::Economy
        && !intent.is_stockpiling()
        && !hegemony.conquest_only
        && !protect_home
        && view.military_delegated
        && view.tick >= policy.mobilize_ticks
        && view.treaty_remaining_ticks <= 0
        && has_trade_territory
        && intent.operation == Some(strategy::Operation::Secure)
        && army::threatened_town(view).is_none()
    {
        hegemony.trade.seek_existing(view);
    }
    let save_for_finish = coordinated
        && !protect_home
        && hegemony.home_alert_until <= view.tick
        && hegemony.treasury.save_for_finish(view, intent);
    let trade_priority = !hegemony.conquest_only
        && has_trade_territory
        && (policy.route == Route::Economy
            && (intent.is_stockpiling() || hegemony.trade.has_lane())
            || (public_trade || save_for_finish) && hegemony.trade.in_service(view));
    let mut local_delivery = None;
    if trade_priority || public_trade && race_dispatch {
        // The economy deputy runs local commercial loops. Reuse its carts,
        // but give one planner control of trade orders during the route plan.
        commands.retain(|order| match order {
            SimCommand::Trade { .. } => {
                if policy.route == Route::Economy
                    && !protect_home
                    && !intent.intercept
                    && hegemony.home_alert_until <= view.tick
                    && view.visible_attackers.is_empty()
                {
                    local_delivery = Some(order.clone());
                }
                false
            }
            SimCommand::Train { unit_def_id, .. } => !tagged(view, unit_def_id, "trade"),
            _ => true,
        });
    }
    let withdrawing = hegemony.opening_raid.withdrawals(
        view,
        ready.economy,
        &mut seat.military,
        rules,
        &mut commands,
    );
    if ready.military && !protect_home {
        let mut unavailable = seat.home_defense.reserved().clone();
        unavailable.extend(hegemony.watch.members());
        unavailable.extend(&withdrawing);
        seat.river.reserve_transit(view, &mut unavailable);
        let tactical = if ready.economy
            && intent.is_stockpiling()
            && hegemony.army.planned(intent)
            && hegemony.army.claimed().is_disjoint(&unavailable)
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
                    reserved: &unavailable,
                    coordinated,
                    reserve_columns: profile.reserve_columns,
                    trade_priority,
                },
            )
        };
        let claimed = hegemony.army.claimed();
        if !claimed.is_empty() {
            commands.retain_mut(|order| army::keep_unclaimed(order, claimed));
            seat.military_orders.extend(claimed);
            commands.extend(tactical);
        }
        let protected_lane = trade_priority
            && hegemony.trade.has_lane()
            && (!intent.stalled
                || view
                    .hegemony_progress
                    .as_ref()
                    .is_some_and(|progress| progress.economy.guarded_trade_routes > 0));
        // A patrol retains its members between reviews. Drop the claim before
        // it can filter the army's latest interception or home-defence order.
        if hegemony.hold_patrol(view)
            || intent.intercept
            || protected_lane
            || intent.operation == Some(strategy::Operation::Breakout)
        {
            hegemony.expedition.stand_down();
        } else if (visible_blockers.is_some() || intent.stalled)
            && (!hegemony.conquest_only || view.conquest && intent.stalled)
        {
            let patrol = profile.patrol_delay.filter(|_| {
                profile.patrol_active(view) && !trade_priority && !intent.is_stockpiling()
            });
            unavailable.extend(hegemony.army.claimed());
            hegemony.expedition.plan(
                view,
                patrol.unwrap_or(policy.stalemate_ticks),
                &mut commands,
                patrol.is_some() || intent.settle_frontier || intent.stalled,
                &unavailable,
                visible_blockers.unwrap_or_default(),
            );
            seat.military_orders.extend(hegemony.expedition.members());
        }
    }
    let reserve = if save_for_finish {
        policy
            .caravans
            .saturating_mul(2)
            .max(policy.campaign_units.div_ceil(2))
    } else if intent.is_stockpiling() && has_trade_territory {
        policy.caravans * 2
    } else {
        policy.campaign_units
    };
    let safe_to_spend = view.visible_attackers.is_empty()
        || (public_trade || intent.is_stockpiling() || intent.stalled)
            && view
                .desktop_city
                .as_ref()
                .is_some_and(|city| city.city.resident_counts.sheltered == 0);
    // A distant scout taking fire is not a reason to release the treasury
    // on a military-only beat. Keep emergency production for attacks at home.
    let banking = intent.operation == Some(strategy::Operation::Bank)
        && hegemony.home_alert_until <= view.tick
        && army::threatened_town(view).is_none();
    if save_for_finish
        || intent.is_stockpiling() && (safe_to_spend || banking)
        || !intent.is_stockpiling()
            && coordinated
            && has_trade_territory
            && !protect_home
            && hegemony.home_alert_until <= view.tick
            && intent.protect_surplus(view)
    {
        trade::protect_stock(view, reserve, &mut commands);
    }
    let purchasing = ready.economy
        && (safe_to_spend || intent.intercept)
        && view.tick >= hegemony.next_economic_order
        && intent.can_fund_campaign(view, policy);
    if purchasing {
        hegemony.next_economic_order = view.tick.saturating_add(120);
        if public_trade && race_dispatch {
            hegemony
                .trade
                .manage(view, policy, None, &mut commands, true);
        } else if intent.is_stockpiling() || trade_priority || public_trade {
            hegemony.trade.plan(
                view,
                if save_for_finish {
                    hegemony.treasury.maintain(policy)
                } else {
                    policy
                },
                hegemony.market_age_cost.as_ref(),
                &mut commands,
            );
            // The strategic planner has first refusal. A road on the map
            // alone should not park an already-paid cart for ten minutes.
            if let Some(order) = local_delivery
                && hegemony.trade.can_fill_wait(view, &order, &commands)
            {
                commands.push(order);
            }
        }
    }
    // Apply earmarks to both deputies. In particular, an automatic
    // caravan order must not spend the advance for this muster.
    if ready.economy {
        hegemony
            .treasury
            .protect_import(view, coordinated && intent.intercept, &mut commands);
    }
    if purchasing && view.military_delegated && (intent.route.is_some() || intent.rival.is_some()) {
        let breach = hegemony.strategy.breach_due(view, intent, policy);
        if intent.intercept
            && view.tick >= hegemony.next_call_up
            && let Some(order) = preparation::emergency_militia(view, &commands)
        {
            hegemony.next_call_up = view.tick.saturating_add(30 * SIM_TPS);
            commands.push(order);
        } else if ((intent.stalled && intent.rival.is_some() && !trade_priority) || breach)
            && let Some(order) = preparation::muster_siege(
                view,
                &commands,
                intent
                    .rival
                    .filter(|_| coordinated && breach && !intent.intercept && !trade_priority),
            )
        {
            commands.push(order);
        } else {
            let isolated = intent.settle_frontier
                && hegemony.expedition.isolated(view, policy.stalemate_ticks);
            let home_guard = isolated.then(|| seat.home_defense.reserved());
            if let Some(order) = preparation::mobilize(
                view,
                || crate::desktop_ai::military::recruitment::Gaps::survey(view, rules),
                reserve,
                &commands,
                home_guard,
                coordinated && intent.intercept,
            ) {
                hegemony.treasury.note_muster(view.tick, &order);
                commands.push(order);
            }
        }
    }
    // Starting a surveyed run costs nothing. A spending freeze must
    // not keep the empty cart driving all the way through a crowded town.
    if ready.economy
        && trade_priority
        && policy.route == Route::Economy
        && !protect_home
        && hegemony.home_alert_until <= view.tick
    {
        hegemony.trade.finish_approach(view, &mut commands);
    }
    if seat.persona == Persona::Merchant
        && ready.economy
        && field_command
        && !protect_home
        && !intent.intercept
        && !intent.stalled
        && view.tick >= policy.mobilize_ticks
        && view.treaty_remaining_ticks <= 0
        && hegemony.home_alert_until <= view.tick
        && army::threatened_town(view).is_none()
    {
        hegemony.trade.commission(view, &mut commands);
    }
    hegemony.opening_raid.orders(
        view,
        ready.economy,
        diplomacy_delegated,
        &withdrawing,
        &mut commands,
    );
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
        && view
            .resolved_defs
            .get(&actor.def_id)
            .is_some_and(field_soldier)
}

fn field_soldier(def: &empire_contracts::generated::EntityDef) -> bool {
    def.kind == EntityKind::Unit
        && def.locomotion.is_some()
        && def.tags.iter().any(|name| name == "military")
        && !def.tags.iter().any(|name| name == "naval")
}
