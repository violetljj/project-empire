//! When several companies each wait for the next one to make space, a
//! single-file retry is not enough. Move the blocked companies on one beat
//! to a shared, surveyed clearing. Keep each company's original assignment.
use super::super::egress;
use super::{
    BTreeMap, Deserialize, EntityActionState, Issued, PlayerView, SIM_TPS, Serialize, Vec2i,
    dispatch::field_order, distance, point,
};

const INTERVAL: u32 = 20 * SIM_TPS;
const ESCAPE: u32 = 25 * SIM_TPS;
const REST: u32 = 90 * SIM_TPS;
const MINIMUM: usize = 12;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Watch {
    next: u32,
    observed: BTreeMap<u32, Vec2i>,
    release: Option<Release>,
    last: Option<Passage>,
}

// Failure belongs to a cohort, not to the whole army. Newly trained men
// must not inherit a detour just because their predecessors used a gate.
#[derive(Clone, Debug, Deserialize, Serialize)]
struct Passage {
    tick: u32,
    via: Vec2i,
    members: Vec<u32>,
    attempts: u8,
}

impl Passage {
    fn repeated(&self, now: u32, blocked: &[u32]) -> bool {
        now.saturating_sub(self.tick) <= REST * 2
            && blocked
                .iter()
                .filter(|id| self.members.binary_search(id).is_ok())
                .count()
                * 2
                >= blocked.len()
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Release {
    tick: u32,
    via: Vec2i,
    leaders: Vec<u32>,
}

impl Watch {
    pub(super) fn review(
        &mut self,
        view: &PlayerView,
        coordinated: bool,
        previous: &BTreeMap<u32, Issued>,
    ) {
        if !coordinated || previous.is_empty() {
            *self = Self::default();
            return;
        }
        let now = view.tick;
        self.release
            .take_if(|p| now.saturating_sub(p.tick) >= ESCAPE);
        if now < self.next && self.release.is_none() {
            return;
        }
        let Some(town) = egress::town_center(view) else {
            *self = Self::default();
            return;
        };
        let home = point(town);
        if town.town_bell_active
            || view.visible_enemies.iter().any(|e| {
                distance(&point(e), &home) <= 14_000_i64.pow(2) && super::super::soldier(view, e)
            })
            || view.hegemony_countdowns.iter().any(|clock| {
                clock.player_id != view.player_id
                    && [clock.economy, clock.diplomacy]
                        .into_iter()
                        .flatten()
                        .any(|left| left <= (45 * SIM_TPS) as i32)
            })
        {
            self.release = None;
            self.observed.clear();
            self.last = None;
            return;
        }
        if now < self.next {
            return;
        }
        // Only compare consecutive surveys. A truce, retreat or a long
        // absence from the field is not evidence of congestion.
        if now.saturating_sub(self.next) > INTERVAL {
            self.observed.clear();
        }
        self.next = now.saturating_add(INTERVAL);
        let last = std::mem::take(&mut self.observed);
        let mut blocked = Vec::new();
        let mut leaders = Vec::new();
        let mut goal = None;
        for (&leader, order) in previous {
            let Some(target) = field_order(&order.task) else {
                continue;
            };
            if distance(target, &home) < 14_000_i64.pow(2) || order.members.len() < 2 {
                continue;
            }
            let before = blocked.len();
            for &id in &order.members {
                let Ok(i) = view.own_entities.binary_search_by_key(&id, |e| e.id) else {
                    continue;
                };
                let actor = &view.own_entities[i];
                let at = point(actor);
                if actor.action != EntityActionState::Moving
                    || distance(&at, &home) > 11_000_i64.pow(2)
                {
                    continue;
                }
                if last
                    .get(&id)
                    .is_some_and(|p| distance(p, &at) <= 2_000_i64.pow(2))
                {
                    blocked.push(id);
                }
                self.observed.insert(id, at);
            }
            if (blocked.len() - before) * 2 < order.members.len() {
                blocked.truncate(before);
                continue;
            }
            leaders.push(leader);
            goal.get_or_insert(target);
        }
        if blocked.len() < MINIMUM || leaders.len() < 2 {
            return;
        }
        let average = |f: fn(&Vec2i) -> i32| {
            let sum: i64 = blocked
                .iter()
                .map(|id| i64::from(f(&self.observed[id])))
                .sum();
            (sum / blocked.len() as i64) as i32
        };
        let center = Vec2i {
            x: average(|p| p.x),
            y: average(|p| p.y),
        };
        let previous = self.last.as_ref().filter(|p| p.repeated(now, &blocked));
        let avoid = previous.filter(|p| p.attempts >= 2).map(|p| &p.via);
        if let Some(to) = goal
            && let Some(via) = egress::waypoint(view, &blocked, &center, to, avoid)
        {
            let attempts = previous
                .filter(|p| distance(&p.via, &via) <= 5_000_i64.pow(2))
                .map_or(1, |p| p.attempts.saturating_add(1));
            blocked.sort_unstable();
            self.last = Some(Passage {
                tick: now,
                via: via.clone(),
                members: blocked,
                attempts,
            });
            self.release = Some(Release {
                tick: now,
                via,
                leaders,
            });
            self.observed.clear();
            self.next = now.saturating_add(REST);
        }
    }

    pub(super) fn lane(&self, leader: u32) -> Option<(u32, &Vec2i)> {
        let p = self.release.as_ref()?;
        p.leaders
            .binary_search(&leader)
            .ok()
            .map(|_| (p.tick, &p.via))
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::super::{CombatStance, FormationType, Group, Orders, SimCommand, Tactical, Task};
    use super::*;

    #[test]
    fn two_stalled_companies_move_together_but_a_bell_cancels_the_detour() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        view.tick = 1000;
        let mut soldier = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        soldier.x = 7500;
        soldier.y = 8500;
        soldier.action = EntityActionState::Moving;
        soldier.stance = CombatStance::Aggressive;
        let mut base = soldier.clone();
        base.id = 60_000;
        base.def_id = "town_center".into();
        base.footprint_tiles_x = None;
        base.footprint_tiles_y = None;
        base.x = 4000;
        base.y = 6000;
        base.is_complete = true;
        view.own_entities = (1..=16)
            .map(|id| {
                let mut e = soldier.clone();
                e.id = id;
                e
            })
            .chain([base])
            .collect();
        view.visible_enemies.clear();
        let target = Vec2i {
            x: 21_500,
            y: 18_000,
        };
        let mut previous: BTreeMap<_, _> = [1, 9]
            .into_iter()
            .map(|leader| {
                (
                    leader,
                    Issued {
                        task: Task::Advance(target.clone()),
                        tick: view.tick,
                        start: view.tick,
                        at: Some(point(&soldier)),
                        retries: 2,
                        members: (leader..leader + 8).collect(),
                    },
                )
            })
            .collect();
        let mut orders = Orders::default();
        orders.column.review(&view, true, &previous);
        assert!(orders.column.lane(1).is_none());
        view.tick += INTERVAL;
        let mut normal = view.clone();
        for soldier in &mut normal.own_entities[..8] {
            soldier.x += 2500;
        }
        let mut walking = orders.column.clone();
        walking.review(&normal, true, &previous);
        assert!(walking.lane(9).is_none());
        let mut blind = view.clone();
        blind.fog = vec![1; blind.fog.len()].into();
        let mut dark = orders.column.clone();
        dark.review(&blind, true, &previous);
        assert!(dark.lane(9).is_none());

        orders.column.review(&view, true, &previous);
        let via = orders.column.lane(1).unwrap().1.clone();
        assert_eq!(orders.column.lane(9).unwrap().1, &via);
        let mut trapped = orders.column.clone();
        let mut later = view.clone();
        for attempt in 2..=3 {
            later.tick += REST;
            trapped.review(&later, true, &previous);
            later.tick += INTERVAL;
            trapped.review(&later, true, &previous);
            let alternate = trapped.lane(1).unwrap().1;
            if attempt == 2 {
                assert_eq!(alternate, &via);
                let last = trapped.last.as_ref().unwrap();
                assert!(!last.repeated(later.tick, &(17..=32).collect::<Vec<_>>()));
                assert!(!last.repeated(later.tick + 2 * REST + 1, &last.members));
            } else {
                assert!(distance(alternate, &via) > 5_000_i64.pow(2));
            }
        }
        let mut result = Tactical {
            coordinated: true,
            ..Tactical::default()
        };
        for leader in [1, 9] {
            let group = Group {
                members: previous[&leader].members.clone(),
                at: point(&soldier),
                formation: Some(FormationType::Line),
                regiment: None,
            };
            orders.issue(
                &view,
                &group,
                Task::Advance(target.clone()),
                &mut result,
                &mut previous,
            );
        }
        assert_eq!(result.commands.len(), 4);
        for pair in result.commands.as_chunks::<2>().0 {
            assert!(matches!(pair, [
                SimCommand::Move { target: p, formation: Some(FormationType::Box), .. },
                SimCommand::AttackMove { target: q, queued: Some(true), .. }
            ] if p == &via && q == &target));
        }
        view.tick += 1;
        view.own_entities.last_mut().unwrap().town_bell_active = true;
        orders.column.review(&view, true, &orders.issued);
        assert!(orders.column.lane(1).is_none());
    }
}
