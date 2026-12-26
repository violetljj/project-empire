//! A delivery can deplete ore or change a worker's route, but never creates
//! buildings or changes their definitions. Share the tagged IDs only within
//! this shift; availability, distance and route checks stay per carrier.
use super::{Action, Entity, ResidentRules, Shift, World};
use crate::{
    economy::{gathering::distance_sq, world_helpers::point},
    engine::Roster,
};
use empire_contracts::generated::EntityKind;

fn storage(world: &World, e: &Entity, rules: &ResidentRules) -> bool {
    world.actor_profile(e).kind == EntityKind::Building
        && world
            .get_def_for_entity(e)
            .tags
            .iter()
            .any(|tag| rules.storage_tags.contains(tag))
}

fn open(e: &Entity, owner: i32) -> bool {
    e.owner_id == owner && e.is_complete && e.action != Action::Dead
}

impl Shift<'_> {
    pub(super) fn accepts(&self, world: &World, e: &Entity, owner: i32) -> bool {
        // Following an existing order must not force a roster scan.
        open(e, owner) && storage(world, e, self.rules)
    }

    pub(super) fn options(
        &mut self,
        world: &World,
        id: u32,
        workplace: u32,
        previous: Option<u32>,
    ) -> &[(u128, u32)] {
        let worker = world.entities.get(id).expect("assigned resident");
        let source = point(worker);
        let stores = self.stores.get_or_insert_with(|| {
            world
                .entities
                .roster(Roster::UnitsAndBuildings)
                .filter(|e| storage(world, e, self.rules))
                .map(|e| e.id)
                .collect()
        });
        self.options.clear();
        for &site in stores.iter() {
            if site != workplace
                && Some(site) != previous
                && let Some(e) = world.entities.get(site)
                && open(e, worker.owner_id)
            {
                self.options.push((distance_sq(&source, &point(e)), site));
            }
        }
        self.options.sort_unstable();
        &self.options
    }
}
