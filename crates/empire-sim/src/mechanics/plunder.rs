use empire_contracts::generated::{
    DiplomaticStance, EntityKind, PlunderMechanicRewardsTrigger as Trigger, SimEvent,
};

use crate::engine::World;

pub(crate) fn balance(world: &World, owner: i32) -> i32 {
    world
        .mechanics
        .as_ref()
        .and_then(|state| state.plunder.get(&owner))
        .copied()
        .unwrap_or(0)
}

pub(crate) fn spend(world: &mut World, owner: i32, amount: i32) {
    if amount > 0 {
        *world
            .mechanics
            .as_mut()
            .expect("plunder enabled")
            .plunder
            .entry(owner)
            .or_default() -= amount;
    }
}

pub(crate) fn record_kill(world: &mut World, attacker: i32, target: u32) {
    let Some(victim) = world.entities.get(target) else {
        return;
    };
    let trigger = match world.get_def_for_entity(victim).kind {
        EntityKind::Building => Trigger::DestroyBuilding,
        EntityKind::Unit => Trigger::KillUnit,
        _ => return,
    };
    award(world, attacker, target, trigger);
}

pub(crate) fn record_hit(world: &mut World, attacker: i32, target: u32) {
    let Some(victim) = world.entities.get(target) else {
        return;
    };
    if world.players.get(&attacker).is_some_and(|player| {
        attacker != victim.owner_id && player.stance(victim.owner_id) == DiplomaticStance::Enemy
    }) {
        award(world, attacker, target, Trigger::RaidResource);
    }
}

fn award(world: &mut World, attacker: i32, target: u32, trigger: Trigger) {
    let Some(seat) =
        super::rules(world, attacker).and_then(|rules| rules.mechanics.plunder.as_ref())
    else {
        return;
    };
    let Some(victim) = world.entities.get(target) else {
        return;
    };
    let Some((index, rule)) =
        seat.rewards.iter().enumerate().find(|(_, rule)| {
            rule.trigger == trigger && rule.target_def_ids.contains(&victim.def_id)
        })
    else {
        return;
    };
    let (amount, cooldown) = (rule.amount, rule.per_target_cooldown_ticks as u32);
    let key = (attacker, target, index);
    let state = world.mechanics.as_mut().expect("plunder enabled");
    if cooldown != 0 {
        if state
            .raids
            .get(&key)
            .is_some_and(|&tick| world.tick - tick < cooldown)
        {
            return;
        }
        state.raids.insert(key, world.tick);
    }
    let balance = state.plunder.entry(attacker).or_default();
    *balance = balance.saturating_add(amount);
    world.events.push(SimEvent::PlunderAwarded {
        tick: world.tick,
        player_id: attacker,
        target_id: target as i32,
        amount,
        balance: *balance,
    });
}
