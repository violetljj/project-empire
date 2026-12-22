//! One batch-local, physical street plan. Troops and enemy threat radii are
//! transient; neither is a reason to move a foundation or tear down a home.
mod forecourts;

use crate::engine::SurveyRow;
use std::collections::VecDeque;

use empire_contracts::generated::EntityKind;

use super::{EntityDef, Footprint, PlayerView};
use crate::economy::{is_trade_origin, is_trade_post};
use crate::engine::plots;

pub(super) type Tile = (i32, i32);
const DIRS: [Tile; 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];

impl Footprint {
    pub(super) fn overlaps(self, other: Self) -> bool {
        self.intersects(other.x, other.y, other.width, other.height)
    }

    pub(super) fn padded(self, n: i32) -> Self {
        Self {
            x: self.x - n,
            y: self.y - n,
            width: self.width + 2 * n,
            height: self.height + 2 * n,
        }
    }

    pub(super) fn covers(self, (x, y): Tile) -> bool {
        self.intersects(x, y, 1, 1)
    }

    pub(super) fn tiles(self) -> impl Iterator<Item = Tile> {
        (self.y..self.y + self.height)
            .flat_map(move |y| (self.x..self.x + self.width).map(move |x| (x, y)))
    }

    pub(super) fn rim(self) -> impl Iterator<Item = Tile> {
        let (x, y) = (self.x, self.y);
        let (end_x, end_y) = (x + self.width, y + self.height);
        (x..end_x)
            .flat_map(move |i| [(i, y - 1), (i, end_y)])
            .chain((y..end_y).flat_map(move |j| [(x - 1, j), (end_x, j)]))
    }

    pub(super) fn wings(self) -> [Self; 2] {
        plots::wings((self.x, self.y), (self.width, self.height)).map(|(x, y, width, height)| {
            Self {
                x,
                y,
                width,
                height,
            }
        })
    }

    pub(super) fn arcade(self, def: &EntityDef) -> bool {
        plots::open(&def.footprint, (self.width, self.height))
    }

    // Each pair is just outside the two ends of one *continuous* file.
    pub(super) fn mouths(self) -> impl Iterator<Item = (Tile, Tile)> {
        (1..self.width.max(self.height) - 1).map(move |i| {
            let (x, y) = (self.x, self.y);
            if self.width > self.height {
                ((x + i, y - 1), (x + i, y + self.height))
            } else {
                ((x - 1, y + i), (x + self.width, y + i))
            }
        })
    }
}

pub(super) struct Roads {
    width: i32,
    height: i32,
    free: Vec<bool>,
    exits: Vec<bool>,
    markets: Vec<Footprint>,
    arcades: Vec<Footprint>,
}

impl Roads {
    pub(super) fn new(view: &PlayerView, town: Footprint) -> Self {
        let mut roads = Self {
            width: view.map_width,
            height: view.map_height,
            free: vec![false; view.fog.len()],
            exits: vec![false; view.fog.len()],
            markets: Vec::new(),
            arcades: Vec::new(),
        };
        let cx = town.x + town.width / 2;
        let cy = town.y + town.height / 2;
        let home = view.known_region_id_at(cx, cy);
        let regions = view.regions.as_deref().unwrap_or_default();
        // A blind bend at the edge of sight is a useful fallback while
        // charting the first way out, not a substitute for a known road.
        let exploring = regions.iter().all(|r| Some(r.id.as_str()) == home)
            && view
                .hegemony_progress
                .as_ref()
                .is_some_and(|progress| (regions.len() as i32) < progress.diplomacy.total_regions);
        // A known outpost is an exit even if its flag is already ours. The
        // opposing town may itself be sealed; do not require a path into it.
        for region in regions.iter().filter(|r| Some(r.id.as_str()) != home) {
            let at = &region.capture_tile;
            for dy in -5..=5 {
                for dx in -5..=5 {
                    let (x, y) = (at.x + dx, at.y + dy);
                    if dx * dx + dy * dy <= 25
                        && view.known_region_id_at(x, y) == Some(region.id.as_str())
                    {
                        roads.exits[(y * roads.width + x) as usize] = true;
                    }
                }
            }
        }
        for (i, &fog) in view.fog.iter().enumerate() {
            if fog == 0 {
                continue;
            }
            let (x, y) = (i as i32 % roads.width, i as i32 / roads.width);
            roads.free[i] = super::super::road::traversable(view, x, y);
            // Before a second marker is discovered, keep a way to the actual
            // chart frontier. Neither a map edge nor a pocket behind the town
            // is proof that a road leads out.
            if exploring
                && (x - cx).pow(2) + (y - cy).pow(2) >= 14_i32.pow(2)
                && DIRS.iter().any(|&(dx, dy)| {
                    roads
                        .index((x + dx, y + dy))
                        .is_some_and(|j| view.fog[j] == 0)
                })
            {
                roads.exits[i] = true;
            }
        }
        let mut resolve = crate::desktop_ai::observed_def(view);
        for row in view.survey_rows() {
            let e = match row {
                SurveyRow::Actor(e) => e,
                SurveyRow::Cell { x, y, .. } => {
                    roads.mark(
                        Footprint {
                            x,
                            y,
                            width: 1,
                            height: 1,
                        },
                        false,
                    );
                    continue;
                }
            };
            if e.hp <= 0 {
                continue;
            }
            if let Some(def) = resolve(&e.def_id)
                && def.kind != EntityKind::Unit
                && def.footprint.blocks_movement
            {
                let plot = Footprint::of(e, def);
                roads.occupy(plot, e.open_passage);
                if (is_trade_origin(def) && view.mutually_allied(e.owner_id))
                    || (is_trade_post(def) && (e.owner_id < 0 || view.mutually_allied(e.owner_id)))
                {
                    roads.markets.push(plot);
                }
            }
        }
        roads
    }

    fn index(&self, (x, y): Tile) -> Option<usize> {
        ((0..self.width).contains(&x) && (0..self.height).contains(&y))
            .then_some((y * self.width + x) as usize)
    }

    pub(super) fn mark(&mut self, plot: Footprint, open: bool) {
        for p in plot.tiles() {
            if let Some(i) = self.index(p) {
                self.free[i] = open;
            }
        }
    }

    pub(super) fn open(&self, tile: Tile) -> bool {
        self.index(tile).is_some_and(|i| self.free[i])
    }

    // A dead-end yard needn't be a through-road, but don't close its one
    // door on someone working there. Stop at eight reachable cells: this
    // scores small pockets only, not general connectivity or legal placement.
    pub(super) fn traps(&self, site: Footprint, workers: &[Tile]) -> bool {
        use crate::nav::frontage::{YARD_SPACE, yard_space};
        let near = site.padded(YARD_SPACE as i32 - 1);
        let room = |start: Tile, building: bool| {
            yard_space(start, |_, t| !(building && site.covers(t)) && self.open(t)) == YARD_SPACE
        };
        workers.iter().copied().any(|at| {
            near.covers(at)
                && !site.covers(at)
                && self.open(at)
                && !room(at, true)
                && room(at, false)
        })
    }

    // Walking and land rights differ: the floor between stalls may carry
    // traffic, but neither a later foundation nor this batch may claim it.
    fn occupy(&mut self, plot: Footprint, open_passage: bool) {
        if open_passage {
            self.arcades.push(plot);
            for stall in plot.wings() {
                self.mark(stall, false);
            }
        } else {
            self.mark(plot, false);
        }
    }

    pub(super) fn leased(&self, site: Footprint) -> bool {
        self.arcades.iter().any(|&plot| plot.overlaps(site))
    }

    pub(super) fn plan(&mut self, site: Footprint, def: &EntityDef) {
        self.occupy(site, site.arcade(def));
        if is_trade_origin(def) {
            self.markets.push(site);
        }
    }

    pub(super) fn path(
        &self,
        starts: impl IntoIterator<Item = Tile>,
        closing: Option<Footprint>,
    ) -> Option<Vec<Tile>> {
        let map = Footprint {
            x: 0,
            y: 0,
            width: self.width,
            height: self.height,
        };
        route(
            map,
            starts,
            |p| self.open(p) && closing.is_none_or(|b| !b.covers(p)),
            |p| self.index(p).is_some_and(|i| self.exits[i]),
        )
    }

    // Slide a two-by-two square through the first streets of the actual
    // exit route. A clearing behind the town or a pair of unrelated narrow
    // alleys is not a two-way road. A distant narrow ford need not be wide.
    pub(super) fn boulevard(
        &self,
        town: Footprint,
        exit: &[Tile],
        closing: Option<Footprint>,
    ) -> Option<Vec<Tile>> {
        let target = exit
            .iter()
            .rev()
            .find(|&&p| !town.padded(8).covers(p))
            .or(exit.first())?;
        self.column(town, town.padded(12), closing, |p| p.covers(*target))
    }

    /// A longer through street can accommodate passing traffic even when
    /// the shortest road to a known flag is a stair of single-file bends.
    /// Require the whole two-by-two square to leave the housing belt.
    pub(super) fn wide_exit(
        &self,
        town: Footprint,
        closing: Option<Footprint>,
    ) -> Option<Vec<Tile>> {
        let belt = town.padded(12);
        self.column(town, belt.padded(2), closing, |p| !belt.overlaps(p))
    }

    pub(super) fn column(
        &self,
        town: Footprint,
        bounds: Footprint,
        closing: Option<Footprint>,
        reaches: impl Fn(Footprint) -> bool,
    ) -> Option<Vec<Tile>> {
        let starts = Footprint {
            x: town.x - 1,
            y: town.y - 1,
            width: town.width + 1,
            height: town.height + 1,
        };
        route(
            bounds,
            starts.rim(),
            |(x, y)| {
                let square = Footprint {
                    x,
                    y,
                    width: 2,
                    height: 2,
                };
                closing.is_none_or(|p| !p.overlaps(square)) && square.tiles().all(|p| self.open(p))
            },
            |(x, y)| {
                reaches(Footprint {
                    x,
                    y,
                    width: 2,
                    height: 2,
                })
            },
        )
    }

    // A cart can go around a new house. It cannot drive through the hill to
    // find a second gate. Check whether the known approaches can still join
    // locally. No assumption about what is beyond the edge of exploration.
    pub(super) fn blocks_loading_area(&self, site: Footprint) -> bool {
        self.arcades.iter().any(|hall| {
            // A two-file entrance needs space to fan out upon exiting.
            // Keep only currently passable squares at the two ends.
            hall.mouths().any(|(a, b)| {
                [a, b].into_iter().any(|(x, y)| {
                    let square = Footprint {
                        x: x - 1,
                        y: y - 1,
                        width: 3,
                        height: 3,
                    };
                    square.overlaps(site) && self.open((x, y))
                })
            })
        })
    }

    pub(super) fn cuts_street(&self, site: Footprint) -> bool {
        // A through-hall can be the army's only street even when the
        // settlement has no market or trade post at all.
        (!self.markets.is_empty() || !self.arcades.is_empty())
            && (self.severs(site, |p| site.covers(p))
                || self
                    .arcades
                    .iter()
                    .any(|&hall| self.closes_bypass(hall, site)))
    }

    // A marching company needs the outside file when carts, workers or
    // reinforcements are coming the other way through the hall. Preserve
    // an existing two-tile bypass, including the turns at the two ends.
    // Already cramped streets are not a reason to postpone housing.
    fn closes_bypass(&self, hall: Footprint, site: Footprint) -> bool {
        if !hall.padded(4).overlaps(site) {
            return false;
        }
        let lanes = if hall.width > hall.height {
            [hall.x - 2, hall.x + hall.width].map(|x| Footprint {
                x,
                y: hall.y - 1,
                width: 2,
                height: hall.height + 2,
            })
        } else {
            [hall.y - 2, hall.y + hall.height].map(|y| Footprint {
                x: hall.x - 1,
                y,
                width: hall.width + 2,
                height: 2,
            })
        };
        lanes.into_iter().any(|lane| {
            if !lane.tiles().all(|p| self.open(p)) {
                return false;
            }
            // A second file can turn out before a crowded entrance. Only
            // preserve this square when it already exists, on the same side.
            let shoulder = if hall.width > hall.height {
                Footprint {
                    x: lane.x + if lane.x < hall.x { -2 } else { 2 },
                    ..lane
                }
            } else {
                Footprint {
                    y: lane.y + if lane.y < hall.y { -2 } else { 2 },
                    ..lane
                }
            };
            lane.overlaps(site) || shoulder.overlaps(site) && shoulder.tiles().all(|p| self.open(p))
        })
    }

    pub(super) fn severs(&self, site: Footprint, blocked: impl Fn(Tile) -> bool) -> bool {
        if self.arcades.iter().any(|&shop| {
            site.padded(1).overlaps(shop)
                && shop
                    .mouths()
                    .any(|(a, b)| self.open(a) && self.open(b) && (blocked(a) || blocked(b)))
        }) {
            return true;
        }
        if self.markets.iter().any(|shop| {
            site.padded(1).overlaps(*shop)
                && shop.rim().any(|p| blocked(p) && self.open(p))
                && shop.rim().all(|p| blocked(p) || !self.open(p))
        }) {
            return true;
        }
        if site.rim().all(|p| self.open(p))
            && [site.x - 1, site.x + site.width].into_iter().all(|x| {
                [site.y - 1, site.y + site.height]
                    .into_iter()
                    .all(|y| self.open((x, y)))
            })
        {
            return false;
        }
        // Ignore single dead-end nooks between buildings. A live approach
        // has at least another charted tile leading away from this site.
        let collar = site.padded(1);
        let mut mouths = site.rim().filter(|&(x, y)| {
            self.open((x, y))
                && DIRS.iter().any(|&(dx, dy)| {
                    let p = (x + dx, y + dy);
                    !collar.covers(p) && self.open(p)
                })
        });
        let Some(first) = mouths.next() else {
            return false;
        };
        let mut pending: Vec<_> = mouths.collect();
        if pending.is_empty() {
            return false;
        }
        // Three extra tiles on each side: even a 4x3 hall checks at most
        // 90 cells. A displaced shop cannot simply seal the next constriction.
        route(
            site.padded(3),
            [first],
            |p| !blocked(p) && self.open(p),
            |p| {
                if let Some(i) = pending.iter().position(|&goal| p == goal) {
                    pending.swap_remove(i);
                }
                pending.is_empty()
            },
        )
        .is_none()
    }
}

// All surveys are four-connected. The full chart is used for the last
// physical exit only; local checks allocate just their small rectangle.
pub(super) fn route(
    area: Footprint,
    starts: impl IntoIterator<Item = Tile>,
    open: impl Fn(Tile) -> bool,
    mut done: impl FnMut(Tile) -> bool,
) -> Option<Vec<Tile>> {
    let index = |(x, y): Tile| ((y - area.y) * area.width + x - area.x) as usize;
    let tile = |i: usize| {
        (
            area.x + i as i32 % area.width,
            area.y + i as i32 / area.width,
        )
    };
    let mut via = vec![usize::MAX; (area.width * area.height) as usize];
    let mut queue = VecDeque::new();
    for p in starts {
        if area.covers(p) && open(p) {
            let i = index(p);
            via[i] = i;
            queue.push_back(i);
        }
    }
    while let Some(i) = queue.pop_front() {
        let (x, y) = tile(i);
        if done((x, y)) {
            let mut path = vec![(x, y)];
            let mut j = i;
            while via[j] != j {
                j = via[j];
                path.push(tile(j));
            }
            return Some(path);
        }
        for (dx, dy) in DIRS {
            let next = (x + dx, y + dy);
            if !area.covers(next) {
                continue;
            }
            let j = index(next);
            if via[j] == usize::MAX && open(next) {
                via[j] = i;
                queue.push_back(j);
            }
        }
    }
    None
}
