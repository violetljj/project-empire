use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityKind,
    SimEventTacticalCalloutKind as Callout, Vec2i, WeaponDef,
};

use crate::engine::{Projectile, World};
use crate::math::{dist_milli, lerp_int};

use super::{
    damage::{Damage, percent},
    frame::CombatFrame,
    hit::{
        Feedback, Hit, damage_at_target, deal_damage, flanking_damage, impact_modifier,
        incoming_angle,
    },
    inside_garrison, sq_distance, tagged,
    targeting::elevation_at,
};

pub(super) fn projectile_kind(weapon: &WeaponDef, def: &EntityDef) -> &'static str {
    if tagged(def, "naval")
        && weapon
            .damage_by_class
            .get("fire")
            .is_some_and(|&fire| fire > 0)
    {
        return "fire_stream";
    }
    if weapon.id.contains("cannonball") || tagged(def, "gunpowder") {
        return "cannonball";
    }
    if weapon.id.contains("bolt") || tagged(def, "anti_siege") {
        return "bolt";
    }
    if tagged(def, "throws_spear") {
        return "spear";
    }
    if tagged(def, "throws_axe") {
        return "axe";
    }
    if weapon.splash_radius_milli > 0 {
        "boulder"
    } else {
        "arrow"
    }
}

pub(super) struct Volley<'a> {
    pub attacker_id: u32,
    pub target_id: Option<u32>,
    pub aim: Vec2i,
    pub weapon: &'a WeaponDef,
    pub kind: &'a str,
    pub damage: &'a Damage,
    pub elevation: i32,
    pub shots: i32,
    pub charge: i32,
    pub ambush: bool,
    pub flank: bool,
}

pub(super) fn launch(world: &mut World, volley: Volley<'_>) {
    let attacker = world
        .entities
        .get(volley.attacker_id)
        .expect("attacker remains in entity store");
    let target = volley.target_id.and_then(|id| world.entities.get(id));
    let weapon = volley.weapon;
    let distance = dist_milli(attacker.x, attacker.y, volley.aim.x, volley.aim.y);
    let speed = i64::from(weapon.projectile_speed_milli_per_tick);
    let travel_ticks = ((distance + speed - 1) / speed).max(1) as i32;
    let velocity = target
        .and_then(|target| target.previous_velocity.as_ref())
        .filter(|_| {
            weapon.splash_radius_milli == 0
                && (weapon.uses_ballistics
                    || crate::rules::player_has_ballistics(world, attacker.owner_id))
        });
    let siege = tagged(world.get_def_for_entity(attacker), "siege");
    let target_z = target.map_or_else(
        || elevation_at(world, &volley.aim) * 750,
        |target| target.z + 400,
    );
    let start_z = attacker.z + 900;
    for shot in 0..volley.shots {
        let ticks = travel_ticks + shot;
        let (x, y) = velocity.map_or((volley.aim.x, volley.aim.y), |velocity| {
            let clamp = |a: i32, v: i32, e: i32| {
                (i64::from(a) + i64::from(v) * i64::from(ticks)).clamp(0, i64::from(e) * 1000 - 1)
                    as i32
            };
            (
                clamp(volley.aim.x, velocity.x, world.map.width),
                clamp(volley.aim.y, velocity.y, world.map.height),
            )
        });
        let projectile = Projectile {
            id: world.next_projectile_seq,
            owner_id: attacker.owner_id,
            source_entity_id: attacker.id,
            target_entity_id: volley.target_id,
            kind: volley.kind.into(),
            x: attacker.x,
            y: attacker.y,
            z: start_z,
            start_x: attacker.x,
            start_y: attacker.y,
            start_z,
            target_x: x,
            target_y: y,
            target_z,
            arc_height_milli: weapon.projectile_arc_height_milli,
            elapsed_ticks: 0,
            total_ticks: ticks,
            splash_radius_milli: weapon.splash_radius_milli,
            friendly_fire: weapon.friendly_fire,
            damage_by_class: volley.damage.clone(),
            source_elevation: volley.elevation,
            ambush: shot == 0 && volley.ambush,
            flank_bonus: volley.flank,
            siege,
            charge_bonus: if shot == 0 { volley.charge } else { 0 },
        };
        world.next_projectile_seq += 1;
        world.projectiles.push(projectile);
    }
}

pub(super) fn step(world: &mut World, frame: &mut CombatFrame, feedback: &mut Feedback) {
    let mut projectiles = std::mem::take(&mut world.projectiles);
    // Resolve impacts from the newest projectile to the oldest. Keep the original
    // order of surviving projectiles for the next tick and state hash.
    for index in (0..projectiles.len()).rev() {
        let shot = &mut projectiles[index];
        shot.elapsed_ticks += 1;
        let num = shot.elapsed_ticks;
        if num >= shot.total_ticks {
            impact(world, frame, feedback, shot);
        } else {
            let den = shot.total_ticks.max(1);
            shot.x = lerp_int(shot.start_x, shot.target_x, num, den);
            shot.y = lerp_int(shot.start_y, shot.target_y, num, den);
            let base_z = lerp_int(shot.start_z, shot.target_z, num, den);
            let arc = (4 * i64::from(num) * i64::from(den - num) * i64::from(shot.arc_height_milli)
                / i64::from(den).pow(2)) as i32;
            shot.z = base_z + arc;
        }
    }
    projectiles.retain(|shot| shot.elapsed_ticks < shot.total_ticks);
    world.projectiles = projectiles;
}

fn impact(world: &mut World, frame: &mut CombatFrame, feedback: &mut Feedback, shot: &Projectile) {
    let start = Vec2i {
        x: shot.start_x,
        y: shot.start_y,
    };
    if shot.splash_radius_milli > 0 {
        let radius = shot.splash_radius_milli;
        let radius_sq = i64::from(radius).pow(2);
        for id in frame.impact_candidates(world, shot.target_x, shot.target_y, radius) {
            let id = id as u32;
            let Some(target) = world
                .entities
                .get(id)
                .filter(|e| e.action != EntityActionState::Dead && !inside_garrison(e))
            else {
                continue;
            };
            if (!shot.friendly_fire || Some(id) == shot.target_entity_id)
                && world
                    .players
                    .get(&shot.owner_id)
                    .is_some_and(|seat| seat.stance(target.owner_id) == DiplomaticStance::Ally)
            {
                continue;
            }
            let distance = sq_distance(target.x, target.y, shot.target_x, shot.target_y);
            let def = world.get_def_for_entity(target);
            if distance > radius_sq || def.health.is_none() {
                continue;
            }
            let amount = damage_at_target(
                world,
                target,
                &shot.damage_by_class,
                shot.source_elevation,
                0,
            );
            let mut damage = amount.amount;
            if 4 * distance > radius_sq {
                damage = percent(damage, 60).max(1);
            }
            if shot.flank_bonus
                && def.kind == EntityKind::Unit
                && def.locomotion.is_some()
                && incoming_angle(target, &start) >= 60_000
            {
                damage = percent(damage, 110);
            }
            let damage = impact_modifier(damage, target, radius, shot.ambush);
            deal_damage(
                world,
                frame,
                feedback,
                Hit {
                    target_id: id,
                    source_id: Some(shot.source_entity_id),
                    owner_id: shot.owner_id,
                    damage,
                    bonus: amount.bonus,
                    callout: None,
                    projectile: Some(shot),
                },
            );
        }
    } else if let Some(id) = shot.target_entity_id {
        let Some(target) = world
            .entities
            .get(id)
            .filter(|e| e.action != EntityActionState::Dead && !inside_garrison(e))
        else {
            return;
        };
        if world
            .players
            .get(&shot.owner_id)
            .is_some_and(|seat| seat.stance(target.owner_id) == DiplomaticStance::Ally)
        {
            return;
        }
        let def = world.get_def_for_entity(target);
        if def.health.is_none()
            || (def.locomotion.is_some()
                && sq_distance(target.x, target.y, shot.target_x, shot.target_y)
                    > i64::from(def.footprint.radius_milli.unwrap_or(300) + 650).pow(2))
        {
            return;
        }
        let amount = damage_at_target(
            world,
            target,
            &shot.damage_by_class,
            shot.source_elevation,
            0,
        );
        let damage = flanking_damage(
            world,
            amount.amount,
            target,
            incoming_angle(target, &start),
            Some(shot.source_entity_id),
            shot.flank_bonus,
        );
        let damage = impact_modifier(damage + shot.charge_bonus, target, 0, shot.ambush);
        deal_damage(
            world,
            frame,
            feedback,
            Hit {
                target_id: id,
                source_id: Some(shot.source_entity_id),
                owner_id: shot.owner_id,
                damage,
                bonus: amount.bonus,
                callout: (shot.charge_bonus != 0).then_some(Callout::Charge),
                projectile: Some(shot),
            },
        );
    }
}
