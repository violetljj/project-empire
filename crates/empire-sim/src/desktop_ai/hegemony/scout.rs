use std::collections::{BTreeMap, BTreeSet, VecDeque};

use empire_contracts::generated::{SIM_TPS, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::{army::Group, objectives::distance, tagged};

const RADIUS: i32 = 12;
const GRID: i32 = RADIUS * 2 + 1;
const PROBE_TIMEOUT: u32 = 18 * SIM_TPS;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Survey {
    Frontier,
    Centre,
    Flank,
}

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
        survey: Survey,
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
        let across = view
            .own_entities
            .iter()
            .find(|actor| actor.hp > 0 && tagged(view, &actor.def_id, "town_center"))
            .map_or((view.map_width / 2, view.map_height / 2), |town| {
                (
                    view.map_width - 1 - town.x.div_euclid(1000),
                    view.map_height - 1 - town.y.div_euclid(1000),
                )
            });
        let towards = match survey {
            Survey::Frontier => across,
            Survey::Centre | Survey::Flank => {
                let side_first = survey == Survey::Flank
                    && matches!(groups, [g] if g.members.len() == 1 && available(g)
                        && view.own_entities.binary_search_by_key(&g.members[0], |e| e.id)
                            .is_ok_and(|i| tagged(view, &view.own_entities[i].def_id, "light_cavalry")));
                flanking_sweep(view, across, &self.visited, side_first).unwrap_or(across)
            }
        };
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
        // A light patrol can head into uncharted ground under a normal Move
        // order. Keep companies on the local, walkable frontier instead.
        if towards != across
            && let Some(&(i, group)) = nearby.iter().find(|(_, g)| g.members.len() <= 2)
        {
            self.goal = Some((group.members[0], destination.clone(), view.tick));
            return Some((i, destination));
        }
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

pub(super) fn missing_districts(view: &PlayerView) -> bool {
    view.hegemony_progress.as_ref().is_some_and(|p| {
        view.regions
            .as_ref()
            .is_some_and(|known| (known.len() as i32) < p.diplomacy.total_regions)
    })
}

/// The first unescorted scout may open on the near wing instead of
/// meeting an opposing scout at the centre. Do not skip the centre
/// on later probes. All bearings come from the map and our own town.
fn flanking_sweep(
    view: &PlayerView,
    across: (i32, i32),
    visited: &BTreeMap<u64, u32>,
    side_first: bool,
) -> Option<(i32, i32)> {
    if !missing_districts(view) {
        return None;
    }
    let (mx, my) = (view.map_width / 2, view.map_height / 2);
    let (dx, dy) = (across.0 - mx, across.1 - my);
    if dx.abs() + dy.abs() < 8 {
        return None;
    }
    let near = (mx - dx / 2, my - dy / 2);
    let side = (3 * dy / 4, -3 * dx / 4);
    let left = (near.0 + side.0, near.1 + side.1);
    let right = (near.0 - side.0, near.1 - side.1);
    let opposite = |(x, y): (i32, i32)| (view.map_width - 1 - x, view.map_height - 1 - y);
    let mut bearings = [(mx, my), left, right, opposite(left), opposite(right)];
    if side_first && visited.is_empty() {
        bearings.swap(0, 1);
    }
    bearings
        .into_iter()
        .map(|(x, y)| {
            (
                x.clamp(0, view.map_width - 1),
                y.clamp(0, view.map_height - 1),
            )
        })
        .find(|&(x, y)| !view.is_explored(x, y) && !visited.contains_key(&key(x, y)))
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
    super::survey::obstacles(
        view,
        |(_, x, y)| (x - origin.0).abs() <= RADIUS + 4 && (y - origin.1).abs() <= RADIUS + 4,
        |x, y, w, h| {
            for (tx, ty) in (x..x + w).flat_map(|tx| (y..y + h).map(move |ty| (tx, ty))) {
                if let Some(i) = index(tx, ty) {
                    blocked[i] = true;
                }
            }
        },
    );
    let mut explored = [false; (GRID * GRID) as usize];
    let mut queue = VecDeque::from([(origin.0, origin.1, 0)]);
    explored[(RADIUS * (GRID + 1)) as usize] = true;
    let mut best = None;
    while let Some((x, y, walked)) = queue.pop_front() {
        // The accessible bank of a known crossing can be just outside the
        // scout's current sight. It remains a legal waypoint, not fresh intel.
        if walked >= 3 && !visited.contains_key(&key(x, y)) {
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
                let key = (!view.is_visible(x, y), drift - 3 * fog, -fog, walked, y, x);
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
            if !explored[i] && !blocked[i] && super::road::traversable(view, nx, ny) {
                explored[i] = true;
                queue.push_back((nx, ny, walked + 1));
            }
        }
    }
    best.map(|(_, _, _, _, y, x)| milli((x, y)))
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

#[cfg(test)]
mod tests {
    use super::super::objective_tests::district_scene;
    use super::*;

    #[test]
    fn survey_the_flanks_only_while_districts_are_missing() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let across = (view.map_width - 4, view.map_height - 5);
        let center = (view.map_width / 2, view.map_height / 2);
        let mut fog = vec![0; view.fog.len()];
        view.fog = fog.clone().into();
        let mut visited = BTreeMap::new();
        assert_eq!(flanking_sweep(&view, across, &visited, false), None);
        view.regions.as_mut().unwrap().truncate(1);
        assert_eq!(flanking_sweep(&view, across, &visited, false), Some(center));
        let first = flanking_sweep(&view, across, &visited, true).unwrap();
        assert_ne!(first, center);
        let done = BTreeMap::from([(key(first.0, first.1), view.tick)]);
        assert_eq!(flanking_sweep(&view, across, &done, true), Some(center));
        fog[(center.1 * view.map_width + center.0) as usize] = 1;
        view.fog = fog.into();
        let flank = flanking_sweep(&view, across, &visited, false).unwrap();
        assert_ne!(flank, center);
        assert_ne!(flank, across);
        assert!(!view.is_explored(flank.0, flank.1));
        visited.insert(key(flank.0, flank.1), view.tick);
        assert_ne!(flanking_sweep(&view, across, &visited, false), Some(flank));
        assert_eq!(flanking_sweep(&view, center, &visited, false), None);
        view.fog = vec![1; view.fog.len()].into();
        assert_eq!(flanking_sweep(&view, across, &visited, false), None);
    }
}
