use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::{EntityKind, RevealMode};
use empire_sim::{
    engine::{Entity, PlayerView, VisibleEntityView, World},
    rules::EXPLORED,
};

use super::{
    actor_view,
    runner::{ActorLook, RememberedView},
};

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Observation {
    tile: usize,
    visible: bool,
    view: RememberedView,
}

/// One local seat's observations. A hidden actor cannot refresh or invalidate
/// its record. The visible state at the previously observed tile decides that.
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct LastSeen(BTreeMap<u32, Observation>);

impl LastSeen {
    /// Upgrade a pre-plot save from the recorded identity alone. Never read
    /// the current occupant (or even whether that building still exists).
    pub(super) fn restore_plots(&mut self, world: &World) {
        for record in self.0.values_mut() {
            let observed = &mut record.view;
            if observed.look == ActorLook::Plain
                && let Some(def) = world.definition(observed.owner_id, &observed.def_id)
            {
                observed.look = actor_view::court_look(world, def, None);
            }
        }
    }

    pub(super) fn observe(&mut self, world: &World, viewer: i32, models: &BTreeMap<String, u32>) {
        if !world.players.contains_key(&viewer) || world.flags.reveal_mode == RevealMode::Visible {
            self.0.clear();
            return;
        }
        for record in self.0.values_mut() {
            record.visible = false;
        }

        for actor in world.entities.iter() {
            if own_or_allied(world, viewer, actor.owner_id) {
                if self.0.contains_key(&actor.id) && world.render_visible(viewer, actor) {
                    self.0.remove(&actor.id);
                }
                continue;
            }
            let [x, z] = tile_of(actor.x, actor.y);
            if !world.is_visible(viewer, x, z) || !world.render_visible(viewer, actor) {
                continue;
            }
            let definition = world.get_def_for_entity(actor);
            let stationary = definition.wildlife_behavior.is_none() || actor.resource_felled;
            if !memory_kind(definition.kind) || !stationary {
                self.0.remove(&actor.id);
                continue;
            }

            let def_id = self
                .0
                .get(&actor.id)
                .filter(|record| record.view.def_id.as_ref() == actor.def_id)
                .map_or_else(
                    || Arc::from(actor.def_id.as_str()),
                    |record| Arc::clone(&record.view.def_id),
                );
            self.0.insert(
                actor.id,
                Observation {
                    tile: (z * world.map.width + x) as usize,
                    visible: true,
                    view: RememberedView {
                        id: actor.id,
                        def_id,
                        model_index: models[&actor.def_id],
                        owner_id: actor.owner_id,
                        x: actor.x as f32 / 1_000.0,
                        z: actor.y as f32 / 1_000.0,
                        facing_deg: actor.facing_milli_deg as f32 / 1_000.0,
                        build_permille: actor_view::construction_progress(actor, definition),
                        look: actor_view::building_look(world, actor, definition),
                    },
                },
            );
        }

        let fog = world.fog.grid(viewer);
        self.0
            .retain(|_, record| record.visible || fog[record.tile] == EXPLORED);
    }

    pub(super) fn publish(&self, out: &mut Vec<RememberedView>) {
        out.clear();
        out.extend(
            self.0
                .values()
                .filter(|record| !record.visible)
                .map(|record| record.view.clone()),
        );
    }
}

pub(super) fn live_actor(world: &World, viewer: i32, actor: &Entity) -> bool {
    // Hidden buildings and resources are published from LastSeen instead. Reject
    // them before the general visibility query, which accepts explored scenery.
    if viewer != -1
        && world.flags.reveal_mode != RevealMode::Visible
        && memory_kind(world.get_def_for_entity(actor).kind)
        && !own_or_allied(world, viewer, actor.owner_id)
    {
        let [x, z] = tile_of(actor.x, actor.y);
        if !world.is_visible(viewer, x, z) {
            return false;
        }
    }
    world.render_visible(viewer, actor)
}

// The simulation's player view allows orders to surveyed resources. The
// desktop projection keeps those hidden models exclusively in `remembered`.
pub(super) fn hide_live_details(world: &World, player: &mut PlayerView) {
    if world.flags.reveal_mode == RevealMode::Visible {
        return;
    }
    let viewer = player.player_id;
    let visible = |actor: &VisibleEntityView| {
        let [x, z] = tile_of(actor.x, actor.y);
        world.is_visible(viewer, x, z)
    };
    player.discovered_resources.retain(visible);
    player.visible_objectives.retain(|actor| {
        // Public Gaia objectives have their own indicator and visibility rules.
        world
            .definition(actor.owner_id, &actor.def_id)
            .is_none_or(|definition| !memory_kind(definition.kind))
            || visible(actor)
    });
}

fn tile_of(x: i32, z: i32) -> [i32; 2] {
    [x.div_euclid(1_000), z.div_euclid(1_000)]
}

fn memory_kind(kind: EntityKind) -> bool {
    matches!(kind, EntityKind::Building | EntityKind::Resource)
}

fn own_or_allied(world: &World, viewer: i32, owner: i32) -> bool {
    viewer == owner || world.mutually_allied(viewer, owner)
}
