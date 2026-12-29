use super::{
    damage::{percent, veteran_hit_points},
    frame::CombatFrame,
    hit::ResolvedHit,
    tagged,
};
use crate::engine::World;
use crate::rules::{add_prestige, on_civ_kill, record_war_loss};
use empire_contracts::generated::{
    CombatStance, DiplomaticStance, EntityActionState, EntityKind, ResourceType, SimEvent,
    VictoryMode, WildlifeBehaviorDefTemperament,
};

pub(super) fn react_to_hit(world: &mut World, frame: &mut CombatFrame, hit: &ResolvedHit) {
    let Some(source) = hit.source_id.and_then(|id| world.entities.get(id)) else {
        return;
    };
    let target = world.entities.get(hit.target_id).expect("victim exists");
    let def = world.get_def_for_entity(target);
    let temperament = def
        .wildlife_behavior
        .as_ref()
        .map(|behavior| behavior.temperament);
    let defensive = target.owner_id == -1
        && !target.wildlife_returning
        && !target.wildlife_enraged
        && source.hp > 0
        && world.players.contains_key(&hit.owner_id)
        && matches!(
            temperament,
            Some(
                WildlifeBehaviorDefTemperament::Retaliatory
                    | WildlifeBehaviorDefTemperament::Aggressive
            )
        );
    let fight_back = source.wildlife_enraged
        && target.action == EntityActionState::Gathering
        && target.stance != CombatStance::NoAttack
        && def.combat.is_some();
    let add_threat = temperament == Some(WildlifeBehaviorDefTemperament::Retaliatory)
        && (def.combat.is_some() || !target.command_queue.is_empty());
    let source_id = source.id;
    let target = world
        .entities
        .get_mut(hit.target_id)
        .expect("victim exists");
    if defensive {
        target.wildlife_enraged = true;
        target.target_entity_id = Some(source_id);
        if add_threat {
            frame.wildlife_threats.push(target.id);
        }
    }
    if fight_back {
        target.action = EntityActionState::Attacking;
        target.target_entity_id = Some(source_id);
        target.replace_waypoints(Vec::new());
    }
}

pub(super) fn finish_casualty(world: &mut World, frame: &mut CombatFrame, hit: &ResolvedHit) {
    let victim = world.entities.get(hit.target_id).expect("victim exists");
    let def = world.get_def_for_entity(victim);
    let (victim_owner, kind) = (victim.owner_id, def.kind);
    let livestock = super::targeting::herd_stock(world, def);
    let wildlife = def
        .wildlife_behavior
        .as_ref()
        .map(|behavior| (behavior.bounty_gold, def.resource_node.is_some()));
    let cargo = victim.trade_cargo_resource.unwrap_or(ResourceType::Gold);
    let looted = if victim.trade_gold_carried > 0
        && tagged(def, "trade")
        && world
            .players
            .get(&hit.owner_id)
            .is_some_and(|p| p.stance(victim_owner) != DiplomaticStance::Ally)
    {
        let value = victim.trade_gold_carried;
        Some(
            (if cargo == ResourceType::Stone {
                percent(value, 75)
            } else {
                value
            }) / 2,
        )
    } else {
        None
    };
    let victim = world
        .entities
        .get_mut(hit.target_id)
        .expect("victim exists");
    victim.hp = 0;
    if let Some((bounty, resource)) = wildlife {
        victim.wildlife_enraged = false;
        victim.wildlife_returning = false;
        victim.target_entity_id = None;
        victim.waypoints.clear();
        if victim_owner == -1
            && let Some(owner) = world.players.get_mut(&hit.owner_id)
        {
            owner.resources.gold += bounty;
        }
        if resource {
            victim.resource_felled = true;
            victim.action = EntityActionState::Idle;
            return;
        }
    }
    let hostile = world.players.contains_key(&victim_owner)
        && world
            .players
            .get(&hit.owner_id)
            .is_some_and(|p| p.stance(victim_owner) == DiplomaticStance::Enemy);
    if let Some(looted) = looted {
        victim.trade_gold_carried = 0;
        let owner = world
            .players
            .get_mut(&hit.owner_id)
            .expect("loot has recipient");
        let label = match cargo {
            ResourceType::Gold => {
                owner.resources.gold += looted;
                "金"
            }
            ResourceType::Food => {
                owner.resources.food += looted;
                "食物"
            }
            ResourceType::Wood => {
                owner.resources.wood += looted;
                "木材"
            }
            ResourceType::Stone => {
                owner.resources.stone += looted;
                "石料"
            }
        };
        if hostile && looted > 0 {
            world.events.push(SimEvent::CivBonusTriggered {
                tick: world.tick,
                player_id: hit.owner_id,
                title: "截获敌方商队".into(),
                detail: format!("掠得 {looted} {label}"),
                x: None,
                y: None,
            });
        }
    }
    if hostile && !livestock {
        world.record_battle_loss(hit.owner_id, hit.target_id);
        if kind == EntityKind::Building {
            crate::economy::residents::Residents::record_ruin(world, hit.target_id);
        }
        crate::mechanics::fame::kill(world, hit.owner_id, hit.source_id, kind);
        if kind == EntityKind::Unit {
            for id in crate::mechanics::veterancy::award(world, hit.target_id, victim_owner) {
                frame.promoted(world.entities.get(id).expect("live promoted contributor"));
            }
        }
    }
    frame.died(world, hit.target_id);
    world.recompute_populations();
    if livestock {
        // Denying a mount is not defeating a soldier. Keep any explicit
        // economic reward in the pack, but never count this as a battle kill.
        crate::mechanics::veterancy::clear_assists(world, hit.target_id);
        if hostile {
            crate::mechanics::plunder::record_kill(world, hit.owner_id, hit.target_id);
        }
        return;
    }
    on_civ_kill(world, hit.owner_id, hit.target_id);
    if world.players.contains_key(&victim_owner) {
        let victim = world
            .entities
            .get(hit.target_id)
            .expect("casualty retains its ID");
        let definition = world.get_def_for_entity(victim).clone();
        let victor_exists = world.players.contains_key(&hit.owner_id);
        let defender = world
            .players
            .get_mut(&victim_owner)
            .expect("defender has seat");
        record_war_loss(defender, &definition);
        if victor_exists
            && hit.owner_id != victim_owner
            && matches!(kind, EntityKind::Building | EntityKind::Unit)
        {
            defender.last_hostile_killer_id = Some(hit.owner_id);
            if world.config.victory_mode == Some(VictoryMode::Regicide) && kind == EntityKind::Unit
            {
                world.regicide_kills.insert(hit.target_id, hit.owner_id);
            }
        }
    }
    world.observe_combat_kill(hit.owner_id, hit.target_id, hostile, hit.projectile_source);
    if hostile {
        if let Some(analytics) = &mut world.analytics {
            analytics.record_kill(hit.owner_id, victim_owner, kind);
        }
        if matches!(kind, EntityKind::Building | EntityKind::Unit) {
            let merit = if kind == EntityKind::Building { 8 } else { 3 };
            add_prestige(
                world
                    .players
                    .get_mut(&hit.owner_id)
                    .expect("victor has seat"),
                merit,
            );
        }
        if kind == EntityKind::Unit {
            promote_attacker(world, frame, hit);
        }
    }
}

fn promote_attacker(world: &mut World, frame: &mut CombatFrame, hit: &ResolvedHit) {
    let Some(source) = hit.source_id.and_then(|id| world.entities.get(id)) else {
        return;
    };
    if source.action == EntityActionState::Dead
        || source.owner_id != hit.owner_id
        || world.get_def_for_entity(source).kind != EntityKind::Unit
    {
        return;
    }
    let uses_assists = crate::mechanics::veterancy::participates(world, source);
    let source = world.entities.get_mut(source.id).expect("source exists");
    source.kill_count += 1;
    if uses_assists {
        return;
    }
    let rank = i32::from(source.kill_count >= 2)
        + i32::from(source.kill_count >= 5)
        + i32::from(source.kill_count >= 10);
    let gained = rank - source.veteran_rank;
    if gained > 0 {
        source.veteran_rank = rank;
        if rank == 3 {
            frame.promoted(source);
        }
        source.max_hp = veteran_hit_points(source.max_hp, gained);
        source.hp = veteran_hit_points(source.hp, gained);
    }
}
