use super::Captive;
use crate::{
    economy::credit,
    engine::World,
    mechanics::{civilization_rules, rules},
    regiments,
};
use empire_contracts::generated::{
    EntityActionState, ResourceType, SimCommandRedeemCaptiveMode as Mode, SimEvent,
};

fn ready(world: &World, owner: i32, c: &Captive) -> bool {
    c.owner == owner
        && c.escort.is_none()
        && c.altar
            .and_then(|id| world.entities.get(id))
            .is_some_and(|altar| altar.owner_id == owner && altar.hp > 0 && altar.is_complete)
}

pub(in crate::mechanics) fn tribute(
    world: &World,
    owner: i32,
    building: u32,
    count: usize,
) -> Option<Vec<u32>> {
    let ids: Vec<_> = world
        .mechanics
        .as_ref()?
        .captives
        .iter()
        .filter(|(id, c)| {
            c.altar == Some(building)
                && ready(world, owner, c)
                && world.entities.get(**id).is_some_and(|e| e.hp > 0)
        })
        .take(count)
        .map(|(&id, _)| id)
        .collect();
    (ids.len() == count).then_some(ids)
}

pub(in crate::mechanics) fn consume(world: &mut World, id: u32) {
    world
        .mechanics
        .as_mut()
        .expect("capture rules enabled")
        .captives
        .remove(&id);
    world.kill_entity(id);
}

pub(in crate::mechanics) fn redeem(world: &mut World, owner: i32, id: u32, mode: Mode) {
    if let Err(reason) = exchange(world, owner, id, mode) {
        world.events.push(SimEvent::CommandRejected {
            tick: world.tick,
            player_id: owner,
            reason: reason.into(),
        });
    }
}

fn exchange(world: &mut World, owner: i32, id: u32, mode: Mode) -> Result<(), &'static str> {
    let state = world.mechanics.as_ref().ok_or("invalid_captive")?;
    let captive = state
        .captives
        .get(&id)
        .filter(|c| ready(world, owner, c))
        .ok_or("captive_not_held")?;
    if world.entities.get(id).is_none_or(|unit| unit.hp <= 0) {
        return Err("invalid_captive");
    }
    let altar = captive.altar.expect("held in altar");
    let rules = civilization_rules(world, owner).ok_or("invalid_captive")?;
    let rule = rules.mechanics.capture.as_ref().ok_or("invalid_captive")?;
    match mode {
        Mode::Resources => credit(
            &mut world
                .players
                .get_mut(&owner)
                .expect("capturing seat")
                .resources,
            &rule.resource_reward,
        ),
        Mode::Labor => {
            let def = world
                .definition(owner, &rule.laborer_def_id)
                .ok_or("invalid_laborer")?;
            let seat = &world.players[&owner];
            if def.population_cost > (seat.population_cap - seat.population).max(0) {
                return Err("population_limit");
            }
            let radius = world
                .regiments
                .as_ref()
                .expect("desktop mechanics")
                .rules
                .spawn_search_radius_tiles;
            let tiles = regiments::spawn_tiles(world, altar, owner, def, 1, radius, &[]);
            if tiles.is_empty() {
                return Err("no_spawn_space");
            }
            let laborer = regiments::spawn_recruits(world, owner, &rule.laborer_def_id, &tiles)[0];
            assign_quarry(world, owner, laborer);
            world.recompute_populations();
        }
    }
    consume(world, id);
    let t = world
        .mechanics
        .as_mut()
        .expect("capture rules enabled")
        .capture_totals
        .entry(owner)
        .or_default();
    t.redeemed += 1;
    if mode == Mode::Labor {
        t.laborers += 1;
    }
    Ok(())
}

/// Use the normal gather/delivery loop, not passive stone income.
fn assign_quarry(world: &mut World, owner: i32, id: u32) {
    let worker = world.entities.get(id).expect("new laborer");
    let nearest = world
        .entities
        .iter()
        .filter(|e| {
            e.resource_remaining.is_some_and(|n| n > 0)
                && world.is_visible(owner, e.x.div_euclid(1000), e.y.div_euclid(1000))
                && world
                    .get_def_for_entity(e)
                    .resource_node
                    .as_ref()
                    .is_some_and(|n| n.resource_type == ResourceType::Stone)
        })
        .min_by_key(|e| {
            (
                i64::from(worker.x - e.x).pow(2) + i64::from(worker.y - e.y).pow(2),
                e.id,
            )
        });
    if let Some(node) = nearest {
        let target = node.id;
        let route = crate::engine::interaction_path(world, worker, node);
        let worker = world.entities.get_mut(id).expect("new laborer");
        worker.gather_target_id = Some(target);
        worker.replace_waypoints(route);
        worker.action = EntityActionState::Gathering;
    }
}

pub(crate) fn can_work(world: &World, owner: i32, id: &str, kind: ResourceType) -> bool {
    kind == ResourceType::Stone
        || rules(world, owner)
            .and_then(|r| r.mechanics.capture.as_ref())
            .is_none_or(|r| r.laborer_def_id != id)
}
