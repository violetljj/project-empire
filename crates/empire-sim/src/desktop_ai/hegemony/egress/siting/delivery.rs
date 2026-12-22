//! A legal exit towards a flag need not lead to storage. A mine on the
//! far bank can have an entire clearing around it and still lose its only
//! way home to a single new foundation.
use super::super::roads::{Tile, route};
use super::{Footprint, PlayerView, Roads};

pub(super) struct Haul<'a> {
    map: &'a Roads,
    area: Footprint,
    stores: Vec<Footprint>,
    // One already charted path per staffed site. If it survives, there
    // is no reason to price a detour or search the map again.
    runs: Vec<(Footprint, Vec<Tile>)>,
}

fn at_door(store: Footprint, (x, y): Tile) -> bool {
    let end_x = store.x + store.width;
    let end_y = store.y + store.height;
    ((store.x..end_x).contains(&x) && (y == store.y - 1 || y == end_y))
        || ((store.y..end_y).contains(&y) && (x == store.x - 1 || x == end_x))
}

impl<'a> Haul<'a> {
    pub(super) fn survey(view: &PlayerView, town: Footprint, map: &'a Roads) -> Self {
        let mut haul = Self {
            map,
            area: town.padded(24),
            stores: vec![town],
            runs: Vec::new(),
        };
        let Some(city) = &view.desktop_city else {
            return haul;
        };
        let mut shifts = Vec::new();
        for building in &view.own_entities {
            if building.hp <= 0 || !building.is_complete {
                continue;
            }
            let Some(def) = view.resolved_defs.get(&building.def_id) else {
                continue;
            };
            if def.kind != super::EntityKind::Building {
                continue;
            }
            let site = Footprint::of(building, def);
            if !haul.area.overlaps(site) {
                continue;
            }
            if def.tags.iter().any(|t| t == "market" || t == "town_center") {
                if !site.overlaps(town) {
                    haul.stores.push(site);
                }
            } else if city.workplaces.contains_key(&def.id)
                && city.places.get(&building.id).is_some_and(|p| {
                    p.stop_reason.is_none() && p.workers.as_ref().is_some_and(|w| w.assigned > 0)
                })
            {
                shifts.push(site);
            }
        }
        for site in shifts {
            if let Some(path) = haul.path(site, None) {
                haul.runs.push((site, path));
            }
        }
        haul
    }

    fn path(&self, post: Footprint, blocked: Option<Footprint>) -> Option<Vec<Tile>> {
        route(
            self.area,
            post.rim(),
            |p| !blocked.is_some_and(|lot| lot.covers(p)) && self.map.open(p),
            |p| self.stores.iter().any(|s| at_door(*s, p)),
        )
    }

    pub(super) fn cuts(&self, plot: Footprint) -> bool {
        self.runs.iter().any(|(job, path)| {
            path.iter().any(|&p| plot.covers(p)) && self.path(*job, Some(plot)).is_none()
        })
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::tests::pass;
    use super::*;
    use empire_contracts::generated::{WorkPriority, WorkersView};

    #[test]
    fn leave_a_return_route_from_a_staffed_clearing_but_allow_a_detour() {
        let mut v = pass();
        let town = Footprint::of(&v.own_entities[1], &v.resolved_defs["town_center"]);
        let mut site = v.own_entities[1].clone();
        site.id = 62000;
        site.x = 17000;
        site.y = 9000;
        site.def_id = "mining_camp".into();
        let city = v.desktop_city.as_mut().unwrap();
        city.places.entry(site.id).or_default().workers = Some(WorkersView {
            assigned: 3,
            slots: 3,
            priority: WorkPriority::Normal,
        });
        v.own_entities.push(site.clone());
        let mut map = Roads::new(&v, town);
        let entrance = Footprint {
            x: 9,
            y: 4,
            width: 2,
            height: 2,
        };
        assert!(!map.traps(entrance, &[(12, 5)]));
        assert!(Haul::survey(&v, town, &map).cuts(entrance));
        // The destination has another source of storage on its own bank.
        let mut store = site;
        store.id += 1;
        store.x = 14500;
        store.y = 14500;
        store.def_id = "market".into();
        v.own_entities.push(store);
        assert!(!Haul::survey(&v, town, &Roads::new(&v, town)).cuts(entrance));
        v.own_entities.pop();
        let side = Footprint {
            x: 9,
            y: 10,
            width: 1,
            height: 1,
        };
        map.mark(side, true);
        assert!(!Haul::survey(&v, town, &map).cuts(entrance));
        map.mark(side, false);
        map.mark(entrance, false);
        assert!(
            !Haul::survey(&v, town, &map).cuts(entrance),
            "already disconnected"
        );
    }
}
