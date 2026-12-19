//! Assign mobile columns to districts after home, escort and guard claims.
//! The first column must be able to stop on a flag. Extra troops screen it
//! only if there is opposition; an empty flag cannot be taken faster by a mob.
use super::super::{
    objectives::{capture, district_order, opposition, pressure, trade_interest},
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

fn objectives<'a>(
    view: &'a PlayerView,
    intent: Intent,
    delayed: &BTreeMap<String, u32>,
) -> Vec<Objective<'a>> {
    let mut result = Vec::new();
    for site in view.regions.iter().flatten() {
        if delayed.contains_key(&site.id) {
            continue;
        }
        let tile = &site.capture_tile;
        let at = capture(site);
        let defend = realm_holds(view, site);
        let enemy = site.controller_player_id.is_some_and(|owner| {
            intent
                .rival
                .is_some_and(|rival| opposition(view, owner, rival))
        });
        let free = site.controller_player_id.is_none() && site.owner_player_id.is_none();
        if !defend && ((!free && !enemy) || intent.operation == Some(Operation::Bank)) {
            continue;
        }
        let opposition = pressure(view, &at) as usize;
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
        let mut value = if defend {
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
        if free && trade_interest(view, site) {
            value += 9;
        }
        result.push(Objective {
            site,
            value: value * 1000,
            pressure: opposition,
            defend,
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
        }
        if engaged && !primary {
            self.capture = None;
        }
        engaged
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::*;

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
