use empire_contracts::generated::{
    EntityActionState as Action, ResidentState, Vec2i, WorkplaceOutput, WorkplaceStopReason,
};

use crate::{
    economy::{TileRect, gathering::carry_role, world_helpers::building_rect},
    engine::{Entity, World},
    math::StateHasher,
    rules::credit_harvest,
};

use super::config::ResidentRules;

#[cfg(test)]
mod dock_tests;
mod docks;
mod stores;

/// Shared only during one ordered pass over workers. Nothing crosses a tick or a save.
pub(super) struct Shift<'a> {
    pub(super) quarters: Option<&'a std::collections::BTreeMap<i32, super::quarters::Boroughs>>,
    rules: &'a ResidentRules,
    first_batch: u32,
    stores: Option<Vec<u32>>,
    options: Vec<(u128, u32)>,
}

impl<'a> Shift<'a> {
    pub(super) fn new(rules: &'a ResidentRules) -> Self {
        Self {
            quarters: None,
            rules,
            first_batch: rules
                .workplaces
                .values()
                .map(|r| r.batch_ticks)
                .min()
                .unwrap_or_default(),
            stores: None,
            options: Vec::new(),
        }
    }
}

/// The load itself is on the entity so movement, presentation and death use the same cargo.
#[derive(Clone, Debug, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Delivery {
    work_ticks: u32,
    /// Hundredths left by the previous rich deposit batch at this job.
    #[serde(default)]
    vein_fraction: u8,
    destination: Option<u32>,
    nav_revision: u32,
    retry_at: u32,
    #[serde(default)]
    walk: Option<docks::Checkpoint>,
}

enum Approach {
    Arrived,
    Walking,
    Blocked,
}

impl Delivery {
    pub(super) fn available_for_construction(&self, actor: &Entity) -> bool {
        (actor.action == Action::Idle && actor.waypoints.is_empty()
            || actor.action == Action::Moving && self.destination.is_some())
            && actor.attack_move_target.is_none()
            && actor.target_entity_id.is_none()
            && actor.guard_target_id.is_none()
            && actor.gather_target_id.is_none()
            && actor.march_goal.is_none()
            && actor.transport_landing.is_none()
    }

    pub(super) fn write_hash(&self, hasher: &mut StateHasher) {
        hasher.write_int(self.work_ticks as i32);
        if self.vein_fraction != 0 {
            hasher.write_string("vein_fraction");
            hasher.write_int(i32::from(self.vein_fraction));
        }
        hasher.write_int(self.destination.unwrap_or_default() as i32);
        hasher.write_int(self.nav_revision as i32);
        hasher.write_int(self.retry_at as i32);
        if let Some(walk) = &self.walk {
            walk.write_hash(hasher);
        }
    }

    pub(super) fn interrupt(&mut self, world: &mut World, id: u32) {
        self.walk = None;
        if self.destination.take().is_some()
            && let Some(worker) = world.entities.get_mut(id)
            && worker.action == Action::Moving
            && worker.march_goal.is_none()
            && worker.garrison_order.is_none()
            && worker.garrisoned_in_id.is_none()
        {
            worker.replace_waypoints(Vec::new());
            worker.action = Action::Idle;
        }
        self.retry_at = 0;
    }

    pub(super) fn reassign(&mut self, world: &mut World, id: u32) {
        self.interrupt(world, id);
        self.work_ticks = 0;
        self.vein_fraction = 0;
        if let Some(worker) = world.entities.get_mut(id) {
            worker.carry_amount = 0;
            worker.carry_type = None;
        }
    }

    /// Called once per economy tick for residents currently allowed to work.
    pub(super) fn step(
        &mut self,
        world: &mut World,
        id: u32,
        workplace: u32,
        recipe_id: &str,
        shift: &mut Shift<'_>,
    ) -> (ResidentState, bool) {
        let hauling = world
            .entities
            .get(id)
            .is_some_and(|worker| worker.carry_amount > 0);
        let state = if hauling {
            ResidentState::Hauling
        } else {
            ResidentState::Working
        };
        if self.nav_revision == world.nav.revision && world.tick < self.retry_at {
            return (state, true);
        }

        let (goal, approach) = if hauling {
            self.approach_storage(world, id, workplace, shift)
        } else {
            (workplace, self.approach(world, id, workplace))
        };
        match approach {
            Approach::Blocked => {
                self.interrupt(world, id);
                self.nav_revision = world.nav.revision;
                self.retry_at = world.tick.saturating_add(shift.rules.retry_route_ticks);
                (state, true)
            }
            Approach::Walking => (state, false),
            Approach::Arrived if hauling => {
                unload(
                    world,
                    id,
                    workplace,
                    goal,
                    shift.rules.adjacent_bonus_permille,
                );
                self.destination = None;
                let path = docks::release_lane(world, id, workplace);
                if !path.is_empty() {
                    self.start_walk(world, id, workplace, path);
                    if let Some(walk) = &mut self.walk {
                        walk.yielding = true;
                    }
                }
                (ResidentState::Working, false)
            }
            Approach::Arrived => {
                if world.entities.get(workplace).is_some_and(|site| {
                    crate::mechanics::herd::workplace_only(world, site.owner_id, &site.def_id)
                }) {
                    return (state, false);
                }
                self.work_ticks += 1;
                if world.tick.is_multiple_of(4)
                    && let Some(quarters) = shift.quarters
                    && let Some(worker) = world.entities.get(id)
                    && quarters
                        .get(&worker.owner_id)
                        .is_some_and(|q| q.craft(workplace))
                {
                    self.work_ticks += 1;
                }
                // No recipe can finish earlier, even after a reassignment
                // or a content change. Only look up the exact batch when due.
                if self.work_ticks < shift.first_batch {
                    return (state, false);
                }
                let recipe = &shift.rules.workplaces[recipe_id];
                if self.work_ticks < recipe.batch_ticks {
                    return (state, false);
                }
                let amount = super::veins::load(world, workplace, recipe, &mut self.vein_fraction);
                let worker = world.entities.get_mut(id).expect("worker at the workplace");
                worker.carry_type = Some(recipe.resource);
                worker.carry_amount = amount;
                worker.villager_role = Some(carry_role(recipe.resource));
                self.work_ticks = 0;
                self.destination = None;
                (ResidentState::Hauling, false)
            }
        }
    }

    fn approach_storage(
        &mut self,
        world: &mut World,
        id: u32,
        workplace: u32,
        shift: &mut Shift<'_>,
    ) -> (u32, Approach) {
        let worker = world.entities.get(id).expect("assigned resident");
        let owner = worker.owner_id;
        let previous = self.destination.filter(|&target| {
            target != workplace
                && world
                    .entities
                    .get(target)
                    .is_some_and(|e| shift.accepts(world, e, owner))
        });
        if let Some(target) = previous {
            let approach = self.approach(world, id, target);
            if !matches!(approach, Approach::Blocked) {
                return (target, approach);
            }
        }
        for &(_, target) in shift.options(world, id, workplace, previous) {
            let approach = self.approach(world, id, target);
            if !matches!(approach, Approach::Blocked) {
                return (target, approach);
            }
        }
        (workplace, Approach::Blocked)
    }

    fn approach(&mut self, world: &mut World, id: u32, target_id: u32) -> Approach {
        let Some((actor, target)) = world.entities.get(id).zip(world.entities.get(target_id))
        else {
            return Approach::Blocked;
        };
        let walking = self.destination == Some(target_id)
            && self.nav_revision == world.nav.revision
            && actor.action == Action::Moving
            && !actor.waypoints.is_empty();
        if walking
            && self
                .walk
                .as_ref()
                .is_some_and(|walk| walk.releasing(world.tick))
        {
            return Approach::Walking;
        }
        if docks::arrived(world, actor, target) {
            self.walk = None;
            if !actor.waypoints.is_empty() || actor.action == Action::Moving {
                let actor = world.entities.get_mut(id).expect("resident at dock");
                actor.replace_waypoints(Vec::new());
                actor.action = Action::Idle;
            }
            self.destination = Some(target_id);
            return Approach::Arrived;
        }
        if walking
            && !self
                .walk
                .get_or_insert_with(|| docks::Checkpoint::new(actor, world.tick))
                .stalled(actor, world.tick)
        {
            return Approach::Walking;
        }
        let route = docks::route(world, actor, target, walking);
        if route.is_empty() {
            return Approach::Blocked;
        }
        self.start_walk(world, id, target_id, route);
        Approach::Walking
    }

    fn start_walk(&mut self, world: &mut World, id: u32, target_id: u32, route: Vec<Vec2i>) {
        self.destination = Some(target_id);
        self.nav_revision = world.nav.revision;
        self.retry_at = 0;
        let worker = world
            .entities
            .get_mut(id)
            .expect("resident starts delivery");
        self.walk = Some(docks::Checkpoint::new(worker, world.tick));
        worker.cancel_march();
        worker.target_entity_id = None;
        worker.gather_target_id = None;
        worker.drop_off_target_id = None;
        worker.replace_waypoints(route);
        worker.action = Action::Moving;
    }
}

pub(super) fn neighboring(a: TileRect, b: TileRect) -> bool {
    let (ar, ab, br, bb) = (a.x + a.width, a.y + a.height, b.x + b.width, b.y + b.height);
    (ar == b.x || br == a.x) && a.y < bb && b.y < ab
        || (ab == b.y || bb == a.y) && a.x < br && b.x < ar
}

fn unload(world: &mut World, id: u32, workplace: u32, storage: u32, bonus: i32) {
    let rect = |site| {
        world
            .entities
            .get(site)
            .and_then(|e| building_rect(e, world.get_def_for_entity(e)))
    };
    let adjacent = rect(workplace)
        .zip(rect(storage))
        .is_some_and(|(a, b)| neighboring(a, b));
    let worker = world.entities.get_mut(id).expect("delivery resident");
    let owner = worker.owner_id;
    let resource = worker.carry_type.take().expect("loaded delivery");
    let batch = std::mem::take(&mut worker.carry_amount);
    let premium = if adjacent {
        i64::from(batch) * i64::from(bonus) / 1000
    } else {
        0
    };
    let amount = (i64::from(batch) + premium).min(i64::from(i32::MAX)) as i32;
    let amount = world.occupied_delivery(owner, workplace, resource, amount);
    let amount = crate::mechanics::ward::delivery(world, workplace, amount);
    let amount = crate::mechanics::estate::delivery(world, owner, workplace, resource, amount);
    credit_harvest(world, owner, resource, amount);
    world.players.get_mut(&owner).expect("delivery owner").score += amount;
    if let Some(analytics) = &mut world.analytics {
        analytics.record_deposit(owner, resource, amount);
    }
}

pub(super) fn output_for(
    assigned: i32,
    blocked: i32,
    sheltered: i32,
    drafted: i32,
) -> (WorkplaceOutput, Option<WorkplaceStopReason>) {
    let interrupted = blocked + sheltered + drafted;
    if assigned > interrupted {
        return (
            if interrupted == 0 {
                WorkplaceOutput::Normal
            } else {
                WorkplaceOutput::Slowed
            },
            None,
        );
    }
    let reason = if sheltered > 0 {
        WorkplaceStopReason::Sheltered
    } else if blocked > 0 {
        WorkplaceStopReason::Blocked
    } else {
        WorkplaceStopReason::NoWorkers
    };
    (WorkplaceOutput::Stopped, Some(reason))
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use empire_contracts::{generated::TerrainType, map::MapEntityPlacement};
    use serde_json::Value;

    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
        math::MILLI_TILE,
        nav::MovementSystem,
    };

    #[test]
    fn sealed_route_holds_the_load_until_the_worker_crosses_and_delivers_once() {
        let fixture: Value =
            serde_json::from_str(include_str!("../fixtures/settlement.json")).unwrap();
        let registry = Arc::new(
            ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).unwrap()).unwrap(),
        );
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        config.map.placements.clear();
        config.map.player_starts.clear();
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        for y in 0..config.map.height {
            config.map.terrain[(y * config.map.width + 11) as usize] = TerrainType::DeepWater;
        }
        let mut engine = Engine::new(registry, config).unwrap();
        engine.add_system(MovementSystem::default());
        let world = engine.world_mut();
        let mut spawn = |name: &str, tile_x| {
            world
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: name.to_string(),
                        owner_id: 0,
                        tile_x,
                        tile_y: 8,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .unwrap()
        };
        let farm = spawn("farm", 6);
        let worker = spawn("villager", 5);
        spawn("market", 16);

        let pack: Value = serde_json::from_slice(include_bytes!(
            "../../../../../packages/data/src/packs/desktop/content.json"
        ))
        .unwrap();
        let rules: ResidentRules =
            serde_json::from_value(pack["triggers"][0]["actions"][0]["params"].clone()).unwrap();
        let farm_rule = &rules.workplaces["farm"];
        let start = world.players[&0].resources.food;
        let actor = world.entities.get_mut(worker).unwrap();
        actor.carry_type = Some(farm_rule.resource);
        actor.carry_amount = farm_rule.batch_amount;
        let mut delivery = Delivery::default();
        assert_eq!(
            delivery.step(world, worker, farm, "farm", &mut Shift::new(&rules)),
            (ResidentState::Hauling, true)
        );
        assert_eq!(world.players[&0].resources.food, start);
        assert_eq!(
            world.entities.get(worker).unwrap().carry_amount,
            farm_rule.batch_amount
        );

        world.nav.stamp_bridge(11, 8, 1, 3, 1);
        for _ in 0..300 {
            let world = engine.world_mut();
            delivery.step(world, worker, farm, "farm", &mut Shift::new(&rules));
            if world.entities.get(worker).unwrap().carry_amount == 0 {
                break;
            }
            assert_eq!(world.players[&0].resources.food, start);
            engine.step(&[]);
        }
        let world = engine.world_mut();
        assert!(world.entities.get(worker).unwrap().x > 11 * MILLI_TILE);
        assert_eq!(
            world.players[&0].resources.food,
            start + farm_rule.batch_amount
        );
        delivery.step(world, worker, farm, "farm", &mut Shift::new(&rules));
        assert_eq!(
            world.players[&0].resources.food,
            start + farm_rule.batch_amount
        );
    }
}
