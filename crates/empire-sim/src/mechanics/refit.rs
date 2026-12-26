use super::chain;
use crate::{
    economy,
    engine::{World, can_interact},
};
use empire_contracts::generated::{DesktopHudRefit, EntityActionState, EntityKind, SimEvent};

pub(crate) fn order(w: &mut World, owner: i32, id: u32, building: u32, to: &str) {
    if let Err(reason) = apply(w, owner, id, building, to) {
        w.events.push(SimEvent::CommandRejected {
            tick: w.tick,
            player_id: owner,
            reason: reason.into(),
        });
    }
}

fn quote(
    w: &World,
    owner: i32,
    id: u32,
    building: u32,
    to: &str,
) -> Result<DesktopHudRefit, &'static str> {
    let rules = super::rules(w, owner).ok_or("refit_unavailable")?;
    let rule = rules.mechanics.refit.as_ref().ok_or("refit_unavailable")?;
    let armory = w
        .entities
        .get(building)
        .filter(|e| {
            e.owner_id == owner && e.def_id == rule.armory_def_id && e.hp > 0 && e.is_complete
        })
        .ok_or("invalid_armory")?;
    let unit = w
        .entities
        .get(id)
        .filter(|e| {
            e.owner_id == owner
                && e.hp > 0
                && e.is_complete
                && e.garrisoned_in_id.is_none()
                && e.mounted_on_wall_id.is_none()
        })
        .ok_or("invalid_refit_unit")?;
    if w.residents
        .as_ref()
        .is_some_and(|city| city.entity_view(id).draft_group_id.is_some())
    {
        return Err("refit_drafted_resident");
    }
    let recipe = rule
        .recipes
        .iter()
        .find(|r| r.from_def_id == unit.def_id && r.to_def_id == to)
        .ok_or("invalid_refit_recipe")?;
    let def = w
        .definition(owner, to)
        .filter(|d| d.kind == EntityKind::Unit)
        .ok_or("invalid_refit_unit")?;
    let seat = &w.players[&owner];
    if (seat.age as u8) < (def.age as u8)
        || !economy::unit_available(w, seat, to)
        || !super::unlocked(w, owner, to, false)
    {
        return Err("refit_locked");
    }
    if !can_interact(w, unit, armory) {
        return Err("refit_out_of_range");
    }
    let delta = def.population_cost - w.get_def_for_entity(unit).population_cost;
    if delta > (seat.population_cap - seat.population).max(0) {
        return Err("population_limit");
    }
    Ok(DesktopHudRefit {
        entity_id: id,
        building_id: building,
        to_def_id: to.to_owned(),
        arms: recipe.arms,
        resources: recipe.resources.clone(),
    })
}

pub(super) fn offers(w: &World, owner: i32) -> Option<Vec<DesktopHudRefit>> {
    let r = super::rules(w, owner)?.mechanics.refit.as_ref()?;
    let armories: Vec<_> = w
        .entities
        .owned()
        .filter(|e| e.owner_id == owner && e.hp > 0 && e.is_complete && e.def_id == r.armory_def_id)
        .collect();
    let mut out = Vec::new();
    for e in w
        .entities
        .owned()
        .filter(|e| e.owner_id == owner && e.hp > 0)
    {
        for recipe in r.recipes.iter().filter(|rule| rule.from_def_id == e.def_id) {
            for building in &armories {
                if let Ok(q) = quote(w, owner, e.id, building.id, &recipe.to_def_id) {
                    out.push(q);
                }
            }
        }
    }
    Some(out)
}

fn apply(w: &mut World, owner: i32, id: u32, building: u32, to: &str) -> Result<(), &'static str> {
    let recipe = quote(w, owner, id, building, to)?;
    let seat = &w.players[&owner];
    if chain::balance(w, owner) < recipe.arms
        || !economy::contains(&seat.resources, &recipe.resources)
    {
        return Err("insufficient_refit_resources");
    }
    let refill_delay = w
        .definition(owner, &w.entities.get(id).expect("quoted unit").def_id)
        .expect("quoted unit definition")
        .train_ticks
        .max(1) as u32;
    if !w.change_resident_definition(id, to) {
        return Err("invalid_refit_unit");
    }
    if let Some(army) = &mut w.regiments {
        army.refit_member(id, w.tick.saturating_add(refill_delay));
    }
    let unit = w.entities.get_mut(id).expect("refitted unit");
    unit.cancel_march();
    unit.replace_waypoints(Vec::new());
    unit.command_queue.clear();
    unit.target_entity_id = None;
    unit.explicit_attack_target_id = None;
    unit.attack_ground_target = None;
    unit.action = EntityActionState::Idle;
    economy::spend(
        &mut w.players.get_mut(&owner).expect("owner").resources,
        &recipe.resources,
    );
    chain::pay(w, owner, recipe.arms);
    chain::record_refit(w, owner);
    w.recompute_populations();
    Ok(())
}
