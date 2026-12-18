//! A ruler may finance a cart across a winding river, but not through
//! unknown land or someone else's province. This is a survey, not a path
//! order: the ordinary cart navigator and the actual crossing log still
//! determine which districts have to be guarded.
use super::{PlayerView, SimCommand, VisibleEntityView, road};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeSet, VecDeque};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Passage {
    pub pair: (u32, u32),
    pub steps: u32,
    pub districts: Vec<String>,
}

#[derive(Clone, Copy)]
struct Site {
    left: i32,
    right: i32,
    top: i32,
    bottom: i32,
}

impl Site {
    fn new(left: i32, top: i32, w: i32, h: i32) -> Self {
        Self {
            left,
            right: left + w - 1,
            top,
            bottom: top + h - 1,
        }
    }

    fn actor(view: &PlayerView, actor: &VisibleEntityView) -> Option<Self> {
        let footprint = &view.resolved_defs.get(&actor.def_id)?.footprint;
        let w = actor.footprint_tiles_x.or(footprint.tiles_x).unwrap_or(1);
        let h = actor.footprint_tiles_y.or(footprint.tiles_y).unwrap_or(1);
        Some(Self::new(
            (actor.x - w * 500).div_euclid(1000),
            (actor.y - h * 500).div_euclid(1000),
            w,
            h,
        ))
    }

    fn doors(self) -> impl Iterator<Item = (i32, i32)> {
        (self.left..=self.right)
            .flat_map(move |x| [(x, self.top - 1), (x, self.bottom + 1)])
            .chain(
                (self.top..=self.bottom)
                    .flat_map(move |y| [(self.left - 1, y), (self.right + 1, y)]),
            )
    }

    fn to_door(self, x: i32, y: i32) -> i32 {
        (self.left - x).max(x - self.right).max(0) + (self.top - y).max(y - self.bottom).max(0) - 1
    }
}

pub(super) fn survey(
    view: &PlayerView,
    source: &VisibleEntityView,
    remote: &VisibleEntityView,
) -> Option<Passage> {
    let from = Site::actor(view, source)?;
    let to = Site::actor(view, remote)?;
    let (steps, districts) = cross(view, from, to)?;
    Some(Passage {
        pair: (source.id, remote.id),
        steps,
        districts,
    })
}

/// Run once for a shortlisted building, never in the placement tile loop.
pub(super) fn can_connect(
    view: &PlayerView,
    order: &SimCommand,
    remote: &VisibleEntityView,
) -> bool {
    let SimCommand::Build {
        building_def_id,
        tile_x,
        tile_y,
        ..
    } = order
    else {
        return false;
    };
    let Some(def) = view.resolved_defs.get(building_def_id) else {
        return false;
    };
    let from = Site::new(
        *tile_x,
        *tile_y,
        def.footprint.tiles_x.unwrap_or(1),
        def.footprint.tiles_y.unwrap_or(1),
    );
    Site::actor(view, remote).is_some_and(|to| cross(view, from, to).is_some())
}

fn cross(view: &PlayerView, from: Site, to: Site) -> Option<(u32, Vec<String>)> {
    // Bound the search relative to the closest pair of doors. A cart may
    // detour to the next crossing; a long diversion warrants a nearer depot.
    let direct = from.doors().map(|(x, y)| to.to_door(x, y)).min()?;
    let extra = (direct / 3).clamp(4, 12);
    let margin = 1 + extra / 2;
    let left = (from.left.min(to.left) - margin).max(0);
    let right = (from.right.max(to.right) + margin).min(view.map_width - 1);
    let top = (from.top.min(to.top) - margin).max(0);
    let bottom = (from.bottom.max(to.bottom) + margin).min(view.map_height - 1);
    let width = right - left + 1;
    let index = |x: i32, y: i32| ((y - top) * width + x - left) as usize;
    const OPEN: usize = usize::MAX;
    const CLOSED: usize = usize::MAX - 1;
    let mut parent = vec![OPEN; (width * (bottom - top + 1)) as usize];
    let mut close = |rect: Site| {
        for y in rect.top.max(top)..=rect.bottom.min(bottom) {
            for x in rect.left.max(left)..=rect.right.min(right) {
                parent[index(x, y)] = CLOSED;
            }
        }
    };
    close(from);
    close(to);
    for actor in view.visible_entities().filter(|e| e.hp > 0) {
        if view
            .resolved_defs
            .get(&actor.def_id)
            .is_some_and(|d| d.footprint.blocks_movement)
            && let Some(site) = Site::actor(view, actor)
        {
            close(site);
        }
    }

    let held: Vec<_> = view
        .regions
        .as_deref()?
        .iter()
        .filter(|region| road::guardable(view, region))
        .map(|region| region.id.as_str())
        .collect();
    let mut queue = VecDeque::new();
    let enqueue = |x, y, steps, prev, parent: &mut [usize], queue: &mut VecDeque<_>| {
        if !(left..=right).contains(&x)
            || !(top..=bottom).contains(&y)
            || steps + to.to_door(x, y) > direct + extra
        {
            return;
        }
        let at = index(x, y);
        if parent[at] != OPEN {
            return;
        }
        parent[at] = CLOSED;
        if view
            .known_region_id_at(x, y)
            .is_some_and(|id| held.contains(&id))
            && road::traversable(view, x, y)
        {
            parent[at] = prev;
            queue.push_back((x, y, steps));
        }
    };
    for (x, y) in from.doors() {
        enqueue(x, y, 0, CLOSED, &mut parent, &mut queue);
    }
    while let Some((x, y, steps)) = queue.pop_front() {
        let mut at = index(x, y);
        if to.to_door(x, y) == 0 {
            let mut districts = BTreeSet::new();
            while at != CLOSED {
                let tx = left + at as i32 % width;
                let ty = top + at as i32 / width;
                districts.insert(view.known_region_id_at(tx, ty)?);
                at = parent[at];
            }
            return Some((
                steps as u32,
                districts.into_iter().map(str::to_owned).collect(),
            ));
        }
        for (tx, ty) in [(x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)] {
            enqueue(tx, ty, steps + 1, at, &mut parent, &mut queue);
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::super::super::{Profiles, objective_tests::district_scene};
    use super::super::{Routes, SimCommand};
    use empire_contracts::{
        generated::{AgeId, EntityActionState},
        map::{MapEntityPlacement, TerrainType},
    };

    #[test]
    fn public_cart_uses_a_scouted_ford_and_requires_its_district_even_between_reviews() {
        let mut engine = district_scene();
        let mut add = |def: &str, owner, x| {
            engine
                .world_mut()
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: def.into(),
                        owner_id: owner,
                        tile_x: x,
                        tile_y: 8,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .unwrap()
        };
        let source = add("market", 0, 3);
        let cart = add("trade_cart", 0, 7);
        let partner = add("neutral_market", -1, 17);
        // Put a third district across the former straight road. Its ford
        // is two tiles off the centre line and has no alternate crossing.
        let map = std::sync::Arc::make_mut(&mut engine.world_mut().map);
        let land = map.territory.as_mut().unwrap();
        let mut ford = land.regions[0].clone();
        ford.id = "ford".into();
        land.regions.push(ford);
        for y in 0..map.height {
            let i = (y * map.width + 12) as usize;
            land.tile_region_indices[i] = 2;
            map.terrain[i] = if y == 11 {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.age = AgeId::Feudal;
        view.resources.wood = 150;
        view.resources.gold = 100;
        view.population_cap = view.population + 2;
        let regions = view.regions.as_mut().unwrap();
        let mut ford = regions[0].clone();
        ford.id = "ford".into();
        regions.push(ford);
        for region in regions {
            region.controller_player_id = Some(0);
            region.owner_player_id = Some(0);
            region.occupied_value_permille = None;
        }
        let policy = Profiles::default().for_civilization(&view.civ_id);
        let mut orders = Vec::new();
        let mut unseen = view.clone();
        let mut fog = unseen.fog.to_vec();
        fog[(11 * view.map_width + 12) as usize] = 0;
        unseen.fog = fog.into();
        Routes::default().plan(&unseen, policy, None, &mut orders);
        assert!(orders.is_empty());

        let mut hiring = view.clone();
        hiring.own_entities.retain(|e| e.id != cart);
        Routes::default().plan(&hiring, policy, None, &mut orders);
        assert!(
            matches!(&orders[..], [SimCommand::Train { building_id, unit_def_id, .. }]
            if *building_id == source && unit_def_id == "trade_cart")
        );
        orders.clear();
        let mut routes = Routes::default();
        routes.plan(&view, policy, None, &mut orders);
        assert!(
            matches!(&orders[..], [SimCommand::Trade { target_market_id, .. }] if *target_market_id == partner as i32)
        );
        assert!(routes.guard_regions().unwrap().contains(&"ford"));
        view.own_entities
            .iter_mut()
            .find(|e| e.id == cart)
            .unwrap()
            .action = EntityActionState::Trading;
        assert!(routes.in_service(&view));
        view.tick += 1;
        let mut gone = view.clone();
        gone.visible_objectives.clear();
        assert!(!routes.in_service(&gone));
        orders.clear();
        let mut missing = routes.clone();
        missing.plan(&gone, policy, None, &mut orders);
        assert!(!missing.has_lane() && orders.is_empty());
        view.regions.as_mut().unwrap()[2].occupied_value_permille = Some(500);
        assert!(!routes.in_service(&view));
        routes.plan(&view, policy, None, &mut orders);
        assert!(!routes.has_lane() && orders.is_empty());
    }
}
