//! Local input acknowledgements use wall time, so they also work while the match is paused.
use std::{
    collections::BTreeMap,
    time::{Duration, Instant},
};

use empire_client_core::{InputPresentation, OrderEcho, OrderEchoKind};
use empire_contracts::generated::{EntityDef, EntityKind};
use empire_host::runner::WorldView;

use crate::events::definition;

#[derive(Default)]
pub(super) struct Feedback {
    selected: Vec<u32>,
    last_echo: Option<u32>,
    next_selection: Option<Instant>,
    next_order: Option<Instant>,
}

impl Feedback {
    /// A replacement host can inherit the presentation's old selection and echo ring.
    pub(super) fn reset(&mut self, presentation: &InputPresentation) {
        presentation.selected_ids().clone_into(&mut self.selected);
        self.last_echo = presentation.order_echoes().last().map(|echo| echo.seq);
        self.next_selection = None;
        self.next_order = None;
    }

    pub(super) fn sample(
        &mut self,
        presentation: &InputPresentation,
        world: &WorldView,
        now: Instant,
    ) -> [Option<&'static str>; 2] {
        [
            self.selection(presentation.selected_ids(), world, now),
            self.order(presentation.order_echoes().last(), now),
        ]
    }

    fn selection(
        &mut self,
        selected: &[u32],
        world: &WorldView,
        now: Instant,
    ) -> Option<&'static str> {
        if self.selected == selected {
            return None;
        }
        selected.clone_into(&mut self.selected);
        if selected.is_empty() || self.next_selection.is_some_and(|next| now < next) {
            return None;
        }

        // Resolve only changed selections, using the same visible-ID lookup as combat audio.
        let mut counts = BTreeMap::new();
        for cue in selected
            .iter()
            .filter_map(|&id| family(definition(world, id)?))
        {
            *counts.entry(cue).or_insert(0usize) += 1;
        }
        // Cue names break ties consistently, independent of click/box-selection order.
        let (winner, _) = counts.into_iter().max_by_key(|&(_, count)| count)?;
        self.next_selection = Some(now + Duration::from_millis(250));
        Some(winner)
    }

    fn order(&mut self, latest: Option<&OrderEcho>, now: Instant) -> Option<&'static str> {
        let latest = latest?;
        // Consume even throttled echoes; an old command must not sound on a later quiet frame.
        if self.last_echo.replace(latest.seq) == Some(latest.seq)
            || self.next_order.is_some_and(|next| now < next)
        {
            return None;
        }
        self.next_order = Some(now + Duration::from_millis(150));
        Some(match latest.kind {
            OrderEchoKind::Attack => "order.attack",
            OrderEchoKind::Move
            | OrderEchoKind::Gather
            | OrderEchoKind::Build
            | OrderEchoKind::Rally
            | OrderEchoKind::Patrol => "order.move",
        })
    }
}

fn family(def: &EntityDef) -> Option<&'static str> {
    let has = |tag: &str| def.tags.iter().any(|t| t == tag);
    match def.kind {
        EntityKind::Building => Some("select.building"),
        EntityKind::Unit if has("ship") => Some("select.ship"),
        EntityKind::Unit if has("siege") => Some("select.siege"),
        EntityKind::Unit if has("villager") => Some("select.villager"),
        EntityKind::Unit if has("cavalry") || has("camel") || has("mounted") => {
            Some("select.mounted")
        }
        EntityKind::Unit => Some("select.foot"),
        EntityKind::Gaia | EntityKind::Resource => None,
    }
}

#[cfg(test)]
mod tests;
