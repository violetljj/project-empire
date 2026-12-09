use std::collections::{BTreeMap, BTreeSet, VecDeque};

use empire_contracts::{
    generated::{SIM_TPS, Vec2i},
    map::TerrainType,
};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::{army::Group, objectives::distance, tagged};

const RADIUS: i32 = 12;
const GRID: i32 = RADIUS * 2 + 1;
const PROBE_TIMEOUT: u32 = 18 * SIM_TPS;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Scout {
    goal: Option<(u32, Vec2i, u32)>,
    visited: BTreeMap<u64, u32>,
    next_search: u32,
    #[serde(default)]
    searched_out: BTreeMap<u64, u32>,
}

impl Scout {
    pub fn next(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        claimed: &BTreeSet<u32>,
        search_alternatives: bool,
    ) -> Option<(usize, Vec2i)> {
        let available = |group: &Group| !claimed.contains(&group.members[0]);
        if let Some((leader, goal, sent)) = &self.goal
            && let Some(i) = groups
                .iter()
                .position(|group| group.members[0] == *leader && available(group))
            && distance(&groups[i].at, goal) > 1500_i64.pow(2)
            && view.tick.saturating_sub(*sent) < PROBE_TIMEOUT
        {
            return Some((i, goal.clone()));
        }
        if let Some((_, goal, _)) = self.goal.take() {
            let (x, y) = tile(&goal);
            self.visited.insert(key(x, y), view.tick);
        }
        if view.tick < self.next_search {
            return None;
        }
        self.next_search = view.tick.saturating_add(64);
        self.visited
            .retain(|_, at| view.tick.saturating_sub(*at) < 2 * 60 * SIM_TPS);
        self.searched_out
            .retain(|_, at| view.tick.saturating_sub(*at) < 32 * SIM_TPS);
        let towards = view
            .own_entities
            .iter()
            .find(|actor| actor.hp > 0 && tagged(view, &actor.def_id, "town_center"))
            .map_or((view.map_width / 2, view.map_height / 2), |town| {
                (
                    view.map_width - 1 - town.x.div_euclid(1000),
                    view.map_height - 1 - town.y.div_euclid(1000),
                )
            });
        let destination = milli(towards);
        let mut nearby: Vec<_> = groups
            .iter()
            .enumerate()
            .filter(|(_, group)| {
                available(group)
                    && (!search_alternatives || !self.searched_out.contains_key(&sector(&group.at)))
            })
            .collect();
        nearby.sort_unstable_by_key(|(_, group)| {
            (distance(&group.at, &destination), group.members[0])
        });
        let search_count = if search_alternatives { 3 } else { 1 };
        let (i, group, goal) = nearby
            .into_iter()
            .take(search_count)
            .find_map(|(i, group)| {
                let goal = frontier(view, tile(&group.at), towards, &self.visited);
                if search_alternatives && goal.is_none() {
                    self.searched_out.insert(sector(&group.at), view.tick);
                }
                Some((i, group, goal?))
            })?;
        self.goal = Some((group.members[0], goal.clone(), view.tick));
        Some((i, goal))
    }
}

pub(super) fn frontier(
    view: &PlayerView,
    origin: (i32, i32),
    towards: (i32, i32),
    visited: &BTreeMap<u64, u32>,
) -> Option<Vec2i> {
    let mut blocked = [false; (GRID * GRID) as usize];
    let index = |x: i32, y: i32| {
        let (x, y) = (x - origin.0 + RADIUS, y - origin.1 + RADIUS);
        (0..GRID)
            .contains(&x)
            .then_some(())
            .filter(|_| (0..GRID).contains(&y))
            .map(|_| (x + y * GRID) as usize)
    };
    for actor in view.visible_entities().filter(|actor| {
        actor.hp > 0
            && (actor.x.div_euclid(1000) - origin.0).abs() <= RADIUS + 4
            && (actor.y.div_euclid(1000) - origin.1).abs() <= RADIUS + 4
    }) {
        let Some(def) = view
            .resolved_defs
            .get(&actor.def_id)
            .filter(|def| def.footprint.blocks_movement)
        else {
            continue;
        };
        let w = actor
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1);
        let h = actor
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1);
        let x = (actor.x - 500 * w).div_euclid(1000);
        let y = (actor.y - 500 * h).div_euclid(1000);
        for (tx, ty) in (x..x + w).flat_map(|tx| (y..y + h).map(move |ty| (tx, ty))) {
            if let Some(i) = index(tx, ty) {
                blocked[i] = true;
            }
        }
    }
    let mut explored = [false; (GRID * GRID) as usize];
    let mut queue = VecDeque::from([(origin.0, origin.1, 0)]);
    explored[(RADIUS * (GRID + 1)) as usize] = true;
    let mut best = None;
    while let Some((x, y, walked)) = queue.pop_front() {
        if walked >= 3 && view.is_visible(x, y) && !visited.contains_key(&key(x, y)) {
            let fog = [
                (-4, 0),
                (4, 0),
                (0, -4),
                (0, 4),
                (-3, -3),
                (-3, 3),
                (3, -3),
                (3, 3),
            ]
            .into_iter()
            .filter(|&(dx, dy)| {
                (0..view.map_width).contains(&(x + dx))
                    && (0..view.map_height).contains(&(y + dy))
                    && !view.is_explored(x + dx, y + dy)
            })
            .count() as i32;
            if fog > 0 {
                let drift = (x - towards.0).abs() + (y - towards.1).abs();
                let key = (drift - 3 * fog, -fog, walked, y, x);
                if best.is_none_or(|old| key < old) {
                    best = Some(key);
                }
            }
        }
        if walked >= RADIUS {
            continue;
        }
        for (nx, ny) in [(x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)] {
            let Some(i) = index(nx, ny) else {
                continue;
            };
            if !explored[i]
                && !blocked[i]
                && view.tile_terrain(nx, ny).is_some_and(|t| {
                    !matches!(
                        t,
                        TerrainType::ShallowWater | TerrainType::DeepWater | TerrainType::Rock
                    )
                })
            {
                explored[i] = true;
                queue.push_back((nx, ny, walked + 1));
            }
        }
    }
    best.map(|(_, _, _, y, x)| milli((x, y)))
}

pub(super) fn tile(at: &Vec2i) -> (i32, i32) {
    (at.x.div_euclid(1000), at.y.div_euclid(1000))
}

fn sector(at: &Vec2i) -> u64 {
    key(at.x.div_euclid(3_000), at.y.div_euclid(3_000))
}

pub(super) fn key(x: i32, y: i32) -> u64 {
    (u64::from(x as u32) << 32) | u64::from(y as u32)
}

fn milli((x, y): (i32, i32)) -> Vec2i {
    Vec2i {
        x: 1000 * x + 500,
        y: 1000 * y + 500,
    }
}
