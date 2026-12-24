use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, EntityRenderState, ResidentState, ResourceType,
};
use empire_sim::engine::VisibleEntityView;

use crate::runner::{ActorLook, EntityView, WorldView};

use super::picking::PickShape;

#[derive(Clone, Copy)]
pub(super) enum ActorState<'a> {
    Native(&'a VisibleEntityView, &'a WorldView),
    Browser(&'a EntityRenderState),
}

#[derive(Clone, Copy)]
pub struct Actor<'a> {
    pub view: &'a EntityView,
    pub(super) state: Option<ActorState<'a>>,
    pub def: Option<&'a EntityDef>,
    pub def_id: &'a str,
}

impl Actor<'_> {
    fn value<T>(
        self,
        native: impl FnOnce(&VisibleEntityView) -> T,
        browser: impl FnOnce(&EntityRenderState) -> T,
    ) -> Option<T> {
        self.state.map(|state| match state {
            ActorState::Native(entity, _) => native(entity),
            ActorState::Browser(entity) => browser(entity),
        })
    }

    pub fn kind(self) -> EntityKind {
        let defined = self.def.map_or(EntityKind::Unit, |def| def.kind);
        self.value(|_| defined, |entity| entity.kind)
            .unwrap_or(defined)
    }

    pub fn tags(self, tag: &str) -> bool {
        if let Some(def) = self.def {
            return def.tags.iter().any(|candidate| candidate == tag);
        }
        // The TASK-223 demo only exposes model IDs and has no content registry.
        match tag {
            "villager" => self.def_id == "villager",
            "military" => matches!(self.def_id, "spearman" | "scout_cavalry"),
            "scout" => self.def_id == "scout_cavalry",
            _ => false,
        }
    }

    pub fn live(self) -> bool {
        // The host poses prisoners with their captor's colour. They have
        // no live seat record and must not fall through to the demo default.
        self.view.death_tick.is_none()
            && !matches!(self.view.look, ActorLook::Captive { .. })
            && self
                .value(
                    |entity| entity.hp > 0 && entity.action != EntityActionState::Dead,
                    |entity| entity.hp > 0 && entity.action != EntityActionState::Dead,
                )
                .unwrap_or(true)
    }

    pub fn complete(self) -> bool {
        self.value(
            |entity| entity.is_complete,
            |entity| entity.construction_progress.unwrap_or(1.0) >= 1.0,
        )
        .unwrap_or(true)
    }

    /// Mirrors the two resident identities in the desktop economy. Before
    /// the first roster entry, the ruleset definition is already sufficient.
    pub(super) fn managed_resident(self) -> bool {
        matches!(self.state, Some(ActorState::Native(actor, frame))
            if frame.resident_def_id.as_deref() == Some(self.def_id)
                || frame.city_entities.get(&actor.id).is_some_and(|e| e.resident_state.is_some()))
    }

    pub fn damaged(self) -> bool {
        self.value(
            |entity| entity.hp < entity.max_hp,
            |entity| entity.hp < entity.max_hp,
        )
        .unwrap_or(false)
    }

    pub fn idle(self) -> bool {
        // At a workbench the actor stands still for an entire production
        // cycle. The household ledger, not that pose, tells us who is free.
        if let Some(ActorState::Native(entity, frame)) = self.state
            && self.tags("villager")
            && let Some(state) = frame
                .city_entities
                .get(&entity.id)
                .and_then(|c| c.resident_state)
            && (state != ResidentState::Idle
                || entity.carry_amount > 0
                || entity.garrisoned_in_id.is_some()
                || entity.guard_target_id.is_some()
                || entity.target_entity_id.is_some()
                || entity.gather_target_id.is_some())
        {
            return false;
        }
        self.value(
            |entity| entity.action == EntityActionState::Idle && !entity.queued_waypoints,
            |entity| {
                entity.action == EntityActionState::Idle
                    && entity.queued_waypoints.as_ref().is_none_or(Vec::is_empty)
            },
        )
        .unwrap_or(false)
    }

    pub fn passengers(self) -> i32 {
        self.value(
            |entity| entity.garrison_count as i32,
            |entity| entity.garrison_count.unwrap_or(0),
        )
        .unwrap_or(0)
    }

    pub fn carrying(self) -> Option<ResourceType> {
        self.value(
            |entity| {
                (entity.carry_amount > 0)
                    .then_some(entity.carry_type)
                    .flatten()
            },
            |entity| {
                (entity.carry_amount.unwrap_or(0) > 0)
                    .then_some(entity.carry_type)
                    .flatten()
            },
        )
        .flatten()
    }

    pub fn mounted(self) -> bool {
        self.value(
            |entity| entity.mounted_on_wall_id.is_some(),
            |entity| entity.mounted_on_wall_id.is_some(),
        )
        .unwrap_or(false)
    }

    pub fn has_resources(self) -> bool {
        self.value(
            |entity| entity.resource_remaining,
            |entity| entity.resource_remaining,
        )
        .flatten()
        .unwrap_or(1)
            > 0
    }

    pub fn enraged(self) -> bool {
        self.value(
            |entity| entity.wildlife_enraged,
            |entity| entity.wildlife_enraged == Some(true),
        )
        .unwrap_or(false)
    }

    pub fn bell_active(self) -> bool {
        self.value(
            |entity| entity.town_bell_active,
            |entity| entity.town_bell_active == Some(true),
        )
        .unwrap_or(false)
    }

    pub fn shape(self) -> PickShape {
        // A viewer's own resolved definition can face a different way.
        if let ActorLook::Court {
            site: [width, height],
            ..
        } = self.view.look
        {
            return PickShape {
                kind: EntityKind::Building,
                width_tiles: i32::from(width),
                height_tiles: i32::from(height),
                gate: false,
            };
        }
        let kind = self.kind();
        if kind == EntityKind::Unit {
            return PickShape::UNIT;
        }
        PickShape {
            kind,
            width_tiles: self
                .value(
                    |entity| entity.footprint_tiles_x,
                    |entity| entity.footprint_tiles_x,
                )
                .flatten()
                .or_else(|| self.def.and_then(|def| def.footprint.tiles_x))
                .unwrap_or(1),
            height_tiles: self
                .value(
                    |entity| entity.footprint_tiles_y,
                    |entity| entity.footprint_tiles_y,
                )
                .flatten()
                .or_else(|| self.def.and_then(|def| def.footprint.tiles_y))
                .unwrap_or(1),
            gate: self.def.is_some_and(|def| def.footprint.is_gate),
        }
    }
}
