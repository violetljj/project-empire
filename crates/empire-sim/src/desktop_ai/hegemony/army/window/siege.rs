//! A single battery and its screen, after relief, withdrawal and road duties.
use super::super::super::{Route, objectives::stronghold};
use super::super::{BTreeSet, reserve::free_for_battle};
use super::*;

impl Orders {
    pub(super) fn concentrate<'a>(
        &mut self,
        view: &'a PlayerView,
        groups: &[Group],
        intent: Intent,
        town: Option<(Vec2i, Option<&'a VisibleEntityView>)>,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        // A loose band can be regrouped under a new leader after casualties.
        // Respect the survivors' assignment, not just the old leader's id.
        let protected: BTreeSet<_> = issued
            .iter()
            .filter(|(_, p)| matches!(p.task, Task::Take { .. } | Task::Guard(_)))
            .flat_map(|(&id, p)| std::iter::once(id).chain(p.members.iter().copied()))
            .collect();
        let free = groups.iter().filter(|g| {
            free_for_battle(view, result, g) && g.members.iter().all(|id| !protected.contains(id))
        });
        let (mut engines, mut line): (Vec<_>, Vec<_>) = free.partition(|g| g.siege(view));
        if engines.is_empty() {
            return;
        }
        let commercial = intent.rival.is_some() && intent.route == Some(Route::Economy);
        let Some((at, visible)) = town.or_else(|| {
            let rival = intent.rival?;
            view.visible_enemies
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.is_complete
                        && e.garrisoned_in_id.is_none()
                        && opposition(view, e.owner_id, rival)
                        && view.diplomacy.get(&e.owner_id) == Some(&DiplomaticStance::Enemy)
                        && if commercial {
                            tagged(view, &e.def_id, "market")
                        } else {
                            stronghold(view, e)
                        }
                })
                .min_by_key(|e| {
                    let committed = engines.iter().any(|g| {
                        issued
                            .get(&g.members[0])
                            .is_some_and(|p| p.task == Task::Raid(e.id))
                    });
                    let gap = engines.iter().map(|g| distance(&g.at, &point(e))).min();
                    (!committed, gap, e.id)
                })
                .map(|e| (point(e), Some(e)))
        }) else {
            return;
        };
        let approach = Task::Advance(land_near(view, &at, false));
        let order = visible.map_or_else(|| approach.clone(), |e| Task::Raid(e.id));
        let priority = |g: &Group| {
            let continuing = issued
                .get(&g.members[0])
                .is_some_and(|p| p.task == order || p.task == approach);
            (!continuing, distance(&g.at, &at), g.members[0])
        };
        engines.sort_by_key(|g| priority(g));
        engines.truncate(3);
        // Commercial interception needs its mobile columns on the road.
        // Else scale the screen with the battery but keep half the free line.
        let mut screen = Vec::new();
        if !commercial {
            let strength = line.iter().map(|g| g.members.len()).sum::<usize>();
            if strength < 4 || strength <= pressure(view, &at) as usize {
                return;
            }
            line.sort_by_key(|g| priority(g));
            let mut budget = strength / 2;
            let columns = engines
                .iter()
                .map(|g| g.members.len())
                .sum::<usize>()
                .min(3);
            for g in line {
                let size = g.members.len();
                if size >= 2
                    && size <= budget
                    && (!priority(g).0
                        || engines
                            .iter()
                            .any(|e| distance(&e.at, &g.at) <= 12_000_i64.pow(2)))
                {
                    screen.push(g);
                    budget -= size;
                    if screen.len() == columns {
                        break;
                    }
                }
            }
            if screen.is_empty() {
                return;
            }
        }
        for engine in engines {
            self.issue(view, engine, order.clone(), result, issued);
        }
        for escort in screen {
            let task = if visible.is_some_and(|e| at_wall(view, escort, e)) {
                order.clone()
            } else {
                approach.clone()
            };
            self.issue(view, escort, task, result, issued);
        }
    }
}
