//! A formation offset can land in a walkable but disconnected courtyard.
//! Only a failed march pays for the extra origin-side query.
use super::*;

pub(super) fn outside(
    nav: &NavGrid,
    fields: &mut FlowFieldCache,
    order: &mut MarchOrder,
    position: &Vec2i,
    reserved: &[Reservation],
    retreat: &[ChokePassage],
) -> Option<Vec<Vec2i>> {
    let p = order.profile;
    let from = fields.get(nav, position, p.mask, p.team)?;
    if from.distance(nav, &order.goal) >= 0 || from.distance(nav, position) < 0 {
        return None;
    }
    let goal = free_berth(
        nav,
        order.goal.clone(),
        p,
        reserved,
        Some(from),
        retreat,
        true,
    )?;
    // 'from' only proves connectivity. Never steer toward our starting tile;
    // the normal pathfinder must still certify the full swept radius.
    let path = plan_route(nav, position, &goal, p, None);
    if path.is_empty() {
        return None;
    }
    order.goal = goal;
    Some(path)
}

impl MarchPlanner {
    pub(super) fn divert(
        &mut self,
        nav: &NavGrid,
        id: u32,
        position: &Vec2i,
    ) -> Option<Vec<Vec2i>> {
        let current = self.orders.get(&id)?;
        let reserved: Vec<_> = self
            .orders
            .values()
            .filter_map(|other| {
                let other = other.after_passage.as_ref().map_or(other, |(_, next)| next);
                (other.serial != current.serial
                    && other.group.id == current.group.id
                    && other.profile.mask == current.profile.mask)
                    .then(|| Reservation {
                        point: other.goal.clone(),
                        radius: other.profile.radius,
                    })
            })
            .collect();
        outside(
            nav,
            &mut self.fields,
            self.orders.get_mut(&id)?,
            position,
            &reserved,
            &[],
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::{LAND, clear_sweep};
    use empire_contracts::{
        generated::RulesetId,
        map::{MapDocument, TerrainType},
    };

    fn yard() -> NavGrid {
        let mut nav = NavGrid::for_ruleset(
            &MapDocument {
                format_version: 1,
                id: "courtyard".into(),
                name: "Market yard".into(),
                template_id: "open_plains".into(),
                seed: 1,
                width: 24,
                height: 24,
                elevation: vec![0; 576],
                terrain: vec![TerrainType::Grass; 576],
                player_starts: Vec::new(),
                placements: Vec::new(),
                territory: None,
                bridges: None,
                triggers: Vec::new(),
            },
            Some(RulesetId::DesktopV1),
        );
        for (x, y, w, h) in [
            (11, 8, 7, 1),
            (11, 14, 7, 1),
            (17, 9, 1, 5),
            (11, 9, 1, 2),
            (11, 12, 1, 2),
        ] {
            nav.stamp_obstacle(x, y, w, h, 1, None);
        }
        nav
    }

    #[test]
    fn a_closed_court_redistributes_only_stranded_slots_on_issue_or_repath() {
        let units = [1, 2, 3].map(|id| MarchUnit {
            id,
            position: tile_center(4, 9 + id as i32),
            rank: 0,
            mask: LAND,
            radius: 270,
            on_march: false,
        });
        let request = || MarchRequest {
            target: tile_center(14, 11),
            formation: FormationType::Box,
            attack_move: true,
            team: 0,
            facing: None,
            deployment: None,
        };
        let mut nav = yard();
        let mut planner = MarchPlanner::default();
        let through = planner.issue(&nav, &units, request());
        assert!(
            through
                .iter()
                .all(|i| i.goal.x > 12000 && i.route.as_ref().is_some_and(|r| !r.is_empty()))
        );
        nav.stamp_obstacle(11, 11, 1, 1, 1, None);
        let outside = |p: &Vec2i| !(11000..18000).contains(&p.x) || !(8000..15000).contains(&p.y);
        for unit in &units {
            let path = planner.refresh(&nav, unit.id, &unit.position).unwrap();
            let goal = &planner.orders[&unit.id].goal;
            assert_eq!(path.last(), Some(goal));
            assert!(outside(goal), "still in the sealed yard at {goal:?}");
        }
        let mut occupied = Vec::new();
        for (unit, issue) in units.iter().zip(planner.issue(&nav, &units, request())) {
            let path = issue.route.unwrap();
            assert_eq!(path.last(), Some(&issue.goal));
            assert!(outside(&issue.goal) && !occupied.contains(&issue.goal));
            let mut from = &unit.position;
            for to in &path {
                assert!(clear_sweep(
                    &nav,
                    from,
                    to,
                    planner.orders[&issue.id].profile
                ));
                from = to;
            }
            occupied.push(issue.goal);
        }
    }
}
