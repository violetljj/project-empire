use std::{
    collections::BTreeMap,
    sync::{Arc, OnceLock},
};

use empire_contracts::generated::{EntityKind, RevealMode};
use empire_sim::{
    engine::{Entity, PlayerView, VisibleEntityView, World},
    rules::{EXPLORED, VISIBLE},
};

use super::{
    actor_view,
    runner::{ActorLook, RememberedView},
};

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Observation {
    tile: usize,
    visible: bool,
    #[serde(skip)]
    refreshed: bool,
    view: RememberedView,
}

/// One local seat's observations. A hidden actor cannot refresh or invalidate
/// its record. The visible state at the previously observed tile decides that.
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
#[serde(transparent)]
pub(super) struct LastSeen {
    records: BTreeMap<u32, Observation>,
    #[serde(skip)]
    opening: bool,
    #[serde(skip)]
    hidden: OnceLock<Arc<[RememberedView]>>,
}

pub(super) fn tracks_sight(world: &World, viewer: i32) -> bool {
    world.flags.reveal_mode != RevealMode::Visible && world.players.contains_key(&viewer)
}

impl LastSeen {
    pub(super) fn opening() -> Self {
        Self {
            opening: true,
            ..Self::default()
        }
    }

    /// Upgrade a pre-plot save from the recorded identity alone. Never read
    /// the current occupant (or even whether that building still exists).
    pub(super) fn restore_plots(&mut self, world: &World) {
        self.hidden.take();
        for record in self.records.values_mut() {
            let observed = &mut record.view;
            if observed.look == ActorLook::Plain
                && let Some(def) = world.definition(observed.owner_id, &observed.def_id)
            {
                observed.look = actor_view::court_look(world, def, None);
            }
        }
    }

    pub(super) fn observe(
        &mut self,
        world: &World,
        viewer: i32,
        models: &BTreeMap<String, u32>,
        live_ids: &mut Vec<u32>,
    ) {
        live_ids.clear();
        let chart = std::mem::take(&mut self.opening)
            && world.tick == 0
            && world.config.reveal_mode == Some(RevealMode::Explored);
        if !tracks_sight(world, viewer) {
            if !self.records.is_empty() {
                self.hidden.take();
                self.records.clear();
            }
            return;
        }

        let mut changed = false;
        let fog = world.fog.grid(viewer);
        let (width, height) = (world.map.width, world.map.height);
        let neutral_ally = own_or_allied(world, viewer, -1);
        for actor in world.entities.iter() {
            let allied = if actor.owner_id == -1 {
                neutral_ally
            } else {
                own_or_allied(world, viewer, actor.owner_id)
            };
            let [x, z] = tile_of(actor.x, actor.y);
            let seen = (0..width).contains(&x)
                && (0..height).contains(&z)
                && fog[(z * width + x) as usize] == VISIBLE;
            let definition = world.get_def_for_entity(actor);
            // Seed the starting landscape once, never as live actors. An
            // unseen harvest must not update this picture on later ticks.
            let hidden_scenery = !seen && !allied && memory_kind(definition.kind);
            if hidden_scenery
                && !(chart
                    && actor.owner_id == -1
                    && definition.kind == EntityKind::Resource
                    && definition.wildlife_behavior.is_none())
            {
                continue;
            }
            if !world.render_visible(viewer, actor) {
                continue;
            }
            if !hidden_scenery {
                live_ids.push(actor.id);
                if !seen && !allied {
                    continue;
                }
            }
            let stationary = definition.wildlife_behavior.is_none() || actor.resource_felled;
            if allied || !memory_kind(definition.kind) || !stationary {
                changed |= self
                    .records
                    .remove(&actor.id)
                    .is_some_and(|old| !old.visible);
                continue;
            }

            let tile = (z * width + x) as usize;
            let record = self.records.entry(actor.id).or_insert_with(|| Observation {
                tile,
                visible: true,
                refreshed: false,
                view: RememberedView {
                    id: actor.id,
                    def_id: Arc::from(actor.def_id.as_str()),
                    model_index: models[&actor.def_id],
                    owner_id: actor.owner_id,
                    x: 0.,
                    z: 0.,
                    facing_deg: 0.,
                    build_permille: None,
                    look: ActorLook::Plain,
                },
            });
            record.tile = tile;
            record.refreshed = seen;
            let view = &mut record.view;
            if view.def_id.as_ref() != actor.def_id {
                view.def_id = Arc::from(actor.def_id.as_str());
                view.model_index = models[&actor.def_id];
            }
            view.owner_id = actor.owner_id;
            view.x = actor.x as f32 / 1_000.0;
            view.z = actor.y as f32 / 1_000.0;
            view.facing_deg = actor.facing_milli_deg as f32 / 1_000.0;
            view.build_permille = actor_view::construction_progress(actor, definition);
            view.look = actor_view::building_look(world, actor, definition);
        }

        // A record can change content only while observed. Hidden records
        // need a new snapshot precisely when one enters or leaves the set.
        self.records.retain(|_, record| {
            let visible = std::mem::take(&mut record.refreshed);
            let hidden = !visible && fog[record.tile] == EXPLORED;
            let was_hidden = !record.visible;
            changed |= hidden != was_hidden;
            record.visible = visible;
            visible || hidden
        });
        if changed {
            self.hidden.take();
        }
    }

    pub(super) fn publish(&self, out: &mut Arc<[RememberedView]>) {
        let snapshot = self.hidden.get_or_init(|| {
            self.records
                .values()
                .filter(|record| !record.visible)
                .map(|record| record.view.clone())
                .collect()
        });
        out.clone_from(snapshot);
    }

    #[cfg(test)]
    pub(super) fn publish_copied(&self, out: &mut Vec<RememberedView>) {
        // Pre-sharing path, including capacity reuse and releasing the old rows.
        out.clear();
        out.extend(
            self.records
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

// The desktop view already omits surveyed resources. Only objectives need
// the host's distinction between remembered structures and public indicators.
pub(super) fn hide_unseen_objectives(world: &World, player: &mut PlayerView) {
    if world.flags.reveal_mode == RevealMode::Visible {
        return;
    }
    let viewer = player.player_id;
    let visible = |actor: &VisibleEntityView| {
        let [x, z] = tile_of(actor.x, actor.y);
        world.is_visible(viewer, x, z)
    };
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
