//! Assign mobile columns to districts after home, escort and guard claims.
//! The first column must be able to stop on a flag. Extra troops screen it
//! only if there is opposition; an empty flag cannot be taken faster by a mob.
use super::super::{
    objectives::{capture, district_order, opposition, pressure, trade_interest},
    soldier,
    strategy::Operation,
};
use super::{
    BTreeMap, CaptureAttempt, Field, Group, Intent, Issued, Orders, PlayerView, Tactical, Task,
    distance, land_near, realm_holds,
};
use empire_contracts::generated::RegionView;

struct Objective<'a> {
    site: &'a RegionView,
    value: i64,
    pressure: usize,
    defend: bool,
}

// A flag in the fog is a last sighting. Our score tells us that the map
// overstates our control, never which outpost fell. Revisit candidates
// through normal capture orders; a new sighting retires a false alarm.
fn missing_control(view: &PlayerView) -> bool {
    let Some(actual) = view
        .hegemony_progress
        .as_ref()
        .and_then(|progress| progress.diplomacy.controlled_region_milli)
    else {
        return false;
    };
    view.overlord_id.is_none()
        && view
            .regions
            .iter()
            .flatten()
            .filter(|r| realm_holds(view, r))
            .map(|r| r.occupied_value_permille.unwrap_or(1000))
            .sum::<i32>()
            > actual
}

fn objectives<'a>(
    view: &'a PlayerView,
    intent: Intent,
    delayed: &BTreeMap<String, u32>,
) -> Vec<Objective<'a>> {
    let mut result = Vec::new();
    let missing = missing_control(view);
    for site in view.regions.iter().flatten() {
        if delayed.contains_key(&site.id) {
            continue;
        }
        let tile = &site.capture_tile;
        let at = capture(site);
        let own = realm_holds(view, site);
        let ally = site
            .controller_player_id
            .is_some_and(|id| id != view.player_id && view.mutually_allied(id));
        let helping = site
            .capture
            .as_ref()
            .and_then(|c| c.player_id)
            .is_some_and(|id| id != view.player_id && view.mutually_allied(id));
        let defend = own || ally || helping;
        let enemy = site.controller_player_id.is_some_and(|owner| {
            intent
                .rival
                .is_some_and(|rival| opposition(view, owner, rival))
        });
        let free = site.controller_player_id.is_none() && site.owner_player_id.is_none();
        if !defend && ((!free && !enemy) || intent.operation == Some(Operation::Bank)) {
            continue;
        }
        // Work from observed bodies at the flag, not a teammate's orders or
        // private view. An allied column can already cover an empty approach.
        let allies = view
            .allied_entities
            .iter()
            .filter(|a| {
                a.owner_id != view.player_id
                    && view.mutually_allied(a.owner_id)
                    && view.is_visible(a.x.div_euclid(1000), a.y.div_euclid(1000))
                    && distance(&super::super::objectives::point(a), &at) < 6000_i64.pow(2)
                    && soldier(view, a)
            })
            .count();
        let opposition = (pressure(view, &at) as usize).saturating_sub(allies);
        if !own && opposition == 0 && (helping || ally || allies > 0 && !intent.intercept) {
            continue;
        }
        let danger = site
            .capture
            .as_ref()
            .is_some_and(|c| c.contested || c.player_id.is_some_and(|id| id != view.player_id));
        let progress = site
            .capture
            .as_ref()
            .is_some_and(|c| c.player_id == Some(view.player_id) && c.progress_permille > 0);
        let reclaim = site.owner_player_id == Some(view.player_id);
        // Expected swing in control, in tile-equivalent costs. Break a rival
        // clock by denying its known lead, not by attacking its distant base.
        let verify =
            own && missing && view.is_explored(tile.x, tile.y) && !view.is_visible(tile.x, tile.y);
        let mut value = if verify {
            54
        } else if defend {
            if !danger && opposition == 0 {
                continue;
            }
            if intent.operation == Some(Operation::Secure) {
                64
            } else {
                40
            }
        } else if reclaim {
            54
        } else if enemy {
            if intent.intercept { 48 } else { 28 }
        } else if view.is_explored(tile.x, tile.y) {
            36
        } else {
            24
        };
        if progress {
            value += 30;
        }
        if trade_interest(view, site) {
            // A discovered station is valuable to both treasuries. Losing it
            // after the first visit is not grounds to forget that value.
            value += if free {
                9
            } else if enemy || defend && opposition > 0 {
                16
            } else {
                0
            };
        }
        result.push(Objective {
            site,
            value: value * 1000,
            pressure: opposition,
            defend: defend && !verify,
        });
    }
    result
}

impl Orders {
    pub(super) fn campaign(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        intent: Intent,
        field: &Field,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        let mut free: Vec<_> = groups.iter().filter(|g| !g.siege(view)).collect();
        let mut targets = objectives(view, intent, &self.resume_capture);
        if field.coordinated {
            // The sentry and its relief have first claim on these companies.
            // Do not send another full wave to an already covered district.
            for target in targets.iter_mut().filter(|o| o.defend) {
                target.pressure = target
                    .pressure
                    .saturating_sub(self.posted(&capture(target.site)));
            }
            targets.retain(|o| !o.defend || o.pressure > 0 || self.posted(&capture(o.site)) == 0);
        }
        let breakout = intent.operation == Some(Operation::Breakout);
        if breakout && targets.is_empty() && self.change_front(view, groups, result, issued) {
            return true;
        }
        let mut engaged = false;
        let mut primary = false;
        let mut columns = field.reserve_columns;
        while columns > 0 && !targets.is_empty() && !free.is_empty() {
            let mut best = None;
            for (i, objective) in targets.iter().enumerate() {
                let at = capture(objective.site);
                for (j, group) in free.iter().enumerate() {
                    let leader = group.members[0];
                    let committed = issued.get(&leader).is_some_and(|prior| match &prior.task {
                        Task::Take { region, .. } => region == &objective.site.id,
                        Task::Advance(goal) => distance(goal, &at) < 4000_i64.pow(2),
                        _ => false,
                    });
                    let gap = distance(&group.at, &at).isqrt();
                    let deficit = objective.pressure.saturating_sub(group.members.len());
                    let cost = gap + deficit as i64 * 3500
                        - objective.value
                        - if committed { 18_000 } else { 0 }
                        + if self.relieve_until.contains_key(&leader) {
                            40_000
                        } else {
                            0
                        };
                    let bid = (cost, objective.site.id.as_str(), leader, i, j);
                    if best.is_none_or(|prior| bid < prior) {
                        best = Some(bid);
                    }
                }
            }
            let Some((_, _, _, i, j)) = best else { break };
            let target = targets.swap_remove(i);
            let group = free.swap_remove(j);
            let at = capture(target.site);
            let mission = if target.defend {
                Task::Advance(land_near(view, &at, false))
            } else {
                let active = self
                    .capture
                    .as_ref()
                    .map(|site| (site.region.as_str(), &site.at));
                district_order(
                    view,
                    target.site,
                    active,
                    field.blockers,
                    intent.intercept,
                    |point| distance(&group.at, point),
                )
                .0
            };
            if !primary && let Task::Take { region, at } = &mission {
                primary = true;
                if self
                    .capture
                    .as_ref()
                    .is_none_or(|site| site.region != *region)
                {
                    self.capture = Some(CaptureAttempt {
                        region: region.clone(),
                        at: at.clone(),
                        started: view.tick,
                        stalled_since: None,
                        best_gap: None,
                        best_progress: 0,
                    });
                }
            }
            self.issue(view, group, mission, result, issued);
            columns -= 1;
            engaged = true;
            let mut need = (target.pressure + 1).saturating_sub(group.members.len());
            if need > 0 && columns > 0 {
                free.sort_by_key(|g| (distance(&g.at, &at), g.members[0]));
                while need > 0 && columns > 0 && !free.is_empty() {
                    let screen = free.remove(0);
                    self.issue(
                        view,
                        screen,
                        Task::Advance(land_near(view, &at, false)),
                        result,
                        issued,
                    );
                    need = need.saturating_sub(screen.members.len());
                    columns -= 1;
                }
            }
            // Concentrate on the best remaining district, without capping
            // its screen or sending the reserve to an unrelated fort.
            if breakout {
                break;
            }
        }
        if engaged && !primary {
            self.capture = None;
        }
        if breakout && engaged {
            self.search.clear();
            return true;
        }
        let supporting = self.reinforce(view, groups, intent, result, issued);
        engaged || supporting
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::super::Vec2i;
    use super::*;

    #[test]
    fn a_missing_half_district_triggers_a_visit_not_a_free_sighting() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let regions = view.regions.as_mut().unwrap();
        for r in &mut *regions {
            r.controller_player_id = Some(0);
            r.capture = None;
        }
        regions[1].occupied_value_permille = Some(500);
        let marker = &regions[1].capture_tile;
        let tile = (marker.y * view.map_width + marker.x) as usize;
        let mut fog = view.fog.to_vec();
        fog[tile] = 1;
        view.fog = fog.clone().into();
        let intent = Intent {
            operation: Some(Operation::Interrupt),
            ..Intent::default()
        };
        let check = |v: &PlayerView| {
            objectives(v, intent, &BTreeMap::new())
                .into_iter()
                .any(|o| o.site.id == "frontier" && !o.defend)
        };
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(1500);
        assert!(!check(&view));
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(1000);
        assert!(check(&view));
        // Exercise the allocator too: an explored, missing flag receives a
        // normal capture order, not a command against a hidden enemy.
        let militia = view
            .own_entities
            .iter_mut()
            .find(|e| e.def_id == "militia")
            .unwrap();
        militia.x = 3500;
        militia.y = 4500;
        let id = militia.id;
        let group = Group {
            members: vec![id],
            at: Vec2i {
                x: militia.x,
                y: militia.y,
            },
            formation: None,
            regiment: None,
        };
        let field = Field {
            blockers: Some(&[]),
            reserved: &Default::default(),
            reserve_columns: 1,
            coordinated: false,
            trade_priority: false,
        };
        let mut orders = Orders::default();
        let mut result = Tactical::default();
        assert!(orders.campaign(
            &view,
            &[group],
            intent,
            &field,
            &mut result,
            &mut BTreeMap::new()
        ));
        assert!(matches!(&orders.issued[&id].task, Task::Take {region,..} if region == "frontier"));
        assert!(result.commands.iter().any(|c| matches!(c,
            super::super::SimCommand::AttackMove {entity_ids, ..} if entity_ids == &[id]
        )));

        fog[tile] = 2;
        view.fog = fog.clone().into();
        assert!(!check(&view));
        fog[tile] = 0;
        view.fog = fog.into();
        assert!(!check(&view));
    }

    #[test]
    fn a_spare_column_takes_a_different_flag_and_respects_failed_approaches() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let mut groups = Vec::new();
        for (i, r) in view.regions.iter_mut().flatten().enumerate() {
            r.controller_player_id = None;
            r.owner_player_id = None;
            groups.push(Group {
                at: capture(r),
                members: vec![10 + i as u32],
                formation: None,
                regiment: None,
            });
        }
        let mut unit = view
            .own_entities
            .iter()
            .find(|u| u.def_id == "militia")
            .unwrap()
            .clone();
        view.own_entities.clear();
        for g in &groups {
            unit.id = g.members[0];
            view.own_entities.push(unit.clone());
        }
        let field = Field {
            blockers: Some(&[]),
            reserved: &Default::default(),
            reserve_columns: 3,
            coordinated: false,
            trade_priority: false,
        };
        let intent = Intent {
            operation: Some(Operation::Expand),
            ..Default::default()
        };
        let mut orders = Orders::default();
        let mut result = Tactical::default();
        assert!(orders.campaign(
            &view,
            &groups,
            intent,
            &field,
            &mut result,
            &mut BTreeMap::new()
        ));
        assert_eq!(result.claimed.len(), 2);
        assert!(matches!(&orders.issued[&10].task, Task::Take {region,..} if region == "home"));
        assert!(matches!(&orders.issued[&11].task, Task::Take {region,..} if region == "frontier"));
        orders
            .resume_capture
            .insert("frontier".into(), view.tick + 60);
        let mut issued = std::mem::take(&mut orders.issued);
        let mut next = Tactical::default();
        orders.campaign(&view, &groups, intent, &field, &mut next, &mut issued);
        assert_eq!(next.claimed.into_iter().collect::<Vec<_>>(), vec![10]);
    }
}
