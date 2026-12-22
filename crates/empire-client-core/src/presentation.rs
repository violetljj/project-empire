use std::collections::BTreeSet;

use crate::HostRuntime;
use bevy::prelude::*;
pub use empire_host::input::BuildPreview;

/// The latest battlefield input for render and HUD systems that run after this set in `Update`.
#[derive(SystemSet, Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct InputPresentationReady;

/// A local HUD sound by audio-manifest event name; never a simulation command.
#[derive(Message)]
pub struct HudAudioCue(pub String);

/// A fixed location requested by a HUD button. Panning the minimap
/// cancels it. It is neither an order acknowledgement nor an ally ping.
#[derive(Resource, Default)]
pub struct MapLocator(pub Option<Vec2>);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OrderEchoKind {
    Move,
    Gather,
    Attack,
    Build,
    Rally,
    Patrol,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct OrderEcho {
    pub seq: u32,
    pub kind: OrderEchoKind,
    /// Horizontal world position (x, z) in map tiles.
    pub point: Vec2,
    pub target: Option<u32>,
}

/// A read-only projection of selection and pointer state. Input systems own the source state.
#[derive(Default, Resource)]
pub struct InputPresentation {
    selected_ids: Vec<u32>,
    hovered_id: Option<u32>,
    placement_def_id: Option<String>,
    placement_sites: Vec<BuildPreview>,
    order_echoes: Vec<OrderEcho>,
    latest_recipients: Vec<u32>,
    formation_line: Option<(Vec2, Vec2)>,
}

impl InputPresentation {
    /// Discard both visible orders and local echoes still waiting to be
    /// published. An entity ID can refer to a different unit after a load.
    pub fn reset_for_load(&mut self, host: &HostRuntime) {
        let _ = host.take_order_echoes();
        *self = Self::default();
    }

    /// Entity IDs in ascending order.
    pub fn selected_ids(&self) -> &[u32] {
        &self.selected_ids
    }

    pub fn hovered_id(&self) -> Option<u32> {
        self.hovered_id
    }

    /// The armed building or landmark, even when the pointer is outside the battlefield.
    pub fn placement_def_id(&self) -> Option<&str> {
        self.placement_def_id.as_deref()
    }

    /// Preview footprints in placement order. A site is legal when its `issue` is `None`.
    pub fn placement_sites(&self) -> &[BuildPreview] {
        &self.placement_sites
    }

    /// The formation line being dragged: (start, end) on the ground, (x, z) in map tiles.
    pub fn formation_line(&self) -> Option<(Vec2, Vec2)> {
        self.formation_line
    }

    /// The latest local submissions, sorted by increasing sequence number.
    pub fn order_echoes(&self) -> &[OrderEcho] {
        &self.order_echoes
    }

    /// Units addressed by the newest local order echo, if it supports a spoken reply.
    pub fn latest_order_recipients(&self) -> &[u32] {
        &self.latest_recipients
    }

    /// Publishes the dragged formation line, only when it changed.
    pub fn set_formation_line(mut presentation: Mut<'_, Self>, line: Option<(Vec2, Vec2)>) {
        if presentation.formation_line != line {
            presentation.formation_line = line;
        }
    }

    /// Publishes only changed fields so consumers can rely on Bevy change detection.
    pub fn update(
        mut presentation: Mut<'_, Self>,
        selected_ids: &BTreeSet<u32>,
        hovered_id: Option<u32>,
        def_id: Option<&str>,
        sites: &[BuildPreview],
        host: Option<&HostRuntime>,
    ) {
        if let Some(host) = host {
            for echo in host.take_order_echoes() {
                let state = &mut *presentation;
                echo.publish(&mut state.order_echoes, &mut state.latest_recipients);
            }
        }
        if !presentation.selected_ids.iter().eq(selected_ids) {
            presentation.selected_ids.clear();
            presentation
                .selected_ids
                .extend(selected_ids.iter().copied());
        }
        if presentation.hovered_id != hovered_id {
            presentation.hovered_id = hovered_id;
        }

        if presentation.placement_def_id.as_deref() != def_id {
            presentation.placement_def_id = def_id.map(str::to_owned);
        }
        if presentation.placement_sites.len() != sites.len()
            || presentation
                .placement_sites
                .iter()
                .zip(sites)
                .any(|(published, current)| {
                    published.site != current.site || published.issue != current.issue
                })
        {
            presentation.placement_sites.clear();
            presentation.placement_sites.extend_from_slice(sites);
        }
    }
}
