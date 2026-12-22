use empire_contracts::generated::{SIM_TPS, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, VisibleEntityView};

use super::super::objectives::land_near;
use super::{TRADE_RANGE, distance, point};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Stage {
    pub cart: u32,
    pub pair: (u32, u32),
    pub until: u32,
}

pub(super) fn closest_home<'a>(
    home: &[&'a VisibleEntityView],
    from: &Vec2i,
    remote: &VisibleEntityView,
    reachable: impl Fn(&VisibleEntityView, &VisibleEntityView) -> bool,
) -> Option<&'a VisibleEntityView> {
    home.iter()
        .copied()
        .filter(|source| {
            distance(&point(source), &point(remote)) >= TRADE_RANGE.pow(2)
                && reachable(source, remote)
        })
        .min_by_key(|source| (distance(&point(source), from), source.id))
}

pub(super) fn stage<Score: Ord + Copy>(
    view: &PlayerView,
    cart: &VisibleEntityView,
    home: &[&VisibleEntityView],
    remotes: &[&VisibleEntityView],
    quality: impl Fn(&VisibleEntityView, &VisibleEntityView) -> Option<Score>,
    eligible: impl Fn(u32, u32) -> bool,
    reachable: impl Fn(&VisibleEntityView, &VisibleEntityView) -> bool,
) -> Option<(Stage, SimCommand)> {
    let at = point(cart);
    let (_, source, remote) = home
        .iter()
        .copied()
        .filter(|market| distance(&point(market), &at) > 2_500_i64.pow(2))
        .flat_map(|source| remotes.iter().map(move |&remote| (source, remote)))
        .filter(|(source, remote)| eligible(source.id, remote.id))
        .filter_map(|(source, remote)| Some((quality(source, remote)?, source, remote)))
        .max_by_key(|(score, source, remote)| {
            (*score, std::cmp::Reverse((source.id, remote.id)))
        })?;
    // Trade selects the nearest eligible home market to the cart's current position.
    let target = land_near(view, &point(source), true);
    if closest_home(home, &target, remote, reachable)?.id != source.id {
        return None;
    }
    Some((
        Stage {
            cart: cart.id,
            pair: super::pair(source.id, remote.id),
            until: view.tick.saturating_add(40 * SIM_TPS),
        },
        SimCommand::Move {
            player_id: view.player_id,
            queued: None,
            entity_ids: vec![cart.id],
            target,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    ))
}

fn assigned(orders: &[SimCommand], id: u32) -> bool {
    orders.iter().any(|order| match order {
        SimCommand::Trade { entity_ids, .. }
        | SimCommand::Move { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. } => entity_ids.contains(&id),
        _ => false,
    })
}

impl super::Routes {
    /// Repositioning is only necessary until Trade would actually pick
    /// the surveyed origin. Recheck the live pair, not just the distance
    /// to the intended market. Never cancel an unrelated move or a queue.
    pub(in super::super) fn finish_approach(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
    ) {
        let (Some(stage), Some(path)) = (&self.staging, &self.passage) else {
            return;
        };
        let (origin, partner) = path.pair;
        let id = stage.cart;
        if view.tick >= stage.until
            || stage.pair != super::pair(origin, partner)
            || !self.carts.is_empty()
            || assigned(orders, id)
            || self.watch.tracks_failed_route(origin, partner)
            || !self.current_passage(view)
        {
            return;
        }
        let Some(cart) = view.own_entities.iter().find(|e| {
            e.id == id
                && super::live(e)
                && e.action == empire_contracts::generated::EntityActionState::Moving
                && !e.queued_waypoints
                && !e.loaded_cart
                && e.guard_target_id.is_none()
                && super::tagged(view, &e.def_id, "trade")
        }) else {
            return;
        };
        let Some(remote) = view.observed_actor(partner) else {
            return;
        };
        let home: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| super::live(e) && super::origin(view, e))
            .collect();
        let Some(first) = closest_home(&home, &point(cart), remote, |a, b| {
            super::public::linked(view, a.id, b)
        }) else {
            return;
        };
        if first.id != origin
            || cart.march_goal.as_ref() != Some(&land_near(view, &point(first), true))
            || view.visible_enemies.iter().any(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && distance(&point(e), &point(cart)) <= 7_500_i64.pow(2)
                    && super::tagged(view, &e.def_id, "military")
            })
        {
            return;
        }
        let Ok(target_market_id) = i32::try_from(partner) else {
            return;
        };
        self.staging = None;
        self.carts.insert(id, path.pair);
        orders.push(SimCommand::Trade {
            player_id: view.player_id,
            entity_ids: vec![id],
            target_market_id,
            queued: None,
        });
    }

    /// Borrow an idle vehicle for a domestic round trip while the second
    /// depot is still missing. This consumes no training slot, claims no
    /// guards and never pins the vehicle to the long-distance route plan.
    pub(in super::super) fn can_fill_wait(
        &self,
        view: &PlayerView,
        offered: &SimCommand,
        issued: &[SimCommand],
    ) -> bool {
        let SimCommand::Trade {
            entity_ids,
            target_market_id,
            ..
        } = offered
        else {
            return false;
        };
        let [id] = entity_ids.as_slice() else {
            return false;
        };
        if self.lane.is_none()
            || self.staging.is_some()
            || !self.carts.is_empty()
            || view
                .hegemony_progress
                .as_ref()
                .is_none_or(|p| p.economy.guarded_trade_routes > 0 || p.economy.held_ticks > 0)
            || assigned(issued, *id)
        {
            return false;
        }
        let ready = |e: &&VisibleEntityView| super::live(e);
        let Some(cart) = view.own_entities.iter().filter(ready).find(|e| {
            e.id == *id
                && !e.queued_waypoints
                && e.guard_target_id.is_none()
                && e.action == empire_contracts::generated::EntityActionState::Idle
                && !e.loaded_cart
                && super::tagged(view, &e.def_id, "trade")
        }) else {
            return false;
        };
        let Some(remote) = view
            .own_entities
            .iter()
            .filter(ready)
            .find(|e| i32::try_from(e.id).ok() == Some(*target_market_id))
        else {
            return false;
        };
        let home: Vec<_> = view
            .own_entities
            .iter()
            .filter(ready)
            .filter(|e| super::origin(view, e))
            .collect();
        let Some(source) = closest_home(&home, &point(cart), remote, |a, b| {
            super::public::linked(view, a.id, b)
        }) else {
            return false;
        };
        let Some(region) = super::public::district(view, source) else {
            return false;
        };
        !self.watch.tracks_failed_route(source.id, remote.id)
            && super::public::district(view, remote) == Some(region)
            && super::public::district(view, cart) == Some(region)
            && view.regions.iter().flatten().any(|r| {
                r.id == region
                    && super::road::guardable(view, r)
                    && !r.capture.as_ref().is_some_and(|c| c.contested)
            })
    }
}
