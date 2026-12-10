use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::RevealMode;

mod snapshot;
#[cfg(test)]
mod tests;

pub use snapshot::FogSnapshot;

pub const UNEXPLORED: u8 = 0;
pub const EXPLORED: u8 = 1;
pub const VISIBLE: u8 = 2;

pub struct SightSeat {
    pub id: i32,
    pub team: i32,
    pub defeated: bool,
    pub mutual_allies: Vec<i32>,
}

#[derive(Clone, Copy, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
pub struct SightSource {
    pub id: u32,
    pub owner_id: i32,
    pub tile_x: i32,
    pub tile_y: i32,
    pub radius: i32,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct SeatGrid {
    receives_from: BTreeSet<i32>,
    cells: FogSnapshot,
    coverage: Vec<u32>,
    explored: Vec<usize>,
}

impl SeatGrid {
    fn new(area: usize, mode: RevealMode) -> Self {
        let initial = match mode {
            RevealMode::Normal => UNEXPLORED,
            RevealMode::Explored => EXPLORED,
            RevealMode::Visible => VISIBLE,
        };
        Self {
            receives_from: BTreeSet::new(),
            cells: vec![initial; area].into(),
            coverage: vec![0; area],
            explored: if initial == UNEXPLORED {
                Vec::new()
            } else {
                (0..area).collect()
            },
        }
    }

    fn cover(&mut self, start: usize, end: usize, add: bool) {
        let cells = self.cells.cells_mut();
        for (offset, (cell, count)) in cells[start..=end]
            .iter_mut()
            .zip(&mut self.coverage[start..=end])
            .enumerate()
        {
            if add {
                let previously_visible = *count != 0;
                *count += 1;
                if !previously_visible {
                    if *cell == UNEXPLORED {
                        self.explored.push(start + offset);
                    }
                    *cell = VISIBLE;
                }
            } else {
                *count -= 1;
                if *count == 0 {
                    *cell = EXPLORED;
                }
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Stamp {
    source: SightSource,
    add: bool,
}

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct Bounds {
    width: i32,
    height: i32,
}

impl Bounds {
    fn spans(self, source: SightSource, widths: &[i32], mut visit: impl FnMut(usize, usize)) {
        for y in (source.tile_y - source.radius).max(0)
            ..=(source.tile_y + source.radius).min(self.height - 1)
        {
            let dx = widths[(y - source.tile_y).unsigned_abs() as usize];
            let left = (source.tile_x - dx).max(0);
            let right = (source.tile_x + dx).min(self.width - 1);
            if left <= right {
                let row = y * self.width;
                visit((row + left) as usize, (row + right) as usize);
            }
        }
    }
}

fn disc_widths(radius: i32) -> Vec<i32> {
    let square = i64::from(radius).pow(2);
    let mut x = radius;
    (0..=radius)
        .map(|y| {
            while i64::from(x).pow(2) + i64::from(y).pow(2) > square {
                x -= 1;
            }
            x
        })
        .collect()
}

/// Tracks live sight and exploration independently for each seat. Allied exploration only uses
/// each ally's direct observations, so chaining alliances cannot relay someone else's discoveries.
#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub struct FogOfWar {
    bounds: Bounds,
    mode: RevealMode,
    empty: FogSnapshot,
    players: BTreeMap<i32, SeatGrid>,
    teams: BTreeMap<i32, i32>,
    personal: BTreeMap<i32, Vec<bool>>,
    sources: BTreeMap<u32, (SightSource, u32)>,
    #[serde(skip)]
    widths: BTreeMap<i32, Vec<i32>>,
    revision: u32,
    #[serde(skip)]
    stamps: Vec<Stamp>,
}

impl FogOfWar {
    pub fn new(width: i32, height: i32, mode: RevealMode) -> Self {
        Self {
            bounds: Bounds { width, height },
            mode,
            empty: vec![UNEXPLORED; width as usize * height as usize].into(),
            players: BTreeMap::new(),
            teams: BTreeMap::new(),
            personal: BTreeMap::new(),
            sources: BTreeMap::new(),
            widths: BTreeMap::new(),
            revision: 0,
            stamps: Vec::new(),
        }
    }

    pub(crate) fn saved_grid_valid(&self, width: i32, height: i32) -> bool {
        let area = (width * height) as usize;
        self.bounds.width == width
            && self.bounds.height == height
            && self.empty.as_slice().len() == area
            && self.players.values().all(|seat| {
                seat.cells.as_slice().len() == area
                    && seat.coverage.len() == area
                    && seat.explored.iter().all(|&tile| tile < area)
            })
            && self.personal.values().all(|cells| cells.len() == area)
    }

    pub fn grid(&self, player_id: i32) -> &[u8] {
        self.seat_grid(player_id).as_slice()
    }

    pub(crate) fn snapshot(&self, player_id: i32) -> FogSnapshot {
        self.seat_grid(player_id).clone()
    }

    fn seat_grid(&self, player_id: i32) -> &FogSnapshot {
        self.players
            .get(&player_id)
            .map_or(&self.empty, |seat| &seat.cells)
    }

    pub fn team_grid(&self, team: i32) -> &[u8] {
        self.teams
            .get(&team)
            .map_or(self.empty.as_slice(), |&id| self.grid(id))
    }

    pub fn explored_tiles(&self, player_id: i32) -> &[usize] {
        self.players
            .get(&player_id)
            .map_or(&[], |seat| &seat.explored)
    }

    pub fn is_visible(&self, player_id: i32, x: i32, y: i32) -> bool {
        (0..self.bounds.width).contains(&x)
            && (0..self.bounds.height).contains(&y)
            && self.grid(player_id)[(y * self.bounds.width + x) as usize] == VISIBLE
    }

    pub fn update(&mut self, seats: &[SightSeat], sources: &[SightSource]) {
        self.refresh_sharing(seats);
        if self.mode == RevealMode::Visible {
            return;
        }
        self.revision = self.revision.wrapping_add(1);
        let revision = self.revision;
        for &source in sources {
            if source.radius < 0 || !self.players.contains_key(&source.owner_id) {
                continue;
            }
            if let Some((old, seen)) = self.sources.get_mut(&source.id) {
                *seen = revision;
                if *old == source {
                    continue;
                }
                self.stamps.push(Stamp {
                    source: *old,
                    add: false,
                });
                *old = source;
            } else {
                self.sources.insert(source.id, (source, revision));
            }
            self.stamps.push(Stamp { source, add: true });
        }
        self.sources.retain(|_, (source, seen)| {
            if *seen == revision {
                return true;
            }
            self.stamps.push(Stamp {
                source: *source,
                add: false,
            });
            false
        });

        for stamp in &self.stamps {
            let source = stamp.source;
            let widths = self
                .widths
                .entry(source.radius)
                .or_insert_with(|| disc_widths(source.radius));
            if stamp.add {
                let personal = self
                    .personal
                    .get_mut(&source.owner_id)
                    .expect("sight owner belongs to a seat");
                self.bounds.spans(source, widths, |start, end| {
                    personal[start..=end].fill(true)
                });
            }
        }
        let bounds = self.bounds;
        let stamps = &self.stamps;
        let widths = &self.widths;
        let apply = |seat: &mut SeatGrid| {
            for stamp in stamps {
                let source = stamp.source;
                if seat.receives_from.contains(&source.owner_id) {
                    bounds.spans(source, &widths[&source.radius], |start, end| {
                        seat.cover(start, end, stamp.add)
                    });
                }
            }
        };
        #[cfg(not(target_arch = "wasm32"))]
        if self.players.len() >= 4 && stamps.len() >= 256 && !crate::batch::is_single_threaded() {
            let mut seats: Vec<_> = self.players.values_mut().collect();
            let group_size = seats.len().div_ceil(4);
            std::thread::scope(|scope| {
                for group in seats.chunks_mut(group_size) {
                    scope.spawn(move || group.iter_mut().for_each(|seat| apply(seat)));
                }
            });
            self.stamps.clear();
            return;
        }
        self.players.values_mut().for_each(apply);
        self.stamps.clear();
    }

    fn refresh_sharing(&mut self, seats: &[SightSeat]) {
        let area = self.empty.len();
        let seats: BTreeMap<_, _> = seats.iter().map(|seat| (seat.id, seat)).collect();
        self.teams.clear();
        for (&id, seat) in &seats {
            self.players
                .entry(id)
                .or_insert_with(|| SeatGrid::new(area, self.mode));
            self.personal.entry(id).or_insert_with(|| vec![false; area]);
            let first = self.teams.entry(seat.team).or_insert(id);
            if seats[first].defeated && !seat.defeated {
                *first = id;
            }
        }
        if self.mode == RevealMode::Visible {
            return;
        }
        let mut changed = false;
        for (&id, seat) in &seats {
            let state = self
                .players
                .get_mut(&id)
                .expect("all seats have a visibility grid");
            let mut sharing = BTreeSet::new();
            if !seat.defeated {
                sharing.insert(id);
                sharing.extend(
                    seat.mutual_allies
                        .iter()
                        .copied()
                        .filter(|ally| seats.get(ally).is_some_and(|seat| !seat.defeated)),
                );
            }
            if sharing == state.receives_from {
                continue;
            }
            changed = true;
            for owner in sharing
                .difference(&state.receives_from)
                .filter(|&&owner| owner != id)
            {
                for (i, &seen) in self.personal[owner].iter().enumerate() {
                    if seen && state.cells[i] == UNEXPLORED {
                        state.cells.cells_mut()[i] = EXPLORED;
                        state.explored.push(i);
                    }
                }
            }
            state.receives_from = sharing;
        }
        if changed {
            self.sources.clear();
            for state in self.players.values_mut() {
                state.coverage.fill(0);
                for cell in state.cells.cells_mut() {
                    if *cell == VISIBLE {
                        *cell = EXPLORED;
                    }
                }
            }
        }
    }
}
