//! Compact cells for repeated walks over large known forests. Created only for
//! an immutable planning snapshot, after the usual visibility filter. No list
//! of unknown objects, and no reuse across seats, ticks, or restored games.
use super::{EntityDef, EntityDefFootprintShape, EntityKind, PlayerView, VisibleEntityView};

#[derive(Clone, Copy, Debug)]
pub(crate) enum SurveyRow<'a> {
    Cell { id: u32, x: i32, y: i32 },
    Actor(&'a VisibleEntityView),
}

pub(super) enum Resources {
    Known,
    Live,
    Planner,
}

#[derive(Clone, Debug, Default)]
pub(super) struct Deposits {
    single: Vec<Option<(u32, i32, i32)>>,
    others: Vec<usize>,
}

impl Deposits {
    // Keep moving animals, camps, unusual plots and every ambiguous row on
    // the full path. A single centred grid cell needs no definition lookup
    // when surveying roads, walking to a flag, or reserving a foundation.
    pub(super) fn record(&mut self, e: &VisibleEntityView, solid: bool) {
        let cell = solid
            && e.hp > 0
            && e.garrisoned_in_id.is_none()
            && !e.open_passage
            && e.footprint_tiles_x.unwrap_or(1) == 1
            && e.footprint_tiles_y.unwrap_or(1) == 1
            && e.x.rem_euclid(1000) == 500
            && e.y.rem_euclid(1000) == 500;
        if !cell {
            self.others.push(self.single.len());
        }
        self.single
            .push(cell.then_some((e.id, e.x.div_euclid(1000), e.y.div_euclid(1000))));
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
        let indices = self.deposits.as_ref().map(|d| &d.others);
        (0..indices.map_or(self.discovered_resources.len(), Vec::len))
            .map(move |i| &self.discovered_resources[indices.map_or(i, |v| v[i])])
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
        let actors = self
            .own_entities
            .iter()
            .chain(&self.visible_enemies)
            .chain(&self.allied_entities)
            .chain(self.other_resources())
            .chain(&self.visible_objectives)
            .chain(&self.neutral_entities);
        (land, actors)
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
