//! Derived actor facts. Each row is rebuilt with its resolved definition, never
//! on a tick or through a lossy key. The full definitions remain the source for
//! commands, weapon data, saves and public views.
use std::ops::Deref;

use empire_contracts::generated::{EntityDef, EntityDefFootprintShape, EntityKind};

use super::{Entity, World, actor_view::ObservationTags};

pub(crate) struct ActorProfile {
    pub kind: EntityKind,
    pub health: bool,
    pub combat: bool,
    pub armed: bool,
    pub gate: bool,
    pub grid: bool,
    pub blocks: bool,
    pub concealable: bool,
    pub military: bool,
    pub momentum: (bool, bool),
    pub(super) tags: ObservationTags,
    pub(super) power: super::power::Weight,
    pub crew_speed_pct: i32,
    pub regen: i32,
    pub sight: i32,
    pub radius: i32,
    pub mask: i32,
    pub speed: Option<i32>,
}

impl ActorProfile {
    fn new(def: &EntityDef) -> Self {
        let tags = ObservationTags::from(def);
        Self {
            kind: def.kind,
            health: def.health.is_some(),
            combat: def.combat.is_some(),
            armed: def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty()),
            gate: def.footprint.is_gate,
            grid: def.footprint.shape == EntityDefFootprintShape::Grid,
            blocks: def.footprint.blocks_movement,
            concealable: crate::combat::can_hide(def),
            military: def.tags.iter().any(|s| s == "military"),
            momentum: crate::combat::default_momentum(def),
            power: super::power::Weight::of(def),
            crew_speed_pct: def
                .garrison
                .as_ref()
                .map_or(0, |g| g.speed_bonus_per_unit_percent),
            tags,
            regen: def
                .health
                .as_ref()
                .map_or(0, |health| health.regen_per_minute),
            sight: def.vision_radius_tiles,
            radius: def.footprint.radius_milli.unwrap_or(300),
            mask: def.footprint.passability_mask,
            speed: def.locomotion.as_ref().map(|d| d.speed_milli_per_tick),
        }
    }
}

impl ActorProfile {
    pub(crate) fn herdable(&self) -> bool {
        self.tags.herdable
    }
}

impl World {
    #[inline]
    pub(crate) fn actor_profile(&self, e: &Entity) -> &ActorProfile {
        &self.indexed_definitions.profiles[e.definition_index as usize]
    }

    #[inline]
    pub(crate) fn base_profile(&self, e: &Entity) -> &ActorProfile {
        &self.indexed_definitions.profiles[e.base_definition_index as usize]
    }
}

/// Deliberately no DerefMut: appends, restored spans and research replacements
/// must update the profile at the same index, including same-ID stat changes.
pub(super) struct DefinitionTable {
    rows: Vec<EntityDef>,
    profiles: Vec<ActorProfile>,
}

impl Deref for DefinitionTable {
    type Target = [EntityDef];

    fn deref(&self) -> &Self::Target {
        &self.rows
    }
}

impl FromIterator<EntityDef> for DefinitionTable {
    fn from_iter<T: IntoIterator<Item = EntityDef>>(iter: T) -> Self {
        let rows: Vec<_> = iter.into_iter().collect();
        let profiles = rows.iter().map(ActorProfile::new).collect();
        Self { rows, profiles }
    }
}

impl DefinitionTable {
    pub(super) fn truncate(&mut self, len: usize) {
        self.rows.truncate(len);
        self.profiles.truncate(len);
    }

    pub(super) fn push(&mut self, def: EntityDef) {
        self.profiles.push(ActorProfile::new(&def));
        self.rows.push(def);
    }

    pub(super) fn replace(&mut self, index: usize, def: EntityDef) {
        self.profiles[index] = ActorProfile::new(&def);
        self.rows[index] = def;
    }

    pub(super) fn refresh<'a>(&mut self, offset: usize, defs: impl Iterator<Item = &'a EntityDef>) {
        for (i, def) in defs.enumerate() {
            let index = offset + i;
            if index == self.rows.len() {
                self.push(def.clone());
            } else {
                self.profiles[index] = ActorProfile::new(def);
                self.rows[index].clone_from(def);
            }
        }
    }
}

#[test]
fn profile_tracks_research_replacement_and_reused_span_slots() {
    let engine = super::audit::desktop(&["aegis_kingdom"]);
    let w = engine.world();
    let mut table: DefinitionTable = w.base_defs.values().cloned().collect();
    let mut def = table[0].clone();
    def.vision_radius_tiles += 1;
    let offset = table.len();
    table.refresh(0, std::iter::once(&def));
    assert_eq!(table.profiles[0].sight, def.vision_radius_tiles);
    table.push(def.clone());
    def.footprint.radius_milli = Some(1234);
    table.replace(offset, def);
    assert_eq!(table.profiles[offset].radius, 1234);
    table.truncate(offset);
    table.push(table[0].clone());
    assert_eq!(table.profiles[offset].radius, table.profiles[0].radius);
    assert_eq!(table.profiles.len(), table.len());
}
