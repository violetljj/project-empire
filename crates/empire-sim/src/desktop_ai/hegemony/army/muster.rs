//! A wave is measured in time to contact, not in orders issued on one tick.
//! Both the field army and the council reserve use the same release decision.
use super::super::objectives::pressure;
use super::{
    Deserialize, Group, Orders, PlayerView, SIM_TPS, Serialize, Task, Vec2i, conquest::at_wall,
    distance, point,
};
use crate::engine::VisibleEntityView;

const TOGETHER: i64 = 3 * SIM_TPS as i64;
const WAIT: u32 = 8 * SIM_TPS;
const WAVE: i64 = TOGETHER + WAIT as i64;

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Rally {
    target: u32,
    leader: u32,
    at: Vec2i,
    until: u32,
}

pub(super) struct Battery {
    pub target: u32,
    first: i64,
    holding: Option<u32>,
}

// An optimistic estimate, not knowledge of a path through the fog. Only
// compare arrivals at the same objective; actual wall contact overrides it.
pub(super) fn eta(view: &PlayerView, g: &Group, at: &Vec2i) -> i64 {
    let Some((speed, reach)) = g.mobility(view) else {
        return i64::MAX;
    };
    (distance(&g.at, at).isqrt() - reach).max(0) / speed
}

pub(super) fn in_wave(first: i64, arrival: i64) -> bool {
    arrival <= first.saturating_add(WAVE)
}

impl Orders {
    pub(super) fn battery(
        &mut self,
        view: &PlayerView,
        target: &VisibleEntityView,
        engines: &[&Group],
        screen: &[&Group],
        urgent: bool,
    ) -> Option<Battery> {
        let at = point(target);
        let mut arrivals = engines
            .iter()
            .map(|&g| (eta(view, g, &at), g))
            .collect::<Vec<_>>();
        arrivals.sort_unstable_by_key(|(time, g)| (*time, g.members[0]));
        let &(first, lead) = arrivals.first()?;
        let leader = lead.members[0];
        // A detached rear echelon never delays a breach. A single engine
        // can also wait for its screen, but not for a third engine once
        // two can already hit together.
        let late = |time| time > first.saturating_add(TOGETHER) && in_wave(first, time);
        let partner = lead.members.len() == 1 && arrivals.get(1).is_some_and(|(t, _)| late(*t));
        let uncovered = screen
            .iter()
            .map(|g| eta(view, g, &at))
            .min()
            .is_some_and(late);
        let gather = !urgent
            && (partner || uncovered)
            && target.hp > target.max_hp / 3
            && (9_000_i64.pow(2)..=18_000_i64.pow(2)).contains(&distance(&lead.at, &at))
            && pressure(view, &lead.at) == 0
            && !engines.iter().any(|g| at_wall(view, g, target));
        // Hold on the lead engine's own traversable tile. Never pull it
        // backwards, renew a timeout on a roster change, or stop in combat.
        self.rally = self.rally.take().filter(|r| r.target == target.id);
        let holding = if gather {
            let r = self.rally.get_or_insert_with(|| Rally {
                target: target.id,
                leader,
                at: lead.at.clone(),
                until: view.tick.saturating_add(WAIT),
            });
            (r.leader == leader
                && view.tick < r.until
                && distance(&lead.at, &r.at) <= 1500_i64.pow(2))
            .then_some(leader)
        } else {
            None
        };
        if holding.is_none()
            && let Some(r) = &mut self.rally
        {
            r.until = r.until.min(view.tick);
        }
        Some(Battery {
            target: target.id,
            first,
            holding,
        })
    }

    pub(super) fn engine_task(
        &self,
        view: &PlayerView,
        g: &Group,
        target: &VisibleEntityView,
        approach: &Vec2i,
        battery: &Battery,
    ) -> Task {
        if at_wall(view, g, target) {
            return Task::Raid(target.id);
        }
        if battery.holding == Some(g.members[0])
            && let Some(r) = &self.rally
        {
            return Task::Muster(r.at.clone());
        }
        if battery.holding.is_some() || !in_wave(battery.first, eta(view, g, &point(target))) {
            return Task::Advance(approach.clone());
        }
        Task::Raid(target.id)
    }
}
