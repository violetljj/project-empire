use std::collections::BTreeMap;

use empire_contracts::generated::{
    CivMechanics, DesktopHudFame, DiplomaticStance, EntityKind, FameMechanic,
};

use crate::{engine::World, math::StateHasher};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct State {
    seats: BTreeMap<i32, DesktopHudFame>,
    // A raiding party shares one cooldown per enemy site; adding archers cannot farm it per arrow.
    raids: BTreeMap<(i32, u32), u32>,
}

fn rule(world: &World, owner: i32) -> Option<&FameMechanic> {
    super::rules(world, owner)?.mechanics.fame.as_ref()
}

fn empty() -> DesktopHudFame {
    DesktopHudFame {
        earned: 0,
        balance: 0,
        raid_count: 0,
        hero_deeds: 0,
    }
}

impl State {
    fn award(&mut self, owner: i32, points: i32) -> &mut DesktopHudFame {
        let seat = self.seats.entry(owner).or_insert_with(empty);
        seat.earned = seat.earned.saturating_add(points);
        seat.balance = seat.balance.saturating_add(points);
        seat
    }

    pub(super) fn write_hash(&self, hash: &mut StateHasher) {
        if self.seats.is_empty() && self.raids.is_empty() {
            return;
        }
        hash.write_string("fame-v1");
        hash.write_int(self.seats.len() as i32);
        for (&owner, f) in &self.seats {
            for value in [owner, f.earned, f.balance, f.raid_count, f.hero_deeds] {
                hash.write_int(value);
            }
        }
        hash.write_int(self.raids.len() as i32);
        for (&(owner, id), &tick) in &self.raids {
            hash.write_int(owner);
            hash.write_int(id as i32);
            hash.write_int(tick as i32);
        }
    }
}

pub(super) fn hud(world: &World, owner: i32) -> Option<DesktopHudFame> {
    rule(world, owner)?;
    Some(
        world
            .mechanics
            .as_ref()?
            .fame
            .seats
            .get(&owner)
            .cloned()
            .unwrap_or_else(empty),
    )
}

pub(super) fn earned(world: &World, owner: i32) -> i32 {
    world
        .mechanics
        .as_ref()
        .and_then(|m| m.fame.seats.get(&owner))
        .map_or(0, |f| f.earned)
}

pub(crate) fn balance(world: &World, owner: i32) -> i32 {
    world
        .mechanics
        .as_ref()
        .and_then(|m| m.fame.seats.get(&owner))
        .map_or(0, |f| f.balance)
}

pub(crate) fn is_hero(world: &World, owner: i32, id: &str) -> bool {
    rule(world, owner).is_some_and(|r| r.hero_def_id == id)
}

pub(crate) fn hero_cost(world: &World, owner: i32, id: &str) -> i32 {
    rule(world, owner)
        .filter(|r| r.hero_def_id == id)
        .map_or(0, |r| r.hero_fame_cost)
}

pub(crate) fn pay(world: &mut World, owner: i32, amount: i32) {
    if amount > 0 {
        world
            .mechanics
            .as_mut()
            .expect("fame enabled")
            .fame
            .seats
            .get_mut(&owner)
            .expect("positive fame balance")
            .balance -= amount;
    }
}

pub(crate) fn refund_hero(world: &mut World, payer: i32, id: &str) {
    let amount = hero_cost(world, payer, id);
    if amount > 0 {
        let state = &mut world.mechanics.as_mut().expect("fame enabled").fame;
        let balance = &mut state.seats.entry(payer).or_insert_with(empty).balance;
        *balance = balance.saturating_add(amount);
    }
}

pub(crate) fn raid(world: &mut World, owner: i32, target: u32) {
    let Some(rule) = rule(world, owner) else {
        return;
    };
    let victim = world.entities.get(target).expect("impact target");
    if rule.raid_points == 0
        || !world.players.contains_key(&victim.owner_id)
        || world.players[&owner].stance(victim.owner_id) != DiplomaticStance::Enemy
    {
        return;
    }
    let def = world.get_def_for_entity(victim);
    if def.kind != EntityKind::Building
        || !rule
            .raid_target_tags
            .iter()
            .any(|tag| def.tags.contains(tag))
    {
        return;
    }
    let (points, cooldown) = (rule.raid_points, rule.raid_cooldown_ticks as u32);
    let state = &mut world.mechanics.as_mut().expect("fame enabled").fame;
    if state
        .raids
        .get(&(owner, target))
        .is_some_and(|tick| world.tick.saturating_sub(*tick) < cooldown)
    {
        return;
    }
    state.raids.insert((owner, target), world.tick);
    let seat = state.award(owner, points);
    seat.raid_count = seat.raid_count.saturating_add(1);
}

/// Called only for a confirmed hostile casualty, not a conversion, prisoner or friendly kill.
pub(crate) fn kill(world: &mut World, owner: i32, source: Option<u32>, kind: EntityKind) {
    let Some(rule) = rule(world, owner) else {
        return;
    };
    let points = match kind {
        EntityKind::Building => rule.building_kill_points,
        EntityKind::Unit => rule.unit_kill_points,
        _ => return,
    };
    let hero = source
        .and_then(|id| world.entities.get(id))
        .is_some_and(|e| e.owner_id == owner && e.def_id == rule.hero_def_id);
    let extra = if hero { rule.hero_deed_points } else { 0 };
    let state = &mut world.mechanics.as_mut().expect("fame enabled").fame;
    let seat = state.award(owner, points.saturating_add(extra));
    if hero {
        seat.hero_deeds = seat.hero_deeds.saturating_add(1);
    }
}

pub(super) fn validate(rules: &CivMechanics) -> Result<(), &'static str> {
    if let Some(r) = &rules.fame
        && (r.hero_def_id.is_empty()
            || r.hero_fame_cost <= 0
            || [
                r.unit_kill_points,
                r.building_kill_points,
                r.raid_points,
                r.hero_deed_points,
            ]
            .iter()
            .any(|&p| p < 0)
            || r.raid_cooldown_ticks < 1
            || r.raid_target_tags.is_empty())
    {
        return Err("invalid fame rewards, raid cooldown or hero cost");
    }
    if let Some(r) = &rules.veterancy
        && (r.unit_tags.is_empty()
            || r.assist_window_ticks < 1
            || r.thresholds.len() != 3
            || r.thresholds[0] < 1
            || r.thresholds.windows(2).any(|pair| pair[0] >= pair[1])
            || r.rank_names.is_empty()
            || r.rank_names.iter().any(String::is_empty))
    {
        return Err(
            "veterancy requires three increasing thresholds, named ranks and a positive assist window",
        );
    }
    if let Some(r) = &rules.landing_buff
        && (r.transport_tags.is_empty()
            || r.unit_tags.is_empty()
            || r.duration_ticks < 1
            || r.move_speed_pct < 0
            || r.attack_speed_pct < 0)
    {
        return Err("invalid unloading buff");
    }
    Ok(())
}
