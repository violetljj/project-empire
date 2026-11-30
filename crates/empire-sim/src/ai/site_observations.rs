use super::SiteMap;
use crate::ai::battlefield::distance_sq;
use crate::ai::scout_memory::position;
use crate::ai::{OrderBudget, SpatialBuckets, TacticalFrame};
use crate::math::MILLI_TILE;
use empire_contracts::generated::{EntityDef, EntityDefFootprintPlacementRule, SimCommand, Vec2i};

impl SiteMap {
    pub fn observe(&mut self, frame: &TacticalFrame<'_>, fresh: bool) {
        self.reset();
        for &unit in frame.own.items() {
            if let Some(def) = frame.definition(unit) {
                self.vision(unit, def, fresh);
            }
        }
        let entities = frame
            .own
            .items()
            .iter()
            .copied()
            .chain(frame.resources.reports())
            .chain(frame.enemies.items().iter().copied())
            .chain(&frame.view.visible_objectives);
        for unit in entities {
            if let Some(def) = frame.definition(unit) {
                self.footprint(
                    &position(unit),
                    def,
                    unit.owner_id == frame.view.player_id && busy(frame, def),
                );
            }
        }
        for node in frame.resources.reports() {
            if let Some(def) = frame.definition(node) {
                self.record_work_faces(node, def);
            }
        }
        let resources =
            SpatialBuckets::new(frame.resources.reports().collect::<Vec<_>>(), |unit| {
                (unit.x, unit.y)
            });
        for &drop in frame.own.items() {
            let Some(def) = frame.definition(drop) else {
                continue;
            };
            let Some(accepts) = &def.drop_off_resources else {
                continue;
            };
            self.reserve_faces(drop, def);
            let nearby = resources.near(&position(drop), 14_000);
            for &kind in accepts {
                let nearest = nearby
                    .iter()
                    .map(|node| **node)
                    .filter(|node| {
                        frame
                            .definition(node)
                            .and_then(|d| d.resource_node.as_ref())
                            .is_some_and(|r| r.resource_type == kind)
                    })
                    .min_by_key(|node| (distance_sq(drop, node), node.id));
                if let Some(node) = nearest {
                    self.haul_lane(&position(drop), &position(node));
                }
            }
        }
    }

    pub fn mark_foundations(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        from: usize,
    ) {
        for order in budget.commands().iter().skip(from) {
            let SimCommand::Build {
                building_def_id,
                tile_x,
                tile_y,
                ..
            } = order
            else {
                continue;
            };
            if let Some(def) = frame.view.resolved_defs.get(building_def_id) {
                let center = Vec2i {
                    x: tile_x * MILLI_TILE + def.footprint.tiles_x.unwrap_or(2) * 500,
                    y: tile_y * MILLI_TILE + def.footprint.tiles_y.unwrap_or(2) * 500,
                };
                self.footprint(&center, def, busy(frame, def));
            }
        }
    }
}

fn busy(frame: &TacticalFrame<'_>, def: &EntityDef) -> bool {
    frame.rules.micro_depth >= 2
        && frame.workers.len() + frame.army.len() >= 10
        && !matches!(
            def.footprint.placement_rule,
            Some(
                EntityDefFootprintPlacementRule::Coastal
                    | EntityDefFootprintPlacementRule::ShoreLand
            )
        )
        && (def
            .drop_off_resources
            .as_ref()
            .is_some_and(|r| !r.is_empty())
            || def
                .production
                .as_ref()
                .is_some_and(|p| !p.trainable_ids.is_empty()))
}
