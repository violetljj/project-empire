use super::{has_tag, primary_weapon};
use empire_contracts::generated::{AgeId, CivAIProfile, EntityDef, EntityKind};

/// Zero armor still declares that the target belongs to a bonus-damage class.
pub fn effective_burst(attacker: &EntityDef, target: &EntityDef) -> i64 {
    let Some(weapon) = primary_weapon(attacker) else {
        return 0;
    };
    let armor = target.health.as_ref().map(|health| &health.armor_by_class);
    let damage: i64 = weapon
        .damage_by_class
        .iter()
        .map(|(class, &power)| {
            let reduction = armor.and_then(|armor| armor.get(class));
            if reduction.is_some() || matches!(class.as_str(), "melee" | "pierce" | "fire") {
                (i64::from(power) - i64::from(reduction.copied().unwrap_or_default())).max(0)
            } else {
                0
            }
        })
        .sum();
    damage.max(1) * i64::from(weapon.burst_count)
}

pub fn breaks_buildings(definition: Option<&EntityDef>) -> bool {
    definition.is_some_and(|d| {
        has_tag(d, "siege")
            && d.combat.as_ref().is_some_and(|combat| {
                combat
                    .weapons
                    .iter()
                    .any(|w| w.damage_by_class.get("building").copied().unwrap_or(0) >= 35)
            })
    })
}

pub fn structure_priority(definition: Option<&EntityDef>) -> i32 {
    let Some(def) = definition.filter(|d| d.kind == EntityKind::Building) else {
        return 0;
    };
    if has_tag(def, "wonder") {
        5
    } else if def.production.as_ref().is_some_and(|p| p.can_advance_age) {
        4
    } else if def
        .production
        .as_ref()
        .is_some_and(|p| !p.trainable_ids.is_empty())
    {
        3
    } else if def.combat.is_some() || has_tag(def, "wall") {
        2
    } else {
        1
    }
}

pub fn assault_size(age: AgeId, profile: Option<&CivAIProfile>) -> i32 {
    let caution = 100 - profile.map_or(60, |p| p.aggression);
    match age {
        AgeId::Imperial => 20 + caution * 6 / 100,
        AgeId::Castle => 12 + caution * 6 / 100,
        AgeId::Dark | AgeId::Feudal => 6 + caution * 2 / 100,
    }
}

pub(super) fn arms_class(unit: Option<&EntityDef>) -> usize {
    if let Some(unit) = unit {
        if has_tag(unit, "siege") {
            return 3;
        }
        if has_tag(unit, "cavalry") {
            return 0;
        }
        if unit
            .combat
            .as_ref()
            .is_some_and(|c| c.weapons.iter().any(|w| w.max_range_milli >= 2500))
        {
            return 1;
        }
    }
    2
}

pub fn ally_cover_bonus(arms: Option<[i32; 4]>, unit: &EntityDef) -> i64 {
    let Some(arms) = arms.filter(|_| unit.combat.is_some()) else {
        return 0;
    };
    let total: i64 = arms.iter().copied().map(i64::from).sum();
    let dominant = arms
        .iter()
        .position(|n| Some(n) == arms.iter().max())
        .unwrap_or(0);
    if total < 4 || i64::from(arms[dominant]) * 2 < total {
        return 0;
    }
    let class = arms_class(Some(unit));
    if class == dominant {
        return -10;
    }
    match (dominant, class) {
        (0, 1) | (1, 2) | (2, 3) | (3, 2) => 20,
        _ => 6,
    }
}
