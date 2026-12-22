//! Optional merchant start: earn real income on one safe, explored public
//! or allied route before the two end provinces are fully controlled. This
//! never labels the shipment as guarded or commandeers an occupied cart.
use super::{
    EntityActionState, PlayerView, Routes, SIM_TPS, SimCommand, TRADE_RANGE, caravan_for, dispatch,
    distance, live, origin, point, public, public_path, tagged,
};
use empire_contracts::generated::AgeId;

impl Routes {
    pub(in super::super) fn commission(
        &mut self,
        view: &PlayerView,
        commands: &mut Vec<SimCommand>,
    ) {
        if view.age == AgeId::Dark
            || view.desktop_city.is_none()
            || self.next_charter.is_some_and(|due| view.tick < due)
            || !self.carts.is_empty()
            || commands.iter().any(|c| {
                matches!(
                    c,
                    SimCommand::Trade { .. }
                        | SimCommand::Train { .. }
                        | SimCommand::AdvanceAge { .. }
                        | SimCommand::Build { .. }
                        | SimCommand::Research { .. }
                )
            })
        {
            return;
        }
        let mut cart = None;
        let mut markets = Vec::new();
        for e in view.own_entities.iter().filter(|e| live(e)) {
            if origin(view, e) {
                if e.production_queue
                    .iter()
                    .any(|item| tagged(view, &item.id, "trade"))
                {
                    return;
                }
                markets.push(e);
            } else if tagged(view, &e.def_id, "trade") {
                if e.action != EntityActionState::Idle {
                    return;
                }
                cart.get_or_insert(e);
            }
        }
        if markets.is_empty() {
            return;
        }
        self.next_charter = Some(view.tick.saturating_add(15 * SIM_TPS));
        self.watch.expire(view.tick);
        let mut best = None;
        for remote in view
            .visible_objectives
            .iter()
            .chain(&view.allied_entities)
            .chain(&view.own_entities)
            .filter(|e| live(e) && public::partner(view, e))
        {
            // Once a cart exists the issuing command always binds its nearest
            // valid home. Evaluate the real endpoints, not a preferred depot.
            let chosen =
                cart.and_then(|c| dispatch::closest_home(&markets, &point(c), remote, |_, _| true));
            for market in &markets {
                if cart.is_some() && chosen.is_none_or(|home| home.id != market.id)
                    || self.watch.tracks_failed_route(market.id, remote.id)
                    || distance(&point(market), &point(remote)) < TRADE_RANGE.pow(2)
                {
                    continue;
                }
                let order = if let Some(c) = cart {
                    let Ok(target_market_id) = i32::try_from(remote.id) else {
                        continue;
                    };
                    SimCommand::Trade {
                        player_id: view.player_id,
                        queued: None,
                        entity_ids: vec![c.id],
                        target_market_id,
                    }
                } else {
                    if !market.production_queue.is_empty() {
                        continue;
                    }
                    let Some(unit) = caravan_for(view, &market.def_id, &view.resources, true)
                    else {
                        continue;
                    };
                    SimCommand::Train {
                        player_id: view.player_id,
                        queued: None,
                        building_id: market.id,
                        unit_def_id: unit.id.clone(),
                        count: 1,
                    }
                };
                if let Some(steps) = public_path::charter(view, market, remote)
                    && steps <= 72
                {
                    let key = (steps, market.id, remote.id);
                    if best.as_ref().is_none_or(|(old, _)| key < *old) {
                        best = Some((key, order));
                    }
                }
            }
        }
        if let Some((_, order)) = best {
            // A lost opening cart is not a reason to pay again immediately.
            if cart.is_some() {
                self.next_charter = Some(view.tick.saturating_add(3 * 60 * SIM_TPS));
            }
            commands.push(order);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::*;
    use empire_contracts::map::MapEntityPlacement;

    #[test]
    fn a_charter_does_not_pretend_to_control_neutral_land_or_cross_a_hostile_flag() {
        let mut engine = district_scene();
        let mut add = |name: &str, owner, x| {
            engine
                .world_mut()
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: name.into(),
                        owner_id: owner,
                        tile_x: x,
                        tile_y: 8,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .unwrap()
        };
        add("market", 0, 3);
        let cart = add("trade_cart", 0, 7);
        let post = add("neutral_market", -1, 17);
        engine.world_mut().update_fog();
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.age = AgeId::Feudal;
        view.regions.as_mut().unwrap()[0].controller_player_id = Some(0);
        view.regions.as_mut().unwrap()[1].controller_player_id = None;
        view.regions.as_mut().unwrap()[1].owner_player_id = None;
        let mut routes = Routes::default();
        let mut orders = Vec::new();
        routes.commission(&view, &mut orders);
        assert!(
            matches!(orders.as_slice(), [SimCommand::Trade { entity_ids, target_market_id,.. }] if *entity_ids == [cart] && *target_market_id==post as i32)
        );
        assert!(!routes.has_lane());
        orders.clear();
        routes.commission(&view, &mut orders);
        assert!(orders.is_empty());
        view.regions.as_mut().unwrap()[1].controller_player_id = Some(1);
        Routes::default().commission(&view, &mut orders);
        assert!(orders.is_empty());
    }
}
