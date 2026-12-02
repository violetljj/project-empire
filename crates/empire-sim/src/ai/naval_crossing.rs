//! Board, sail and unload using observed passengers and the normal garrison commands.
use super::{
    Action, Expedition, Landings, OrderBudget, Phase, SimCommand, TacticalFrame, Unit, Vec2i,
    distance, gap, hidden,
};
use crate::{ai::has_tag, math::dist_milli};

impl Landings {
    pub(super) fn press(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        let Some(op) = &mut self.beachhead else {
            return;
        };
        let troops: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|u| op.ids.contains(&u.id))
            .collect();
        let Some(&lead) = troops.first().filter(|_| frame.view.tick < op.until) else {
            self.beachhead = None;
            return;
        };
        let target = frame
            .view
            .visible_enemies
            .iter()
            .filter(|e| {
                e.owner_id != -1
                    && frame
                        .enemy_definition(e)
                        .is_some_and(|d| !has_tag(d, "ship"))
                    && gap(e, lead) <= 11000
            })
            .min_by_key(|e| {
                (
                    !frame
                        .enemy_definition(e)
                        .is_some_and(|d| d.gatherer.is_some()),
                    gap(e, lead),
                    e.id,
                )
            });
        let id = target.map(|u| u.id);
        if let Some(t) = target {
            let distance = gap(t, lead);
            if op.aim != id || distance + 600 < op.gap || t.hp < op.target_hp {
                op.until = frame.view.tick + 420;
                op.gap = distance;
            }
            op.target_hp = t.hp;
        }
        let tick = i64::from(frame.view.tick);
        if op.aim != id || tick - op.last >= 80 {
            let entity_ids: Vec<_> = troops
                .iter()
                .filter(|u| budget.available(u.id))
                .map(|u| u.id)
                .collect();
            if !entity_ids.is_empty() {
                let player_id = frame.view.player_id;
                let command = if let Some(target_entity_id) = id {
                    SimCommand::AttackTarget {
                        player_id,
                        queued: None,
                        entity_ids,
                        target_entity_id,
                    }
                } else {
                    SimCommand::AttackMove {
                        player_id,
                        queued: None,
                        entity_ids,
                        target: op.goal.clone(),
                        formation: None,
                        line_end: None,
                        facing_milli_deg: None,
                    }
                };
                if budget.issue(command, None) {
                    op.aim = id;
                    op.last = tick;
                }
            }
        }
        budget.hold(&troops.iter().map(|u| u.id).collect::<Vec<_>>());
    }
}

impl Expedition {
    pub(super) fn board(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        ship: &Unit,
        troops: &[&Unit],
    ) {
        let now = i64::from(frame.view.tick);
        let speed = |u: &Unit| {
            frame
                .definition(u)
                .and_then(|d| d.locomotion.as_ref())
                .map_or(0, |m| m.speed_milli_per_tick)
        };
        for &u in troops {
            if gap(u, ship)
                <= 2400 + i64::from(frame.rules.cadence) * i64::from(speed(u) + speed(ship))
            {
                self.at_hatch.insert(u.id);
            } else {
                self.at_hatch.remove(&u.id);
            }
        }
        // Disappearing from sight can mean death. Require a prior boarding
        // order, a sighting at the hatch and the matching hidden population.
        let aboard: Vec<_> = self
            .chosen
            .iter()
            .copied()
            .filter(|id| {
                self.ordered.contains(id)
                    && self.at_hatch.contains(id)
                    && !troops.iter().any(|u| u.id == *id)
            })
            .collect();
        let mut costs: Vec<_> = aboard.iter().map(|id| self.costs[id]).collect();
        costs.sort_unstable();
        if aboard.len() >= 4
            && hidden(frame) >= self.initial_population + costs.iter().take(4).sum::<i32>()
        {
            self.chosen = aboard;
            self.phase = Phase::Cross;
            self.last = -10_000;
            self.best_gap = i64::MAX;
            self.progress = frame.view.tick;
            return;
        }
        if frame.view.tick - self.progress > 500 {
            self.phase = Phase::Abort;
            self.last = -10_000;
            self.progress = frame.view.tick;
            return;
        }
        if troops.is_empty() {
            return;
        }
        if aboard.is_empty()
            && distance(ship, &self.launch) > 2100
            && now - self.last >= 65
            && (ship.action != Action::Moving || self.last < 0)
            && budget.issue(voyage(frame.view.player_id, ship.id, &self.launch), None)
        {
            self.last = now;
        }
        if now - self.last < 25 {
            return;
        }
        let walkers: Vec<_> = troops
            .iter()
            .filter(|u| {
                budget.available(u.id)
                    && (!self.ordered.contains(&u.id) || u.action != Action::Moving)
            })
            .map(|u| u.id)
            .collect();
        if !walkers.is_empty()
            && budget.issue(
                SimCommand::Garrison {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: walkers.clone(),
                    building_id: ship.id,
                },
                None,
            )
        {
            self.ordered.extend(walkers);
            self.last = now;
        }
    }
    pub(super) fn cross(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        ship: &Unit,
    ) {
        let gap = distance(ship, &self.target);
        if gap + 450 < self.best_gap {
            self.best_gap = gap;
            self.progress = frame.view.tick;
        }
        if 2 * gap < dist_milli(self.launch.x, self.launch.y, self.target.x, self.target.y)
            || frame.view.tick - self.progress >= 140
        {
            self.phase = Phase::Land;
            self.last = -10_000;
            self.progress = frame.view.tick;
        } else if i64::from(frame.view.tick) - self.last >= 100
            && (self.last < 0 || ship.action != Action::Moving)
            && budget.issue(voyage(frame.view.player_id, ship.id, &self.target), None)
        {
            self.last = i64::from(frame.view.tick);
        }
    }
}
fn voyage(player_id: i32, ship: u32, goal: &Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id,
        queued: None,
        entity_ids: vec![ship],
        target: goal.clone(),
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}
