//! A stalled healthy scout can justify a limited survey of a possible shoreline.
use super::{HarborOptions, HarborSurvey, ScoutPosition, defense_timber};
use crate::ai::{
    BasePlanner, BuildRequest, OrderBudget, TacticalFrame,
    battlefield::{distance_sq, distance_to_point, square},
    has_tag,
    scout_memory::position,
};
use empire_contracts::generated::{EntityActionState, EntityDefFootprintPlacementRule, Vec2i};

impl HarborSurvey {
    pub fn inspect_stalled_scout(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        base: &mut BasePlanner,
        march: Option<(u32, &Vec2i)>,
        yard: &HarborOptions<'_>,
    ) {
        let port = yard.buildings.iter().copied().find(|d| {
            d.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::Coastal)
                && d.production.as_ref().is_some_and(|p| {
                    p.trainable_ids.iter().any(|id| {
                        frame
                            .view
                            .resolved_defs
                            .get(id)
                            .is_some_and(|unit| has_tag(unit, "ship"))
                    })
                })
        });
        let Some(((scout, target), (port, cost))) =
            march.zip(port.and_then(|d| Some((d, d.cost.as_ref()?))))
        else {
            self.coast = None;
            return;
        };
        let tick = frame.view.tick;
        if frame.home.is_none()
            || yard.crisis
            || frame.workers.is_empty()
            || budget.funds().wood < cost.wood + 100
            || tick < self.coast_after
            || frame.own.items().iter().any(|e| {
                e.def_id == port.id || frame.definition(e).is_some_and(|d| has_tag(d, "ship"))
            })
            || frame
                .resources
                .fish()
                .any(|u| frame.definition(u).is_some_and(|d| has_tag(d, "fish")))
        {
            self.coast = None;
            return;
        }
        let Some(&scout) = frame.army.iter().find(|u| {
            u.id == scout
                && u.hp == u.max_hp
                && u.action != EntityActionState::Attacking
                && frame.enemies.items().is_empty()
                && distance_to_point(u, target) >= square(3500)
                && frame
                    .workers
                    .iter()
                    .any(|w| distance_sq(w, u) <= square(18_000))
        }) else {
            self.coast = None;
            return;
        };
        let Some(last) = self
            .coast
            .as_ref()
            .filter(|l| l.id == scout.id && distance_to_point(scout, &l.here) <= square(800))
        else {
            self.coast = Some(ScoutPosition {
                id: scout.id,
                here: position(scout),
                since: tick,
            });
            return;
        };
        if tick - last.since < 80 {
            return;
        }
        let (dx, dy) = (target.x - scout.x, target.y - scout.y);
        let span = dx.abs().max(dy.abs());
        let aim = Vec2i {
            x: scout.x + 1300 * dx / span,
            y: scout.y + 1300 * dy / span,
        };
        if !(2500..=frame.view.map_width * 1000 - 2500).contains(&aim.x)
            || !(2500..=frame.view.map_height * 1000 - 2500).contains(&aim.y)
            || frame
                .own
                .items()
                .iter()
                .copied()
                .chain(frame.resources.reports())
                .any(|u| {
                    frame.definition(u).is_some_and(|d| {
                        d.footprint.blocks_movement
                            && distance_to_point(u, &aim)
                                < square(1300 + d.footprint.tiles_x.unwrap_or(1) * 500)
                    })
                })
        {
            return;
        }
        if budget.funds().wood >= cost.wood + defense_timber(frame, yard, None)
            && base.build(
                frame,
                budget,
                BuildRequest {
                    definition: port,
                    buildable: &[port],
                    anchor: None,
                    inner_city: false,
                    field_builders: None,
                    jobs: Some(yard.jobs),
                    scouted_shore: Some(&aim),
                },
            )
        {
            self.coast_after = tick + 1200;
            self.coast = None;
        }
    }
}
