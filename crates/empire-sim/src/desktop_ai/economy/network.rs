use super::placement::{Sites, tile};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{
    EntityActionState, EntityDef, ProductionQueueItemViewKind, SimCommand,
};

fn hub(def: &EntityDef) -> bool {
    def.building_aura
        .as_ref()
        .is_some_and(|aura| aura.is_domestic_trade_hub == Some(true))
}

/// Place a second building within link range. Space markets far enough apart to run a real route.
pub(super) fn extend(sites: &Sites, center: &VisibleEntityView) -> Option<SimCommand> {
    let view = sites.view;
    let rules = sites.city.rules.as_ref()?;
    let rule = rules.network.as_ref()?;
    let nodes = sites.city.mechanics.as_ref()?.networks.as_ref()?;
    let trade = rule.trade_bonus_per_node_bps > 0;
    // Courtyards extend a route, but cannot buy or dispatch cargo. A market
    // plus a relay still needs a second trading endpoint.
    let matches = |def: &EntityDef| {
        def.tags.iter().any(|tag| rule.building_tags.contains(tag))
            && (!trade || crate::economy::is_trade_origin(def))
    };
    if nodes.iter().any(|network| {
        network.entity_ids.len() >= 2
            && (!trade
                || view
                    .own_entities
                    .iter()
                    .filter(|e| {
                        network.entity_ids.contains(&e.id)
                            && view.resolved_defs.get(&e.def_id).is_some_and(matches)
                    })
                    .nth(1)
                    .is_some())
    }) {
        return None;
    }
    if view.own_entities.iter().any(|e| {
        e.hp > 0 && !e.is_complete && view.resolved_defs.get(&e.def_id).is_some_and(matches)
    }) {
        return None;
    }
    let existing = view.own_entities.iter().find(|e| {
        e.hp > 0 && e.is_complete && view.resolved_defs.get(&e.def_id).is_some_and(matches)
    });
    let def = sites
        .city
        .available
        .iter()
        .filter_map(|id| view.resolved_defs.get(id))
        .filter(|def| {
            matches(def)
                && def.age as u8 <= view.age as u8
                && sites.affords(def)
                && !super::tagged(def, "vanguard_post")
                && rules
                    .staged_building
                    .as_ref()
                    .is_none_or(|stage| stage.building_def_id != def.id)
        })
        .min_by_key(|def| {
            let cost = def.cost.as_ref().expect("affordable building");
            let vision = def.vision_radius_tiles.max(1);
            // When building a beacon prefer vision; don't fill the town center with isolated wall tiles.
            (cost.wood + cost.stone + cost.gold - vision * 8, &def.id)
        })?;
    let Some(first) = existing else {
        return sites.build(def, tile(center), 4, 8);
    };
    let min_radius = if trade { 8 } else { rule.link_radius_tiles / 2 };
    sites.build_within_matching(def, first, rule.link_radius_tiles, |plot| {
        !plot.within(first, min_radius)
    })
}

/// Payment is made when training starts. Count those commitments across
/// *all* our producers; another empty market is not an unspent cart slot.
pub(in crate::desktop_ai) fn queued_caravans(view: &PlayerView) -> usize {
    view.own_entities
        .iter()
        .filter(|actor| actor.hp > 0)
        .flat_map(|actor| &actor.production_queue)
        .filter(|item| {
            item.kind == ProductionQueueItemViewKind::Unit
                && view
                    .resolved_defs
                    .get(&item.id)
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "trade"))
        })
        .count()
}

pub(super) fn caravan(sites: &Sites) -> Option<SimCommand> {
    let view = sites.view;
    let rules = sites.city.rules.as_ref()?;
    if rules.network.as_ref()?.trade_bonus_per_node_bps == 0 {
        return None;
    }
    let home_def = &rules.mercenary.as_ref()?.market_def_id;
    let home = view
        .own_entities
        .iter()
        .find(|e| e.hp > 0 && e.is_complete && &e.def_id == home_def)?;
    let distance =
        |e: &VisibleEntityView| i64::from(e.x - home.x).pow(2) + i64::from(e.y - home.y).pow(2);
    let connected = sites
        .city
        .mechanics
        .as_ref()?
        .networks
        .as_ref()?
        .iter()
        .find(|nodes| nodes.entity_ids.contains(&home.id));
    let remote = view
        .own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && e.is_complete
                && distance(e) >= 8_000_i64.pow(2)
                && view.resolved_defs.get(&e.def_id).is_some_and(|def| {
                    hub(def)
                        || (crate::economy::is_trade_origin(def)
                            && connected.is_some_and(|nodes| nodes.entity_ids.contains(&e.id)))
                })
        })
        .min_by_key(|e| (distance(e), e.id))?;
    let carts = view.own_entities.iter().filter(|e| {
        e.hp > 0
            && view.resolved_defs.get(&e.def_id).is_some_and(|def| {
                def.locomotion.is_some() && def.tags.iter().any(|tag| tag == "trade")
            })
    });
    if let Some(cart) = carts.clone().find(|e| e.action == EntityActionState::Idle) {
        return Some(SimCommand::Trade {
            player_id: view.player_id,
            queued: None,
            entity_ids: vec![cart.id],
            target_market_id: i32::try_from(remote.id).ok()?,
        });
    }
    if !home.production_queue.is_empty() || carts.take(2).count() + queued_caravans(view) >= 2 {
        return None;
    }
    let cart = view
        .resolved_defs
        .get(home_def)?
        .production
        .as_ref()?
        .trainable_ids
        .iter()
        .filter_map(|id| view.resolved_defs.get(id))
        .find(|def| {
            def.tags.iter().any(|tag| tag == "trade")
                && def.age as u8 <= view.age as u8
                && def.population_cost + view.population <= view.population_cap
                && sites.affords(def)
        })?;
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id: home.id,
        unit_def_id: cart.id.clone(),
        count: 1,
    })
}
