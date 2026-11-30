use super::TacticalFrame;
use super::battlefield::{distance_sq, square};
use super::scout_memory::position;
use crate::engine::VisibleEntityView;
use crate::math::{cos_deg_milli, dist_sq_big_int, normalize_milli, sin_deg_milli};
use empire_contracts::generated::{EntityKind, Vec2i};

/// Pick a new lane through observed footprints when an assault column stalls
/// near its own settlement. The grid's unseen tiles never inform this choice.
pub(super) fn escape_lane(
    frame: &TacticalFrame<'_>,
    lead: &VisibleEntityView,
    goal: &Vec2i,
) -> Option<Vec2i> {
    let close = |entity: &VisibleEntityView| distance_sq(entity, lead) <= square(10_500);
    let nearby = frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|entity| close(entity));
    if !nearby.clone().any(|entity| {
        frame
            .definition(entity)
            .is_some_and(|d| d.kind == EntityKind::Building)
    }) {
        return None;
    }
    let mut footprints = Vec::new();
    let mut people = Vec::new();
    for entity in nearby.chain(frame.resources.reports().filter(|entity| close(entity))) {
        let Some(def) = frame.definition(entity) else {
            continue;
        };
        if def.kind == EntityKind::Unit {
            if entity.id != lead.id {
                people.push(entity);
            }
        } else if def.footprint.blocks_movement {
            let width = def.footprint.tiles_x.unwrap_or(1) * 500;
            let height = def.footprint.tiles_y.unwrap_or(1) * 500;
            footprints.push((entity.x, entity.y, width, height));
        }
    }
    let here = position(lead);
    let heading = normalize_milli(goal.x - lead.x, goal.y - lead.y);
    let mut best = None;
    for angle in (0..360).step_by(30) {
        let (x, y) = (cos_deg_milli(angle), sin_deg_milli(angle));
        let end = Vec2i {
            x: lead.x + 7 * x,
            y: lead.y + 7 * y,
        };
        if !(650..=frame.view.map_width * 1000 - 650).contains(&end.x)
            || !(650..=frame.view.map_height * 1000 - 650).contains(&end.y)
            || !frame.safe_leg(&here, &end)
        {
            continue;
        }
        let mut value = i64::from(heading.0 * x + heading.1 * y) / 25_000;
        for step in 1..=7 {
            let (px, py) = (lead.x + step * x, lead.y + step * y);
            for &(x, y, width, height) in &footprints {
                let gap = ((px - x).abs() - width).max((py - y).abs() - height);
                value -= if gap < 250 {
                    120
                } else if gap < 850 {
                    12
                } else {
                    0
                };
            }
            for p in &people {
                if dist_sq_big_int(p.x, p.y, px, py) < square(1150) {
                    value -= 12;
                }
            }
        }
        if best.as_ref().is_none_or(|(score, _)| value > *score) {
            best = Some((value, end));
        }
    }
    best.map(|(_, point)| point)
}
