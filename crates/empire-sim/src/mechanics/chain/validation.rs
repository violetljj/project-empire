use crate::content::ContentRegistry;
use empire_contracts::generated::{AgeProgressSource, CivMechanics};
use std::collections::BTreeSet;

pub(in crate::mechanics) fn validate(m: &CivMechanics) -> Result<(), String> {
    if let Some(r) = &m.chain {
        if r.foundry_def_id == r.armory_def_id
            || r.ore_per_batch <= 0
            || r.wood_per_batch <= 0
            || r.arms_per_batch <= 0
            || r.batch_ticks <= 0
            || r.adjacency_bonus_bps < 0
        {
            return Err(
                "chain requires two different workshops and positive recipe amounts/duration"
                    .into(),
            );
        }
        let mut ids = BTreeSet::new();
        if r.unit_costs
            .iter()
            .any(|c| c.arms <= 0 || !ids.insert(&c.id))
        {
            return Err("invalid or duplicate unit armament cost".into());
        }
        ids.clear();
        if r.tech_costs
            .iter()
            .any(|c| c.arms <= 0 || !ids.insert(&c.id))
        {
            return Err("invalid or duplicate technology armament cost".into());
        }
    }
    if let Some(r) = &m.rail
        && (m.chain.is_none()
            || r.mine_def_ids.is_empty()
            || r.cargo_capacity <= 0
            || r.link_radius_tiles <= 0)
    {
        return Err(
            "rail requires a processing chain, mine, cargo capacity and endpoint radius".into(),
        );
    }
    if let Some(r) = &m.refit {
        if m.chain
            .as_ref()
            .is_none_or(|c| r.armory_def_id != c.armory_def_id)
        {
            return Err("refit must use the chain armory".into());
        }
        let mut sides = BTreeSet::new();
        for q in &r.recipes {
            if q.from_def_id == q.to_def_id
                || q.arms <= 0
                || !sides.insert((&q.from_def_id, &q.to_def_id))
                || [
                    q.resources.wood,
                    q.resources.food,
                    q.resources.stone,
                    q.resources.gold,
                ]
                .iter()
                .any(|&a| a < 0)
            {
                return Err("invalid refit recipe".into());
            }
        }
    }
    if let Some(p) = &m.patent
        && (p.points_per_tech <= 0 || p.bonus_per_prior_tech < 0)
    {
        return Err("invalid research patent award".into());
    }
    if let Some(p) = &m.age_progress
        && p.transitions.iter().any(|t| {
            t.sources
                .iter()
                .any(|s| s.kind == AgeProgressSource::Patent)
                && (m.patent.is_none() || t.sources.len() != 1)
        })
    {
        return Err("patent-funded stages require a single patent source".into());
    }
    Ok(())
}

pub(in crate::mechanics) fn validate_references(
    reg: &ContentRegistry,
    m: &CivMechanics,
) -> Result<(), String> {
    let entity = |id: &str, kind: &str| {
        reg.raw_entity(id)
            .filter(|e| e["kind"] == kind)
            .ok_or_else(|| format!("missing {kind} definition {id}"))
    };
    if let Some(r) = &m.chain {
        entity(&r.foundry_def_id, "building")?;
        entity(&r.armory_def_id, "building")?;
        for c in &r.unit_costs {
            entity(&c.id, "unit")?;
        }
        for c in &r.tech_costs {
            if !reg
                .table("techs")
                .unwrap_or_default()
                .iter()
                .any(|t| t["id"].as_str() == Some(&c.id))
            {
                return Err(format!("missing armament-cost technology {}", c.id));
            }
        }
    }
    if let Some(r) = &m.rail {
        let track = entity(&r.track_def_id, "building")?;
        let cart = entity(&r.cart_def_id, "unit")?;
        let fp = &track["footprint"];
        if fp["shape"] != "grid"
            || fp["tilesX"] != 1
            || fp["tilesY"] != 1
            || fp["blocksMovement"] != false
            || cart["locomotion"].is_null()
            || cart["populationCost"] != 0
            || !cart["gatherer"].is_null()
        {
            return Err("rail requires single traversable track tiles and mobile, nonresident zero-population carts".into());
        }
        for id in &r.mine_def_ids {
            if reg
                .find_entity(id)
                .is_none_or(|e| e.resource_node.is_none())
            {
                return Err(format!("missing rail mine {id}"));
            }
        }
    }
    if let Some(r) = &m.refit {
        for p in &r.recipes {
            entity(&p.from_def_id, "unit")?;
            entity(&p.to_def_id, "unit")?;
        }
    }
    Ok(())
}
