//! Build a stake line between a friendly strongpoint and observed cavalry, leaving
//! a reserve for the next age. Final footprint and builder choice belong to BasePlanner.
use super::{
    BasePlanner, OrderBudget, TacticalFrame,
    battlefield::{distance_sq, distance_to_point, square},
    has_tag,
    opening_plan::OpeningCatalog,
    resource_priorities::resource_parts,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{MILLI_TILE, dist_milli, normalize_milli};
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, EntityDef, EntityDefFootprintShape, EntityKind,
    ResourceBundle, Vec2i,
};

struct Threat<'a> {
    unit: &'a Unit,
    range: i32,
    mounted: bool,
}

fn observed_threats<'a>(frame: &TacticalFrame<'a>) -> Vec<Threat<'a>> {
    frame
        .view
        .visible_enemies
        .iter()
        .filter_map(|unit| {
            if unit.owner_id == -1 || unit.hp <= 0 || unit.action == Action::Dead {
                return None;
            }
            let def = frame.enemy_definition(unit)?;
            if def.kind != EntityKind::Unit || def.gatherer.is_some() {
                return None;
            }
            let range = def
                .combat
                .as_ref()?
                .weapons
                .iter()
                .map(|weapon| weapon.max_range_milli)
                .max()?;
            let mounted = (has_tag(def, "cavalry") || has_tag(def, "camel"))
                && (!has_tag(def, "scout") || unit.action == Action::Attacking);
            Some(Threat {
                unit,
                range,
                mounted,
            })
        })
        .collect()
}

fn spare_funds(
    funds: &ResourceBundle,
    cost: &ResourceBundle,
    wood: i64,
    advance: Option<&ResourceBundle>,
) -> bool {
    let reserve = advance.map_or([0; 4], resource_parts);
    resource_parts(cost)
        .into_iter()
        .enumerate()
        .all(|(i, item)| {
            item == 0
                || resource_parts(funds)[i] >= item + reserve[i] + if i == 1 { wood } else { 0 }
        })
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct FieldDefenses {
    next: u32,
}

impl FieldDefenses {
    pub(super) fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        catalog: &OpeningCatalog<'_>,
        base: &mut BasePlanner,
        advance: Option<&ResourceBundle>,
    ) {
        let view = frame.view;
        if frame.rules.micro_depth == 0
            || view.age == AgeId::Dark
            || view.tick < self.next
            || budget.funds().wood < 200 && budget.funds().gold < 100
            || view.visible_enemies.is_empty() && view.age != AgeId::Imperial
        {
            return;
        }
        self.next = view.tick + 48;
        let threats = observed_threats(frame);
        if frame.workers.is_empty() || !threats.iter().any(|t| t.mounted) {
            return;
        }
        let Some(trap) = catalog.buildings.iter().copied().find(|def| {
            def.kind == EntityKind::Building
                && def.footprint.shape == EntityDefFootprintShape::Grid
                && has_tag(def, "stakes")
                && !catalog.disabled.contains(def.id.as_str())
        }) else {
            return;
        };
        if !trap
            .cost
            .as_ref()
            .is_some_and(|c| spare_funds(budget.funds(), c, 200, advance))
        {
            return;
        }
        let placed: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                e.action != Action::Dead
                    && frame.definition(e).is_some_and(|d| has_tag(d, "stakes"))
            })
            .collect();
        if placed.len() >= 4 {
            return;
        }
        let mut best: Option<(&Unit, &EntityDef, &Unit, i128)> = None;
        for &at in frame.own.items() {
            if !at.is_complete || at.action == Action::Dead {
                continue;
            }
            let Some(def) = frame.definition(at) else {
                continue;
            };
            let fortified = has_tag(def, "defense");
            if def.kind != EntityKind::Building
                || has_tag(def, "stakes")
                || !fortified && def.drop_off_resources.as_ref().is_none_or(Vec::is_empty)
                || placed
                    .iter()
                    .filter(|e| distance_sq(at, e) <= square(6500))
                    .take(3)
                    .count()
                    >= 3
            {
                continue;
            }
            for t in threats.iter().filter(|t| t.mounted) {
                let gap = distance_sq(at, t.unit);
                if !(square(4200)..=square(13000)).contains(&gap) {
                    continue;
                }
                let score = gap - if fortified { square(3000) } else { 0 };
                if best.is_none_or(|(_, _, _, was)| score < was) {
                    best = Some((at, def, t.unit, score));
                }
            }
        }
        let Some((at, def, threat, _)) = best else {
            return;
        };
        let (dx, dy) = normalize_milli(threat.x - at.x, threat.y - at.y);
        let depth = def
            .footprint
            .tiles_x
            .unwrap_or(1)
            .max(def.footprint.tiles_y.unwrap_or(1));
        let ahead =
            (i64::from(depth) * 500 + 2300).min(dist_milli(at.x, at.y, threat.x, threat.y) - 2500);
        let (dx, dy) = (i64::from(dx), i64::from(dy));
        let points: Vec<_> = [0, -1500, 1500, -3000, 3000]
            .into_iter()
            .map(|offset| Vec2i {
                x: at.x + ((dx * ahead - dy * offset) / i64::from(MILLI_TILE)) as i32,
                y: at.y + ((dy * ahead + dx * offset) / i64::from(MILLI_TILE)) as i32,
            })
            .filter(|point| {
                !threats
                    .iter()
                    .any(|t| distance_to_point(t.unit, point) < square(2400.max(t.range + 1000)))
            })
            .collect();
        if !points.is_empty() {
            base.build_trap(frame, budget, trap, &points);
        }
    }
}
