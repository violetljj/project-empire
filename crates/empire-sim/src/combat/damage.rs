use std::collections::BTreeMap;

pub(super) type Damage = BTreeMap<String, i32>;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct DamageAmount {
    pub amount: i32,
    pub bonus: i32,
}

pub fn compute_armor_class_damage(
    attack: &Damage,
    armor: &Damage,
    attacker_elevation: i32,
    target_elevation: i32,
) -> i32 {
    armor_class_damage(
        attack,
        Some(armor),
        attacker_elevation,
        target_elevation,
        0,
        0,
        0,
    )
    .amount
}

pub(super) fn armor_class_damage(
    attack: &Damage,
    armor: Option<&Damage>,
    attacker_elevation: i32,
    target_elevation: i32,
    melee_armor: i32,
    pierce_armor: i32,
    crew_damage: i32,
) -> DamageAmount {
    let mut raw = 0_i64;
    let mut bonus = 0_i64;
    for (class, &attack) in attack {
        let channel_armor = armor.and_then(|classes| classes.get(class)).copied();
        let specialized = !matches!(class.as_str(), "melee" | "pierce" | "fire");
        if specialized && channel_armor.is_none() {
            continue;
        }
        let armor_add = match class.as_str() {
            "melee" => melee_armor,
            "pierce" => pierce_armor,
            _ => 0,
        };
        let crew = if class == "building" { crew_damage } else { 0 };
        let dealt = (i64::from(attack) + i64::from(crew)
            - i64::from(channel_armor.unwrap_or_default())
            - i64::from(armor_add))
        .max(0);
        raw += dealt;
        if specialized {
            bonus += dealt;
        }
    }
    if crew_damage != 0
        && !attack.contains_key("building")
        && let Some(&building_armor) = armor.and_then(|armor| armor.get("building"))
    {
        let crew = (i64::from(crew_damage) - i64::from(building_armor)).max(0);
        raw += crew;
        bonus += crew;
    }
    let percent = match attacker_elevation.cmp(&target_elevation) {
        std::cmp::Ordering::Greater => 125,
        std::cmp::Ordering::Equal => 100,
        std::cmp::Ordering::Less => 75,
    };
    DamageAmount {
        amount: (raw.max(1) * percent / 100).max(1) as i32,
        bonus: bonus as i32,
    }
}

pub fn veteran_hit_points(mut hp: i32, ranks: i32) -> i32 {
    for _ in 0..ranks {
        hp = percent(hp, 115);
    }
    hp
}

pub(super) fn percent(value: i32, rate: i32) -> i32 {
    (i64::from(value) * i64::from(rate) / 100) as i32
}

pub(super) fn round_percent(value: i32, rate: i32) -> i32 {
    ((i64::from(value) * i64::from(rate) + 50).div_euclid(100)) as i32
}

pub(super) fn attack_damage(damage: &Damage, rank: i32, buff: i32) -> std::borrow::Cow<'_, Damage> {
    use std::borrow::Cow;
    if rank == 0 && buff == 0 {
        return Cow::Borrowed(damage);
    }
    let channel = if damage.contains_key("melee") {
        Some("melee")
    } else if damage.contains_key("pierce") {
        Some("pierce")
    } else {
        damage.first_key_value().map(|(key, _)| key.as_str())
    };
    Cow::Owned(
        damage
            .iter()
            .map(|(key, &amount)| {
                let adjusted = amount
                    + if Some(key.as_str()) == channel {
                        rank
                    } else {
                        0
                    };
                (key.clone(), round_percent(adjusted, 100 + buff))
            })
            .collect(),
    )
}
