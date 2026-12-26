use empire_contracts::generated::{ResourceType, SimEvent};

use crate::{
    engine::{Entity, World},
    rules::credit_harvest,
};

pub(super) fn distance(a: &Entity, b: &Entity) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}

pub(crate) fn delivery(
    world: &mut World,
    owner: i32,
    workplace: u32,
    resource: ResourceType,
    amount: i32,
) -> i32 {
    let Some(rules) = super::rules(world, owner).and_then(|rules| rules.mechanics.estate.clone())
    else {
        return amount;
    };
    let Some(site) = world.entities.get(workplace) else {
        return amount;
    };
    if !rules.beneficiary_def_ids.contains(&site.def_id) {
        return amount;
    }
    let radius_sq = (i64::from(rules.radius_tiles) * 1000).pow(2);
    let usable = |e: &&Entity| e.owner_id == owner && e.hp > 0 && e.is_complete;
    let Some(manor) = world
        .entities
        .owned()
        .filter(usable)
        .filter(|e| e.def_id == rules.manor_def_id && distance(site, e) <= radius_sq)
        .min_by_key(|e| (distance(site, e), e.id))
    else {
        return amount;
    };
    let manor_id = manor.id;
    let bonus = (i64::from(amount) * i64::from(rules.gather_bonus_bps) / 10_000) as i32;
    if bonus > 0 {
        world.events.push(SimEvent::EstateBonusApplied {
            tick: world.tick,
            player_id: owner,
            manor_id: manor_id as i32,
            workplace_id: workplace as i32,
            bonus,
        });
    }
    let total = amount.saturating_add(bonus);
    let Some(tithe) = rules
        .tithe
        .as_ref()
        .filter(|tithe| tithe.source_resource == resource)
    else {
        return total;
    };
    let Some(collector) = world
        .entities
        .owned()
        .filter(usable)
        .filter(|e| e.def_id == tithe.collector_def_id && distance(manor, e) <= radius_sq)
        .min_by_key(|e| (distance(manor, e), e.id))
        .map(|e| e.id)
    else {
        return total;
    };
    let target = tithe.target_resource;
    let share = tithe.share_bps;
    let remainder = world
        .mechanics
        .as_mut()
        .expect("estate rules enabled")
        .tithes
        .entry(manor_id)
        .or_default();
    let due = i64::from(*remainder) + i64::from(total) * i64::from(share);
    *remainder = (due % 10_000) as i32;
    let tax = (due / 10_000) as i32;
    if tax > 0 {
        credit_harvest(world, owner, target, tax);
        world.events.push(SimEvent::EstateTithePaid {
            tick: world.tick,
            player_id: owner,
            manor_id: manor_id as i32,
            collector_id: collector as i32,
            resource: target,
            amount: tax,
        });
    }
    total - tax
}
