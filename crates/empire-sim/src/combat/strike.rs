use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityKind, FormationType,
    SimEventTacticalCalloutKind as Callout, Vec2i,
};

use crate::engine::{Entity, World};
use crate::rules::{ability_effects, edict_effects, match_param};

use super::{
    actor::active_weapon,
    damage::{Damage, attack_damage, percent, round_percent},
    frame::CombatFrame,
    hit::{
        Feedback, Hit, damage_at_target, deal_damage, flanking_damage, impact_modifier,
        incoming_angle,
    },
    point,
    projectile::{Volley, launch, projectile_kind},
    sq_distance, tactics, tagged,
    targeting::combat_elevation,
};

fn commander_bonus(world: &World, frame: &CombatFrame, unit: &Entity) -> i32 {
    if frame.commanders.iter().any(|&id| {
        world.entities.get(id).is_some_and(|commander| {
            commander.veteran_rank == 3
                && commander.is_complete
                && commander.hp > 0
                && commander.action != EntityActionState::Dead
                && commander.garrisoned_in_id.is_none()
                && sq_distance(commander.x, commander.y, unit.x, unit.y) <= 4000_i64.pow(2)
                && world
                    .players
                    .get(&commander.owner_id)
                    .is_some_and(|p| !p.defeated)
                && world.mutually_allied(unit.owner_id, commander.owner_id)
        })
    }) {
        8
    } else {
        0
    }
}

fn town_bonus(world: &World, def: &EntityDef, tier: i32) -> i32 {
    if !tagged(def, "town_center") {
        return 0;
    }
    world
        .registry
        .table("prosperityTiers")
        .and_then(|rows| {
            rows.iter()
                .find(|row| row["tier"].as_i64() == Some(i64::from(tier)))
        })
        .and_then(|row| row["tcAttackBonusPct"].as_i64())
        .unwrap_or(0) as i32
}

fn milli_arrows(world: &World, def: &EntityDef) -> i32 {
    let Some(entry) = world.registry.raw_entity(&def.id) else {
        return 0;
    };
    let Some(factor) = entry["garrison"]["extraArrowsPerUnit"].as_number() else {
        return 0;
    };
    if let Some(integer) = factor.as_i64() {
        return integer as i32 * 1000;
    }
    // Convert the declarative decimal to thousandths before using it in combat.
    let text = factor.to_string();
    let (integer, fraction) = text.split_once('.').unwrap_or((text.as_str(), ""));
    let whole = integer.parse::<i32>().unwrap_or(0) * 1000;
    let mut digits = fraction
        .bytes()
        .take_while(u8::is_ascii_digit)
        .map(|d| i32::from(d - b'0'));
    let fractional = (0..3).fold(0, |n, _| n * 10 + digits.next().unwrap_or(0));
    whole + fractional + i32::from(digits.next().is_some_and(|n| n >= 5))
}

pub(super) fn strike(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
    id: u32,
    target_id: Option<u32>,
    aim: Vec2i,
) {
    if crate::mechanics::subvert::pacified(world, id) {
        return;
    }
    let attacker = world.entities.get(id).expect("attacker retains its slot");
    let def = world.get_def_for_entity(attacker);
    let weapon = active_weapon(attacker, def)
        .expect("attacker has a selected weapon")
        .clone();
    let owner_id = attacker.owner_id;
    let owner = &world.players[&owner_id];
    let unit = def.kind == EntityKind::Unit;
    let cooldown_pct = if unit {
        world.influence_bonuses.get(&id).copied().unwrap_or(0)
            + commander_bonus(world, frame, attacker)
            + edict_effects(world, owner_id).map_or(0, |e| e.attack_cooldown_pct)
            + ability_effects(world, attacker).map_or(0, |e| e.attack_cooldown_pct)
    } else {
        0
    };
    let cooldown = round_percent(weapon.reload_ticks, 100 - cooldown_pct).max(1);
    let landing_speed = crate::mechanics::landing::speeds(world, owner_id, id).1;
    let cooldown = if landing_speed == 0 {
        cooldown
    } else {
        ((100 * i64::from(cooldown)) / (100 + i64::from(landing_speed))).max(1) as i32
    };
    let buff = if unit && owner.civ_attack_buff_ticks != 0 {
        owner.civ_attack_buff_pct
    } else {
        0
    };
    let aura = if unit && tagged(def, "military") {
        world.unit_attack_bonuses.get(&id).copied().unwrap_or(0)
    } else {
        0
    };
    let rank = attacker.veteran_rank;
    let damage = attack_damage(
        &weapon.damage_by_class,
        rank.min(2),
        buff + aura
            + town_bonus(world, def, owner.prosperity_tier)
            + if rank == 3 { 15 } else { 0 },
    );
    let charge = if attacker.charge_ready {
        let channel = damage
            .get("melee")
            .or_else(|| damage.get("pierce"))
            .copied()
            .unwrap_or(0);
        percent(
            channel,
            40 + match_param(world, owner_id, "chargeBonusPct", 0),
        )
        .max(1)
    } else {
        0
    };
    let concealment_enabled = world.forest_cover.is_some() && tactics::can_hide(def);
    let elevation = combat_elevation(world, attacker);
    let flank = attacker.tactical_formation == Some(FormationType::Flank);
    let kind = projectile_kind(&weapon, def);
    let ranged = weapon.projectile_speed_milli_per_tick > 0;
    let shots = if ranged {
        weapon.burst_count
            + (attacker.garrisoned_ids.len() as i32 * milli_arrows(world, def) / 1000)
    } else {
        0
    };
    let target = target_id.and_then(|id| world.entities.get(id));
    let crew = if !ranged
        && def.locomotion.is_some()
        && def.garrison.is_some()
        && tagged(def, "siege")
        && target.is_some_and(|e| world.get_def_for_entity(e).kind == EntityKind::Building)
    {
        attacker.garrisoned_ids.len() as i32 * 20
    } else {
        0
    };
    let (x, y) = (attacker.x, attacker.y);
    let attacker = world
        .entities
        .get_mut(id)
        .expect("attacker remains addressable");
    attacker.attack_cooldown_ticks = cooldown;
    attacker.last_combat_tick = Some(world.tick as i32);
    let ambush = tactics::reveal_on_attack(attacker, concealment_enabled, world.tick as i32);
    if charge > 0 {
        attacker.charge_ready = false;
        attacker.charge_dist_milli = 0;
    }
    if ambush {
        feedback.emit(world, Callout::Ambush, x, y);
    }
    if ranged {
        launch(
            world,
            Volley {
                attacker_id: id,
                target_id,
                aim,
                weapon: &weapon,
                kind,
                damage: &damage,
                elevation,
                shots,
                charge,
                ambush,
                flank,
            },
        );
    } else if let Some(target_id) = target_id {
        let strike = Melee {
            source_id: id,
            target_id,
            owner_id,
            elevation,
            damage: &damage,
            charge,
            ambush,
            flank,
            crew,
        };
        if weapon.self_destruct_on_hit == Some(true) {
            self_destruct(world, frame, feedback, &strike, weapon.splash_radius_milli);
        } else {
            melee_impact(world, frame, feedback, &strike);
        }
    }
}

struct Melee<'a> {
    source_id: u32,
    target_id: u32,
    owner_id: i32,
    elevation: i32,
    damage: &'a Damage,
    charge: i32,
    ambush: bool,
    flank: bool,
    crew: i32,
}

fn melee_impact(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
    strike: &Melee<'_>,
) {
    let attacker = world
        .entities
        .get(strike.source_id)
        .expect("attacker exists");
    let target = world
        .entities
        .get(strike.target_id)
        .expect("melee target exists");
    let target_owner = target.owner_id;
    let angle = incoming_angle(target, &point(attacker));
    let braced = strike.charge > 0 && target.bracing && angle < 60_000;
    let base = damage_at_target(world, target, strike.damage, strike.elevation, strike.crew);
    let modified = flanking_damage(
        world,
        base.amount,
        target,
        angle,
        Some(strike.source_id),
        strike.flank,
    );
    let charge = if braced { 0 } else { strike.charge };
    let damage = impact_modifier(modified + charge, target, 0, strike.ambush);
    deal_damage(
        world,
        frame,
        feedback,
        Hit {
            target_id: strike.target_id,
            source_id: Some(strike.source_id),
            owner_id: strike.owner_id,
            damage,
            bonus: base.bonus,
            callout: (charge > 0).then_some(Callout::Charge),
            projectile: None,
        },
    );
    if braced {
        deal_damage(
            world,
            frame,
            feedback,
            Hit {
                target_id: strike.source_id,
                source_id: Some(strike.target_id),
                owner_id: target_owner,
                damage: 12,
                bonus: 0,
                callout: Some(Callout::Brace),
                projectile: None,
            },
        );
    }
}

fn self_destruct(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
    strike: &Melee<'_>,
    radius: i32,
) {
    let target = world
        .entities
        .get(strike.target_id)
        .expect("blast centre retains its slot");
    let owner = &world.players[&strike.owner_id];
    let victims = if radius > 0 {
        frame
            .candidates(target.x, target.y, radius)
            .into_iter()
            .filter_map(|id| {
                let e = world.entities.get(id as u32)?;
                (e.action != EntityActionState::Dead
                    && owner.stance(e.owner_id) != DiplomaticStance::Ally
                    && sq_distance(e.x, e.y, target.x, target.y) <= i64::from(radius).pow(2)
                    && matches!(
                        world.get_def_for_entity(e).kind,
                        EntityKind::Unit | EntityKind::Building
                    ))
                .then_some(e.id)
            })
            .collect::<Vec<_>>()
    } else {
        vec![target.id]
    };
    for id in victims {
        let target = world
            .entities
            .get(id)
            .expect("blast candidate remains addressable");
        let base = damage_at_target(world, target, strike.damage, strike.elevation, 0);
        let damage = impact_modifier(base.amount, target, radius, strike.ambush);
        deal_damage(
            world,
            frame,
            feedback,
            Hit {
                target_id: id,
                source_id: Some(strike.source_id),
                owner_id: strike.owner_id,
                damage,
                bonus: base.bonus,
                callout: None,
                projectile: None,
            },
        );
    }
    world
        .entities
        .get_mut(strike.source_id)
        .expect("blast source retains slot")
        .hp = 0;
    frame.died(world, strike.source_id);
    world.recompute_populations();
}
