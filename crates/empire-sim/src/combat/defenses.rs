use super::{
    actor::CombatSystem,
    hit::{Hit, damage_at_target, deal_damage},
    point,
    projectile::{self, Volley, projectile_kind},
    sq_distance, tactics, tagged,
    targeting::{Attack, elevation_at, in_strike_range},
};
use crate::engine::World;
use crate::rules::has_truce;
use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, EntityKind,
    SimEventTacticalCalloutKind as Callout, TurretUpgradeId,
};

impl CombatSystem {
    pub(super) fn step_wildlife_attack(&mut self, world: &mut World, id: u32) {
        let cooldown = world
            .entities
            .get(id)
            .expect("wildlife actor is present")
            .attack_cooldown_ticks;
        if cooldown != 0 {
            world
                .entities
                .get_mut(id)
                .expect("wildlife actor is present")
                .attack_cooldown_ticks = (cooldown - 1).max(0);
        }
        let animal = world.entities.get(id).expect("wildlife actor is present");
        if !animal.wildlife_enraged || animal.hp <= 0 || animal.attack_cooldown_ticks > 0 {
            return;
        }
        let Some(prey) = animal
            .target_entity_id
            .and_then(|id| world.entities.get(id))
            .filter(|prey| prey.hp > 0 && prey.garrisoned_in_id.is_none())
        else {
            return;
        };
        let def = world.get_def_for_entity(animal);
        let Some(weapon) = def
            .combat
            .as_ref()
            .and_then(|combat| combat.weapons.first())
        else {
            return;
        };
        let Some(behavior) = &def.wildlife_behavior else {
            return;
        };
        if animal.wildlife_home.as_ref().is_some_and(|home| {
            sq_distance(home.x, home.y, prey.x, prey.y)
                > i64::from(behavior.leash_radius_milli).pow(2)
        }) || !in_strike_range(world, animal, def, prey, weapon)
        {
            return;
        }
        let (target_id, owner_id) = (prey.id, animal.owner_id);
        let elevation = elevation_at(world, &point(animal));
        let amount = damage_at_target(world, prey, &weapon.damage_by_class, elevation, 0).amount;
        let reload = weapon.reload_ticks;
        let animal = world
            .entities
            .get_mut(id)
            .expect("wildlife actor is present");
        animal.attack_cooldown_ticks = reload;
        animal.last_combat_tick = Some(world.tick as i32);
        deal_damage(
            world,
            &mut self.frame,
            &mut self.feedback,
            Hit {
                target_id,
                source_id: Some(id),
                owner_id,
                damage: amount,
                bonus: 0,
                callout: None,
                projectile: None,
            },
        );
    }

    pub(super) fn step_stakes(&mut self, world: &mut World) {
        for &id in &self.frame.stake_timers {
            let entity = world
                .entities
                .get_mut(id)
                .expect("stake timer retains its ID");
            if entity.action == Action::Dead {
                continue;
            }
            entity.stake_slow_ticks = entity.stake_slow_ticks.filter(|&t| t > 1).map(|t| t - 1);
            entity.stake_cooldown_ticks = entity
                .stake_cooldown_ticks
                .filter(|&t| t > 1)
                .map(|t| t - 1);
        }
        if world.treaty_remaining_ticks > 0 {
            return;
        }
        for id in world.active_terrain_stakes.clone() {
            let Some(stake) = world
                .entities
                .get(id)
                .filter(|e| e.hp > 0 && e.action != Action::Dead)
            else {
                continue;
            };
            let owner_id = stake.owner_id;
            if !world.players.contains_key(&owner_id) {
                continue;
            }
            let (x, y) = (stake.x, stake.y);
            for rider_id in self
                .frame
                .candidates(x, y, tactics::STAKE_RADIUS)
                .into_iter()
                .map(|id| id as u32)
            {
                let Some(rider) = world.entities.get(rider_id) else {
                    continue;
                };
                if rider.hp <= 0
                    || rider.action == Action::Dead
                    || rider.garrisoned_in_id.is_some()
                    || rider.stake_cooldown_ticks.is_some()
                    || sq_distance(x, y, rider.x, rider.y) > i64::from(tactics::STAKE_RADIUS).pow(2)
                    || !world.players.contains_key(&rider.owner_id)
                    || world.players[&owner_id].stance(rider.owner_id) != DiplomaticStance::Enemy
                    || has_truce(&world.players[&owner_id], rider.owner_id, world.tick)
                {
                    continue;
                }
                let def = world.get_def_for_entity(rider);
                if def.kind != EntityKind::Unit || !(tagged(def, "cavalry") || tagged(def, "camel"))
                {
                    continue;
                }
                let rider = world.entities.get_mut(rider_id).expect("rider exists");
                let charging = rider.charge_ready;
                if charging {
                    rider.charge_ready = false;
                    rider.charge_dist_milli = 0;
                }
                rider.stake_slow_ticks = Some(40);
                rider.stake_cooldown_ticks = Some(30);
                deal_damage(
                    world,
                    &mut self.frame,
                    &mut self.feedback,
                    Hit {
                        target_id: rider_id,
                        source_id: Some(id),
                        owner_id,
                        damage: if charging { 38 } else { 18 },
                        bonus: 0,
                        callout: Some(Callout::Stakes),
                        projectile: None,
                    },
                );
                let stake = world.entities.get_mut(id).expect("stake still has a slot");
                stake.hp = (stake.hp - 45).max(0);
                if stake.hp == 0 {
                    self.frame.died(world, id);
                    world.recompute_populations();
                    break;
                }
            }
        }
    }

    pub(super) fn step_turret(&mut self, world: &mut World, id: u32) {
        let building = world.entities.get_mut(id).expect("turret actor is present");
        building.turret_cooldown_ticks = (building.turret_cooldown_ticks - 1).max(0);
        if building.turret_cooldown_ticks > 0 || world.treaty_remaining_ticks > 0 {
            return;
        }
        let building = world.entities.get(id).expect("turret actor is present");
        let Some(upgrade) = building
            .turret_upgrade
            .and_then(|id| tactics::turret_def(world, id))
        else {
            return;
        };
        let Some(owner) = world.players.get(&building.owner_id) else {
            return;
        };
        let owner_id = owner.player_id;
        let def = world.get_def_for_entity(building);
        let attack = Attack {
            attacker: building,
            def,
            owner,
            weapon: &upgrade.weapon,
            can_chase: false,
        };
        let Some(target_id) = attack.nearest_turret_target(world, &self.frame) else {
            return;
        };
        let target = world.entities.get(target_id).expect("turret target exists");
        let weapon = &upgrade.weapon;
        let aim = point(target);
        let elevation = elevation_at(world, &point(building));
        let projectile = match upgrade.id {
            TurretUpgradeId::Cannon => "cannonball",
            TurretUpgradeId::BoilingOil => "fire_stream",
            _ => projectile_kind(weapon, def),
        };
        let damage = (weapon.projectile_speed_milli_per_tick <= 0)
            .then(|| damage_at_target(world, target, &weapon.damage_by_class, elevation, 0));
        world
            .entities
            .get_mut(id)
            .expect("turret actor is present")
            .turret_cooldown_ticks = weapon.reload_ticks;
        if let Some(damage) = damage {
            deal_damage(
                world,
                &mut self.frame,
                &mut self.feedback,
                Hit {
                    target_id,
                    source_id: Some(id),
                    owner_id,
                    damage: damage.amount,
                    bonus: damage.bonus,
                    callout: None,
                    projectile: None,
                },
            );
        } else {
            projectile::launch(
                world,
                Volley {
                    attacker_id: id,
                    target_id: Some(target_id),
                    aim,
                    weapon,
                    kind: projectile,
                    damage: &weapon.damage_by_class,
                    elevation,
                    shots: weapon.burst_count,
                    charge: 0,
                    ambush: false,
                    flank: false,
                },
            );
        }
    }
}
