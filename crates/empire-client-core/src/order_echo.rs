use bevy::math::Vec2;
use empire_contracts::generated::{SimCommand, Vec2i};
use empire_host::{
    input::{BattlefieldContext, frame::Frame},
    runtime::HostRuntime,
};

use crate::presentation::{OrderEcho, OrderEchoKind};

pub(crate) const ORDER_ECHO_LIMIT: usize = 8;

#[derive(Clone, Copy, Eq, PartialEq)]
pub enum OrderEchoMode {
    Command,
    Patrol,
    FollowUp,
}

pub(crate) struct PendingOrderEcho {
    kind: OrderEchoKind,
    point: Vec2,
    target: Option<u32>,
    recipients: Vec<u32>,
}

enum Destination {
    Point(Vec2, Option<u32>),
    Entity(u32),
}

impl PendingOrderEcho {
    pub(crate) fn from_command(
        command: &SimCommand,
        host: &HostRuntime,
        mode: OrderEchoMode,
    ) -> Option<Self> {
        use Destination::{Entity, Point};
        use OrderEchoKind as Kind;

        if mode == OrderEchoMode::FollowUp {
            return None;
        }
        let (kind, destination) = match command {
            SimCommand::Move { target, .. } => (Kind::Move, Point(world_point(target), None)),
            SimCommand::AttackMove { target, .. } | SimCommand::AttackGround { target, .. } => {
                (Kind::Attack, Point(world_point(target), None))
            }
            SimCommand::AttackTarget {
                target_entity_id, ..
            } => (Kind::Attack, Entity(*target_entity_id)),
            SimCommand::Gather {
                resource_entity_id, ..
            } => (Kind::Gather, Entity(*resource_entity_id)),
            SimCommand::Build { tile_x, tile_y, .. } => {
                (Kind::Build, Point(tile_center(*tile_x, *tile_y), None))
            }
            SimCommand::AdvanceAge {
                landmark_tile: Some(tile),
                ..
            } => (Kind::Build, Point(tile_center(tile.x, tile.y), None)),
            SimCommand::Repair {
                target_entity_id, ..
            } => (Kind::Build, Entity(*target_entity_id)),
            SimCommand::SetRally {
                target,
                target_entity_id,
                ..
            } => (Kind::Rally, Point(world_point(target), *target_entity_id)),
            _ => return None,
        };

        let sample = host.sample_view();
        let context = BattlefieldContext::default();
        let frame = Frame::new(&sample.current, &context);
        if !frame.can_submit() || frame.local_id() != command.player_id() {
            return None;
        }
        let (point, target) = match destination {
            Point(point, target) => (point, target),
            Entity(id) => {
                let actor = frame.by_id(id).filter(|actor| actor.live())?.view;
                (
                    world_point(&Vec2i {
                        x: actor.x,
                        y: actor.y,
                    }),
                    Some(id),
                )
            }
        };
        let kind = if mode == OrderEchoMode::Patrol {
            Kind::Patrol
        } else {
            kind
        };
        Some(Self {
            kind,
            point,
            target,
            // Keep the actual addressees, not whatever the player selects by the next frame.
            // Repair, landmark placement and rally points have no matching spoken build order.
            recipients: match command {
                SimCommand::Move { entity_ids, .. }
                | SimCommand::AttackMove { entity_ids, .. }
                | SimCommand::AttackTarget { entity_ids, .. }
                | SimCommand::AttackGround { entity_ids, .. }
                | SimCommand::Gather { entity_ids, .. } => entity_ids.clone(),
                SimCommand::Build { builder_ids, .. } => builder_ids.clone(),
                _ => Vec::new(),
            },
        })
    }

    pub(super) fn publish(self, echoes: &mut Vec<OrderEcho>, recipients: &mut Vec<u32>) {
        let sequence = echoes.last().map_or(0, |echo| echo.seq);
        let Some(seq) = sequence.checked_add(1) else {
            return;
        };
        if echoes.len() == ORDER_ECHO_LIMIT {
            echoes.remove(0);
        }
        *recipients = self.recipients;
        echoes.push(OrderEcho {
            seq,
            kind: self.kind,
            point: self.point,
            target: self.target,
        });
    }
}

fn world_point(point: &Vec2i) -> Vec2 {
    Vec2::new(point.x as f32, point.y as f32) / 1_000.0
}

fn tile_center(x: i32, y: i32) -> Vec2 {
    Vec2::new(x as f32, y as f32) + Vec2::splat(0.5)
}
