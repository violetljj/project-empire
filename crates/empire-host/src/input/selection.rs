use std::collections::BTreeSet;

use empire_contracts::generated::EntityKind;
use glam::Vec3;

use crate::view::ViewSample;

use super::{
    frame::{Actor, Frame},
    picking::{ScreenProjection, ScreenRect, overlap, positions, projected_bounds},
};

const DOUBLE_CLICK_SECONDS: f64 = 0.340;
const DOUBLE_GROUP_SECONDS: f64 = 0.350;

#[derive(Clone, Copy, Default)]
pub struct Modifiers {
    pub ctrl: bool,
    pub shift: bool,
    pub alt: bool,
    pub meta: bool,
}

/// Current local selection, shared by selection rings and the HUD.
#[derive(Default)]
pub struct Selection {
    pub ids: BTreeSet<u32>,
    pub subgroup_model: Option<u32>,
    groups: [BTreeSet<u32>; 9],
    last_click: Option<(u32, f64)>,
    last_recall: Option<(usize, f64)>,
}

impl Selection {
    pub fn clear(&mut self) {
        self.subgroup_model = None;
        self.ids.clear();
    }

    /// A roster row is anchored to one currently selected actor. Never let a
    /// delayed WebView click import units or split a regiment by model.
    pub fn narrow_to(&mut self, anchor: u32, frame: &Frame<'_>) -> bool {
        if !frame.can_submit() || !self.ids.contains(&anchor) {
            return false;
        }
        let own_unit = |id| {
            frame.by_id(id).filter(|actor| {
                actor.view.owner_id == frame.local_id()
                    && actor.kind() == EntityKind::Unit
                    && actor.live()
            })
        };
        let Some(row) = own_unit(anchor) else { return false };
        let group = row.view.regiment_id;
        if group.is_none() && row.def_id.is_empty() {
            return false;
        }
        let before = self.ids.len();
        self.ids.retain(|&id| {
            own_unit(id).is_some_and(|actor| {
                actor.view.regiment_id == group && (group.is_some() || actor.def_id == row.def_id)
            })
        });
        if self.ids.len() == before && self.subgroup_model.is_none() {
            return false;
        }
        self.subgroup_model = None;
        self.last_click = None;
        self.last_recall = None;
        true
    }

    pub fn retain_live(&mut self, frame: &Frame<'_>) {
        self.ids
            .retain(|id| frame.by_id(*id).is_some_and(Actor::live));
        self.expand_regiments(frame);
        if self.subgroup_model.is_some_and(|model| {
            !self
                .ids
                .iter()
                .filter_map(|id| frame.by_id(*id))
                .any(|e| e.view.model_index == model)
        }) {
            self.subgroup_model = None;
        }
    }

    /// Selecting any one soldier selects every living, visible member of its regiment.
    fn expand_regiments(&mut self, frame: &Frame<'_>) {
        if self.ids.is_empty() {
            return;
        }
        let Some(seat) = frame
            .view
            .player_view
            .as_deref()
            .filter(|p| p.tick == frame.view.tick)
        else {
            return;
        };
        for group in &seat.regiments {
            let members = group
                .members
                .iter()
                .filter_map(|&id| u32::try_from(id).ok());
            if members.clone().any(|id| self.ids.contains(&id)) {
                self.ids
                    .extend(members.filter(|&id| frame.by_id(id).is_some_and(Actor::live)));
            }
        }
    }

    pub fn click(
        &mut self,
        hit: Option<u32>,
        frame: &Frame<'_>,
        sample: &ViewSample,
        projection: &ScreenProjection,
        modifiers: Modifiers,
        time: f64,
    ) {
        self.subgroup_model = None;
        if !modifiers.shift {
            self.ids.clear();
        }
        let Some(actor) = hit
            .and_then(|id| frame.by_id(id))
            .filter(|actor| actor.live())
        else {
            self.last_click = None;
            return;
        };
        let id = actor.view.id;
        let same = self
            .last_click
            .is_some_and(|(last, at)| last == id && time - at < DOUBLE_CLICK_SECONDS);
        self.last_click = Some((id, time));
        if actor.view.owner_id == frame.local_id()
            && matches!(actor.kind(), EntityKind::Unit | EntityKind::Building)
            && (modifiers.ctrl || same)
        {
            self.ids
                .extend(positions(sample).filter_map(|(entity, point)| {
                    if entity.owner_id != frame.local_id() {
                        return None;
                    }
                    let candidate = frame.entity(entity);
                    (candidate.def_id == actor.def_id
                        && candidate.live()
                        && projection.project(point).is_some_and(|p| {
                            p.cmpge(projection.viewport.min).all()
                                && p.cmplt(projection.viewport.max).all()
                        }))
                    .then_some(entity.id)
                }));
        } else if modifiers.shift && self.ids.remove(&id) {
            if let Some(group) = actor.view.regiment_id {
                self.ids.retain(|&id| {
                    frame
                        .by_id(id)
                        .is_some_and(|actor| actor.view.regiment_id != Some(group))
                });
            }
        } else {
            self.ids.insert(id);
        }
        self.expand_regiments(frame);
    }

    pub fn marquee(
        &mut self,
        frame: &Frame<'_>,
        sample: &ViewSample,
        projection: &ScreenProjection,
        rect: ScreenRect,
        modifiers: Modifiers,
    ) {
        let mut boxed = Vec::new();
        for (entity, point) in positions(sample) {
            if entity.owner_id != frame.local_id()
                || projection.project(point).is_none_or(|p| !rect.contains(p))
            {
                continue;
            }
            let actor = frame.entity(entity);
            if actor.kind() == EntityKind::Unit && actor.live() {
                boxed.push(actor);
            }
        }
        if boxed.is_empty() && !modifiers.alt {
            boxed.extend(positions(sample).filter_map(|(entity, point)| {
                if entity.owner_id != frame.local_id() {
                    return None;
                }
                let actor = frame.entity(entity);
                let shape = actor.shape();
                (shape.gate
                    && actor.live()
                    && projected_bounds(projection, point, shape, entity.radius_milli)
                        .is_some_and(|bounds| overlap(rect, bounds)))
                .then_some(actor)
            }));
        }
        if modifiers.ctrl && modifiers.alt {
            boxed.retain(|actor| actor.tags("military"));
        } else if modifiers.alt && boxed.iter().any(|actor| actor.tags("villager")) {
            boxed.retain(|actor| actor.tags("villager"));
        } else if !modifiers.alt
            // Ctrl-drag explicitly takes the whole group (e.g. an escort
            // and its builders). Shift still adds to the current selection.
            && !modifiers.ctrl
            && frame.context.prefer_military
            && boxed.iter().any(|actor| actor.tags("military"))
        {
            boxed.retain(|actor| actor.tags("military"));
        }
        if boxed.is_empty() && modifiers.alt {
            return;
        }
        self.last_click = None;
        self.subgroup_model = None;
        if !modifiers.shift {
            self.ids.clear();
        }
        self.ids
            .extend(boxed.into_iter().map(|actor| actor.view.id));
        self.expand_regiments(frame);
    }

    pub fn group(
        &mut self,
        index: usize,
        modifiers: Modifiers,
        time: f64,
        frame: &Frame<'_>,
    ) -> bool {
        let Some(group) = self.groups.get_mut(index) else {
            return false;
        };
        if modifiers.ctrl {
            group.clone_from(&self.ids);
        } else if modifiers.shift {
            group.extend(self.ids.iter().copied());
        } else {
            group.retain(|id| frame.by_id(*id).is_some_and(Actor::live));
            if !group.is_empty() {
                self.ids.clone_from(group);
                self.expand_regiments(frame);
                self.subgroup_model = None;
                let center = self
                    .last_recall
                    .is_some_and(|(last, at)| last == index && time - at < DOUBLE_GROUP_SECONDS);
                self.last_recall = Some((index, time));
                return center;
            }
        }
        false
    }

    pub fn cycle_subgroup(&mut self, frame: &Frame<'_>) {
        let models: BTreeSet<_> = self
            .actors(frame)
            .map(|actor| actor.view.model_index)
            .collect();
        self.subgroup_model = if models.len() < 2 {
            None
        } else {
            match self.subgroup_model {
                Some(active) => models.into_iter().find(|model| *model > active),
                None => models.into_iter().next(),
            }
        };
    }

    pub fn select_all(&mut self, frame: &Frame<'_>, matches: impl Fn(Actor<'_>) -> bool) {
        let ids = frame
            .actors()
            .filter(|actor| own_unit(*actor, frame.local_id()) && matches(*actor))
            .map(|actor| actor.view.id)
            .collect::<BTreeSet<_>>();
        if !ids.is_empty() {
            self.ids = ids;
            self.expand_regiments(frame);
            self.subgroup_model = None;
        }
    }

    pub fn select_next_idle(
        &mut self,
        frame: &Frame<'_>,
        matches: impl Fn(Actor<'_>) -> bool,
    ) -> bool {
        let mut seen_groups = BTreeSet::new();
        let mut candidates = frame
            .actors()
            .filter(|actor| own_unit(*actor, frame.local_id()) && actor.idle() && matches(*actor))
            .filter(|actor| {
                actor
                    .view
                    .regiment_id
                    .is_none_or(|id| seen_groups.insert(id))
            });
        let Some(first) = candidates.next() else {
            return false;
        };
        let current = self
            .ids
            .first()
            .copied()
            .filter(|&id| {
                self.ids.len() == 1
                    || frame
                        .by_id(id)
                        .is_some_and(|a| a.view.regiment_id.is_some())
            })
            .unwrap_or(0);
        let chosen = if first.view.id > current {
            first
        } else {
            candidates
                .find(|actor| actor.view.id > current)
                .unwrap_or(first)
        };
        self.clear();
        self.ids.insert(chosen.view.id);
        self.expand_regiments(frame);
        true
    }

    pub fn center(&self, sample: &ViewSample) -> Option<Vec3> {
        let (sum, count) = positions(sample)
            .filter(|(entity, _)| self.ids.contains(&entity.id))
            .fold((Vec3::ZERO, 0_u32), |(sum, count), (_, point)| {
                (sum + point, count + 1)
            });
        (count > 0).then(|| sum / count as f32)
    }

    pub fn actors<'a>(&'a self, frame: &'a Frame<'a>) -> impl Iterator<Item = Actor<'a>> + 'a {
        let local = frame.local_id();
        self.ids
            .iter()
            .filter_map(|id| frame.by_id(*id))
            .filter(move |actor| actor.view.owner_id == local && actor.live())
    }
}

fn own_unit(actor: Actor<'_>, local: i32) -> bool {
    actor.view.owner_id == local && actor.live() && actor.kind() == EntityKind::Unit
}
