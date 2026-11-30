use super::has_tag;
use empire_contracts::generated::{
    AgeId, CivAIProfile, CivAIProfileAgeUpFocus, CivAIProfileAgeUpFocusCastle,
    CivAIProfileAgeUpFocusFeudal, CivAIProfileAgeUpFocusImperial, CivAIProfileEcoPriorityWeights,
    CivilizationDef, EffectHookEvent, EntityDef, EntityKind, ImperialDoctrineDef, StatModifierOp,
    TagSelector, TechDef,
};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

pub struct DoctrineCatalog<'a> {
    pub entities: &'a [EntityDef],
    pub techs: &'a [TechDef],
    pub doctrines: &'a [ImperialDoctrineDef],
}

pub fn resolve_civ_doctrine(civ: &CivilizationDef, catalog: DoctrineCatalog<'_>) -> CivAIProfile {
    if let Some(profile) = &civ.ai_profile {
        return profile.clone();
    }
    let blocked: BTreeSet<_> = civ.disabled_entity_ids.iter().map(String::as_str).collect();
    let own_unit_ids: BTreeSet<_> = std::iter::once(civ.unique_unit_id.as_str())
        .chain(
            civ.extra_unique_unit_ids
                .iter()
                .flatten()
                .map(String::as_str),
        )
        .chain(civ.replaces_entities.values().map(String::as_str))
        .collect();
    let definitions: BTreeMap<_, _> = catalog
        .entities
        .iter()
        .map(|d| (d.id.as_str(), d))
        .collect();
    let units: Vec<_> = catalog
        .entities
        .iter()
        .filter(|d| {
            d.kind == EntityKind::Unit
                && d.gatherer.is_none()
                && !blocked.contains(d.id.as_str())
                && (!has_tag(d, "unique") || own_unit_ids.contains(d.id.as_str()))
        })
        .collect();
    let signatures: Vec<_> = units
        .iter()
        .copied()
        .filter(|d| own_unit_ids.contains(d.id.as_str()))
        .collect();
    let buildings: Vec<_> = civ
        .unique_building_id
        .iter()
        .chain(civ.extra_unique_building_ids.iter().flatten())
        .filter(|id| !blocked.contains(id.as_str()))
        .filter_map(|id| definitions.get(id.as_str()).copied())
        .collect();
    let trains = |building: &EntityDef, tag: &str| {
        building.production.as_ref().is_some_and(|production| {
            production.trainable_ids.iter().any(|id| {
                !blocked.contains(id.as_str())
                    && definitions
                        .get(id.as_str())
                        .is_some_and(|d| has_tag(d, tag))
            })
        })
    };
    let mut military = BTreeMap::new();
    let mut counters = BTreeMap::new();
    let add = |scores: &mut BTreeMap<String, i32>, tag: &str, gain| {
        if units.iter().any(|d| has_tag(d, tag)) {
            *scores.entry(tag.to_owned()).or_default() += gain;
        }
    };
    for def in &signatures {
        for tag in &def.tags {
            if !matches!(tag.as_str(), "unit" | "military" | "unique" | "melee") {
                add(&mut military, tag, if tag == "ranged" { 3 } else { 8 });
            }
        }
    }
    let mut profile = CivAIProfile {
        playstyle_name: buildings
            .first()
            .map_or_else(|| "均衡发展".to_owned(), |d| d.display_name.clone()),
        power_spike_age: signatures
            .iter()
            .find(|d| d.id == civ.unique_unit_id)
            .map_or(AgeId::Castle, |d| d.age),
        aggression: 45,
        boom_bias: 45,
        trade_bias: 25,
        fortify_bias: 40,
        forward_build_bias: 20,
        raid_harass_weight: 30,
        unique_building_target_count: 1,
        diplomacy_personality: None,
        age_up_focus: CivAIProfileAgeUpFocus {
            feudal: CivAIProfileAgeUpFocusFeudal::Economy,
            castle: CivAIProfileAgeUpFocusCastle::Military,
            imperial: CivAIProfileAgeUpFocusImperial::Military,
        },
        preferred_doctrine_id: None,
        preferred_unit_tags: Vec::new(),
        avoid_unit_tags: Vec::new(),
        counter_priority_tags: Vec::new(),
        eco_priority_weights: CivAIProfileEcoPriorityWeights {
            food: 55,
            wood: 31,
            gold: 19,
            stone: 6,
        },
    };
    let eco = &mut profile.eco_priority_weights;
    for modifier in &civ.modifiers {
        let bits = modifier.value.to_bits();
        let sign = bits >> 63;
        let magnitude = bits & !(1 << 63);
        let discounted = match modifier.op {
            StatModifierOp::Mul => sign != 0 || magnitude < ONE,
            StatModifierOp::Add => sign != 0 && magnitude != 0,
            StatModifierOp::Set => false,
        };
        let increased = match modifier.op {
            StatModifierOp::Mul => sign == 0 && magnitude > ONE,
            StatModifierOp::Add => sign == 0 && magnitude != 0,
            StatModifierOp::Set => false,
        };
        let affects_combat = modifier.stat.starts_with("combat.")
            || modifier.stat.starts_with("health.")
            || modifier.stat == "locomotion.speedMilliPerTick";
        for tag in modifier.target.tags.iter().flatten() {
            if tag.starts_with("anti_") && modifier.stat.starts_with("cost.") && discounted {
                add(&mut counters, tag, 20);
                add(&mut military, tag, 16);
            }
            if increased
                && affects_combat
                && units.iter().any(|d| d.combat.is_some() && has_tag(d, tag))
            {
                add(&mut military, tag, 4);
            }
        }
        if modifier.op == StatModifierOp::Mul && increased {
            let bonus = gather_weight_bonus(bits);
            match modifier.stat.as_str() {
                "gatherer.gatherPerTickMilli.food" => eco.food += bonus,
                "gatherer.gatherPerTickMilli.wood" => eco.wood += bonus,
                "gatherer.gatherPerTickMilli.gold" => eco.gold += bonus,
                "gatherer.gatherPerTickMilli.stone" => eco.stone += bonus,
                _ => (),
            }
        }
    }
    let siege = military.contains_key("siege");
    let auras = || buildings.iter().filter_map(|d| d.building_aura.as_ref());
    if auras().any(|a| a.farm_gold_per_deposit.is_some_and(|n| n != 0)) {
        profile.boom_bias += 23;
        profile.fortify_bias += 10;
        eco.food += 20;
        eco.wood += 7;
        if buildings.iter().any(|d| trains(d, "heavy_cavalry")) {
            add(&mut military, "heavy_cavalry", 12);
        }
    }
    if let Some(pasture) = buildings.iter().find(|d| {
        d.building_aura
            .as_ref()
            .and_then(|a| definitions.get(a.spawn_entity_def_id.as_deref()?))
            .is_some_and(|d| d.resource_node.is_some() || has_tag(d, "herdable"))
    }) {
        profile.unique_building_target_count = 2;
        profile.aggression += 26;
        profile.raid_harass_weight += 34;
        profile.power_spike_age = pasture.age;
        eco.food += 8;
        eco.wood += 6;
    }
    if auras().any(|a| a.gold_per_nearby_distinct_building.is_some_and(|n| n != 0)) {
        profile.boom_bias += 34;
        eco.wood += 17;
        eco.gold += 8;
        profile.age_up_focus.castle = CivAIProfileAgeUpFocusCastle::Economy;
    }
    if auras().any(|a| a.is_domestic_trade_hub == Some(true)) {
        profile.boom_bias += 25;
        profile.trade_bias += 55;
        eco.wood += 15;
        profile.age_up_focus.castle = CivAIProfileAgeUpFocusCastle::Economy;
        if buildings.iter().any(|d| trains(d, "camel")) {
            add(&mut military, "camel", 15);
        }
    }
    if auras().any(|a| a.network_scale_per_copy_pct.is_some_and(|n| n != 0)) {
        profile.unique_building_target_count = 4;
        profile.boom_bias += 26;
        profile.fortify_bias += 40;
        eco.wood += 12;
        eco.stone += 14;
        profile.age_up_focus.castle = CivAIProfileAgeUpFocusCastle::Economy;
    }
    if let Some(shrine) = buildings.iter().find(|d| {
        d.building_aura
            .as_ref()
            .and_then(|a| a.prestige_per60_ticks)
            .is_some_and(|n| n != 0)
            && trains(d, "monk")
    }) {
        profile.aggression += 14;
        profile.raid_harass_weight += 24;
        eco.gold += 14;
        profile.power_spike_age = shrine.age;
        add(&mut military, "monk", 12);
        add(&mut counters, "monk", 15);
    }
    if siege && auras().any(|a| a.mining_gather_pct.is_some_and(|n| n != 0)) {
        profile.fortify_bias += 40;
        profile.boom_bias += 18;
        eco.stone += 29;
        eco.gold += 11;
        add(&mut military, "siege", 18);
        add(&mut military, "gunpowder", 18);
        add(&mut counters, "anti_siege", 8);
    }
    let blocked_tag = |tag| {
        blocked
            .iter()
            .any(|id| definitions.get(id).is_some_and(|d| has_tag(d, tag)))
    };
    if blocked_tag("wall") {
        profile.raid_harass_weight += 18;
        profile.fortify_bias -= 15;
    }
    for hook in &civ.hooks {
        let args = &hook.params;
        if let Some(tag) = args.get("fieldBuilderTag").and_then(Value::as_str)
            && args
                .get("fieldBuildableTags")
                .and_then(Value::as_array)
                .is_some_and(|tags| !tags.is_empty())
        {
            profile.forward_build_bias += 70;
            profile.aggression += 38;
            profile.raid_harass_weight += 22;
            profile.power_spike_age = AgeId::Feudal;
            eco.wood += 13;
            add(&mut military, tag, 14);
        }
        if hook.event == EffectHookEvent::OnKill
            && args.get("victimKind").and_then(Value::as_str) == Some("building")
        {
            profile.raid_harass_weight += 26;
            profile.aggression += 10;
        }
        if args
            .get("tradeBonusGoldPct")
            .and_then(Value::as_number)
            .is_some_and(|value| {
                let decimal = value.to_string();
                !decimal.starts_with('-')
                    && decimal.split(['e', 'E']).next().is_some_and(|coefficient| {
                        coefficient
                            .bytes()
                            .any(|digit| (b'1'..=b'9').contains(&digit))
                    })
            })
        {
            profile.trade_bias += 18;
        }
    }
    if profile.aggression >= 70 {
        profile.age_up_focus.feudal = CivAIProfileAgeUpFocusFeudal::Military;
    }
    if profile.fortify_bias >= 75 || profile.trade_bias >= 70 {
        profile.aggression -= 15;
    }
    for rating in [
        &mut profile.aggression,
        &mut profile.boom_bias,
        &mut profile.trade_bias,
        &mut profile.fortify_bias,
        &mut profile.forward_build_bias,
        &mut profile.raid_harass_weight,
    ] {
        *rating = (*rating).clamp(0, 100);
    }
    eco.food = eco.food.clamp(10, 100);
    eco.wood = eco.wood.clamp(10, 100);
    eco.gold = eco.gold.clamp(10, 100);
    eco.stone = eco.stone.clamp(0, 100);

    let lacks_mounted_armor = catalog.techs.iter().any(|tech| {
        civ.disabled_tech_ids.contains(&tech.id)
            && tech.modifiers.iter().any(|m| {
                m.stat.starts_with("health.armorByClass.")
                    && m.target.tags.iter().flatten().any(|tag| tag == "cavalry")
            })
    });
    if lacks_mounted_armor && !signatures.iter().any(|d| has_tag(d, "heavy_cavalry")) {
        profile.avoid_unit_tags.push("heavy_cavalry".to_owned());
    }
    for tag in ["cavalry", "camel", "gunpowder"] {
        if !units.iter().any(|d| has_tag(d, tag)) && blocked_tag(tag) {
            profile.avoid_unit_tags.push(tag.to_owned());
        }
    }
    for def in &signatures {
        for tag in &def.tags {
            if tag.starts_with("anti_") {
                add(&mut counters, tag, 4);
            }
        }
    }
    for tag in ["anti_cavalry", "anti_archer", "anti_heavy"] {
        add(&mut counters, tag, 1);
    }
    profile.preferred_unit_tags = sorted_tags(military)
        .into_iter()
        .filter(|tag| !profile.avoid_unit_tags.contains(tag))
        .collect();
    profile.counter_priority_tags = sorted_tags(counters);
    profile.preferred_doctrine_id =
        choose_doctrine(catalog.doctrines, &signatures, &profile, siege);
    profile
}

const ONE: u64 = 0x3ff0_0000_0000_0000;

// Preserve JS Math.round((modifier - 1) * 30), including its rounded product.
// The input is a positive multiplier greater than 1. Larger values saturate the
// final weight, so only binary64 operands in (1, 8) need integer evaluation.
fn gather_weight_bonus(bits: u64) -> i32 {
    const SCALE: u64 = 1 << 52;
    let exponent = (bits >> 52) - 1023;
    if exponent >= 3 {
        return 100;
    }
    let delta = ((SCALE | (bits & (SCALE - 1))) << exponent) - SCALE;
    let product = delta * 30;
    let shift = (product.ilog2() + 1).saturating_sub(53);
    let rounded = if shift == 0 {
        product
    } else {
        let truncated = product >> shift;
        let half = 1 << (shift - 1);
        let remainder = product & ((1 << shift) - 1);
        let up = remainder > half || remainder == half && !truncated.is_multiple_of(2);
        (truncated + u64::from(up)) << shift
    };
    ((rounded + SCALE / 2) / SCALE).min(100) as i32
}

fn sorted_tags(scores: BTreeMap<String, i32>) -> Vec<String> {
    let mut tags: Vec<_> = scores.into_iter().collect();
    tags.sort_by(|(a, x), (b, y)| {
        y.cmp(x)
            .then_with(|| a.encode_utf16().cmp(b.encode_utf16()))
    });
    tags.into_iter().map(|(tag, _)| tag).collect()
}

fn choose_doctrine(
    doctrines: &[ImperialDoctrineDef],
    units: &[&EntityDef],
    profile: &CivAIProfile,
    uses_siege: bool,
) -> Option<String> {
    let mut best: Option<(&str, i64)> = None;
    for doctrine in doctrines {
        let mut score =
            i64::from(doctrine.trade_yield_pct) * i64::from((profile.trade_bias - 50).max(0)) / 12
                + i64::from(doctrine.fort_repair_per40_ticks)
                    * i64::from((profile.fortify_bias - 55).max(0));
        for modifier in &doctrine.modifiers {
            let target = &modifier.target;
            if units.iter().any(|d| selector_matches(target, d)) {
                score += 12;
            }
            if uses_siege && target.tags.iter().flatten().any(|tag| tag == "siege") {
                score += 18;
            }
        }
        if score > 0
            && best.is_none_or(|(id, current)| {
                score > current
                    || score == current && doctrine.id.encode_utf16().cmp(id.encode_utf16()).is_lt()
            })
        {
            best = Some((&doctrine.id, score));
        }
    }
    best.map(|(id, _)| id.to_owned())
}

fn selector_matches(selector: &TagSelector, definition: &EntityDef) -> bool {
    selector
        .def_ids
        .as_ref()
        .is_none_or(|ids| ids.is_empty() || ids.contains(&definition.id))
        && selector
            .tags
            .iter()
            .flatten()
            .all(|t| has_tag(definition, t))
        && !selector
            .not_tags
            .iter()
            .flatten()
            .any(|t| has_tag(definition, t))
}
