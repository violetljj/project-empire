//! Standard victory: a surplus field company can screen a siege without
//! diverting the guards or the main force racing for a district.
use super::super::objectives::{opposition, pressure};
use super::{
    BTreeMap, Group, Intent, Issued, Orders, PlayerView, SIM_TPS, Tactical, Task, Vec2i,
    conquest::{Sighting, at_wall},
    distance, land_near, point, tagged, threatened_town,
};
use crate::engine::VisibleEntityView;
use empire_contracts::generated::DiplomaticStance;

mod siege;
#[cfg(test)]
mod tests;

const MEMORY: u32 = 20 * SIM_TPS;

fn stand_down(view: &PlayerView, remaining: Option<i32>) -> bool {
    remaining.is_some_and(|t| t <= 45 * SIM_TPS as i32) || threatened_town(view).is_some()
}

impl Orders {
    pub(super) fn standard_front(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        intent: Intent,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        let remaining = view
            .hegemony_countdowns
            .iter()
            .filter(|c| intent.intercept && Some(c.player_id) == intent.rival)
            .flat_map(|c| [c.economy, c.diplomacy])
            .flatten()
            .min();
        // A breach of the opponent's exchange is part of the interception,
        // not permission to start an unrelated siege of their town.
        let commercial =
            intent.rival.is_some() && intent.route == Some(super::super::Route::Economy);
        if commercial {
            self.sighting = None;
            if !result.coordinated {
                self.breach(view, groups, intent, result, issued);
                return;
            }
        }
        if stand_down(view, if commercial { None } else { remaining }) {
            self.sighting = None;
            return;
        }
        // A brief lead on our own road can erase the campaign slot. It
        // cannot authorize a new target, but need not recall a live escort.
        let Some(rival) = intent
            .rival
            .or_else(|| self.sighting.as_ref().map(|s| s.owner))
        else {
            return;
        };
        if view.treaty_remaining_ticks > 0
            || !opposition(view, rival, rival)
            || view.diplomacy.get(&rival) != Some(&DiplomaticStance::Enemy)
        {
            self.sighting = None;
            return;
        }
        let town = if commercial {
            None
        } else {
            self.town_target(view, rival)
        };
        if result.coordinated {
            self.concentrate(view, groups, intent, town, result, issued);
            return;
        }
        // Don't let a failed strength check fall through to an unescorted
        // raid on that very same town. Other fort/market breaches stay valid.
        if !town.is_some_and(|target| self.screen_town(view, groups, target, result, issued)) {
            self.breach(view, groups, intent, result, issued);
        }
    }

    fn town_target<'a>(
        &mut self,
        view: &'a PlayerView,
        rival: i32,
    ) -> Option<(Vec2i, Option<&'a VisibleEntityView>)> {
        let visible = view
            .visible_enemies
            .iter()
            .filter(|e| {
                e.owner_id == rival
                    && e.hp > 0
                    && e.is_complete
                    && e.garrisoned_in_id.is_none()
                    && tagged(view, &e.def_id, "town_center")
            })
            .min_by_key(|e| {
                (
                    !self
                        .sighting
                        .as_ref()
                        .is_some_and(|s| s.owner == rival && s.at == point(e)),
                    e.id,
                )
            });
        if let Some(town) = visible {
            self.sighting = Some(Sighting {
                owner: rival,
                at: point(town),
                seen: view.tick,
            });
        }
        let last = self.sighting.as_ref()?;
        if last.owner != rival
            || view.tick.saturating_sub(last.seen) >= MEMORY
            || visible.is_none()
                && view.is_visible(last.at.x.div_euclid(1000), last.at.y.div_euclid(1000))
        {
            self.sighting = None;
            return None;
        }
        Some((last.at.clone(), visible))
    }

    fn screen_town(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        (at, visible): (Vec2i, Option<&VisibleEntityView>),
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        let free = groups
            .iter()
            .filter(|g| !result.claimed.contains(&g.members[0]));
        let Some(engine) = free
            .clone()
            .filter(|g| g.siege(view))
            .min_by_key(|g| (distance(&g.at, &at), g.members[0]))
        else {
            return false;
        };
        let field = free.filter(|g| !g.siege(view));
        let available = field.clone().map(|g| g.members.len()).sum::<usize>();
        if available <= pressure(view, &at) as usize || available < 4 {
            return false;
        }
        let approach = Task::Advance(land_near(view, &at, false));
        let order = visible.map_or_else(|| approach.clone(), |e| Task::Raid(e.id));
        // All guard / trade / withdrawal reservations have already run. Leave
        // at least half the line and every active capture to the flag planner.
        let continuing = |group: &Group| {
            issued
                .get(&group.members[0])
                .is_some_and(|p| p.task == approach || p.task == order)
        };
        let Some(escort) = field
            .filter(|g| {
                let prior = issued.get(&g.members[0]);
                g.members.len() >= 2
                    && g.members.len() * 2 <= available
                    && !prior.is_some_and(|p| matches!(p.task, Task::Take { .. } | Task::Guard(_)))
                    && (distance(&g.at, &engine.at) <= 12_000_i64.pow(2) || continuing(g))
            })
            .min_by_key(|g| (!continuing(g), distance(&g.at, &at), g.members[0]))
        else {
            return false;
        };
        let screen = if visible.is_some_and(|target| at_wall(view, escort, target)) {
            order.clone()
        } else {
            approach
        };
        self.issue(view, engine, order, result, issued);
        self.issue(view, escort, screen, result, issued);
        true
    }
}
