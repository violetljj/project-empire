//! The host publishes less often than we render. Visit all live rows on each
//! publication, then only the ones that still need work until the next one.
use std::collections::BTreeMap;
use std::sync::{Arc, Weak};

use bevy::prelude::Vec3;
use empire_contracts::generated::RegimentState;
use empire_host::runner::WorldView;

use super::{Actors, sorted_lookup};

impl Actors {
    pub(super) fn refresh_roster(&mut self, current: &WorldView, stable: bool) -> Vec<u32> {
        // Forests often contain long runs of one model. The last radius wins.
        for run in current
            .entities
            .chunk_by(|a, b| a.model_index == b.model_index)
        {
            let e = &run[run.len() - 1];
            self.radius.insert(e.model_index, e.radius_milli);
        }
        let mut visible = sorted_lookup(current.entities.iter(), |e| e.id);
        let gone = if stable {
            // No hidden id could have left. An id which never finished loading
            // has no root to despawn or fell, just as in the full scan below.
            self.live_roster
                .iter()
                .copied()
                .filter(|&id| visible(id).is_none() && self.by_id.contains_key(&id))
                .collect()
        } else {
            let mut hidden = sorted_lookup(current.remembered.iter(), |r| r.id);
            self.by_id
                .keys()
                .copied()
                .filter(|&id| visible(id).is_none() && hidden(id).is_none())
                .collect()
        };
        self.live_roster.clear();
        self.live_roster
            .extend(current.entities.iter().map(|e| e.id));
        gone
    }

    // A save can start with thousands of remembered rows and no roots.
    // Recheck only the missing ones while the host shares this exact slice:
    // one slow or unavailable model must not keep the entire forest awake.
    pub(super) fn refresh_pending_memory(&mut self, current: &WorldView, stable: bool) {
        if stable {
            self.pending_memory
                .retain(|&i| !self.by_id.contains_key(&current.remembered[i].id));
        } else {
            let mut existing = sorted_lookup(self.by_id.keys().copied(), |id| *id);
            self.pending_memory.clear();
            self.pending_memory.extend(
                current
                    .remembered
                    .iter()
                    .enumerate()
                    .filter_map(|(i, r)| existing(r.id).is_none().then_some(i)),
            );
            self.last_memory = Some(Arc::clone(&current.remembered));
        }
    }
}

#[derive(Default)]
pub(super) struct Epoch {
    // Weak keeps identity unique without pinning old views in the host's pool.
    view: Weak<WorldView>,
    previous: Weak<WorldView>,
    pub regiments: BTreeMap<i32, RegimentState>,
    active: Vec<usize>,
    full: bool,
    kept: usize,
    paths: Vec<Path>,
    moving: usize,
}

struct Path {
    id: u32,
    from: Option<Vec3>,
    to: Vec3,
}

impl Epoch {
    pub fn begin(&mut self, previous: &Arc<WorldView>, current: &Arc<WorldView>) -> bool {
        self.full = self.view.as_ptr() != Arc::as_ptr(current)
            || self.previous.as_ptr() != Arc::as_ptr(previous);
        self.kept = 0;
        self.moving = 0;
        if self.full {
            self.view = Arc::downgrade(current);
            self.previous = Arc::downgrade(previous);
            self.active.clear();
            self.paths.clear();
            self.regiments = current
                .player_view
                .as_deref()
                .map(|view| view.regiments.iter().map(|r| (r.id, r.state)).collect())
                .unwrap_or_default();
        }
        self.full
    }

    pub fn count(&self, current: &WorldView) -> usize {
        if self.full {
            current.entities.len()
        } else {
            self.active.len()
        }
    }

    pub fn index(&self, row: usize) -> usize {
        if self.full { row } else { self.active[row] }
    }

    // Keep rows in host order for the previous-pose merge. On repeated frames
    // compact in place: the write cursor never overtakes the input row.
    pub fn revisit(&mut self, row: usize) {
        if self.full {
            self.active.push(row);
        } else if self.kept != row {
            debug_assert!(self.kept < row);
            self.active[self.kept] = self.active[row];
        }
        self.kept += 1;
    }

    /// Cache ground/deck samples, never the interpolated result. The active
    /// movers form a sorted subsequence; a newly loaded model can join it at
    /// any point, so discard the suffix on the first mismatched id.
    pub fn position(
        &mut self,
        id: u32,
        alpha: f32,
        sample: impl FnOnce() -> (Option<Vec3>, Vec3),
    ) -> Vec3 {
        if self.paths.get(self.moving).is_none_or(|path| path.id != id) {
            self.paths.truncate(self.moving);
            let (from, to) = sample();
            self.paths.push(Path { id, from, to });
        }
        let path = &self.paths[self.moving];
        self.moving += 1;
        path.from.map_or(path.to, |from| from.lerp(path.to, alpha))
    }

    pub fn finish(&mut self) {
        self.active.truncate(self.kept);
        self.paths.truncate(self.moving);
    }
}

#[test]
fn only_settled_scenery_sleeps_and_a_new_view_always_wakes_it() {
    use empire_host::runner::EntityView;

    let view = Arc::new(WorldView {
        entities: (1..=6)
            .map(|id| EntityView {
                id,
                ..Default::default()
            })
            .collect(),
        ..Default::default()
    });
    let mut epoch = Epoch::default();
    let mut visit = |view: &Arc<WorldView>, revisit: &[u32]| {
        let fresh = epoch.begin(view, view);
        let mut visited = Vec::new();
        for row in 0..epoch.count(view) {
            let id = view.entities[epoch.index(row)].id;
            visited.push(id);
            if revisit.contains(&id) {
                epoch.revisit(row);
            }
        }
        epoch.finish();
        (fresh, visited)
    };

    // Two units and one still loading; the latter settles next frame.
    assert_eq!(visit(&view, &[2, 4, 6]), (true, vec![1, 2, 3, 4, 5, 6]));
    assert_eq!(visit(&view, &[2, 6]), (false, vec![2, 4, 6]));
    assert_eq!(visit(&view, &[]), (false, vec![2, 6]));
    assert_eq!(visit(&view, &[]), (false, vec![]));

    // A load or seat change can replace the view at the very same tick.
    let replacement = Arc::new((*view).clone());
    assert_eq!(Arc::strong_count(&view), 1);
    assert_eq!(visit(&replacement, &[]), (true, vec![1, 2, 3, 4, 5, 6]));
    assert!(Arc::try_unwrap(replacement).is_ok());
}

#[test]
fn interpolation_keeps_running_and_a_late_spawn_cannot_borrow_another_path() {
    let view = Arc::new(WorldView::default());
    let mut epoch = Epoch::default();
    epoch.begin(&view, &view);
    let track = || (Some(Vec3::ZERO), Vec3::X);
    assert_eq!(epoch.position(2, 0.25, track), Vec3::X * 0.25);
    assert_eq!(epoch.position(6, 0.25, || (None, Vec3::Z)), Vec3::Z);
    epoch.finish();

    epoch.begin(&view, &view);
    assert_eq!(
        epoch.position(2, 0.75, || panic!("re-sampled")),
        Vec3::X * 0.75
    );
    assert_eq!(epoch.position(4, 0.75, || (None, Vec3::Y)), Vec3::Y);
    assert_eq!(epoch.position(6, 0.75, || (None, Vec3::Z)), Vec3::Z);
    epoch.finish();

    let previous = Arc::new(WorldView::default());
    assert!(epoch.begin(&previous, &view));
    assert_eq!(epoch.position(2, 0.75, || (None, Vec3::ONE)), Vec3::ONE);
}

#[test]
fn pending_models_retry_only_while_still_remembered() {
    use super::{Built, Instance};
    use bevy::prelude::Entity;
    use empire_host::runner::{ActorLook, RememberedView};

    let memory = |id| RememberedView {
        id,
        def_id: "house".into(),
        model_index: 0,
        owner_id: 1,
        x: 0.,
        z: 0.,
        facing_deg: 0.,
        build_permille: None,
        look: ActorLook::Plain,
    };
    let mut view = WorldView {
        remembered: vec![memory(2), memory(4), memory(6)].into(),
        ..Default::default()
    };
    let mut actors = Actors::default();
    let spawn = || Instance {
        root: Entity::PLACEHOLDER,
        built: Built::new((0, 1)),
        colours: None,
        settled_hp: None,
    };
    actors.by_id.insert(4, spawn());
    actors.refresh_pending_memory(&view, false);
    assert_eq!(actors.pending_memory, [0, 2]);
    actors.by_id.insert(2, spawn());
    actors.refresh_pending_memory(&view, true);
    assert_eq!(actors.pending_memory, [2]);
    view.remembered = vec![memory(4), memory(8)].into();
    assert_eq!(actors.refresh_roster(&view, false), [2]);
    actors.refresh_pending_memory(&view, false);
    assert_eq!(actors.pending_memory, [1]);
}
