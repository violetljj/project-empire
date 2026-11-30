use super::*;
use empire_contracts::generated::WeaponDef;

pub(super) fn hard_counter(enemy: &EntityDef, tags: &[String]) -> bool {
    enemy.tags.iter().any(|tag| {
        tag.strip_prefix("anti_")
            .is_some_and(|tag| tags.iter().any(|t| t == tag))
    })
}

pub(super) fn counter_battery(unit: &EntityDef) -> bool {
    has_tag(unit, "siege") && has_tag(unit, "anti_siege") && !breaks_buildings(Some(unit))
}

pub(super) struct Matchups {
    pub(super) count: i64,
    pub(super) damage: i64,
    pub(super) majority: bool,
    pub(super) vulnerable: bool,
    pub(super) outranges_screen: bool,
}

pub(super) fn matchups<'a>(
    unit: &EntityDef,
    weapon: &WeaponDef,
    has_profile: bool,
    main_tags: &[String],
    bad_matchup: bool,
    army_size: i64,
    enemies: impl Iterator<Item = (&'a EntityDef, i64)>,
) -> Matchups {
    let mut damage = 0;
    let mut count = 0;
    let mut dangerous = 0;
    let mut outranged = 0;
    let counter_tags: Vec<_> = unit
        .tags
        .iter()
        .filter_map(|t| t.strip_prefix("anti_"))
        .collect();
    for (enemy, weight) in enemies {
        if let Some(health) = &enemy.health {
            for (class, &armor) in &health.armor_by_class {
                if !matches!(class.as_str(), "melee" | "pierce")
                    && let Some(&bonus) = weapon.damage_by_class.get(class).filter(|&&n| n != 0)
                {
                    damage += weight * (i64::from(bonus) - i64::from(armor)).clamp(0, 25);
                }
            }
        }
        if weapon.splash_radius_milli != 0 && has_tag(enemy, "archer") {
            damage += weight * 8;
        }
        if enemy.kind != EntityKind::Unit {
            continue;
        }
        if counter_tags.iter().any(|tag| has_tag(enemy, tag)) {
            count += weight;
        }
        if has_profile && hard_counter(enemy, &unit.tags) {
            dangerous += weight;
        }
        if bad_matchup
            && hard_counter(enemy, main_tags)
            && i64::from(weapon.max_range_milli)
                >= i64::from(primary_weapon(enemy).map_or(0, |w| w.max_range_milli)) + 2000
        {
            outranged += weight;
        }
    }
    let vulnerable = has_profile && army_size >= 2 && dangerous * 2 >= army_size;
    Matchups {
        count,
        damage,
        majority: count >= 2 && count * 2 >= army_size,
        vulnerable,
        outranges_screen: bad_matchup && !vulnerable && outranged * 2 >= army_size,
    }
}

pub(super) fn efficiency_bonus(unit: &EntityDef, base: &EntityDef) -> i64 {
    if std::ptr::eq(unit, base) {
        return 0;
    }
    let change =
        |actual: i64, original: i64| (100 * (actual - original) / original.max(1)).clamp(-30, 40);
    let price = |d: &EntityDef| {
        d.cost
            .as_ref()
            .map_or(0, |r| resource_parts(r).into_iter().sum())
    };
    let weapon = |d: &EntityDef| {
        primary_weapon(d).map_or((0, 0), |w| {
            (
                i64::from(w.damage_by_class.get("melee").copied().unwrap_or(0))
                    + i64::from(w.damage_by_class.get("pierce").copied().unwrap_or(0)),
                i64::from(w.max_range_milli),
            )
        })
    };
    let hp = |d: &EntityDef| d.health.as_ref().map_or(0, |h| i64::from(h.max_hp));
    let (damage, reach) = weapon(unit);
    let (base_damage, base_reach) = weapon(base);
    (change(hp(unit), hp(base)) + change(damage, base_damage) + change(reach, base_reach)
        - change(i64::from(unit.train_ticks), i64::from(base.train_ticks))
        - change(price(unit), price(base)))
        / 2
}
