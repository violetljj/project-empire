//! Grow along a walkable street. Site preferences reserve no land: an
//! existing order still falls back to the nearest usable lot.
mod charter;

use super::{EntityDef, EntityKind, Plot, SimCommand, Sites, VisibleEntityView, scan, tile};
use crate::desktop_ai::economy::view::tagged;
use empire_contracts::generated::CityNeed;
use std::{cmp::Reverse, collections::VecDeque};

type Cell = (i32, i32);
const DIRECTIONS: [Cell; 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];

fn lot(e: &VisibleEntityView, def: &EntityDef) -> Plot {
    let width = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
    let height = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
    Plot {
        x: (e.x - 500 * width).div_euclid(1000),
        y: (e.y - 500 * height).div_euclid(1000),
        width,
        height,
    }
}

fn rim(p: Plot) -> impl Iterator<Item = Cell> {
    let (x, y) = (p.x, p.y);
    (x..x + p.width)
        .flat_map(move |i| [(i, y - 1), (i, y + p.height)])
        .chain((y..y + p.height).flat_map(move |j| [(x - 1, j), (x + p.width, j)]))
}

struct Walk {
    width: i32,
    cells: Vec<u8>,
}

impl Walk {
    // Only a bounded walk on a construction beat. A visible clearing across
    // the river is not proof that workers can get to the proposed borough.
    fn from(sites: &Sites, start: Plot, limit: u8) -> Self {
        let mut map = Self {
            width: sites.view.map_width,
            cells: vec![u8::MAX; sites.view.fog.len()],
        };
        let mut queue = VecDeque::new();
        let mut visit = |(x, y): Cell, d, queue: &mut VecDeque<_>| {
            if x < 0 || y < 0 || x >= sites.view.map_width || y >= sites.view.map_height {
                return;
            }
            let at = &mut map.cells[(y * map.width + x) as usize];
            if *at == u8::MAX && sites.open_street(x, y) && sites.secure(x, y) {
                *at = d;
                queue.push_back((x, y, d));
            }
        };
        for p in rim(start) {
            visit(p, 0, &mut queue);
        }
        while let Some((x, y, d)) = queue.pop_front() {
            if d < limit {
                for (dx, dy) in DIRECTIONS {
                    visit((x + dx, y + dy), d + 1, &mut queue);
                }
            }
        }
        map
    }

    fn at(&self, (x, y): Cell) -> u8 {
        if x < 0 || x >= self.width || y < 0 {
            return u8::MAX;
        }
        self.cells
            .get((y * self.width + x) as usize)
            .copied()
            .unwrap_or(u8::MAX)
    }

    fn door(&self, p: Plot) -> u8 {
        rim(p).map(|c| self.at(c)).min().unwrap_or(u8::MAX)
    }
}

impl Sites<'_> {
    fn secure(&self, x: i32, y: i32) -> bool {
        let Some(id) = self.view.known_region_id_at(x, y) else {
            return false;
        };
        let ours = Some(self.view.player_id);
        self.view.regions.iter().flatten().any(|r| {
            r.id == id
                && r.owner_player_id == ours
                && r.controller_player_id == ours
                && r.capture.as_ref().is_none_or(|c| !c.contested)
        })
    }

    // Both gates must meet the same street face. A short walk to an
    // isolated back yard does not make the opposite side a delivery dock.
    fn frontage(p: Plot, core: &Walk, local: &Walk) -> u8 {
        let pair = |a, b| {
            let steps = |cell| {
                if core.at(cell) == u8::MAX {
                    u8::MAX
                } else {
                    local.at(cell)
                }
            };
            steps(a).max(steps(b))
        };
        let across = [p.y - 1, p.y + p.height]
            .into_iter()
            .flat_map(|y| (p.x..p.x + p.width - 1).map(move |x| pair((x, y), (x + 1, y))));
        let along = [p.x - 1, p.x + p.width]
            .into_iter()
            .flat_map(|x| (p.y..p.y + p.height - 1).map(move |y| pair((x, y), (x, y + 1))));
        across.chain(along).min().unwrap_or(u8::MAX)
    }

    // A loading wall can earn the existing delivery premium. Leave the
    // other workplaces, the market's approach and live traffic alone.
    fn loading_wall(&self, p: Plot, hub: Plot) -> bool {
        if !rim(p).any(|(x, y)| {
            (hub.x..hub.x + hub.width).contains(&x) && (hub.y..hub.y + hub.height).contains(&y)
        }) {
            return false;
        }
        let g = self.geometry();
        g.traffic.penalty(p.x, p.y, p.width, p.height) == 0
            && g.workplace_access
                .iter()
                .all(|&b| (b.x, b.y) == (hub.x, hub.y) || (!b.touches(p) && !b.touches(hub)))
    }

    // Between the first house and a mature district, one more ring of
    // greensward is worth more than a third door onto a blind alley. The
    // whole frontage must still be accessible from the seat of the town.
    fn courtyard(&self, p: Plot) -> u8 {
        let blocked =
            |x, y| super::board_index(self.view, x, y).is_none_or(|i| self.geometry().occupied[i]);
        if rim(p).any(|(x, y)| blocked(x, y)) {
            return 2;
        }
        let garden = Plot {
            x: p.x - 1,
            y: p.y - 1,
            width: p.width + 2,
            height: p.height + 2,
        };
        u8::from(rim(garden).any(|(x, y)| blocked(x, y)))
    }

    pub(in crate::desktop_ai::economy) fn outer_estate(
        &self,
        center: &VisibleEntityView,
        site: &VisibleEntityView,
        def: &EntityDef,
        radius: i32,
    ) -> Option<SimCommand> {
        if self.view.regions.is_none()
            || !self.city.available.contains(&def.id)
            || (self.view.age as u8) < def.age as u8
            || !self.affords(def)
        {
            return None;
        }
        let core = Walk::from(
            self,
            lot(center, self.view.resolved_defs.get(&center.def_id)?),
            16,
        );
        let candidate = scan(self.view, def, tile(site), Some(site));
        let mut best = None;
        for y in -radius..=radius {
            for x in -radius..=radius {
                let p = candidate(x, y);
                if !p.within(site, radius)
                    || p.within(center, 6)
                    || !self.fits(def, p)
                    || self.access_penalty(def, p) > 0
                    || !p.footprint().all(|(x, y)| self.secure(x, y))
                {
                    continue;
                }
                let d = Self::frontage(p, &core, &core);
                if d > 12 {
                    continue;
                }
                let key = (p.within(center, 8), self.courtyard(p), d);
                if best.is_none_or(|(k, _)| key < k) {
                    best = Some((key, p));
                }
            }
        }
        best.map(|(_, p)| self.order(def, p))
    }

    pub(in crate::desktop_ai::economy) fn quarter(
        &self,
        center: &VisibleEntityView,
        def: &EntityDef,
        min: i32,
        max: i32,
    ) -> Option<SimCommand> {
        let local = || {
            // Search a little past the central square for a workshop
            // before filling a narrow residential lane by default.
            let reach = if self.view.regions.is_some()
                && !tagged(def, "house")
                && self.city.workplaces.contains_key(&def.id)
                && self
                    .city
                    .rules
                    .as_ref()
                    .and_then(|r| r.ward.as_ref())
                    .is_none()
            {
                max.max(14)
            } else {
                max
            };
            self.build(def, tile(center), min, reach)
        };
        if self.view.regions.is_none()
            || !self.city.available.contains(&def.id)
            || (self.view.age as u8) < def.age as u8
            || !self.affords(def)
            || tagged(def, "military")
        {
            return local();
        }
        let Some(town) = self.view.resolved_defs.get(&center.def_id) else {
            return local();
        };
        let buildings = || {
            self.view.own_entities.iter().filter_map(|e| {
                let d = self.view.resolved_defs.get(&e.def_id)?;
                (e.hp > 0 && e.is_complete && d.kind == EntityKind::Building).then_some((e, d))
            })
        };
        let stores: Vec<_> = buildings()
            .filter(|(e, d)| e.id != center.id && (tagged(d, "market") || tagged(d, "town_center")))
            .collect();
        if !tagged(town, "town_center")
            || self
                .city
                .rules
                .as_ref()
                .and_then(|r| r.ward.as_ref())
                .is_some()
        {
            return local();
        }
        let core = Walk::from(self, lot(center, town), 24);
        let plan = if tagged(def, "market") {
            self.crossroads(center, def, &core, &stores)
        } else {
            self.neighborhood(center, def, &core, &stores).or_else(|| {
                if !tagged(def, "house") {
                    return None;
                }
                self.find_matching(def, tile(center), 5..=10, true, |p| {
                    !p.within(center, 6)
                        && p.within(center, 10)
                        && self.courtyard(p) < 2
                        && p.footprint().all(|(x, y)| self.secure(x, y))
                        && Self::frontage(p, &core, &core) <= 11
                })
            })
        };
        plan.map(|p| self.order(def, p)).or_else(local)
    }

    // Each market has two jobs: serve an actual uncovered household
    // and act as the next delivery point. Prefer the outer end of the street.
    fn crossroads(
        &self,
        center: &VisibleEntityView,
        def: &EntityDef,
        core: &Walk,
        stores: &[(&VisibleEntityView, &EntityDef)],
    ) -> Option<Plot> {
        let missing: Vec<_> = self
            .view
            .own_entities
            .iter()
            .filter(|e| {
                e.hp > 0
                    && self
                        .city
                        .places
                        .get(&e.id)
                        .and_then(|p| p.unmet_needs.as_ref())
                        .is_some_and(|needs| needs.contains(&CityNeed::Market))
            })
            .collect();
        if missing.is_empty() {
            return None;
        }
        let candidate = scan(self.view, def, tile(center), Some(center));
        let mut best = None;
        for dy in -17..=17 {
            for dx in -17..=17 {
                let p = candidate(dx, dy);
                if p.within(center, if stores.is_empty() { 6 } else { 8 })
                    || !p.within(center, 16)
                    || !self.fits(def, p)
                    || self.access_penalty(def, p) != 0
                    || !p.footprint().all(|(x, y)| self.secure(x, y))
                    || Self::frontage(p, core, core) == u8::MAX
                {
                    continue;
                }
                let served = missing.iter().filter(|e| p.within(e, 9)).count();
                if served == 0 {
                    continue;
                }
                let steps = core.door(p);
                let rank = (
                    Reverse(served),
                    stores.iter().any(|(hub, _)| p.within(hub, 11)),
                    self.courtyard(p) == 2,
                    p.within(center, if stores.is_empty() { 7 } else { 11 }),
                    steps,
                );
                if best.is_none_or(|(key, _)| rank < key) {
                    best = Some((rank, p));
                }
            }
        }
        best.map(|(_, p)| p)
    }

    fn neighborhood(
        &self,
        center: &VisibleEntityView,
        def: &EntityDef,
        core: &Walk,
        stores: &[(&VisibleEntityView, &EntityDef)],
    ) -> Option<Plot> {
        let home = tagged(def, "house");
        let mut best = None;
        for &(hub, d) in stores {
            let anchor = lot(hub, d);
            let trunk = core.door(anchor);
            if trunk == u8::MAX || anchor.within(center, 6) {
                continue;
            }
            // A different street may reach a hub, but don't consume any
            // of the existing shortest links to the central square.
            let growing = self.missing_neighbors(center, hub, home);
            let local = Walk::from(self, anchor, 9);
            let candidate = scan(self.view, def, tile(hub), Some(hub));
            for dy in -6..=6 {
                for dx in -6..=6 {
                    let p = candidate(dx, dy);
                    if p.within(center, 7)
                        || !p.within(hub, 6)
                        || !self.fits(def, p)
                        || !p.footprint().all(|(x, y)| {
                            self.secure(x, y)
                                && core.at((x, y)).saturating_add(local.at((x, y))) > trunk
                        })
                    {
                        continue;
                    }
                    if home
                        && !p.within(center, 11)
                        && !self.view.own_entities.iter().any(|e| {
                            e.hp > 0
                                && e.is_complete
                                && p.within(e, 11)
                                && self.view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                                    tagged(d, "town_center")
                                        || tagged(d, "outpost")
                                        || tagged(d, "tower")
                                })
                        })
                    {
                        continue;
                    }
                    let steps = Self::frontage(p, core, &local);
                    let budget = if home { 8 } else { 4 };
                    if steps > budget {
                        continue;
                    }
                    let dock = !home && self.loading_wall(p, anchor);
                    if !dock && self.access_penalty(def, p) != 0 {
                        continue;
                    }
                    let tight = rim(p).filter(|&c| local.at(c) == u8::MAX).count();
                    let rank = (
                        home && self.courtyard(p) == 2,
                        !growing,
                        growing && p.within(center, 16),
                        !home && p.within(center, 12),
                        !dock,
                        tight > 2,
                        home && p.within(center, 9),
                        if home { self.courtyard(p) } else { 0 },
                        steps,
                        tight,
                        trunk,
                    );
                    if best.is_none_or(|(key, _)| rank < key) {
                        best = Some((rank, p));
                    }
                }
            }
        }
        best.map(|(_, p)| p)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn disconnected_yards_do_not_add_up_to_a_delivery_street() {
        let p = Plot {
            x: 1,
            y: 1,
            width: 2,
            height: 2,
        };
        let lanes = |ids: &[usize]| {
            let mut walk = Walk {
                width: 4,
                cells: vec![u8::MAX; 16],
            };
            for &i in ids {
                walk.cells[i] = 2;
            }
            walk
        };
        let town = lanes(&[1, 2, 7]);
        assert_eq!(Sites::frontage(p, &town, &lanes(&[13, 14, 7])), u8::MAX);
        assert_eq!(Sites::frontage(p, &town, &lanes(&[1, 2])), 2);
    }
}
