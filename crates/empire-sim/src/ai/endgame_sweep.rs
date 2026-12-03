use super::siege;
use crate::ai::battlefield::{distance_to_point, movement_speed, square};
use crate::ai::scout_memory::position;
use crate::ai::{MarchOrder, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro};
use crate::engine::VisibleEntityView as Unit;
use crate::math::dist_milli;
use empire_contracts::generated::{FormationType, Vec2i};
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct EndgameSweep {
    patrols: Vec<Patrol>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Patrol {
    ids: Vec<u32>,
    destination: Option<(Vec2i, u32)>,
}

impl EndgameSweep {
    pub fn release(&mut self, deployed: &mut BTreeSet<u32>) {
        for patrol in self.patrols.drain(..) {
            deployed.extend(patrol.ids);
        }
    }

    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        orders: &mut UnitMicro,
        force: &[&Unit],
        home: &Unit,
    ) {
        if frame.rules.micro_depth == 0 || frame.army.len() < 8 {
            self.patrols.clear();
            return;
        }
        let living: BTreeMap<_, _> = force
            .iter()
            .copied()
            .filter(|u| budget.available(u.id) && !siege(frame, u))
            .map(|u| (u.id, u))
            .collect();
        for patrol in &mut self.patrols {
            patrol.ids.retain(|id| living.contains_key(id));
        }
        self.patrols.retain(|p| p.ids.len() >= 2);
        let speed = |u: &Unit| frame.definition(u).map_or(0, movement_speed);
        let taken: BTreeSet<_> = self
            .patrols
            .iter()
            .flat_map(|p| p.ids.iter().copied())
            .collect();
        let mut reserve: Vec<_> = living
            .values()
            .copied()
            .filter(|u| !taken.contains(&u.id))
            .collect();
        reserve.sort_by_key(|u| (Reverse(speed(u)), u.id));
        let wanted = 4.min(living.len() / 2);
        while self.patrols.len() < wanted && reserve.len() >= 2 {
            let count = (reserve.len() / (wanted - self.patrols.len())).clamp(2, 5);
            self.patrols.push(Patrol {
                ids: reserve.drain(..count).map(|u| u.id).collect(),
                destination: None,
            });
        }
        let tick = frame.view.tick;
        for patrol in &mut self.patrols {
            let group: Vec<_> = patrol.ids.iter().map(|id| living[id]).collect();
            let lead = group[0];
            if patrol.destination.as_ref().is_some_and(|(point, until)| {
                tick < *until && distance_to_point(lead, point) > square(1800)
            }) {
                continue;
            }
            let Some(next) = memory.frontier(tick, &position(lead), &position(home)) else {
                continue;
            };
            if !orders.move_units(
                frame,
                budget,
                &group,
                MarchOrder {
                    key: &format!("sweep-{}", next.sector),
                    target: &next.point,
                    assault: true,
                    formation: FormationType::Line,
                    interval: 80,
                },
            ) {
                continue;
            }
            let travel = dist_milli(lead.x, lead.y, next.point.x, next.point.y);
            let pace = i64::from(group.iter().map(|u| speed(u)).min().unwrap_or(1).max(1));
            let ticks = (travel + pace - 1) / pace;
            patrol.destination = Some((next.point, tick + 100 + 2 * ticks as u32));
            memory.record_destination(next.sector, tick);
        }
    }
}
