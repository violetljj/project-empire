//! A territorial countdown is public; the flags behind it are not. Look off
//! the line of advance before committing every available company to a siege.
use super::super::{
    Route,
    objectives::{capture, opposition, pressure},
    scout::tile,
};
use super::{
    BTreeMap, Group, Intent, Issued, Orders, PlayerView, SIM_TPS, Tactical, Task, Vec2i, distance,
    realm_holds, tagged, threatened_town,
};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Sweep {
    probe: Option<Probe>,
    retry: BTreeMap<u32, u32>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Probe {
    leader: u32,
    goal: Vec2i,
    gap: i64,
    advanced: u32,
}

pub(super) fn needed(view: &PlayerView, intent: Intent, columns: usize) -> bool {
    columns > 0
        && intent.intercept
        && intent.route == Some(Route::Diplomacy)
        && !view.conquest
        && view.treaty_remaining_ticks == 0
        && intent.rival.is_some_and(|id| {
            opposition(view, id, id)
                && unexplained_lead(view, id)
                && view.hegemony_countdowns.iter().any(|c| {
                    c.player_id == id && c.diplomacy.is_some_and(|t| t > (45 * SIM_TPS) as i32)
                })
        })
        && !ring(view, 2).any(|p| discovered(view, &p))
        && threatened_town(view).is_none()
}

// Compare last sightings (including half-value occupations) with our live
// ledger. If they already explain the lead, contest those known flags first.
fn unexplained_lead(view: &PlayerView, rival: i32) -> bool {
    let (Some(progress), Some(known)) = (&view.hegemony_progress, &view.regions) else {
        return false;
    };
    let ours = &progress.diplomacy;
    // A single unseen district may just be the enemy home. With a flank
    // already located, leave relief and trade escorts on their regular jobs.
    if known.len() < 2
        || ours.total_regions - (known.len() as i32) < 2
        || view.overlord_id.is_some()
    {
        return false;
    }
    let seen: i32 = known
        .iter()
        .filter(|r| {
            r.controller_player_id
                .is_some_and(|id| opposition(view, id, rival))
        })
        .map(|r| r.occupied_value_permille.unwrap_or(1000))
        .sum();
    seen <= ours
        .controlled_region_milli
        .unwrap_or(ours.controlled_regions * 1000)
}

// Sample broad sectors just inside each edge, not map-specific flag coordinates.
// A discovered post is a job for the usual capture, blocker and relief planner.
fn ring(view: &PlayerView, inset: i32) -> impl Iterator<Item = Vec2i> {
    let (w, h) = (view.map_width, view.map_height);
    [(inset, 11), (20 - inset, 9), (9, inset), (11, 20 - inset)]
        .into_iter()
        .map(move |(x, y)| Vec2i {
            x: (x * w / 20) * 1000 + 500,
            y: (y * h / 20) * 1000 + 500,
        })
}

fn sectors(view: &PlayerView) -> impl Iterator<Item = Vec2i> + '_ {
    // Sweep across the map before searching deeper. A glimpse of the
    // near edge of a clearing need not disclose the flag behind it.
    let deepen = ring(view, 2).all(|p| {
        let (x, y) = tile(&p);
        view.is_explored(x, y)
    });
    ring(view, if deepen { 1 } else { 2 }).filter(move |p| {
        let (x, y) = tile(p);
        !view.is_explored(x, y) && !discovered(view, p)
    })
}

fn discovered(view: &PlayerView, goal: &Vec2i) -> bool {
    view.regions
        .iter()
        .flatten()
        .any(|r| distance(goal, &capture(r)) <= 9000_i64.pow(2))
}

// A light cavalry regiment is a single manoeuvre unit, not six
// independent scouts. Never split it to meet the loose-party limit.
fn patrol(view: &PlayerView, group: &Group) -> bool {
    group.members.len() <= 4
        || group.regiment.is_some()
            && view
                .own_entities
                .binary_search_by_key(&group.members[0], |actor| actor.id)
                .is_ok_and(|i| tagged(view, &view.own_entities[i].def_id, "light_cavalry"))
}

impl Orders {
    pub(super) fn search_wing(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        let sweep = self.wing.get_or_insert_default();
        let key = |goal: &Vec2i| {
            let (x, y) = tile(goal);
            (y * view.map_width + x) as u32
        };
        let mobile = |g: &&Group| !g.siege(view);
        if let Some(mut probe) = sweep.probe.take() {
            let (x, y) = tile(&probe.goal);
            if view.is_explored(x, y) || discovered(view, &probe.goal) {
                // Hand the discoverer back on the very beat we see the marker.
                return;
            }
            if let Some(g) = groups
                .iter()
                .filter(|g| mobile(g) && patrol(view, g))
                .find(|g| g.members[0] == probe.leader)
            {
                let gap = distance(&g.at, &probe.goal).isqrt();
                if gap + 750 < probe.gap {
                    probe.gap = gap;
                    probe.advanced = view.tick;
                }
                if gap > 1800 && view.tick.saturating_sub(probe.advanced) < 20 * SIM_TPS {
                    let task = Task::Scout(probe.goal.clone());
                    sweep.probe = Some(probe);
                    self.issue(view, g, task, result, issued);
                    return;
                }
            }
            sweep
                .retry
                .insert(key(&probe.goal), view.tick + 90 * SIM_TPS);
        }

        let spare = groups.iter().filter(mobile).count() > 1;
        let goals: Vec<_> = sectors(view).collect();
        let mut best = None;
        for group in groups.iter().filter(mobile) {
            let leader = group.members[0];
            if !patrol(view, group) || pressure(view, &group.at) > 0 {
                continue;
            }
            // Do not pull the last column off a known, reachable flag. A
            // distant walled town is not an excuse to ignore the whole map.
            if view.regions.iter().flatten().any(|r| {
                let at = capture(r);
                !realm_holds(view, r)
                    && !self.resume_capture.contains_key(&r.id)
                    && (distance(&group.at, &at) <= 12_000_i64.pow(2)
                        || !spare
                            && pressure(view, &at) == 0
                            && distance(&group.at, &at) <= 30_000_i64.pow(2))
            }) {
                continue;
            }
            for (sector, goal) in goals.iter().enumerate() {
                if sweep
                    .retry
                    .get(&key(goal))
                    .is_some_and(|&until| view.tick < until)
                {
                    continue;
                }
                let gap = distance(&group.at, goal).isqrt();
                let rank = (group.members.len(), gap, sector, leader);
                if best.as_ref().is_none_or(|(old, _, _)| rank < *old) {
                    best = Some((rank, group, goal.clone()));
                }
            }
        }
        if let Some(((_, gap, _, leader), group, goal)) = best {
            sweep.probe = Some(Probe {
                leader,
                goal: goal.clone(),
                gap,
                advanced: view.tick,
            });
            self.issue(view, group, Task::Scout(goal), result, issued);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::super::{BTreeSet, SimCommand, groups};
    use super::*;

    fn fogged() -> PlayerView {
        let mut v = district_scene().world().desktop_player_view(0).unwrap();
        v.regiments.clear();
        v.visible_enemies.clear();
        v.own_entities.retain(|u| u.def_id == "militia");
        v.own_entities[0].regiment_id = None;
        v.own_entities[0].stance = super::super::CombatStance::Defensive;
        for r in v.regions.iter_mut().flatten() {
            r.controller_player_id = Some(0);
            r.owner_player_id = Some(0);
        }
        v.fog = vec![0; (v.map_width * v.map_height) as usize].into();
        v.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .total_regions = 5;
        v
    }

    #[test]
    fn a_half_occupation_does_not_explain_a_public_lead_over_a_full_district() {
        let mut v = fogged();
        v.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(1000);
        for r in v.regions.iter_mut().flatten() {
            r.controller_player_id = Some(1);
            r.occupied_value_permille = Some(500);
        }
        assert!(unexplained_lead(&v, 1));
        let mut almost_known = v.clone();
        almost_known
            .hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .total_regions = v.regions.as_ref().unwrap().len() as i32 + 1;
        assert!(!unexplained_lead(&almost_known, 1));
        v.regions.as_mut().unwrap()[0].occupied_value_permille = None;
        assert!(!unexplained_lead(&v, 1));
    }

    fn probe(v: &PlayerView, army: &mut Orders) -> Tactical {
        let companies = groups::collect(v, true, &BTreeSet::new());
        let mut result = Tactical::default();
        let mut prev = std::mem::take(&mut army.issued);
        army.search_wing(v, &companies, &mut result, &mut prev);
        result
    }

    #[test]
    fn a_probe_keeps_course_rotates_if_blocked_and_releases_the_discoverer() {
        let mut v = fogged();
        let mut army = Orders::default();
        let goal = |plan: Tactical| {
            plan.commands
                .into_iter()
                .find_map(|c| match c {
                    SimCommand::Move { target, .. } => Some(target),
                    _ => None,
                })
                .unwrap()
        };
        let first = goal(probe(&v, &mut army));
        v.tick += SIM_TPS;
        let continuing = probe(&v, &mut army);
        assert!(continuing.claimed.contains(&v.own_entities[0].id));
        assert!(continuing.commands.is_empty());
        v.tick += 20 * SIM_TPS;
        let next = goal(probe(&v, &mut army));
        assert_ne!(first, next);
        let mut flag = v.regions.as_ref().unwrap()[0].clone();
        flag.id = "new".into();
        (flag.capture_tile.x, flag.capture_tile.y) = tile(&next);
        flag.controller_player_id = Some(1);
        v.regions.as_mut().unwrap().push(flag);
        assert!(probe(&v, &mut army).claimed.is_empty());
    }

    #[test]
    fn seeing_the_first_search_line_does_not_reveal_the_far_edge() {
        let mut v = fogged();
        v.regions.as_mut().unwrap().clear();
        let mut fog = v.fog.to_vec();
        for p in sectors(&v) {
            let (x, y) = tile(&p);
            fog[(x + y * v.map_width) as usize] = 1;
        }
        v.fog = fog.into();
        assert_eq!(sectors(&v).count(), 4);
        assert!(sectors(&v).all(|p| !v.is_explored(tile(&p).0, tile(&p).1)));
    }
}
