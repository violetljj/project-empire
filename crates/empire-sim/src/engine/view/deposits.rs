//! Compact cells for repeated walks over large known forests. Created only for
//! a planning snapshot, after the usual visibility filter. Only the planner's
//! private scratch can reuse unmodified, already surveyed cells.
use super::{EntityDef, EntityDefFootprintShape, EntityKind, PlayerView, VisibleEntityView};
use std::sync::OnceLock;

#[derive(Clone, Copy, Debug)]
pub(crate) enum SurveyRow<'a> {
    Cell { id: u32, x: i32, y: i32 },
    Actor(&'a VisibleEntityView),
}

pub(super) enum Resources<'a> {
    Known,
    Live,
    Planner(&'a mut super::PlannerCache),
}

#[derive(Clone, Debug, Default)]
pub(super) struct Deposits {
    pub(super) single: Vec<Option<(u32, i32, i32)>>,
    others: Vec<usize>,
    occupied: OnceLock<Vec<u64>>,
}

impl Deposits {
    pub(super) fn reset(&mut self) {
        self.others.clear();
        self.occupied.take();
    }

    pub(super) fn finish(&mut self, count: usize) {
        self.single.truncate(count);
    }

    // Keep moving animals, camps, unusual plots and every ambiguous row on
    // the full path. A single centred grid cell needs no definition lookup
    // when surveying roads, walking to a flag, or reserving a foundation.
    pub(super) fn record(&mut self, at: usize, e: &VisibleEntityView, solid: bool) -> bool {
        let cell = solid
            && e.hp > 0
            && e.garrisoned_in_id.is_none()
            && !e.open_passage
            && e.footprint_tiles_x.unwrap_or(1) == 1
            && e.footprint_tiles_y.unwrap_or(1) == 1
            && e.x.rem_euclid(1000) == 500
            && e.y.rem_euclid(1000) == 500;
        if !cell {
            self.others.push(at);
        }
        let entry = cell.then_some((e.id, e.x.div_euclid(1000), e.y.div_euclid(1000)));
        if let Some(slot) = self.single.get_mut(at) {
            *slot = entry;
        } else {
            self.single.push(entry);
        }
        cell
    }

    pub(super) fn solid(def: &EntityDef) -> bool {
        def.kind == EntityKind::Resource
            && def.wildlife_behavior.is_none()
            && !crate::economy::is_trade_post(def)
            && def.footprint.blocks_movement
            && def.footprint.shape == EntityDefFootprintShape::Grid
            && def.footprint.tiles_x == Some(1)
            && def.footprint.tiles_y == Some(1)
    }
}

impl PlayerView {
    /// Retrieve a reported contact without treating the world's entity store
    /// as observable. Each roster in a planning snapshot follows entity ID.
    pub(crate) fn observed_actor(&self, id: u32) -> Option<&VisibleEntityView> {
        if self.deposits.is_none() {
            return self.visible_entities().find(|e| e.id == id);
        }
        [
            &self.own_entities,
            &self.visible_enemies,
            &self.allied_entities,
            &self.discovered_resources,
            &self.visible_objectives,
            &self.neutral_entities,
        ]
        .into_iter()
        .find_map(|list| {
            list.binary_search_by_key(&id, |e| e.id)
                .ok()
                .map(|i| &list[i])
        })
    }

    pub(crate) fn other_resources(&self) -> impl Iterator<Item = &VisibleEntityView> {
        self.survey_resources(false)
    }

    pub(crate) fn survey_resources(
        &self,
        include_cells: bool,
    ) -> impl Iterator<Item = &VisibleEntityView> {
        let indices = self
            .deposits
            .as_ref()
            .filter(|_| !include_cells)
            .map(|d| &d.others);
        (0..indices.map_or(self.discovered_resources.len(), Vec::len))
            .map(move |i| &self.discovered_resources[indices.map_or(i, |v| v[i])])
    }

    /// A mod may allow ordinary single-tile deposits as raid targets, so
    /// consult the actual target definitions before omitting those cells.
    pub(crate) fn can_be_surveyed_cell(&self, id: &str) -> bool {
        self.resolved_defs.get(id).is_some_and(Deposits::solid)
    }

    /// All reported actors except the single-tile, non-unit blockers already
    /// represented by surveyed_cells. Unindexed views keep the ordinary walk.
    pub(crate) fn survey_actors(&self) -> impl Iterator<Item = &VisibleEntityView> {
        self.own_entities
            .iter()
            .chain(&self.visible_enemies)
            .chain(&self.allied_entities)
            .chain(self.other_resources())
            .chain(&self.visible_objectives)
            .chain(&self.neutral_entities)
    }

    /// Repeated local door probes need just the union of surveyed cells.
    /// Paint lazily once per observation, not once per candidate foundation.
    pub(crate) fn surveyed_cells(&self) -> impl Fn(i32, i32) -> bool + '_ {
        let bits = self.deposits.as_ref().map(|deposits| {
            deposits.occupied.get_or_init(|| {
                let mut bits = vec![0; self.fog.len().div_ceil(64)];
                for &(_, x, y) in deposits.single.iter().flatten() {
                    if let Some(i) = self.index(x, y) {
                        bits[i / 64] |= 1 << (i % 64);
                    }
                }
                bits
            })
        });
        move |x, y| {
            bits.is_some_and(|bits| {
                self.index(x, y)
                    .is_some_and(|i| bits[i / 64] & (1 << (i % 64)) != 0)
            })
        }
    }

    /// When only the union of blocked cells is needed, paint known
    /// single-tile deposits directly and leave all other actors for callers.
    /// Never use this to assign owners or rank actors; that needs survey_rows.
    pub(crate) fn survey_ground(
        &self,
        include: impl Fn(u32, i32, i32) -> bool,
    ) -> (Vec<bool>, impl Iterator<Item = &VisibleEntityView>) {
        let mut land = vec![false; self.fog.len()];
        if let Some(index) = &self.deposits {
            for &(id, x, y) in index.single.iter().flatten() {
                if (0..self.map_width).contains(&x)
                    && (0..self.map_height).contains(&y)
                    && include(id, x, y)
                {
                    land[(y * self.map_width + x) as usize] = true;
                }
            }
        }
        (land, self.survey_actors())
    }

    // Same order as visible_entities, including buildings with open passages.
    pub(crate) fn survey_rows(&self) -> impl Iterator<Item = SurveyRow<'_>> {
        let deposits = self.deposits.as_ref();
        let resources = self
            .discovered_resources
            .iter()
            .enumerate()
            .map(move |(i, e)| match deposits.and_then(|d| d.single[i]) {
                Some((id, x, y)) => SurveyRow::Cell { id, x, y },
                None => SurveyRow::Actor(e),
            });
        self.own_entities
            .iter()
            .chain(&self.visible_enemies)
            .chain(&self.allied_entities)
            .map(SurveyRow::Actor)
            .chain(resources)
            .chain(
                self.visible_objectives
                    .iter()
                    .chain(&self.neutral_entities)
                    .map(SurveyRow::Actor),
            )
    }
}
