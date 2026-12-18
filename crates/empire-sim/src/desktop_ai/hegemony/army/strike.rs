use super::super::{
    Route,
    objectives::{land_near, opposition, stronghold},
};
use super::{
    BTreeMap, EntityActionState, Group, Intent, Issued, Orders, PlayerView, SIM_TPS, Tactical,
    Task, Vec2i, distance, point, tagged,
};

impl Orders {
    pub(super) fn rotate_scouts(
        &mut self,
        view: &PlayerView,
        groups: &mut Vec<Group>,
        issued: &BTreeMap<u32, Issued>,
    ) {
        self.rested_scouts.retain(|_, until| *until > view.tick);
        for (&leader, order) in issued {
            if matches!(order.task, Task::Scout(_))
                && view.tick.saturating_sub(order.tick) >= super::RETRY
                && let Some(group) = groups.iter().find(|g| g.members[0] == leader)
                && order
                    .at
                    .as_ref()
                    .is_some_and(|from| distance(from, &group.at) < 500_i64.pow(2))
            {
                // A blocked scout need not monopolise every reconnaissance
                // window. Offer another column a chance to take a different bank.
                self.rested_scouts.insert(leader, view.tick + 18 * SIM_TPS);
            }
        }
        groups.retain(|g| !g.siege(view) && !self.rested_scouts.contains_key(&g.members[0]));
    }

    pub(super) fn pursue_convoy(
        &mut self,
        view: &PlayerView,
        intent: Intent,
        objective: Option<(Task, Vec2i)>,
    ) -> Option<(Task, Vec2i)> {
        let Some(rival) = intent
            .rival
            .filter(|_| intent.intercept && intent.route == Some(Route::Economy))
        else {
            self.convoy = None;
            return objective;
        };
        if let Some((Task::Raid(id), at)) = &objective
            && view
                .visible_enemies
                .iter()
                .any(|e| e.id == *id && e.action == EntityActionState::Trading)
        {
            self.convoy = Some((rival, at.clone(), view.tick));
            return objective;
        }
        if let Some((owner, at, seen)) = &self.convoy
            && *owner == rival
            && view.tick.saturating_sub(*seen) < 12 * SIM_TPS
            && !view.is_visible(at.x.div_euclid(1000), at.y.div_euclid(1000))
        {
            // Follow a sighting only to the last observed tile. Do not send
            // AttackTarget with an unseen entity id, nor predict its route.
            return Some((Task::Advance(at.clone()), at.clone()));
        }
        self.convoy = None;
        objective
    }

    pub(super) fn breach(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        intent: Intent,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        let Some(rival) = intent.rival else {
            return;
        };
        let Some(engine) = groups
            .iter()
            .find(|g| g.siege(view) && !result.claimed.contains(&g.members[0]))
        else {
            return;
        };
        let commercial = intent.route == Some(Route::Economy);
        let fort = view
            .visible_enemies
            .iter()
            .filter(|e| opposition(view, e.owner_id, rival))
            .filter(|e| {
                if commercial {
                    e.hp > 0 && e.is_complete && tagged(view, &e.def_id, "market")
                } else {
                    stronghold(view, e)
                        && (view.conquest
                            || self.sighting.is_none()
                            || !tagged(view, &e.def_id, "town_center"))
                }
            })
            .min_by_key(|e| {
                let committed = issued
                    .get(&engine.members[0])
                    .is_some_and(|prior| prior.task == Task::Raid(e.id));
                (
                    distance(&engine.at, &point(e)).isqrt()
                        - if committed { 12_000 } else { 0 }
                        - if tagged(view, &e.def_id, "town_center") {
                            5_000
                        } else {
                            0
                        },
                    e.id,
                )
            });
        let Some(fort) = fort else {
            return;
        };
        self.issue(view, engine, Task::Raid(fort.id), result, issued);
        // A spare line unit screens the engines. Never redirect the only
        // available interception column away from its flag or a live convoy.
        if !intent.intercept
            && !commercial
            && let Some(screen) = groups
                .iter()
                .filter(|g| !result.claimed.contains(&g.members[0]) && !g.siege(view))
                .filter(|g| distance(&g.at, &engine.at) <= 12_000_i64.pow(2))
                .min_by_key(|g| (distance(&g.at, &point(fort)), g.members[0]))
        {
            self.issue(
                view,
                screen,
                Task::Advance(land_near(view, &point(fort), false)),
                result,
                issued,
            );
        }
    }
}
