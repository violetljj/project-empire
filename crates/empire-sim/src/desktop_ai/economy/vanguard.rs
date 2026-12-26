//! One opening outpost after subsistence, not another regiment producer.
use crate::engine::VisibleEntityView;
use empire_contracts::generated::{AgeId, EntityDef, SimCommand};

use super::{
    arsenal::{footprint, gap},
    expeditions::{can_enlist, inventory},
    placement::{Sites, tile},
    settlement::{grazing, tagged_building},
    view::tagged,
};

pub(super) fn project(sites: &Sites, home: &VisibleEntityView) -> Option<SimCommand> {
    let view = sites.view;
    if !view.military_delegated {
        return None;
    }
    let post = tagged_building(sites, "vanguard_post")?;
    if !sites.affords(post) || inventory(view, &post.id) > 0 {
        return None;
    }
    let rules = sites.city.rules.as_ref()?;
    if rules.herd.is_some() {
        return grazing::build(sites, home, post, 4..=9);
    }
    // Prefer the edge of explored land: the beacon extends build influence.
    if rules
        .influence
        .as_ref()
        .is_some_and(|r| r.exempt_building_def_ids.contains(&post.id))
        && let Some(order) = sites.build(post, tile(home), 8, 15)
    {
        return Some(order);
    }
    linked_site(sites, home, post).or_else(|| sites.build(post, tile(home), 3, 8))
}

fn linked_site(sites: &Sites, home: &VisibleEntityView, post: &EntityDef) -> Option<SimCommand> {
    let rules = sites.city.rules.as_ref()?;
    let view = sites.view;
    let mut ready = view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.is_complete);
    if let Some(estate) = &rules.estate
        && estate.beneficiary_def_ids.contains(&post.id)
    {
        let manor = ready.find(|e| e.def_id == estate.manor_def_id)?;
        return sites.build_within(post, manor, estate.radius_tiles);
    }
    if let Some(chain) = &rules.chain {
        let foundry = ready.find(|e| e.def_id == chain.foundry_def_id)?;
        let at = footprint(foundry, view.resolved_defs.get(&foundry.def_id)?);
        return sites.build_within_matching(post, foundry, 5, |plot| gap(at, plot) == 1);
    }
    if let Some(rule) = &rules.ward {
        // Pick the ward already closest to completing the post's own recipe.
        // Unlike the civic project this does not wait for a later-age market.
        let recipe = rule
            .combinations
            .iter()
            .find(|r| r.required_tags.iter().any(|tag| tagged(post, tag)))?;
        let wards = sites.city.mechanics.as_ref()?.wards.as_ref()?;
        let ward = wards.iter().max_by_key(|w| {
            w.combinations
                .iter()
                .find(|c| c.id == recipe.id)
                .map_or(0, |c| c.matched_tags.len())
        })?;
        let size = rule.grid_size_tiles;
        return sites.build_within_matching(post, home, size + 5, |p| {
            (ward.tile_x..ward.tile_x + size).contains(&p.x)
                && (ward.tile_y..ward.tile_y + size).contains(&p.y)
        });
    }
    let net = rules.network.as_ref()?;
    let relay = ready.find(|e| {
        view.resolved_defs
            .get(&e.def_id)
            .is_some_and(|def| net.building_tags.iter().any(|tag| tagged(def, tag)))
    })?;
    // Space successive posts out so the link covers new ground.
    sites
        .build_within_matching(post, relay, net.link_radius_tiles, |p| {
            !p.within(relay, net.link_radius_tiles / 2)
        })
        .or_else(|| sites.build_within(post, relay, net.link_radius_tiles))
}

pub(super) fn train(sites: &Sites) -> Option<SimCommand> {
    let (view, city) = (sites.view, sites.city);
    if !view.military_delegated || !matches!(view.age, AgeId::Dark | AgeId::Feudal) {
        return None;
    }
    let post = tagged_building(sites, "vanguard_post")?;
    let host = view.own_entities.iter().find(|e| {
        e.def_id == post.id && e.hp > 0 && e.is_complete && e.production_queue.is_empty()
    })?;
    let id = post.production.as_ref()?.trainable_ids.first()?;
    let unit = view.resolved_defs.get(id)?;
    let cost = unit.cost.as_ref()?;
    let reserve = |amount| {
        if view.visible_attackers.is_empty() {
            amount * city.recruit_reserve_percent / 100
        } else {
            0
        }
    };
    if unit.age as u8 > view.age as u8
        || city.unavailable_recruits.contains(id)
        || inventory(view, id) >= 2.min(city.recruit_limit)
        || !can_enlist(sites, unit)
        || view.resources.food < cost.food + reserve(110)
        || view.resources.wood < cost.wood + reserve(40)
    {
        return None;
    }
    if let Some(mount) = city.livestock_costs.get(id) {
        let free = city
            .reservable_livestock
            .get(&mount.livestock_def_id)
            .copied()
            .unwrap_or(0);
        // A small pen can start raiding before a full company is possible.
        // Never break up a ready remount, or dip into its Feudal reserve.
        let company = super::civilization::reserve_animals(sites, &mount.livestock_def_id);
        let keep = if view.age == AgeId::Dark && free < company {
            0
        } else {
            company
        };
        if free < keep + mount.count as usize {
            return None;
        }
    }
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id: host.id,
        unit_def_id: id.clone(),
        count: 1,
    })
}
