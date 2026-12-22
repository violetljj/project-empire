//! A save can replace the entire map without launching a new client. The
//! existing HUD stays up; only cover a genuinely different battlefield until
//! it has presented. Never resume the simulation as a side effect of loading.
use std::{
    sync::Arc,
    time::{Duration, Instant},
};

use super::{Candidate, OpeningFrame};
use bevy::{
    camera::{CameraOutputMode, NormalizedRenderTarget},
    prelude::*,
    render::camera::ExtractedCamera,
};
use empire_client_core::{BattlefieldMap, HostRuntime, ReloadCurtain};
use empire_contracts::map::MapDocument;

#[derive(Resource)]
pub(super) struct Reload {
    pub(super) signal: OpeningFrame,
    started: Instant,
}

impl Reload {
    fn new() -> Self {
        Self {
            signal: OpeningFrame::default(),
            started: Instant::now(),
        }
    }
}

// A quick-load can reconstruct a fresh Arc for an identical map. Comparing
// the immutable document only on replacement avoids both per-frame scans and
// false transitions on F8, while distinguishing two seeds with the same id.
fn changed<T: PartialEq>(last: &mut Option<Arc<T>>, next: &Arc<T>) -> bool {
    last.replace(Arc::clone(next))
        .is_some_and(|old| old != *next)
}

pub(super) fn handoff(
    mut commands: Commands,
    map: Option<Res<BattlefieldMap>>,
    opening: Option<Res<OpeningFrame>>,
    reload: Option<Res<Reload>>,
    mut last: Local<Option<Arc<MapDocument>>>,
) {
    if let Some(map) = map.filter(|m| m.is_changed())
        && changed(&mut last, &map.document)
        && opening.is_none()
    {
        info!("Waiting for replacement battlefield to present");
        commands.insert_resource(Reload::new());
        commands.insert_resource(ReloadCurtain);
        return;
    }
    let Some(reload) = reload else { return };
    let elapsed = reload.started.elapsed();
    if reload.signal.presented() {
        info!("Replacement battlefield presented after {elapsed:?}");
    } else if elapsed < Duration::from_secs(45) {
        return;
    } else {
        warn!("Replacement battlefield presentation timed out; releasing cover");
    }
    commands.remove_resource::<Reload>();
    commands.remove_resource::<ReloadCurtain>();
}

// The HUD paints asynchronously. Protect the first presentation while its
// curtain is travelling, including the edge where a loaded host has just
// overtaken the old map resource in PreUpdate.
#[derive(Default)]
pub(super) struct Cover {
    generation: Option<u64>,
    signal: Option<OpeningFrame>,
    pending: bool,
}

impl Cover {
    pub(super) fn hold(
        &mut self,
        host: Option<&HostRuntime>,
        map: Option<&BattlefieldMap>,
        reload: Option<&Reload>,
    ) -> bool {
        let generation = host.map(|h| h.load_generation());
        let edge = self.generation.is_some() && self.generation != generation;
        self.generation = generation;
        let mismatch = edge
            && host.zip(map).is_some_and(|(host, map)| {
                host.sample_view()
                    .current
                    .native_map
                    .as_ref()
                    .is_some_and(|native| *native != map.document)
            });
        self.pending = self.raised(reload) || mismatch;
        self.pending
    }

    fn raised(&mut self, reload: Option<&Reload>) -> bool {
        let Some(reload) = reload else {
            self.signal = None;
            return false;
        };
        if self
            .signal
            .as_ref()
            .is_some_and(|old| Arc::ptr_eq(&old.0, &reload.signal.0))
        {
            return false;
        }
        self.signal = Some(reload.signal.clone());
        true
    }
}

pub(super) fn retain_last_present(
    candidate: Res<Candidate>,
    mut cameras: Query<&mut ExtractedCamera>,
) {
    if !candidate.cover.pending {
        return;
    }
    for mut camera in &mut cameras {
        if matches!(camera.target, Some(NormalizedRenderTarget::Window(_))) {
            // Skip swap-chain acquisition, not simulation or camera extraction.
            // Bevy replaces this render-world copy on the very next frame.
            camera.output_mode = CameraOutputMode::Skip;
            debug!("Retaining the previous presentation at a map change");
        }
    }
}

#[test]
fn a_cover_edge_holds_once_and_cannot_latch_or_swallow_another_load() {
    let mut cover = Cover::default();
    let old = Reload::new();
    let next = Reload::new();
    assert!(!cover.hold(None, None, None));
    assert!(cover.hold(None, None, Some(&old)));
    assert!(!cover.hold(None, None, Some(&old)));
    assert!(cover.hold(None, None, Some(&next)));
    assert!(!cover.hold(None, None, Some(&next)));
    assert!(!cover.hold(None, None, None));
}

#[test]
fn same_map_restore_and_opening_never_raise_a_second_curtain() {
    let mut last = None;
    let map = Arc::new(("town", 7));
    assert!(!changed(&mut last, &map));
    assert!(!changed(&mut last, &Arc::new(*map)));
    assert!(changed(&mut last, &Arc::new(("town", 9))));
    assert!(changed(&mut last, &Arc::new(("border", 9))));
}

#[test]
fn a_late_receipt_for_a_previous_load_cannot_release_its_replacement() {
    let old = Reload::new();
    let active = Reload::new();
    old.signal
        .0
        .store(true, std::sync::atomic::Ordering::Release);
    assert!(!active.signal.presented());
}
