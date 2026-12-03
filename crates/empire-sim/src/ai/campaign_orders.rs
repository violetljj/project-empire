use super::FieldDirective;
use crate::ai::battlefield::{distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::{TacticalFrame, has_tag, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{MILLI_TILE, cos_deg_milli, dist_milli, normalize_milli, sin_deg_milli};
use empire_contracts::generated::{
    CampaignDirective, CampaignDirectiveKind, EntityKind, FormationType, SimCommand, Vec2i,
};

#[derive(Clone, Copy, PartialEq, serde::Deserialize, serde::Serialize)]
enum OrderKind {
    Move,
    AttackMove,
    AttackTarget(u32),
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct FieldOrder {
    kind: OrderKind,
    pub(super) goal: Vec2i,
    pub(super) tolerance: i32,
}

impl FieldOrder {
    pub(super) fn march(goal: Vec2i, tolerance: i32, attack: bool) -> Self {
        let kind = if attack {
            OrderKind::AttackMove
        } else {
            OrderKind::Move
        };
        Self {
            kind,
            goal,
            tolerance,
        }
    }

    pub(super) fn attack(unit: &Unit) -> Self {
        Self {
            kind: OrderKind::AttackTarget(unit.id),
            goal: position(unit),
            tolerance: 0,
        }
    }

    pub(super) fn is_attack_target(&self) -> bool {
        matches!(self.kind, OrderKind::AttackTarget(_))
    }

    pub(super) fn same_order(&self, previous: &Self) -> bool {
        self.kind == previous.kind && (self.is_attack_target() || self.goal == previous.goal)
    }

    pub(super) fn command(&self, player_id: i32, entity_ids: Vec<u32>) -> SimCommand {
        match self.kind {
            OrderKind::Move => SimCommand::Move {
                player_id,
                entity_ids,
                target: self.goal.clone(),
                formation: Some(FormationType::Box),
                queued: None,
                line_end: None,
                facing_milli_deg: None,
            },
            OrderKind::AttackMove => SimCommand::AttackMove {
                player_id,
                entity_ids,
                target: self.goal.clone(),
                formation: Some(FormationType::Box),
                queued: None,
                line_end: None,
                facing_milli_deg: None,
            },
            OrderKind::AttackTarget(target_entity_id) => SimCommand::AttackTarget {
                player_id,
                entity_ids,
                target_entity_id,
                queued: None,
            },
        }
    }
}

pub(super) fn field_order(
    frame: &TacticalFrame<'_>,
    directive: &FieldDirective,
    troops: &[&Unit],
) -> FieldOrder {
    use CampaignDirectiveKind::*;
    let order = &directive.order;
    let goal = objective(order);
    let from = center(troops);
    let radius = order.radius_tiles * MILLI_TILE;
    let nearby = frame.enemies.near(&goal, radius);
    let local = || {
        nearby
            .iter()
            .map(|&unit| *unit)
            .filter(|unit| unit.owner_id >= 0 && unit.hp > 0)
    };
    let guards: Vec<_> = local()
        .filter(|u| {
            frame.enemy_definition(u).is_some_and(|def| {
                def.kind == EntityKind::Unit
                    && def.gatherer.is_none()
                    && primary_weapon(def).is_some()
            })
        })
        .collect();
    let threat = nearest(&from, guards.iter().copied());
    if let Some(threat) = threat
        && matches!(order.kind, FeintPressure | RaidEconomy)
        && guards.len() >= 3.max(troops.len().div_ceil(2))
    {
        let reach = guards
            .iter()
            .filter_map(|u| frame.enemy_definition(u)?.combat.as_ref())
            .flat_map(|combat| &combat.weapons)
            .map(|weapon| weapon.max_range_milli)
            .fold(6000, i32::max);
        let target = position(threat);
        let bearing = if from == target {
            frame.home.map_or_else(|| goal.clone(), position)
        } else {
            from
        };
        let distance = i64::from(reach) + 3500 - point_distance(&bearing, &target);
        let (dx, dy) = (bearing.x - target.x, bearing.y - target.y);
        let (x, y) = normalize_milli(if dx == 0 && dy == 0 { 1 } else { dx }, dy);
        let clamp = |value: i32, component: i32, size: i32| {
            (i64::from(value) + i64::from(component) * distance / i64::from(MILLI_TILE))
                .min(i64::from(size * MILLI_TILE - 500))
                .max(500) as i32
        };
        let point = Vec2i {
            x: clamp(bearing.x, x, frame.view.map_width),
            y: clamp(bearing.y, y, frame.view.map_height),
        };
        return FieldOrder::march(point, 1600, false);
    }
    match order.kind {
        FeintPressure => FieldOrder::march(goal, radius.min(3400), false),
        RaidEconomy => {
            let mut safe = local().filter(|u| {
                frame.enemy_definition(u).is_some_and(|def| {
                    def.gatherer.is_some()
                        || has_tag(def, "trade")
                        || def.resource_node.is_some()
                        || def
                            .drop_off_resources
                            .as_ref()
                            .is_some_and(|resources| !resources.is_empty())
                }) && (!order.avoid_castles || frame.safe_leg(&from, &position(u)))
            });
            let preferred = directive
                .winter_raid
                .as_ref()
                .and_then(|raid| safe.clone().find(|u| u.id == raid.target_id));
            if let Some(target) = preferred.or_else(|| nearest(&from, &mut safe)) {
                return FieldOrder::attack(target);
            }
            let sites = frame.resources.reports().filter(|site| {
                distance_to_point(site, &goal) <= square(radius)
                    && site.resource_remaining.unwrap_or(0) > 0
                    && frame
                        .definition(site)
                        .is_some_and(|def| def.resource_node.is_some())
            });
            // Working deposits are destinations. Only enemy units and buildings can be targets.
            let site = nearest(&goal, sites).map_or(goal, position);
            FieldOrder::march(site, 2200, false)
        }
        SeizeHold | DefendZone => {
            let target = if threat.is_none() && order.kind == SeizeHold {
                nearest(&from, local())
            } else {
                threat
            };
            target.map_or_else(
                || {
                    FieldOrder::march(
                        goal,
                        radius.min(2800),
                        order.kind == SeizeHold && !order.avoid_castles,
                    )
                },
                FieldOrder::attack,
            )
        }
    }
}

pub(super) fn detour(frame: &TacticalFrame<'_>, from: &Vec2i, goal: &Vec2i) -> Option<Vec2i> {
    let (width, height) = (frame.view.map_width, frame.view.map_height);
    if let Some(post) = frame.forts.observation_post(width, height, from, goal)
        && frame.safe_leg(&post, &post)
    {
        return Some(post);
    }
    let penalty = i64::from(width + height) * i64::from(MILLI_TILE);
    frame
        .forts
        .forts()
        .iter()
        .flat_map(|fort| {
            let radius = i64::from(fort.radius) + 2500;
            (0..360).step_by(30).map(move |angle| Vec2i {
                x: fort.position.x
                    + (i64::from(cos_deg_milli(angle)) * radius / i64::from(MILLI_TILE)) as i32,
                y: fort.position.y
                    + (i64::from(sin_deg_milli(angle)) * radius / i64::from(MILLI_TILE)) as i32,
            })
        })
        .filter(|p| {
            (500..width * MILLI_TILE - 500).contains(&p.x)
                && (500..height * MILLI_TILE - 500).contains(&p.y)
                && frame.safe_leg(from, p)
                && frame.safe_leg(p, p)
        })
        .min_by_key(|p| {
            let onward = if frame.safe_leg(p, goal) { 0 } else { penalty };
            point_distance(from, p) + point_distance(p, goal) + onward
        })
}

pub(super) fn objective(order: &CampaignDirective) -> Vec2i {
    Vec2i {
        x: order.x,
        y: order.y,
    }
}

pub(super) fn center(troops: &[&Unit]) -> Vec2i {
    let (x, y) = troops.iter().fold((0_i64, 0_i64), |(x, y), u| {
        (x + i64::from(u.x), y + i64::from(u.y))
    });
    let count = troops.len() as i64;
    Vec2i {
        x: (x / count) as i32,
        y: (y / count) as i32,
    }
}

fn nearest<'a>(from: &Vec2i, units: impl Iterator<Item = &'a Unit>) -> Option<&'a Unit> {
    units.min_by_key(|u| (distance_to_point(u, from), u.id))
}

fn point_distance(a: &Vec2i, b: &Vec2i) -> i64 {
    dist_milli(a.x, a.y, b.x, b.y)
}
