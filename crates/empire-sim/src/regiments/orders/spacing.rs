//! External mixed orders are dispatched one company at a time. MarchPlanner
//! reserves the members of one company, but it cannot see the next one's
//! berths. Resolve inter-company overlaps here, while the original selection
//! is still intact. Never change ordinary single-company or legacy marches.
use super::*;
use crate::{
    engine::QueuedOrder,
    math::{dist_sq_big_int, normalize_milli},
    nav::{LAND, NavGrid, TravelProfile, clear_sweep, line_facing, plan_drawn_line_spaced},
};

struct Footprint {
    members: Vec<FormationMember>,
    bodies: BTreeMap<i32, TravelProfile<'static>>,
    formation: FormationType,
    pitch: Option<i32>,
    line: Option<(Vec2i, i32)>,
}

struct Slot {
    at: Vec2i,
    profile: TravelProfile<'static>,
}

impl Slot {
    fn clashes(&self, other: &Self) -> bool {
        // The same clearance as free_berth: a tangent is not a spare slot.
        let clearance = self.profile.radius + other.profile.radius + 20;
        self.at.x.abs_diff(other.at.x) < clearance as u32
            && self.at.y.abs_diff(other.at.y) < clearance as u32
            && dist_sq_big_int(self.at.x, self.at.y, other.at.x, other.at.y)
                < i128::from(clearance).pow(2)
    }
}

impl Footprint {
    fn from_order(w: &World, order: &SimCommand) -> Option<Self> {
        let (SimCommand::Move {
            entity_ids,
            player_id,
            target,
            queued,
            formation,
            line_end,
            facing_milli_deg,
        }
        | SimCommand::AttackMove {
            entity_ids,
            player_id,
            target,
            queued,
            formation,
            line_end,
            facing_milli_deg,
        }) = order
        else {
            return None;
        };
        let team = Some(w.players.get(player_id)?.team);
        let mut bodies = BTreeMap::new();
        let mut members = Vec::with_capacity(entity_ids.len());
        let mut fallback = None;
        let deferred = *queued == Some(true)
            && entity_ids.iter().any(|&id| {
                w.entities.get(id).is_some_and(|e| {
                    !e.command_queue.is_empty()
                        || e.action != empire_contracts::generated::EntityActionState::Idle
                })
            });
        for &id in entity_ids {
            let e = w.entities.get(id)?;
            let def = w.get_def_for_entity(e);
            if e.garrisoned_in_id.is_some()
                || def
                    .locomotion
                    .as_ref()
                    .is_none_or(|m| m.speed_milli_per_tick <= 0)
            {
                continue;
            }
            let mask = def.footprint.passability_mask;
            if mask & LAND == 0 {
                // Don't translate naval or air orders to accommodate a land column.
                return None;
            }
            let radius = def.footprint.radius_milli.unwrap_or(300);
            fallback.get_or_insert(e.formation);
            let origin = if deferred {
                match e.command_queue.last() {
                    Some(QueuedOrder::Move { target, slot, .. }) => slot.as_ref().or(Some(target)),
                    _ => e.march_goal.as_ref(),
                }
            } else {
                None
            };
            bodies.insert(
                id as i32,
                TravelProfile {
                    mask,
                    radius,
                    team,
                    excluded_tiles: None,
                },
            );
            members.push(FormationMember {
                id: id as i32,
                rank: def.formation_rank,
                radius,
                x: origin.map_or(e.x, |p| p.x),
                y: origin.map_or(e.y, |p| p.y),
            });
        }
        let line = line_facing(target, line_end.as_ref(), *facing_milli_deg)
            .zip(line_end.as_ref())
            .map(|(angle, end)| {
                (
                    Vec2i {
                        x: end.x - target.x,
                        y: end.y - target.y,
                    },
                    angle,
                )
            });
        Some(Self {
            members,
            bodies,
            formation: formation.unwrap_or(fallback?),
            pitch: w.regiments.as_ref()?.spacing_for(entity_ids),
            line,
        })
    }

    fn slots(&self, target: &Vec2i) -> Vec<Slot> {
        // A translated target changes the approach angle. Re-project, rather
        // than adding a constant to the old slots. Keep actor order for sweep.
        let mut points = if let Some((offset, angle)) = &self.line {
            let end = Vec2i {
                x: target.x + offset.x,
                y: target.y + offset.y,
            };
            plan_drawn_line_spaced(&self.members, target, &end, *angle, self.pitch)
        } else {
            plan_formation_spaced(&self.members, target, self.formation, None, self.pitch)
        };
        points.sort_unstable_by_key(|(id, _)| *id);
        points
            .into_iter()
            .map(|(id, at)| Slot {
                at,
                profile: self.bodies[&id],
            })
            .collect()
    }

    fn shift(
        &self,
        nav: &NavGrid,
        center: &Vec2i,
        target: &Vec2i,
        original: &[Slot],
        taken: &[Slot],
    ) -> Option<(Vec2i, Vec<Slot>)> {
        let overlap = original
            .iter()
            .any(|s| taken.iter().any(|other| s.clashes(other)));
        if !overlap
            || original
                .iter()
                .any(|s| !clear_sweep(nav, &s.at, &s.at, s.profile))
        {
            return None;
        }
        let (dx, dy) = (target.x - center.x, target.y - center.y);
        let scale = if dx.abs().max(dy.abs()) < 1000 {
            1000
        } else {
            1
        };
        let (x, y) = normalize_milli(dx * scale, dy * scale);
        let (x, y) = if (x, y) == (0, 0) { (0, 1000) } else { (x, y) };
        // First try the outward side, then along the file in either
        // direction. Limit displacement to a local adjustment (1.5 tiles).
        // No space? Leave the normal choke/obstacle planner in charge.
        for step in 1..=12 {
            for (a, b) in [(x, y), (-y, x), (y, -x), (-x, -y)] {
                let dest = Vec2i {
                    x: target.x + a * step / 8,
                    y: target.y + b * step / 8,
                };
                if !nav.in_bounds(dest.x.div_euclid(1000), dest.y.div_euclid(1000)) {
                    continue;
                }
                if let Some((end, _)) = &self.line
                    && !nav.in_bounds(
                        (dest.x + end.x).div_euclid(1000),
                        (dest.y + end.y).div_euclid(1000),
                    )
                {
                    continue;
                }
                let projected = self.slots(&dest);
                if projected
                    .iter()
                    .all(|s| taken.iter().all(|other| !s.clashes(other)))
                    && original
                        .iter()
                        .zip(&projected)
                        .all(|(a, b)| clear_sweep(nav, &a.at, &b.at, b.profile))
                {
                    return Some((dest, projected));
                }
            }
        }
        None
    }
}

pub(super) fn separate(w: &World, issued: &SimCommand, orders: &mut [SimCommand]) {
    if orders.len() < 2
        || w.config.ruleset != Some(empire_contracts::generated::RulesetId::DesktopV1)
    {
        return;
    }
    let (SimCommand::Move { target: center, .. } | SimCommand::AttackMove { target: center, .. }) =
        issued
    else {
        return;
    };
    let mut reserved = Vec::new();
    for order in orders {
        let Some(shape) = Footprint::from_order(w, order) else {
            continue;
        };
        let (SimCommand::Move {
            target, line_end, ..
        }
        | SimCommand::AttackMove {
            target, line_end, ..
        }) = order
        else {
            continue;
        };
        let slots = shape.slots(target);
        if let Some((next, adjusted)) = shape.shift(&w.nav, center, target, &slots, &reserved) {
            if let Some(end) = line_end {
                end.x += next.x - target.x;
                end.y += next.y - target.y;
            }
            *target = next;
            reserved.extend(adjusted);
        } else {
            reserved.extend(slots);
        }
    }
}

#[cfg(test)]
mod tests;
