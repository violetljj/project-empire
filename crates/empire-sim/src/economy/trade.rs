use std::collections::BTreeMap;

use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, MarketPrices, ResourceBundle, ResourceType,
    RulesetId, SimCommand, SimCommandMarketTradeAction,
};

use crate::{
    engine::{Entity, Player, World, can_interact, interaction_path},
    math::dist_milli,
    rules::{allowed_gate_teams, edict_gold_income, market_fee, match_param},
};

use super::{
    MarketFee, MarketFill,
    city::{cancel_orders, owner_actors},
    exchange_market,
    gathering::{distance_sq, has_tag},
    resources::resource_mut,
    world_helpers::{building_rect, point, reach, table_number},
};

/// Minimum squared centre distance, in milli-tiles, for an eligible pair.
pub const MIN_ROUTE_SQUARED: u128 = 8000 * 8000;

/// A completed unloading. No remote location or state is exposed here.
#[derive(Clone, Copy, Debug, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PaidTrip {
    pub tick: u32,
    pub cart: u32,
    pub home: u32,
    pub crossed: bool,
    pub resource: ResourceType,
    pub amount: i32,
    pub bonus_food: i32,
}

#[cfg(test)]
mod post_tests;

/// A trading post remains a destination after it changes hands. Ownership
/// and alliances are checked separately, not inferred from its original tags.
pub fn is_trade_post(def: &EntityDef) -> bool {
    def.is_trade_waystation == Some(true) || has_tag(def, "neutral_market")
}

/// Some waystations also carry the market tag, but only a regular market
/// can originate a desktop route.
pub fn is_trade_origin(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building && has_tag(def, "market") && !is_trade_post(def)
}

pub(super) fn complete(entity: &Entity) -> bool {
    entity.is_complete && entity.action != Action::Dead
}

fn home_market(world: &World, entity: &Entity) -> bool {
    let def = world.get_def_for_entity(entity);
    complete(entity)
        && if world.config.ruleset == Some(RulesetId::DesktopV1) {
            is_trade_origin(def)
        } else {
            def.kind == EntityKind::Building && has_tag(def, "market")
        }
}

fn reachable_market(world: &World, owner: i32, entity: &Entity, home: Option<u32>) -> bool {
    if !complete(entity) {
        return false;
    }
    let def = world.get_def_for_entity(entity);
    if entity.owner_id == owner {
        world.config.ruleset == Some(RulesetId::DesktopV1) && is_trade_post(def)
            || def
                .building_aura
                .as_ref()
                .is_some_and(|aura| aura.is_domestic_trade_hub == Some(true))
            || has_tag(def, "market")
                && crate::mechanics::network::domestic_route(world, owner, entity.id, home)
    } else if entity.owner_id == -1 {
        is_trade_post(def)
    } else {
        has_tag(def, "market") && world.mutually_allied(owner, entity.owner_id)
    }
}

fn trade_homes<'a>(
    world: &'a World,
    owner: i32,
    remote: &'a Entity,
) -> impl Iterator<Item = &'a Entity> {
    world.entities.owned().filter(move |entity| {
        entity.owner_id == owner
            && home_market(world, entity)
            && distance_sq(&point(entity), &point(remote)) >= MIN_ROUTE_SQUARED
            && reachable_market(world, owner, remote, Some(entity.id))
    })
}

pub(super) fn has_trade_route(world: &World, owner: i32, remote: &Entity) -> bool {
    reachable_market(world, owner, remote, None)
        && trade_homes(world, owner, remote).next().is_some()
}

fn protects_market(world: &World, player: &Player) -> bool {
    player
        .doctrine_id
        .as_deref()
        .and_then(|id| world.table_row("doctrines", id))
        .is_some_and(|row| row["marketNoPricePenalty"].as_bool() == Some(true))
}

fn market_terms(world: &World, owner: &Player) -> Option<MarketFee> {
    let fee = if world.config.ruleset == Some(RulesetId::DesktopV1) {
        if !world
            .entities
            .owned()
            .any(|e| e.owner_id == owner.player_id && home_market(world, e))
        {
            return None;
        }
        crate::rules::market_fee_percent(world, owner)
    } else {
        market_fee(world, owner)?
    };
    let fee = fee.min(owner.market_fee_percent.unwrap_or(fee));
    let policy = owner
        .economic_policy_id
        .as_deref()
        .and_then(|id| world.table_row("economicPolicies", id));
    Some(MarketFee {
        basis_points: fee * (100 - table_number(policy, "marketFeeDiscountPct")).max(0),
        guild: protects_market(world, owner),
        guild_buyback: world
            .players
            .values()
            .any(|p| !p.defeated && protects_market(world, p)),
    })
}

/// Current gold paid or received for one 100-unit lot. Preview each sale on
/// its own copies, including policy discounts and the guild buyback limit.
pub fn market_quotes(world: &World, owner: i32) -> Option<(MarketPrices, MarketPrices)> {
    let fee = market_terms(world, world.players.get(&owner)?)?;
    let sell = |resource| {
        let mut stock = ResourceBundle {
            food: 100,
            wood: 100,
            stone: 100,
            gold: 0,
        };
        exchange_market(
            &mut stock,
            &mut world.market_prices.clone(),
            resource,
            SimCommandMarketTradeAction::Sell,
            100,
            fee,
        );
        stock.gold
    };
    let ask = super::effective_market_prices(&world.market_prices, fee.guild);
    let bid = MarketPrices {
        food: sell(ResourceType::Food),
        wood: sell(ResourceType::Wood),
        stone: sell(ResourceType::Stone),
    };
    Some((ask, bid))
}

pub(super) fn market_trade(
    world: &mut World,
    owner_id: i32,
    ty: ResourceType,
    action: SimCommandMarketTradeAction,
    amount: i32,
) {
    // A town that actually lost its timber works may buy exactly one
    // replacement lot, not sell, request another commodity or bypass
    // the market for bulk trades. The ordinary exchange settles the
    // live price, affordability, transaction record and price change.
    let Some(quoted) = market_terms(world, &world.players[&owner_id]).or_else(|| {
        (ty == ResourceType::Wood
            && action == SimCommandMarketTradeAction::Buy
            && amount == 100
            && world
                .residents
                .as_ref()
                .is_some_and(|c| c.can_buy_timber(world, owner_id)))
        .then_some(MarketFee {
            basis_points: 0,
            guild: false,
            guild_buyback: false,
        })
    }) else {
        if let Some(analytics) = &mut world.analytics {
            let mut fill = MarketFill::new(ty, action, amount);
            fill.reason = Some("market");
            analytics.treasury_mut(owner_id).exchange(world.tick, fill);
        }
        return;
    };
    let resources = &mut world
        .players
        .get_mut(&owner_id)
        .expect("owner exists")
        .resources;
    let fill = exchange_market(
        resources,
        &mut world.market_prices,
        ty,
        action,
        amount,
        quoted,
    );
    if ty == ResourceType::Wood
        && action == SimCommandMarketTradeAction::Buy
        && fill.units > 0
        && let Some(city) = &mut world.residents
    {
        city.bought_timber(owner_id);
    }
    if let Some(analytics) = &mut world.analytics {
        analytics.treasury_mut(owner_id).exchange(world.tick, fill);
    }
}

fn clear_order(actor: &mut Entity) {
    cancel_orders(actor);
    actor.replace_waypoints(Vec::new());
    actor.target_entity_id = None;
    actor.gather_target_id = None;
    actor.drop_off_target_id = None;
}

pub(super) fn assign_trade(world: &mut World, owner: i32, ids: &[u32], remote_id: u32) {
    let Some(remote) = world
        .entities
        .get(remote_id)
        .filter(|entity| reachable_market(world, owner, entity, None))
    else {
        return;
    };
    let homes: Vec<_> = trade_homes(world, owner, remote)
        .map(|entity| entity.id)
        .collect();
    for id in owner_actors(world, owner, ids) {
        let cart = world.entities.get(id).expect("selected cart exists");
        let def = world.get_def_for_entity(cart);
        if !def
            .locomotion
            .as_ref()
            .is_some_and(|movement| movement.speed_milli_per_tick > 0)
            || !has_tag(def, "trade")
        {
            continue;
        }
        let home = homes
            .iter()
            .filter_map(|&id| world.entities.get(id))
            .map(|e| (distance_sq(&point(e), &point(cart)), e.id))
            .min()
            .map(|(_, id)| id);
        let Some(home) = home else { continue };
        if cart.action == Action::Trading
            && cart.trade_home_market_id == Some(home)
            && cart.trade_remote_market_id == Some(remote_id)
        {
            continue;
        }
        let cart = world.entities.get_mut(id).expect("selected cart exists");
        clear_order(cart);
        cart.action = Action::Trading;
        cart.trade_home_market_id = Some(home);
        cart.trade_remote_market_id = Some(remote_id);
        cart.trade_leg = Some("to_remote".into());
        cart.trade_gold_carried = 0;
    }
}

fn trade_yield_pct(world: &World, owner: &Player) -> i32 {
    let stations = world
        .entities
        .roster(crate::engine::Roster::Waystations)
        .filter(|site| {
            site.waystation_owner_id == Some(owner.player_id)
                && complete(site)
                && world.get_def_for_entity(site).is_trade_waystation == Some(true)
        })
        .take(2)
        .count() as i32;
    let policy = owner
        .economic_policy_id
        .as_deref()
        .and_then(|id| world.table_row("economicPolicies", id));
    let doctrine = owner
        .doctrine_id
        .as_deref()
        .and_then(|id| world.table_row("doctrines", id));
    stations * 25 + table_number(policy, "tradeYieldPct") + table_number(doctrine, "tradeYieldPct")
}

fn step_cart(world: &mut World, id: u32, bonuses: &BTreeMap<u32, i32>) {
    let cart = world.entities.get(id).expect("cart exists");
    let owner = &world.players[&cart.owner_id];
    let owner_id = owner.player_id;
    let home = cart
        .trade_home_market_id
        .and_then(|id| world.entities.get(id));
    let remote = cart
        .trade_remote_market_id
        .and_then(|id| world.entities.get(id));
    let (Some(home), Some(remote)) = (home, remote) else {
        return cancel_trade(world, id);
    };
    if home.owner_id != owner_id
        || !home_market(world, home)
        || distance_sq(&point(home), &point(remote)) < MIN_ROUTE_SQUARED
        || !reachable_market(world, owner_id, remote, Some(home.id))
    {
        return cancel_trade(world, id);
    }
    let outbound = cart.trade_leg.as_deref() == Some("to_remote");
    let target = if outbound { remote } else { home };
    if !can_interact(world, cart, target) {
        if cart.waypoints.is_empty() {
            let path = interaction_path(world, cart, target);
            world
                .entities
                .get_mut(id)
                .expect("cart exists")
                .replace_waypoints(path);
        }
        return;
    }
    let path = interaction_path(world, cart, if outbound { home } else { remote });
    let mut new_cargo = 0;
    if outbound {
        let dist = dist_milli(home.x, home.y, remote.x, remote.y);
        let base_gold = (dist * 24 / 10_000).clamp(15, 180) as i32;
        let pct = bonuses.get(&home.id).copied().unwrap_or_default()
            + match_param(world, owner_id, "tradeBonusGoldPct", 0)
            + trade_yield_pct(world, owner);
        new_cargo = crate::mechanics::network::trade_yield(
            world,
            owner_id,
            home.id,
            (base_gold * (100 + pct)).div_euclid(100).max(0),
        );
    } else {
        let kind = cart.trade_cargo_resource.unwrap_or(ResourceType::Gold);
        let amount = cart.trade_gold_carried;
        let amount = match kind {
            ResourceType::Gold => edict_gold_income(world, owner_id, amount),
            ResourceType::Stone => (amount * 75).div_euclid(100),
            _ => amount,
        };
        let food = match_param(world, owner_id, "tradeBonusFood", 0);
        let crossed = world.trade_crosses_regions(home, remote);
        let amount = if crossed
            && amount > 0
            && let Some(city) = &mut world.residents
        {
            city.receive_caravan(world.tick, owner_id, home, amount)
        } else {
            amount
        };
        let paid = PaidTrip {
            tick: world.tick,
            cart: id,
            home: home.id,
            crossed,
            resource: kind,
            amount,
            bonus_food: food,
        };
        if kind == ResourceType::Gold
            && let Some(analytics) = &mut world.analytics
        {
            analytics.record_trade_gold(owner_id, amount);
        }
        let stock = &mut world
            .players
            .get_mut(&owner_id)
            .expect("owner exists")
            .resources;
        *resource_mut(stock, kind) += amount;
        stock.food += food;
        if let Some(analytics) = &mut world.analytics {
            analytics.treasury_mut(owner_id).unload(paid);
        }
        super::residents::Residents::settle_market(world, id, amount);
    }
    let cart = world.entities.get_mut(id).expect("cart exists");
    cart.trade_gold_carried = new_cargo;
    cart.trade_leg = Some(if outbound { "to_home" } else { "to_remote" }.into());
    cart.replace_waypoints(path);
}

fn cancel_trade(world: &mut World, id: u32) {
    let cart = world.entities.get_mut(id).expect("cart exists");
    cart.replace_waypoints(Vec::new());
    cart.action = Action::Idle;
    cart.trade_home_market_id = None;
    cart.trade_remote_market_id = None;
    cart.trade_leg = None;
    cart.trade_gold_carried = 0;
}

pub(super) fn assign_repair(world: &mut World, owner: i32, ids: &[u32], target_id: u32) {
    let Some(target) = world.entities.get(target_id).filter(|target| {
        complete(target)
            && target.garrisoned_in_id.is_none()
            && target.hp < target.max_hp
            && (target.owner_id == owner || world.mutually_allied(owner, target.owner_id))
    }) else {
        return;
    };
    let def = world.get_def_for_entity(target);
    if def.kind != EntityKind::Building && !has_tag(def, "siege") {
        return;
    }
    for id in owner_actors(world, owner, ids) {
        let worker = world.entities.get(id).expect("selected worker exists");
        let def = world.get_def_for_entity(worker);
        if def.gatherer.is_none()
            || !def
                .locomotion
                .as_ref()
                .is_some_and(|movement| movement.speed_milli_per_tick > 0)
        {
            continue;
        }
        {
            let worker = world.entities.get_mut(id).expect("selected worker exists");
            clear_order(worker);
            worker.action = Action::Repairing;
            worker.target_entity_id = Some(target_id);
        }
        let worker = world.entities.get(id).expect("selected worker exists");
        let target = world.entities.get(target_id).expect("repair target exists");
        if !reach(world, worker, target) {
            let route = interaction_path(world, worker, target);
            world
                .entities
                .get_mut(id)
                .expect("selected worker exists")
                .replace_waypoints(route);
        }
    }
}

fn set_gate_access(world: &mut World, id: u32, lock_changed: bool) {
    let gate = world.entities.get(id).expect("gate exists");
    let owner = &world.players[&gate.owner_id];
    let Some(rect) = building_rect(gate, world.get_def_for_entity(gate)) else {
        return;
    };
    let allowed = allowed_gate_teams(world, owner.player_id);
    let index = world.nav.index(rect.x, rect.y);
    world.nav.set_gate_access(
        index,
        gate.gate_locked,
        owner.team,
        &allowed,
        (rect.width, rect.height),
        lock_changed,
    );
}

pub(super) fn toggle_gate(world: &mut World, owner: i32, id: u32, locked: bool) {
    let Some(gate) = world.entities.get(id).filter(|gate| {
        complete(gate) && gate.owner_id == owner && world.get_def_for_entity(gate).footprint.is_gate
    }) else {
        return;
    };
    let changed = gate.gate_locked != locked;
    let gate = world.entities.get_mut(id).expect("gate exists");
    gate.gate_locked = locked;
    if locked {
        gate.gate_open = false;
    }
    set_gate_access(world, id, changed);
}

pub(super) fn step_trade_and_gates(world: &mut World, bonuses: &BTreeMap<u32, i32>) {
    let candidates: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::Owned)
        .filter(|entity| {
            entity.owner_id >= 0
                && entity.action != Action::Dead
                && entity.garrisoned_in_id.is_none()
                && (world.actor_profile(entity).gate
                    || entity.is_complete
                        && matches!(entity.action, Action::Trading | Action::Repairing))
        })
        .map(|entity| entity.id)
        .collect();
    for id in candidates {
        let entity = world.entities.get(id).expect("candidate exists");
        if !world.players.contains_key(&entity.owner_id) {
            continue;
        }
        let gate = world.actor_profile(entity).gate;
        if entity.action == Action::Trading {
            step_cart(world, id, bonuses);
        } else if entity.action == Action::Repairing
            && entity.waypoints.is_empty()
            && let Some(target) = entity
                .target_entity_id
                .and_then(|id| world.entities.get(id))
                .filter(|target| !reach(world, entity, target))
        {
            let route = interaction_path(world, entity, target);
            world
                .entities
                .get_mut(id)
                .expect("candidate exists")
                .replace_waypoints(route);
        }
        if gate {
            set_gate_access(world, id, false);
            let entity = world.entities.get(id).expect("gate exists");
            let half_x = (entity.footprint_tiles_x.unwrap_or(1) - 1) * 500;
            let half_y = (entity.footprint_tiles_y.unwrap_or(1) - 1) * 500;
            let open = entity.is_complete
                && !entity.gate_locked
                && world
                    .entities
                    .roster(crate::engine::Roster::UnitsAndBuildings)
                    .any(|other| {
                        if other.action == Action::Dead || other.garrisoned_in_id.is_some() {
                            return false;
                        }
                        let dx = (0i64).max(
                            (i64::from(other.x) - i64::from(entity.x)).abs() - i64::from(half_x),
                        );
                        let dy = (0i64).max(
                            (i64::from(other.y) - i64::from(entity.y)).abs() - i64::from(half_y),
                        );
                        dx <= 1800
                            && dy <= 1800
                            && dx * dx + dy * dy <= 1800 * 1800
                            && (other.owner_id == entity.owner_id
                                || world.mutually_allied(entity.owner_id, other.owner_id))
                            && world.actor_profile(other).kind == EntityKind::Unit
                    });
            world.entities.get_mut(id).expect("gate exists").gate_open = open;
        }
    }
}

pub(super) fn set_trade_cargo(world: &mut World, command: &SimCommand) -> bool {
    let SimCommand::SetTradeCargo {
        player_id,
        entity_ids,
        resource,
        ..
    } = command
    else {
        return false;
    };
    for &id in entity_ids {
        let existing = world.entities.get(id).filter(|entity| {
            entity.owner_id == *player_id
                && complete(entity)
                && has_tag(world.get_def_for_entity(entity), "trade")
        });
        if existing.is_some() {
            world
                .entities
                .get_mut(id)
                .expect("selected cart exists")
                .trade_cargo_resource = Some(*resource);
        }
    }
    true
}
