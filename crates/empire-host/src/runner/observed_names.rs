use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState, EntityKind};
use empire_sim::engine::{PlayerView, VisibleEntityView, World};

use super::WorldView;

/// Upgrades can rename a unit without changing its type ID. Keep one string
/// per visible (owner, type), not a clone of each player's resolved catalogue.
#[derive(Clone, Default)]
pub struct ObservedNames(BTreeMap<i32, BTreeMap<String, String>>);

impl ObservedNames {
    pub(crate) fn clear(&mut self) {
        self.0.clear();
    }

    pub(crate) fn project(&mut self, world: &World, viewer: Option<&PlayerView>) {
        self.clear();
        let Some(viewer) = viewer else { return };
        for seen in viewer
            .visible_enemies
            .iter()
            .chain(&viewer.allied_entities)
            .chain(&viewer.neutral_entities)
        {
            if !foreign_unit_candidate(viewer, seen) {
                continue;
            }
            let names = self.0.entry(seen.owner_id).or_default();
            if names.contains_key(&seen.def_id) {
                continue;
            }
            // Never scan other players' forces or consult their tech tree.
            // Start at the sight-filtered list, including truce partners.
            if let Some(unit) = world.entities.get(seen.id)
                && unit.owner_id == seen.owner_id
                && unit.def_id == seen.def_id
            {
                let def = world.get_def_for_entity(unit);
                if def.kind == EntityKind::Unit {
                    names.insert(seen.def_id.clone(), def.display_name.clone());
                }
            }
        }
    }
}

fn foreign_unit_candidate(viewer: &PlayerView, seen: &VisibleEntityView) -> bool {
    seen.owner_id >= 0
        && seen.owner_id != viewer.player_id
        && seen.hp > 0
        && seen.action != EntityActionState::Dead
}

impl WorldView {
    /// A visible twin must not identify an unseen unit of the same type.
    pub fn observed_unit_name(&self, id: u32) -> Option<&str> {
        let seat = self.player_view.as_deref()?;
        let unit = [
            &seat.visible_enemies,
            &seat.allied_entities,
            &seat.neutral_entities,
        ]
        .into_iter()
        .find_map(|units| {
            let index = units.binary_search_by_key(&id, |e| e.id).ok()?;
            Some(&units[index])
        })?;
        foreign_unit_candidate(seat, unit).then_some(())?;
        self.observed_names
            .0
            .get(&unit.owner_id)?
            .get(&unit.def_id)
            .map(String::as_str)
    }
}
