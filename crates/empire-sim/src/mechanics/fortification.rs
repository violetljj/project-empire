//! Walls and gates retain their individual footprint, garrison and existing damage.
use crate::engine::World;
use empire_contracts::generated::{
    AgeId, CivMechanics, EntityDef, EntityKind, FortificationMechanic,
};

fn rule(world: &World, owner: i32) -> Option<&FortificationMechanic> {
    super::rules(world, owner)?.mechanics.fortification.as_ref()
}
fn matches(r: &FortificationMechanic, d: &EntityDef) -> bool {
    d.kind == EntityKind::Building && r.building_tags.iter().any(|t| d.tags.contains(t))
}
pub(super) fn validate(m: &CivMechanics) -> Result<(), &'static str> {
    if m.fortification.as_ref().is_some_and(|r| {
        r.building_tags.is_empty()
            || r.hp_pct_per_age < 0
            || r.armor_per_age < 0
            || (r.hp_pct_per_age == 0 && r.armor_per_age == 0)
    }) {
        return Err("invalid fortification tiers");
    }
    Ok(())
}
pub(super) fn tier(world: &World, owner: i32) -> Option<i32> {
    rule(world, owner)?;
    Some(world.players.get(&owner)?.age as i32)
}

fn fortified(base: i32, age: AgeId, pct: i32) -> i32 {
    (i128::from(base) * (100 + i128::from(age as i32) * i128::from(pct)) / 100)
        .clamp(1, i128::from(i32::MAX)) as i32
}
/// Called on a fresh copy of the base definition, after ordinary, stackable technologies.
/// No fortification modifier is applied to an already-upgraded stat.
pub(crate) fn apply(world: &World, owner: i32, def: &mut EntityDef) {
    let Some(r) = rule(world, owner).filter(|r| matches(r, def)) else {
        return;
    };
    let age = world.players[&owner].age;
    if age == AgeId::Dark {
        return;
    }
    if let Some(h) = &mut def.health {
        h.max_hp = fortified(h.max_hp, age, r.hp_pct_per_age);
        let armor = r.armor_per_age.saturating_mul(age as i32);
        for class in ["melee", "pierce"] {
            let v = h.armor_by_class.entry(class.into()).or_default();
            *v = v.saturating_add(armor);
        }
    }
    if let Some(span) = &mut def.footprint.variable_span
        && span.extra_tile_hp > 0
    {
        span.extra_tile_hp = fortified(span.extra_tile_hp, age, r.hp_pct_per_age);
    }
}
