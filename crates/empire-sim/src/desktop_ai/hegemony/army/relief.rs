//! A failed approach need not invalidate the whole campaign.
use super::{BTreeMap, Group, Issued, Orders, PlayerView, SIM_TPS, Task, distance, realm_holds};

impl Orders {
    pub(super) fn review_capture(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        issued: &BTreeMap<u32, Issued>,
    ) {
        self.resume_capture.retain(|_, ready| view.tick < *ready);
        self.relieve_until.retain(|_, ready| view.tick < *ready);
        let Some(attempt) = &mut self.capture else {
            return;
        };
        let region = view
            .regions
            .as_deref()
            .unwrap_or_default()
            .iter()
            .find(|region| region.id == attempt.region);
        // An old friendly mark is exactly what a recovery patrol verifies.
        // Preserve its no-progress timer until we actually see the flag.
        if region.is_none_or(|r| {
            realm_holds(view, r) && view.is_visible(r.capture_tile.x, r.capture_tile.y)
        }) {
            self.capture = None;
            return;
        }
        let sent = groups.iter().filter(|group| {
            issued.get(&group.members[0]).is_some_and(|prior| {
                matches!(&prior.task, Task::Take { region, .. } if *region == attempt.region)
            })
        });
        let gap = sent
            .clone()
            .map(|group| distance(&group.at, &attempt.at).isqrt())
            .min();
        let progress = region
            .and_then(|region| region.capture.as_ref())
            .filter(|capture| capture.player_id == Some(view.player_id))
            .map_or(0, |c| c.progress_permille);
        if progress > attempt.best_progress {
            attempt.best_progress = progress;
            attempt.started = view.tick;
            attempt.stalled_since = None;
        } else if gap.is_some_and(|d| attempt.best_gap.is_none_or(|old| d + 500 < old)) {
            attempt.best_gap = gap;
            attempt.stalled_since = None;
        } else {
            attempt.stalled_since.get_or_insert(view.tick);
        }
        // Stop repeatedly giving *different* flags to a column that
        // cannot get out of the same street. Leave it eligible for home
        // defence and for operations without an alternative.
        let stalled = attempt
            .stalled_since
            .is_some_and(|tick| view.tick - tick >= 20 * SIM_TPS);
        if stalled {
            for group in sent {
                let engaged = group.members.iter().any(|id| {
                    view.own_entities
                        .binary_search_by_key(id, |e| e.id)
                        .is_ok_and(|i| {
                            view.own_entities[i].action == super::EntityActionState::Attacking
                        })
                });
                if !engaged && distance(&group.at, &attempt.at) > 10_000_i64.pow(2) {
                    for &id in &group.members {
                        self.relieve_until.insert(id, view.tick + 90 * SIM_TPS);
                    }
                }
            }
        }
        if stalled || view.tick - attempt.started >= 90 * SIM_TPS {
            self.resume_capture
                .insert(attempt.region.clone(), view.tick + 60 * SIM_TPS);
            self.capture = None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Route, objective_tests::district_scene};
    use super::super::{BTreeSet, Field, Intent, Orders, Task};
    #[test]
    fn prefer_a_fresh_column_but_keep_the_last_resort_and_home_reserve() {
        let engine = district_scene();
        let mut view = engine.world().player_view(0).unwrap();
        view.own_entities.retain(|e| e.def_id == "militia");
        let leader = &mut view.own_entities[0];
        leader.regiment_id = None;
        leader.x = 11_500;
        leader.y = 4_500;
        let id = leader.id;
        let mut spare = leader.clone();
        spare.id = 70001;
        spare.y = 15_500;
        view.own_entities.push(spare);
        view.regiments.clear();
        view.visible_enemies.clear();
        let regions = view.regions.as_mut().unwrap();
        regions[0].controller_player_id = Some(0);
        regions[0].owner_player_id = Some(0);
        regions[1].controller_player_id = Some(1);
        regions[1].owner_player_id = Some(1);
        let decide = |stalled, hold| {
            let mut orders = Orders::default();
            orders.relieve_until.insert(id, view.tick + 500);
            let mut reserved = BTreeSet::new();
            if hold {
                reserved.insert(70001);
            }
            orders.decide(
                &view,
                &engine.world().regiments.as_ref().unwrap().rules,
                Intent {
                    route: Some(Route::Diplomacy),
                    rival: Some(1),
                    intercept: true,
                    stalled,
                    ..Intent::default()
                },
                false,
                &Default::default(),
                Field {
                    blockers: Some(&[]),
                    reserved: &reserved,
                    trade_priority: false,
                    reserve_columns: 2,
                    coordinated: false,
                },
            );
            orders
                .issued
                .iter()
                .find_map(|(&k, v)| matches!(v.task, Task::Take { .. }).then_some(k))
        };
        for stalled in [false, true] {
            assert_eq!(decide(stalled, false), Some(70001));
            assert_eq!(decide(stalled, true), Some(id));
        }
    }
}
