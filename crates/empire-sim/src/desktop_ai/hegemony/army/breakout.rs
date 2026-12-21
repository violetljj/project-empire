//! Give one free company ownership of a stalled search. A survey by the
//! field army and a new patrol must not keep restarting each other's orders.
use super::super::scout;
use super::{
    BTreeMap, Group, Issued, Orders, PlayerView, SIM_TPS, Tactical, Task, Vec2i, distance, survey,
};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Search {
    probe: Option<Probe>,
    avoided: BTreeMap<u32, u32>,
    next: u32,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Probe {
    leader: u32,
    at: Vec2i,
    gap: i64,
    advanced: u32,
}

impl Search {
    pub(super) fn clear(&mut self) {
        self.probe = None;
    }

    fn retire(&mut self, view: &PlayerView, at: &Vec2i) {
        // Adjacent tiles along the same cliff are not independent routes.
        let (x, y) = scout::tile(at);
        for ty in (y - 3).max(0)..=(y + 3).min(view.map_height - 1) {
            for tx in (x - 3).max(0)..=(x + 3).min(view.map_width - 1) {
                self.avoided.insert(
                    (ty * view.map_width + tx) as u32,
                    view.tick + 3 * 60 * SIM_TPS,
                );
            }
        }
    }
}

impl Orders {
    pub(super) fn change_front(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        // Keep an advancing flag party and let the regular allocator deal
        // with known targets. A failed approach opens the search for a flank.
        if self.capture.is_some()
            || !scout::missing_districts(view) && self.resume_capture.is_empty()
        {
            self.search.clear();
            return false;
        }
        if let Some(mut probe) = self.search.probe.take()
            && let Some(group) = groups.iter().find(|g| g.members[0] == probe.leader)
        {
            let gap = distance(&group.at, &probe.at).isqrt();
            if gap + 750 < probe.gap {
                probe.gap = gap;
                probe.advanced = view.tick;
            }
            if gap > 1800 && view.tick.saturating_sub(probe.advanced) < 20 * SIM_TPS {
                self.issue(view, group, Task::Scout(probe.at.clone()), result, issued);
                self.search.probe = Some(probe);
                return true;
            }
            if gap > 1800 {
                self.relieve_until
                    .insert(probe.leader, view.tick + 90 * SIM_TPS);
            }
            self.search.retire(view, &probe.at);
        }
        if view.tick < self.search.next {
            return false;
        }
        self.search.next = view.tick + 5 * SIM_TPS;
        self.search.avoided.retain(|_, until| *until > view.tick);
        let mut free: Vec<_> = groups.iter().filter(|g| !g.siege(view)).collect();
        free.sort_by_key(|g| {
            let leader = g.members[0];
            (
                self.relieve_until.contains_key(&leader)
                    || self
                        .rested_scouts
                        .get(&leader)
                        .is_some_and(|&until| until > view.tick),
                g.members.len() == 1,
                g.members.len(),
                leader,
            )
        });
        for group in free.into_iter().take(3) {
            let Some(at) = survey::destination(view, &group.at, &self.search.avoided) else {
                continue;
            };
            self.search.probe = Some(Probe {
                leader: group.members[0],
                gap: distance(&group.at, &at).isqrt(),
                at: at.clone(),
                advanced: view.tick,
            });
            self.issue(view, group, Task::Scout(at), result, issued);
            return true;
        }
        false
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Route, objective_tests::district_scene, strategy::Operation};
    use super::super::{BTreeSet, CombatStance, Field, Intent, SimCommand};
    use super::*;

    #[test]
    fn the_sweep_excludes_committed_companies_and_changes_a_blocked_bearing() {
        let engine = district_scene();
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.treaty_remaining_ticks = 0;
        view.visible_enemies.clear();
        view.regiments.clear();
        let foot = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        let troop = |id, x, y| {
            let mut unit = foot.clone();
            unit.id = id;
            unit.regiment_id = None;
            unit.x = x;
            unit.y = y;
            unit.stance = CombatStance::Defensive;
            unit.action = super::super::EntityActionState::Idle;
            unit
        };
        view.own_entities = vec![
            troop(101, 3500, 4500),
            troop(102, 4500, 14500),
            troop(103, 15500, 14500),
            troop(104, 16500, 14500),
            troop(105, 17500, 4500),
            troop(106, 16500, 4500),
        ];
        view.own_entities[4].stance = CombatStance::NoAttack;
        let regions = view.regions.as_mut().unwrap();
        regions.truncate(1);
        regions[0].controller_player_id = Some(0);
        regions[0].owner_player_id = Some(1);
        regions[0].occupied_value_permille = Some(500);
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .total_regions = 2;
        view.fog = (0..view.map_width * view.map_height)
            .map(|i| {
                if i % view.map_width <= 19 && i / view.map_width <= 19 {
                    2
                } else {
                    0
                }
            })
            .collect::<Vec<_>>()
            .into();
        let plan = |army: &mut Orders, v: &PlayerView| {
            army.decide(
                v,
                &engine.world().regiments.as_ref().unwrap().rules,
                Intent {
                    operation: Some(Operation::Breakout),
                    route: Some(Route::Diplomacy),
                    ..Intent::default()
                },
                false,
                &Default::default(),
                Field {
                    reserved: &BTreeSet::from([106]),
                    coordinated: true,
                    trade_priority: false,
                    blockers: Some(&[]),
                    reserve_columns: 2,
                },
            )
        };
        let mut orders = Orders::default();
        let commands = plan(&mut orders, &view);
        assert!(
            commands
                .iter()
                .any(|c| matches!(c,SimCommand::Move{entity_ids,..} if entity_ids==&[103,104]))
        );
        assert!(matches!(orders.issued[&101].task, Task::Guard(_)));
        let first = orders.search.probe.as_ref().unwrap().at.clone();
        view.tick += 10 * SIM_TPS;
        plan(&mut orders, &view);
        assert_eq!(orders.search.probe.as_ref().unwrap().at, first);
        view.tick += 11 * SIM_TPS;
        plan(&mut orders, &view);
        let relief = orders.search.probe.as_ref().unwrap();
        assert_eq!(relief.leader, 102);
        assert!(distance(&relief.at, &first) > 3000_i64.pow(2));
        assert!(matches!(orders.issued[&101].task, Task::Guard(_)));
    }
}
