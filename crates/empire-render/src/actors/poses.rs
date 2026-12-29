//! Read the cast unit actually on screen, including gender variants and
//! company dress, without exposing or walking the complete actor index.
use super::{Actors, EntityView, KindState, UnitLibrary, VatBake, actors_kind};
use bevy::{ecs::system::SystemParam, prelude::*};

#[derive(SystemParam)]
pub(crate) struct UnitPoses<'w> {
    actors: Res<'w, Actors>,
    library: Res<'w, UnitLibrary>,
}

impl UnitPoses<'_> {
    pub(crate) fn root(&self, id: u32) -> Option<Entity> {
        self.actors.by_id.get(&id).map(|actor| actor.root)
    }

    pub(crate) fn unit(&self, e: &EntityView) -> Option<(Entity, &VatBake)> {
        let actor = self.actors.by_id.get(&e.id)?;
        let kind = match actor.colours {
            Some(name) => self.library.0.get(name)?,
            None => actors_kind(&self.actors, &self.library, e)?.0,
        };
        let KindState::Ready(unit) = kind else {
            return None;
        };
        Some((actor.root, &unit.bake))
    }
}
