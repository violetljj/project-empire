use super::{
    frame::{CandidateIntent, CombatFrame, Query},
    hit::Feedback,
    inside_garrison, point, projectile, ready_to_fire, sq_distance, tactics,
    targeting::{Attack, approach_ground, in_strike_range, ranged_high_ground},
};
use crate::engine::{Entity, Phase, TickSystem, World};
use crate::math::atan2_milli_deg;
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, EntityDef, EntityDefFootprintShape, SimCommand,
    Vec2i, WeaponDef,
};

#[derive(Default)]
pub struct CombatSystem {
    pub(super) frame: CombatFrame,
    pub(super) feedback: Feedback,
    pending_turns: Vec<(u32, i32)>,
    turret_research: Vec<u32>,
    wildlife: super::wildlife::Wildlife,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedCombat {
    turret_research: Vec<u32>,
    wildlife: super::wildlife::SavedWildlife,
}

impl CombatSystem {
    pub(crate) fn restore(saved: SavedCombat) -> Self {
        Self {
            turret_research: saved.turret_research,
            wildlife: super::wildlife::Wildlife::restore(saved.wildlife),
            ..Self::default()
        }
    }
}

impl TickSystem for CombatSystem {
    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::combat(SavedCombat {
            turret_research: self.turret_research.clone(),
            wildlife: self.wildlife.save(),
        }))
    }

    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            Phase::Combat => self.step(world),
            Phase::TurretUpgrades => tactics::step_upgrades(world, &mut self.turret_research),
            Phase::Relics => super::step_relics(world),
            Phase::Depth => super::depth::step(world),
            Phase::Wildlife => self.wildlife.step(world),
            _ => {}
        }
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        if let SimCommand::UpgradeTurret {
            player_id,
            building_id,
            turret_id,
            ..
        } = command
        {
            if tactics::order_upgrade(world, *player_id, *building_id, *turret_id) {
                self.turret_research.push(*building_id);
            }
            return true;
        }
        super::orders::handle(world, command) || super::depth::command(world, command)
    }
}

impl CombatSystem {
    pub fn step(&mut self, world: &mut World) {
        self.frame.begin(world);
        crate::regiments::battle::intercept_charges(world, |x, y, radius| {
            self.frame.candidates(x, y, radius)
        });
        self.step_stakes(world);
        projectile::step(world, &mut self.frame, &mut self.feedback);
        let intents = self.collect_intents(world);
        for index in 0..self.frame.actors.len() {
            let id = self.frame.actors[index];
            let intent = intents.get(index).and_then(|slot| slot.as_ref());
            self.step_actor(world, id, intent);
        }
        // Melee evaluates flanks and bracing *before* recording damage. Publish
        // turns together so a later striker cannot see an earlier one's new front.
        for (id, facing) in self.pending_turns.drain(..) {
            if let Some(unit) = world.entities.get_mut(id) {
                unit.facing_milli_deg = facing;
            }
        }
        super::hit::settle_regiment_impacts(world, &mut self.frame, &mut self.feedback);
    }

    fn collect_intents(&self, world: &World) -> Vec<Option<CandidateIntent>> {
        if cfg!(target_arch = "wasm32")
            || self.frame.actors.len() < 1024
            || self.frame.geometry_revision != 0
        {
            return Vec::new();
        }
        let pipeline: Vec<_> = self
            .frame
            .actors
            .iter()
            .map(|&id| prospective_query(world, id))
            .collect();
        if !pipeline.iter().any(Option::is_some) {
            return Vec::new();
        }
        let mut prepared: Vec<Option<CandidateIntent>> =
            (0..pipeline.len()).map(|_| None).collect();
        let fill = |queries: &[Option<Query>], output: &mut [Option<CandidateIntent>]| {
            for (query, output) in queries.iter().zip(output) {
                *output = query.map(|query| CandidateIntent {
                    query,
                    candidates: self.frame.nearby_enemies(world, query).into_owned(),
                });
            }
        };
        // Each worker reads the same pre-settlement frame and writes disjoint ID ranges.
        // The ordered actor pass revalidates candidates against current HP and visibility.
        if crate::batch::is_single_threaded() {
            fill(&pipeline, &mut prepared);
            return prepared;
        }
        let shard_ids = self
            .frame
            .actors
            .last()
            .copied()
            .unwrap_or_default()
            .div_ceil(1024)
            * 256;
        std::thread::scope(|scope| {
            let mut start = 0;
            let mut prepared = prepared.as_mut_slice();
            for shard in 1..=4 {
                let end = self
                    .frame
                    .actors
                    .partition_point(|id| *id <= shard * shard_ids);
                let (result, other) = prepared.split_at_mut(end - start);
                prepared = other;
                let queries = &pipeline[start..end];
                if queries.iter().any(Option::is_some) {
                    scope.spawn(move || fill(queries, result));
                }
                start = end;
            }
        });
        prepared
    }

    fn step_actor(&mut self, world: &mut World, id: u32, intent: Option<&CandidateIntent>) {
        update_actor(world, id);
        let entity = world
            .entities
            .get(id)
            .expect("combat actor remains addressable");
        if !may_act(entity) {
            return;
        }
        let turret = entity.turret_upgrade.is_some() && entity.stance != CombatStance::NoAttack;
        if crate::regiments::battle::interrupt(world, id) {
            return;
        }
        if turret {
            self.step_turret(world, id);
        }
        let entity = world
            .entities
            .get(id)
            .expect("combat actor remains addressable");
        let def = world.actor_profile(entity);
        if !def.armed {
            return;
        }
        let mobile = def.speed.is_some();
        if !world.players.contains_key(&entity.owner_id) {
            self.step_wildlife_attack(world, id);
            return;
        }
        let can_chase = mobile
            && entity.stance != CombatStance::StandGround
            && entity.mounted_on_wall_id.is_none();
        let entity = world.entities.get_mut(id).expect("combat actor is present");
        entity.attack_cooldown_ticks = (entity.attack_cooldown_ticks - 1).max(0);
        if mobile {
            update_withdrawal(entity, world.tick);
        }
        if entity.action != Action::Attacking || entity.target_entity_id.is_some() {
            entity.attack_ground_target = None;
        }
        // No present target to invalidate and no possible automatic order.
        // Keep this *after* withdrawal, cooldown and stale ground-order cleanup.
        if entity.target_entity_id.is_none()
            && entity.attack_ground_target.is_none()
            && (entity.stance == CombatStance::NoAttack
                || (entity.guard_target_id.is_none()
                    && entity.attack_move_target.is_none()
                    && !can_acquire_while_idle(entity, entity.action)))
        {
            return;
        }
        let entity = world.entities.get(id).expect("combat actor is present");
        let def = world.get_def_for_entity(entity);
        let weapon = active_weapon(entity, def);
        let Some(weapon) = weapon else { return };
        let ground = entity.attack_ground_target.clone();
        let attack = Attack {
            attacker: entity,
            def,
            weapon,
            owner: &world.players[&entity.owner_id],
            can_chase,
        };
        let ward = entity.guard_target_id.and_then(|id| world.entities.get(id));
        let escort_nearby = ward
            .is_some_and(|ward| sq_distance(ward.x, ward.y, entity.x, entity.y) <= 9500_i64.pow(2));
        let existing = entity
            .target_entity_id
            .and_then(|id| world.entities.get(id))
            .filter(|target| {
                (!ward.is_some_and(|ward| {
                    !escort_nearby
                        || sq_distance(ward.x, ward.y, target.x, target.y) > 7000_i64.pow(2)
                })) && attack.can_target(
                    world,
                    &self.frame,
                    target,
                    entity.explicit_attack_target_id == Some(target.id),
                )
            });
        let invalidate = entity.target_entity_id.is_some() && existing.is_none();
        let action = if invalidate && matches!(entity.action, Action::Idle | Action::Attacking) {
            if entity.gather_target_id.is_some() {
                Action::Gathering
            } else if entity.attack_move_target.is_some() {
                Action::Moving
            } else {
                Action::Idle
            }
        } else {
            entity.action
        };
        let acquire = ground.is_none()
            && existing.is_none()
            && entity.stance != CombatStance::NoAttack
            && if ward.is_some() {
                escort_nearby
            } else {
                can_acquire_while_idle(entity, action) || entity.attack_move_target.is_some()
            };
        let acquired = if acquire {
            attack
                .nearest(world, &self.frame, ward, intent)
                .or_else(|| {
                    crate::regiments::shared_target(world, entity, |target| {
                        attack.can_target(world, &self.frame, target, false)
                    })
                })
        } else {
            None
        };
        let target_id = existing.map(|e| e.id).or(acquired);
        if !invalidate && ground.is_none() && target_id.is_none() {
            return;
        }
        let escort_attack = acquired.is_some() && ward.is_some();
        let entity = world.entities.get_mut(id).expect("combat actor is present");
        if invalidate {
            entity.explicit_attack_target_id = None;
            if matches!(entity.action, Action::Idle | Action::Attacking) {
                entity.replace_waypoints(Vec::new());
            }
            entity.action = action;
        }
        if escort_attack {
            entity.replace_waypoints(Vec::new());
            entity.action = Action::Attacking;
        }
        entity.target_entity_id = target_id;
        self.seek_or_strike(world, id, target_id, ground, can_chase);
    }

    fn seek_or_strike(
        &mut self,
        world: &mut World,
        id: u32,
        target_id: Option<u32>,
        ground: Option<Vec2i>,
        can_chase: bool,
    ) {
        let target = target_id.and_then(|id| world.entities.get(id));
        let Some(aim) = ground.clone().or_else(|| target.map(point)) else {
            return;
        };
        let entity = world.entities.get(id).expect("combat actor is present");
        let def = world.get_def_for_entity(entity);
        let weapon = active_weapon(entity, def).expect("same actor selected its weapon");
        let attack = Attack {
            attacker: entity,
            def,
            weapon,
            owner: &world.players[&entity.owner_id],
            can_chase,
        };
        let mobile = def.locomotion.is_some();
        let needs_ground_range = ground.is_some() && {
            let distance = sq_distance(entity.x, entity.y, aim.x, aim.y);
            distance
                > i64::from(
                    weapon.max_range_milli + ranged_high_ground(world, entity, &aim, weapon),
                )
                .pow(2)
                || distance < i64::from(weapon.min_range_milli).pow(2)
        };
        if needs_ground_range {
            if mobile && entity.waypoints.is_empty() {
                let path = approach_ground(world, &attack, &aim);
                world
                    .entities
                    .get_mut(id)
                    .expect("combat actor is present")
                    .replace_waypoints(path);
            }
            return;
        }
        if let Some(target) = target
            && !in_strike_range(world, entity, def, target, weapon)
        {
            if can_chase
                && entity.waypoints.is_empty()
                && world.get_def_for_entity(target).footprint.shape != EntityDefFootprintShape::Grid
            {
                let path = world.nav.find_path(
                    &point(entity),
                    &aim,
                    def.footprint.passability_mask,
                    None,
                    Some(attack.owner.team),
                    true,
                );
                world
                    .entities
                    .get_mut(id)
                    .expect("combat actor is present")
                    .replace_waypoints(path);
            }
            return;
        }
        let aim = if weapon.projectile_speed_milli_per_tick <= 0
            && let Some(target) = target.filter(|e| e.footprint_tiles_x.is_some())
        {
            let td = world.get_def_for_entity(target);
            crate::nav::frontage::contact(
                &point(entity),
                &aim,
                super::frame::footprint(target, td),
                &td.footprint,
            )
            .unwrap_or(aim)
        } else {
            aim
        };
        let needs_unpack = weapon.requires_unpacked;
        let simultaneous = mobile && crate::regiments::cohesion::enabled(world);
        let entity = world.entities.get_mut(id).expect("combat actor is present");
        if mobile {
            entity.replace_waypoints(Vec::new());
        }
        entity.action = Action::Attacking;
        let facing = atan2_milli_deg(aim.y - entity.y, aim.x - entity.x);
        if !simultaneous {
            entity.facing_milli_deg = facing;
        } else if entity.facing_milli_deg != facing {
            self.pending_turns.push((id, facing));
        }
        if (needs_unpack && !ready_to_fire(entity, world.tick)) || entity.attack_cooldown_ticks > 0
        {
            return;
        }
        super::strike::strike(
            world,
            &mut self.frame,
            &mut self.feedback,
            id,
            target_id,
            aim,
        );
    }
}

fn update_actor(world: &mut World, id: u32) {
    let entity = world.entities.get(id).expect("combat actor retains its ID");
    let reset = entity.explicit_attack_target_id.is_some()
        && (entity.action != Action::Attacking
            || entity.target_entity_id != entity.explicit_attack_target_id);
    let mut heal = 0;
    if entity.hp > 0
        && entity.hp < entity.max_hp
        && entity.is_complete
        && entity.garrisoned_in_id.is_none()
        && world.actor_profile(entity).regen != 0
    {
        let regen = world.actor_profile(entity).regen;
        let phase = (world.tick % 1200) as i32;
        heal = ((phase + 1) * regen / 1200) - (phase * regen / 1200);
    }
    // Even an unchanged mutable borrow dirties a neutral projection page.
    if heal != 0 || reset {
        let entity = world
            .entities
            .get_mut(id)
            .expect("combat actor retains its ID");
        if heal != 0 {
            entity.hp = (entity.hp + heal).min(entity.max_hp);
        }
        if reset {
            entity.explicit_attack_target_id = None;
        }
    }
}

fn update_withdrawal(entity: &mut Entity, tick: u32) {
    if entity.owner_id >= 0
        && entity.hp * 3 <= entity.max_hp
        && entity.action == Action::Moving
        && !entity.waypoints.is_empty()
        && entity.attack_move_target.is_none()
        && entity.target_entity_id.is_none()
    {
        entity.disengaging_until = Some(tick as i32 + 20);
    }
    if entity.disengaging_until.is_some_and(|until| {
        tick as i32 >= until
            || entity.attack_move_target.is_some()
            || entity.action == Action::Attacking
            || entity.hp * 3 > entity.max_hp
    }) {
        entity.disengaging_until = None;
    }
}

fn can_acquire_while_idle(entity: &Entity, action: Action) -> bool {
    action == Action::Idle && entity.command_queue.is_empty() && entity.disengaging_until.is_none()
}

fn may_act(entity: &Entity) -> bool {
    entity.is_complete
        && !inside_garrison(entity)
        && !matches!(
            entity.action,
            Action::Dead
                | Action::Building
                | Action::Repairing
                | Action::Gathering
                | Action::Returning
        )
}

pub(super) fn active_weapon<'a>(entity: &Entity, def: &'a EntityDef) -> Option<&'a WeaponDef> {
    let combat = def.combat.as_ref()?;
    if entity.attack_ground_target.is_some() {
        combat.weapons.iter().find(|weapon| {
            weapon.splash_radius_milli > 0 && weapon.projectile_speed_milli_per_tick > 0
        })
    } else {
        combat.weapons.first()
    }
}

fn prospective_query(world: &World, id: u32) -> Option<Query> {
    let entity = world.entities.get(id)?;
    if !may_act(entity)
        || entity.stance == CombatStance::NoAttack
        || entity.target_entity_id.is_some()
        || entity.attack_ground_target.is_some()
        || !(entity.action == Action::Idle
            || entity.attack_move_target.is_some()
            || entity.guard_target_id.is_some())
    {
        return None;
    }
    let owner = world.players.get(&entity.owner_id)?;
    let def = world.get_def_for_entity(entity);
    let weapon = active_weapon(entity, def)?;
    let ward = entity.guard_target_id.and_then(|id| world.entities.get(id));
    let attack = Attack {
        attacker: entity,
        def,
        weapon,
        owner,
        can_chase: def.locomotion.is_some()
            && entity.stance != CombatStance::StandGround
            && entity.mounted_on_wall_id.is_none(),
    };
    Some(attack.acquisition(world, ward).0)
}
