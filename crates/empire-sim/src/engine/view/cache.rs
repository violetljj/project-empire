//! A seat may reuse an unchanged run of *reported* forest cells. No world
//! entities, coordinates of unseen actors, or previous intelligence are
//! available to the planner through this scratch.
use super::{Deposits, PlayerView, RegimentView, VisibleEntityView, World};
use crate::engine::entity::ProjectionPages;
use std::{
    fmt,
    sync::{Arc, Weak},
    vec::IntoIter,
};

/// Coarse invalidation only. Each bit covers an 8x8 sector, folding every
/// 128 tiles on larger maps. A collision can only cause extra work. We need
/// the sectors of *all* neutral slots, including those skipped in unknown fog:
/// newly exploring one could insert a row anywhere in this run.
#[derive(Default, Clone, Copy)]
pub(super) struct Sectors([u64; 4]);

impl Sectors {
    pub(super) fn mark(&mut self, x: i32, y: i32) {
        let bit = ((y as usize & 120) << 1) | ((x as usize & 120) >> 3);
        self.0[bit >> 6] |= 1 << (bit & 63);
    }

    fn overlaps(self, other: Self) -> bool {
        self.0.into_iter().zip(other.0).any(|(a, b)| a & b != 0)
    }

    fn changes(previous: &mut [u8], current: &[u8], width: i32) -> Self {
        debug_assert_eq!(previous.len(), current.len());
        let mut result = Self::default();
        let mut update = |offset: usize, old: &mut [u8], now: &[u8]| {
            for (i, (&a, &b)) in old.iter().zip(now).enumerate() {
                if (a == 0) != (b == 0) {
                    let tile = (offset + i) as i32;
                    result.mark(tile % width, tile / width);
                }
            }
            old.copy_from_slice(now);
        };
        // Most of the map is unchanged between beats. Compare a word at
        // a time, inspecting individual sight levels only on moved edges.
        let (old, old_tail) = previous.as_chunks_mut::<8>();
        let (now, now_tail) = current.as_chunks::<8>();
        for (i, (a, b)) in old.iter_mut().zip(now).enumerate() {
            if *a != *b {
                update(i * 8, a, b);
            }
        }
        update(now.len() * 8, old_tail, now_tail);
        result
    }
}

#[derive(Clone, Copy, Default)]
struct Run {
    revision: Option<u32>,
    start: usize,
    end: usize,
    sectors: Sectors,
}

// The common case needs no copying. If a growing page would overwrite
// the next page's rows, move the unconsumed suffix once. Verified runs
// can then be appended in ID order without cloning their strings or
// revisiting scattered world entities. Both iterators share the same cursor.
struct Suffix {
    at: usize,
    rows: IntoIter<VisibleEntityView>,
    cells: IntoIter<Option<(u32, i32, i32)>>,
}

/// These actors always take the full visibility and projection path. Only
/// vector and string allocations survive; no previous sightings are reused.
#[derive(Default)]
pub(super) struct Actors {
    pub(super) own: Vec<VisibleEntityView>,
    pub(super) enemies: Vec<VisibleEntityView>,
    pub(super) allies: Vec<VisibleEntityView>,
    pub(super) objectives: Vec<VisibleEntityView>,
    pub(super) neutrals: Vec<VisibleEntityView>,
    pub(super) regiments: Vec<RegimentView>,
}

impl Suffix {
    fn append(&mut self, run: Run, view: &mut PlayerView) {
        let skip = run.start - self.at;
        let n = run.end - run.start;
        view.discovered_resources
            .extend(self.rows.by_ref().skip(skip).take(n));
        view.deposits
            .as_mut()
            .expect("planner survey")
            .single
            .extend(self.cells.by_ref().skip(skip).take(n));
        self.at = run.end;
    }
}

#[derive(Default)]
pub(crate) struct PlannerCache {
    lineage: Weak<()>,
    definitions: Weak<crate::engine::Catalogue>,
    owner: i32,
    width: i32,
    explored: Vec<u8>,
    exploration: Option<(Arc<()>, usize)>,
    changed: Sectors,
    runs: Vec<Run>,
    last_saved: usize,
    suffix: Option<Suffix>,
    rows: Vec<VisibleEntityView>,
    actors: Actors,
    pub(super) members: Vec<u64>,
    cells: Deposits,
    returned: bool,
    #[cfg(test)]
    pub(super) hits: usize,
    #[cfg(test)]
    pub(super) moved: usize,
}

impl Clone for PlannerCache {
    fn clone(&self) -> Self {
        Self::default()
    }
}

impl fmt::Debug for PlannerCache {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("PlannerCache").finish_non_exhaustive()
    }
}

impl PlannerCache {
    pub(super) fn take_actors(&mut self) -> Actors {
        std::mem::take(&mut self.actors)
    }

    pub(super) fn begin(
        &mut self,
        world: &World,
        owner: i32,
        fog: &[u8],
        sacred_countdown: bool,
    ) -> (Vec<VisibleEntityView>, Deposits) {
        let lineage = Arc::downgrade(&world.entities.projection.lineage);
        let definitions = Arc::downgrade(&world.players[&owner].resolved_defs);
        let log = world.fog.exploration_log(owner);
        self.suffix = None;
        // A neutral, ordinary deposit projects identically in explored and
        // visible fog. With the same log, only new exploration can affect
        // these pages. Live contacts still consult the full current grid.
        if !std::mem::take(&mut self.returned)
            || self.owner != owner
            || !self.lineage.ptr_eq(&lineage)
            || !self.definitions.ptr_eq(&definitions)
            || self.width != world.map.width
            || sacred_countdown
            || self.explored.len() != fog.len()
        {
            self.changed = Sectors::default();
            self.runs.clear();
            self.explored.clear();
            self.explored.extend_from_slice(fog);
            self.lineage = lineage;
            self.definitions = definitions;
            self.owner = owner;
            self.width = world.map.width;
        } else if let Some((token, tiles)) = log
            && let Some((saved, at)) = &self.exploration
            && Arc::ptr_eq(saved, token)
            && let Some(added) = tiles.get(*at..)
        {
            self.changed = Sectors::default();
            for &tile in added {
                self.explored[tile] = fog[tile];
                let tile = tile as i32;
                self.changed.mark(tile % self.width, tile / self.width);
            }
        } else {
            // A replacement grid may even have the same count and different
            // cells. Compare all exploration bits before reusing any page.
            self.changed = Sectors::changes(&mut self.explored, fog, self.width);
        }
        self.exploration = log.map(|(token, tiles)| (Arc::clone(token), tiles.len()));
        self.last_saved = self
            .runs
            .iter()
            .rev()
            .find(|r| r.revision.is_some() && r.end > r.start)
            .map_or(0, |r| r.end);
        #[cfg(test)]
        {
            self.hits = 0;
            self.moved = 0;
        }
        self.cells.reset();
        (
            std::mem::take(&mut self.rows),
            std::mem::take(&mut self.cells),
        )
    }

    // Called only for a fresh resource row, before writing over old storage.
    pub(super) fn preserve(&mut self, page: usize, at: usize, view: &mut PlayerView) {
        if at < self.last_saved
            && self.suffix.is_none()
            && self.runs.get(page).is_some_and(|r| at == r.end)
        {
            self.suffix = Some(Suffix {
                at,
                rows: view.discovered_resources.split_off(at).into_iter(),
                cells: view
                    .deposits
                    .as_mut()
                    .expect("planner survey")
                    .single
                    .split_off(at)
                    .into_iter(),
            });
        }
    }

    pub(super) fn replay(
        &mut self,
        page: usize,
        revision: u32,
        at: usize,
        next_member: Option<u32>,
        view: &mut PlayerView,
    ) -> Option<usize> {
        let run = *self.runs.get(page)?;
        if run.revision != Some(revision) || run.sectors.overlaps(self.changed) {
            return None;
        }
        // Membership lives outside EntityStore, so a newly assigned regiment
        // in this ID range must force a fresh observation.
        if run.end != run.start
            && next_member.is_some_and(|id| id as usize <= (page + 1) * ProjectionPages::WIDTH)
        {
            return None;
        }
        let end = at + (run.end - run.start);
        if end > at {
            if let Some(suffix) = &mut self.suffix {
                debug_assert_eq!(at, view.discovered_resources.len());
                suffix.append(run, view);
            } else if at < run.start {
                // A previous page shrank. Move left in ascending order so
                // overlapping ranges never clobber a row still to be read.
                for (dest, src) in (at..end).zip(run.start..run.end) {
                    view.discovered_resources.swap(dest, src);
                }
                view.deposits
                    .as_mut()
                    .expect("planner survey")
                    .single
                    .copy_within(run.start..run.end, at);
            } else {
                debug_assert_eq!(at, run.start);
            }
        }
        self.runs[page].start = at;
        self.runs[page].end = end;
        #[cfg(test)]
        {
            // Distinguish the original zero-copy path from relocated rows.
            if at == run.start && self.suffix.is_none() {
                self.hits += 1;
            } else if end > at {
                self.moved += 1;
            }
        }
        Some(end)
    }

    pub(super) fn record(
        &mut self,
        page: usize,
        revision: u32,
        start: usize,
        end: usize,
        pure: bool,
        sectors: Sectors,
    ) {
        if page >= self.runs.len() {
            self.runs.resize(page + 1, Run::default());
        }
        self.runs[page] = Run {
            revision: (pure && revision != u32::MAX).then_some(revision),
            start,
            end,
            sectors,
        };
    }

    /// The coordinator returns its immutable planning projection after use.
    pub(crate) fn recycle(&mut self, view: PlayerView) {
        self.suffix = None;
        self.actors = Actors {
            own: view.own_entities,
            enemies: view.visible_enemies,
            allies: view.allied_entities,
            objectives: view.visible_objectives,
            neutrals: view.neutral_entities,
            regiments: view.regiments,
        };
        self.rows = view.discovered_resources;
        self.cells = view
            .deposits
            .expect("planning views carry the survey index");
        self.returned = true;
    }

    #[cfg(test)]
    pub(super) fn cold(rows: Vec<VisibleEntityView>) -> Self {
        Self {
            rows,
            ..Self::default()
        }
    }
}

#[test]
fn incremental_discovery_matches_full_grid_comparison_after_alliance_clone_and_restore() {
    use crate::rules::{FogOfWar, SightSeat, SightSource};
    use empire_contracts::generated::RevealMode;

    let mut engine = crate::engine::audit::desktop(&["aegis_kingdom", "crescent_sultanate"]);
    let w = engine.world_mut();
    let mut seats = [0, 1].map(|id| SightSeat {
        id,
        team: id,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    let at = |owner_id, tile_x| SightSource {
        id: owner_id as u32 + 1,
        owner_id,
        tile_x,
        tile_y: 4,
        radius: 0,
    };
    w.fog = FogOfWar::new(w.map.width, w.map.height, RevealMode::Normal);
    w.fog.update(&seats, &[]);
    let mut previous = w.fog.grid(0).to_vec();
    let mut cache = PlannerCache::default();
    let mut compare = |w: &World| {
        let grid = w.fog.grid(0);
        let expected = Sectors::changes(&mut previous, grid, w.map.width);
        let view = w
            .planner_view_cached(0, &w.power_ratings(), &mut cache)
            .unwrap();
        assert_eq!(cache.changed.0, expected.0);
        assert!(
            cache
                .explored
                .iter()
                .zip(grid)
                .all(|(&old, &now)| (old == 0) == (now == 0))
        );
        cache.recycle(view);
    };
    compare(w);
    let original = Arc::clone(w.fog.exploration_log(0).unwrap().0);
    let mut fork = w.fog.clone();
    let restored: FogOfWar = serde_json::from_slice(&serde_json::to_vec(&w.fog).unwrap()).unwrap();
    assert!(!Arc::ptr_eq(&original, fork.exploration_log(0).unwrap().0));
    assert!(!Arc::ptr_eq(
        &original,
        restored.exploration_log(0).unwrap().0
    ));

    w.fog.update(&seats, &[at(0, 3), at(1, 18)]);
    compare(w);
    w.fog.update(&seats, &[]);
    compare(w);
    seats[0].mutual_allies.push(1);
    w.fog.update(&seats, &[]);
    compare(w);
    assert!(Arc::ptr_eq(&original, w.fog.exploration_log(0).unwrap().0));
    fork.update(&seats, &[at(0, 9), at(1, 12)]);
    assert_eq!(fork.explored_tiles(0).len(), w.fog.explored_tiles(0).len());
    w.fog = fork;
    compare(w);
    w.fog = restored;
    compare(w);
}

#[test]
fn word_comparison_marks_only_changes_of_exploration_even_across_rows() {
    for width in [1, 7, 8, 9, 17, 127, 133] {
        let len = (width * 13) as usize;
        let mut previous: Vec<_> = (0..len).map(|i| (i % 3) as u8).collect();
        for shift in 0..9 {
            let mut current = previous.clone();
            for i in (shift..len).step_by(13) {
                current[i] = (current[i] + 1) % 3;
            }
            let mut direct = Sectors::default();
            for i in 0..len {
                if (previous[i] == 0) != (current[i] == 0) {
                    direct.mark(i as i32 % width, i as i32 / width);
                }
            }
            assert_eq!(Sectors::changes(&mut previous, &current, width).0, direct.0);
            assert_eq!(previous, current);
            assert_eq!(Sectors::changes(&mut previous, &current, width).0, [0; 4]);
        }
    }
}
