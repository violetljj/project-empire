//! Keep the common wardrobe when loading another point in the game, not
//! the union of every civilisation seen since the process started. Only
//! sweep *between* worlds, never when a unit walks behind fog or dies.
use super::{Actors, KindState, Look, UnitLibrary, colours, vat};
use bevy::prelude::*;
use std::collections::HashSet;

fn keep(needed: &HashSet<&str>, key: &str) -> bool {
    needed.contains(key)
        || key
            .strip_suffix("_man")
            .or_else(|| key.strip_suffix("_woman"))
            .is_some_and(|base| needed.contains(base))
}

pub(super) fn retire(
    actors: Res<Actors>,
    mut library: ResMut<UnitLibrary>,
    mut tiers: ResMut<vat::formation::Formation>,
) {
    // The first complete pass has chosen every look, including troop
    // types still waiting for a GLB. Do not use only the spawned roots.
    let mut needed = HashSet::new();
    for look in actors.looks.values() {
        if let Look::Unit(key, _) = look {
            needed.insert(key.as_str());
            // Flag bearers are assigned on the following observation.
            if let Some(bearer) = colours::variant(key) {
                needed.insert(bearer);
            }
        }
    }
    let before = library.0.len();
    library.0.retain(|key, _| keep(&needed, key));
    library.1.retain(|key, _| needed.contains(key.as_str()));
    if before == library.0.len() {
        return;
    }
    let mut active = HashSet::new();
    for state in library.0.values() {
        if let KindState::Ready(kind) = state {
            active.extend(kind.parts.iter().map(|(near, _)| near.id()));
        }
    }
    tiers.retain(&active);
    debug!(target: "empire_client::render::actors", "wardrobe: kept {} of {} kinds after load", library.0.len(), before);
}

#[test]
fn keep_every_cast_of_the_same_unit_but_not_a_different_role() {
    let needed = HashSet::from(["v2_scout", "v2_villager"]);
    for key in ["v2_villager_man", "v2_villager_woman", "v2_scout"] {
        assert!(keep(&needed, key));
    }
    for key in ["v2_scout_cavalry", "v2_archer", "v2_archer_man"] {
        assert!(!keep(&needed, key));
    }
}
