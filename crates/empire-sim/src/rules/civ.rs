mod effects;

use effects::{award, heal_nearby, kind};

use std::collections::BTreeMap;

use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, ResourceBundle, ResourceType,
};
use serde_json::Value;

use crate::{
    engine::{Player, World},
    math::dist_sq_big_int,
};

use super::{abilities::age_id, diplomacy::stock_mut};

const RESOURCES: [(ResourceType, &str, &str); 4] = [
    (ResourceType::Food, "food", "食物"),
    (ResourceType::Wood, "wood", "木材"),
    (ResourceType::Gold, "gold", "黄金"),
    (ResourceType::Stone, "stone", "石料"),
];

fn hooks<'a>(
    world: &'a World,
    player: &'a Player,
    event: &'a str,
) -> impl Iterator<Item = &'a Value> {
    let civ = world.table_row("civilizations", &player.civ_id);
    let research = world
        .registry
        .table("techs")
        .into_iter()
        .flatten()
        .filter(move |tech| {
            tech["id"]
                .as_str()
                .is_some_and(|id| player.researched_tech_ids.contains(id))
        });
    civ.into_iter()
        .chain(research)
        .filter_map(|def| def["hooks"].as_array())
        .flatten()
        .filter(move |hook| hook["event"].as_str() == Some(event))
}

fn amount(params: &Value, key: &str) -> i32 {
    if let Some(n) = params[key].as_i64() {
        return n as i32;
    }
    if params[key].is_number() {
        return params[key]
            .to_string()
            .split('.')
            .next()
            .and_then(|n| n.parse().ok())
            .unwrap_or_default();
    }
    0
}

fn factor_milli(number: &Value) -> Option<i64> {
    let decimal = number.as_number()?.to_string();
    let (mantissa, exp) = decimal.split_once(['e', 'E']).unwrap_or((&decimal, "0"));
    let exp: i32 = exp.parse().ok()?;
    let digits = mantissa.replace('.', "");
    let places = mantissa
        .split_once('.')
        .map_or(0, |(_, rest)| rest.len() as i32);
    let integer: i128 = digits.parse().ok()?;
    let scale = exp - places + 3;
    if scale >= 0 {
        i64::try_from(integer.checked_mul(10_i128.checked_pow(scale as u32)?)?).ok()
    } else {
        let divisor = 10_i128.checked_pow(scale.unsigned_abs())?;
        let rounded =
            integer.div_euclid(divisor) + i128::from(integer.rem_euclid(divisor) >= divisor / 2);
        i64::try_from(rounded).ok()
    }
}

fn matches(def: &EntityDef, params: &Value) -> bool {
    params.get("tagFilter").is_none_or(|tag| {
        tag.as_str()
            .is_some_and(|tag| def.tags.iter().any(|item| item == tag))
    }) && params["excludeTags"].as_array().is_none_or(|tags| {
        tags.iter()
            .filter_map(Value::as_str)
            .all(|tag| !def.tags.iter().any(|item| item == tag))
    })
}

pub fn research_cost(world: &World, owner: i32, base: &ResourceBundle) -> ResourceBundle {
    let Some(player) = world.players.get(&owner) else {
        return base.clone();
    };
    let factor = hooks(world, player, "onAgeUp")
        .filter_map(|hook| factor_milli(&hook["params"][age_id(player.age)]))
        .fold(1_000_i64, |factor, next| factor * next / 1_000);
    let cost = |base| (i64::from(base) * factor).div_euclid(1_000) as i32;
    ResourceBundle {
        food: cost(base.food),
        wood: cost(base.wood),
        gold: cost(base.gold),
        stone: cost(base.stone),
    }
}

pub fn match_param(world: &World, owner: i32, key: &str, fallback: i32) -> i32 {
    let Some(player) = world.players.get(&owner) else {
        return fallback;
    };
    let civ = world.table_row("civilizations", &player.civ_id);
    let base = civ
        .and_then(|civ| civ["hooks"].as_array())
        .into_iter()
        .flatten()
        .find(|hook| hook["event"] == "onMatchStart" && hook["params"][key].is_number())
        .map_or(fallback, |hook| amount(&hook["params"], key));
    let add_key = format!("{key}Add");
    base + world
        .registry
        .table("techs")
        .into_iter()
        .flatten()
        .filter(|tech| {
            tech["id"]
                .as_str()
                .is_some_and(|id| player.researched_tech_ids.contains(id))
        })
        .filter_map(|tech| tech["hooks"].as_array())
        .flatten()
        .filter(|hook| hook["event"] == "onMatchStart")
        .map(|hook| amount(&hook["params"], &add_key))
        .sum::<i32>()
}

pub fn player_has_ballistics(world: &World, owner: i32) -> bool {
    world.players.get(&owner).is_some_and(|p| {
        hooks(world, p, "onUnitSpawn").any(|hook| hook["params"]["enableBallistics"] == true)
    })
}

pub fn construction_power(world: &World, owner: i32, builder: &EntityDef, site: &EntityDef) -> i32 {
    if builder.kind != EntityKind::Unit || site.kind != EntityKind::Building {
        return 0;
    }
    if let Some(gatherer) = &builder.gatherer {
        return gatherer.build_power_per_tick;
    }
    let has = |def: &EntityDef, tag: &str| def.tags.iter().any(|item| item == tag);
    if (has(site, "stakes") && has(builder, "infantry"))
        || builder
            .can_build_tags
            .as_ref()
            .is_some_and(|tags| tags.iter().any(|tag| has(site, tag)))
    {
        return 8;
    }
    let civ = world
        .players
        .get(&owner)
        .and_then(|p| world.table_row("civilizations", &p.civ_id));
    let field_builder = civ
        .and_then(|civ| civ["hooks"].as_array())
        .into_iter()
        .flatten()
        .any(|hook| {
            let params = &hook["params"];
            hook["event"] == "onMatchStart"
                && params["fieldBuilderTag"]
                    .as_str()
                    .is_some_and(|tag| has(builder, tag))
                && params["fieldBuildableTags"].as_array().is_some_and(|tags| {
                    tags.iter()
                        .filter_map(Value::as_str)
                        .any(|tag| has(site, tag))
                })
        });
    8 * i32::from(field_builder)
}

pub fn on_civ_age_up(world: &mut World, owner: i32) {
    let rewards: Vec<_> = hooks(world, &world.players[&owner], "onAgeUp")
        .map(|hook| {
            let params = &hook["params"];
            ResourceBundle {
                food: 0,
                wood: amount(params, "ageUpWoodBonus"),
                gold: amount(params, "ageUpGoldBonus"),
                stone: 0,
            }
        })
        .collect();
    for reward in rewards {
        award(world, owner, "时代赏赐", &reward, None, "")
    }
}

pub fn on_civ_unit_spawn(world: &mut World, owner: i32, id: u32) {
    let (Some(unit), Some(player)) = (world.entities.get(id), world.players.get(&owner)) else {
        return;
    };
    let point = (unit.x, unit.y);
    let def = world.get_def_for_entity(unit);
    let rewards: Vec<_> = hooks(world, player, "onUnitSpawn")
        .filter_map(|hook| {
            let params = &hook["params"];
            if !matches(def, params) {
                return None;
            }
            if let Some(aura) = params["withinAuraOf"].as_str()
                && !world.entities.iter().any(|source| {
                    if source.def_id != aura
                        || source.owner_id != owner
                        || !source.is_complete
                        || source.hp <= 0
                    {
                        return false;
                    }
                    let Some(aura) = world.get_def_for_entity(source).building_aura.as_ref() else {
                        return false;
                    };
                    dist_sq_big_int(source.x, source.y, unit.x, unit.y)
                        <= (i128::from(aura.radius_tiles) * 1_000).pow(2)
                })
            {
                return None;
            }
            Some(ResourceBundle {
                food: amount(params, "foodRefund"),
                wood: amount(params, "woodRefund"),
                gold: amount(params, "goldRefund"),
                stone: 0,
            })
        })
        .collect();
    for reward in rewards {
        award(world, owner, "训练返还", &reward, Some(point), "")
    }
}

pub fn on_civ_building_complete(world: &mut World, owner: i32, id: u32) {
    let Some(site) = world.entities.get(id) else {
        return;
    };
    let (Some(cost), Some(player)) = (site.paid_build_cost.clone(), world.players.get(&owner))
    else {
        return;
    };
    let def = world.get_def_for_entity(site);
    let keep_cost = def.footprint.is_gate || def.tags.iter().any(|tag| tag == "wall");
    let point = (site.x, site.y);
    let rules: Vec<_> = hooks(world, player, "onBuildingComplete")
        .map(|hook| &hook["params"])
        .filter(|params| matches(def, params))
        .cloned()
        .collect();
    if !keep_cost {
        world
            .entities
            .get_mut(id)
            .expect("building is present")
            .paid_build_cost = None
    }
    for params in rules {
        let pct = amount(&params, "refundPercent");
        let refund = |cost| (i64::from(cost) * i64::from(pct)).div_euclid(100) as i32;
        let wood = refund(cost.wood) + amount(&params, "flatWoodRefund");
        let reward = ResourceBundle {
            food: refund(cost.food),
            wood: if world.config.ruleset == Some(empire_contracts::generated::RulesetId::DesktopV1)
            {
                wood.min(cost.wood)
            } else {
                wood
            },
            gold: refund(cost.gold),
            stone: refund(cost.stone),
        };
        let recovery = heal_nearby(world, owner, &params, point);
        let title = if recovery.is_empty() {
            "营建返还"
        } else {
            "营建补给"
        };
        award(world, owner, title, &reward, Some(point), &recovery);
    }
}

pub fn on_civ_kill(world: &mut World, killer: i32, victim: u32) {
    let (Some(player), Some(victim)) = (world.players.get(&killer), world.entities.get(victim))
    else {
        return;
    };
    if !world.players.contains_key(&victim.owner_id)
        || player.stance(victim.owner_id) != empire_contracts::generated::DiplomaticStance::Enemy
    {
        return;
    }
    let def = world.get_def_for_entity(victim);
    if !matches!(def.kind, EntityKind::Building | EntityKind::Unit) {
        return;
    }
    let point = (victim.x, victim.y);
    let rules: Vec<_> = hooks(world, player, "onKill")
        .filter(|hook| {
            let params = &hook["params"];
            params
                .get("victimKind")
                .is_none_or(|kind_id| kind_id.as_str() == Some(kind(def)))
                && matches(def, params)
        })
        .cloned()
        .collect();
    if rules.is_empty() {
        return;
    }
    world
        .players
        .get_mut(&killer)
        .expect("killer owns a seat")
        .civ_kill_counter += 1;
    for rule in rules {
        let params = &rule["params"];
        let player = world.players.get_mut(&killer).expect("killer owns a seat");
        let every = amount(params, "everyNKills");
        if every > 1 {
            let hook_id = rule["id"].as_str().expect("effect hook has a validated ID");
            let count = player.civ_kill_progress.entry(hook_id.into()).or_default();
            *count += 1;
            if *count < every {
                continue;
            }
            player.civ_kill_progress.remove(hook_id);
        }
        let mut reward = ResourceBundle {
            food: 0,
            wood: 0,
            gold: 0,
            stone: 0,
        };
        for (resource, key, _) in RESOURCES {
            *stock_mut(&mut reward, resource) = amount(params, key)
        }
        let (ticks, pct) = (amount(params, "buffTicks"), amount(params, "attackBuffPct"));
        let active = if player.civ_attack_buff_ticks != 0 {
            player.civ_attack_buff_pct
        } else {
            0
        };
        let mut title = "战利品";
        let mut detail = Vec::new();
        if ticks > 0 && pct > 0 && pct >= active {
            player.civ_attack_buff_ticks = if pct == active {
                ticks.max(player.civ_attack_buff_ticks)
            } else {
                ticks
            };
            player.civ_attack_buff_pct = pct;
            title = params["buffLabel"].as_str().unwrap_or("全军振奋");
            detail.push(format!("全军攻击 +{pct}%"));
        }
        let recovery = heal_nearby(world, killer, params, point);
        if !recovery.is_empty() {
            detail.push(recovery)
        }
        award(
            world,
            killer,
            title,
            &reward,
            Some(point),
            &detail.join("，"),
        );
    }
}

pub(super) fn step(world: &mut World) {
    for player in world.players.values_mut() {
        if player.civ_attack_buff_ticks > 0 {
            player.civ_attack_buff_ticks -= 1;
            if player.civ_attack_buff_ticks == 0 {
                player.civ_attack_buff_pct = 0
            }
        }
    }
    let due: BTreeMap<_, Vec<_>> = world
        .players
        .values()
        .filter(|p| !p.defeated)
        .filter_map(|player| {
            let rules: Vec<_> = hooks(world, player, "periodicAura")
                .filter_map(|hook| {
                    let params = &hook["params"];
                    let interval = amount(params, "intervalTicks");
                    let heal = amount(params, "healAmount");
                    (interval != 0 && heal > 0 && (world.tick as i32 + 1) % interval == 0)
                        .then_some((params, interval, heal))
                })
                .collect();
            (!rules.is_empty()).then_some((player.player_id, rules))
        })
        .collect();
    if due.is_empty() {
        return;
    }
    let healed: Vec<_> = world
        .entities
        .iter()
        .filter_map(|entity| {
            if !entity.is_complete
                || entity.action == EntityActionState::Dead
                || entity.hp >= entity.max_hp
            {
                return None;
            }
            let rules = due.get(&entity.owner_id)?;
            let def = world.get_def_for_entity(entity);
            let mut hp = entity.hp;
            for &(params, interval, heal) in rules {
                if params["targetKind"].as_str() != Some(kind(def)) || !matches(def, params) {
                    continue;
                }
                if params["outOfCombatOnly"] == true
                    && (entity.action == EntityActionState::Attacking
                        || (world.tick as i32 - entity.last_combat_tick.unwrap_or(-interval))
                            < interval)
                {
                    continue;
                }
                hp = (hp + heal).min(entity.max_hp);
            }
            (hp != entity.hp).then_some((entity.id, hp))
        })
        .collect();
    for (id, hp) in healed {
        world
            .entities
            .get_mut(id)
            .expect("healed entity is present")
            .hp = hp
    }
}
