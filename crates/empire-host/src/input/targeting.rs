use std::collections::BTreeSet;

use empire_contracts::generated::{EntityKind, SimCommand, Vec2i};
use glam::{Vec2, Vec3};

use super::{
    Selection,
    frame::{Actor, Frame},
    orders::{TargetOrder, attack_ground_capable, landing, loaded_transport, rally_capable},
    picking::milli,
};

pub(super) fn ids(actors: &[Actor<'_>]) -> Vec<u32> {
    actors.iter().map(|actor| actor.view.id).collect()
}

pub(super) fn move_order(
    player_id: i32,
    entity_ids: Vec<u32>,
    target: Vec2i,
    attack: bool,
    queued: bool,
    line_end: Option<Vec2i>,
    facing_milli_deg: Option<i32>,
) -> SimCommand {
    let queued = Some(queued);
    if attack {
        SimCommand::AttackMove {
            player_id,
            entity_ids,
            target,
            queued,
            formation: None,
            line_end,
            facing_milli_deg,
        }
    } else {
        SimCommand::Move {
            player_id,
            entity_ids,
            target,
            queued,
            formation: None,
            line_end,
            facing_milli_deg,
        }
    }
}

pub fn formation_members(frame: &Frame<'_>, selection: &Selection) -> Vec<u32> {
    selection
        .actors(frame)
        .filter(|actor| {
            actor.kind() == EntityKind::Unit
                && actor.tags("military")
                && !actor.tags("villager")
                && !actor.mounted()
                && actor
                    .def
                    .is_none_or(|def| def.footprint.passability_mask & 1 != 0)
        })
        .map(|actor| actor.view.id)
        .collect()
}

pub struct FormationLine {
    start: Vec3,
    end: Vec3,
}

pub(super) fn line_angle(delta: Vec2) -> i32 {
    let facing = (delta.x.atan2(-delta.y).to_degrees() * 1_000.0 + 0.5).floor() as i32;
    facing.rem_euclid(360_000)
}

impl FormationLine {
    pub fn from_drag(frame: &Frame<'_>, start: Vec3, end: Vec3) -> Option<Self> {
        let line = Self { start, end };
        let (a, b) = line.endpoints();
        (within_map(frame, &milli(end)) && a.distance_squared(b) >= 2.25).then_some(line)
    }

    pub fn endpoints(&self) -> (Vec2, Vec2) {
        (
            Vec2::new(self.start.x, self.start.z),
            Vec2::new(self.end.x, self.end.z),
        )
    }

    pub fn order(&self, player_id: i32, ids: Vec<u32>, attack: bool, queued: bool) -> SimCommand {
        let (start, end) = self.endpoints();
        move_order(
            player_id,
            ids,
            milli(self.start),
            attack,
            queued,
            Some(milli(self.end)),
            Some(line_angle(end - start)),
        )
    }
}

pub fn within_map(frame: &Frame<'_>, point: &Vec2i) -> bool {
    point.x >= 0
        && point.y >= 0
        && (point.x / 1_000) < frame.view.map_width_tiles as i32
        && (point.y / 1_000) < frame.view.map_height_tiles as i32
}

pub fn minimap_move(
    frame: &Frame<'_>,
    selection: &Selection,
    tile: Vec2,
    queued: bool,
) -> Option<SimCommand> {
    if !frame.can_submit() || !tile.is_finite() || tile.cmplt(Vec2::ZERO).any() {
        return None;
    }
    let target = milli(Vec3::new(tile.x, 0.0, tile.y));
    if !within_map(frame, &target) {
        return None;
    }
    let units: Vec<_> = selection
        .actors(frame)
        .filter(|actor| actor.kind() == EntityKind::Unit && !actor.mounted())
        .map(|actor| actor.view.id)
        .collect();
    (!units.is_empty())
        .then(|| move_order(frame.local_id(), units, target, false, queued, None, None))
}

pub(super) fn rally(
    frame: &Frame<'_>,
    selected: &[Actor<'_>],
    hit: Option<Actor<'_>>,
    ground: Option<Vec2i>,
) -> Option<SimCommand> {
    let target = ground
        .filter(|point| within_map(frame, point))
        .or_else(|| {
            hit.map(|actor| Vec2i {
                x: actor.view.x,
                y: actor.view.y,
            })
        })?;
    let building_ids: Vec<_> = selected
        .iter()
        .copied()
        .filter(|actor| rally_capable(*actor))
        .filter_map(|actor| i32::try_from(actor.view.id).ok())
        .collect();
    (!building_ids.is_empty()).then(|| SimCommand::SetRally {
        player_id: frame.local_id(),
        building_ids,
        target,
        target_entity_id: hit.map(|actor| actor.view.id),
        queued: None,
    })
}

pub(super) fn land(player_id: i32, selected: &[Actor<'_>], target: Vec2i) -> Vec<SimCommand> {
    selected
        .iter()
        .copied()
        .filter(|actor| loaded_transport(*actor))
        .map(|actor| SimCommand::Ungarrison {
            player_id,
            building_id: actor.view.id,
            target: Some(target.clone()),
            queued: None,
        })
        .collect()
}

pub fn armed(actor: Actor<'_>) -> bool {
    actor.kind() == EntityKind::Unit
        && actor.def.map_or_else(
            || actor.tags("military"),
            |def| {
                def.combat
                    .as_ref()
                    .is_some_and(|combat| !combat.weapons.is_empty())
            },
        )
}

pub fn target_orders(
    frame: &Frame<'_>,
    selected: &[Actor<'_>],
    hit: Option<Actor<'_>>,
    ground: Option<Vec2i>,
    mode: TargetOrder,
    shift: bool,
    patrol: &BTreeSet<u32>,
) -> Vec<SimCommand> {
    let player_id = frame.local_id();
    if mode == TargetOrder::Rally {
        return rally(frame, selected, hit, ground).into_iter().collect();
    }
    let Some(target) = ground else {
        return Vec::new();
    };
    match mode {
        TargetOrder::Context | TargetOrder::Rally | TargetOrder::DeployLine => Vec::new(),
        TargetOrder::AttackMove => {
            let entities: Vec<_> = selected
                .iter()
                .filter(|actor| actor.kind() == EntityKind::Unit)
                .map(|actor| actor.view.id)
                .collect();
            if entities.is_empty() {
                Vec::new()
            } else {
                vec![move_order(
                    player_id, entities, target, true, shift, None, None,
                )]
            }
        }
        TargetOrder::AttackGround if within_map(frame, &target) => {
            let entity_ids: Vec<_> = selected
                .iter()
                .copied()
                .filter(|actor| attack_ground_capable(*actor))
                .map(|actor| actor.view.id)
                .collect();
            if entity_ids.is_empty() {
                Vec::new()
            } else {
                vec![SimCommand::AttackGround {
                    player_id,
                    entity_ids,
                    target,
                    queued: Some(false),
                }]
            }
        }
        TargetOrder::Patrol if within_map(frame, &target) => {
            patrol_orders(player_id, selected, patrol, target)
        }
        TargetOrder::LandTransport => landing(frame, None, Some(target), true)
            .map_or_else(Vec::new, |point| land(player_id, selected, point)),
        TargetOrder::Flare if frame.view.map_width_tiles > 0 && frame.view.map_height_tiles > 0 => {
            vec![SimCommand::MapFlare {
                player_id,
                queued: None,
                intent: None,
                note: None,
                target: Vec2i {
                    x: target
                        .x
                        .clamp(0, frame.view.map_width_tiles as i32 * 1_000 - 1),
                    y: target
                        .y
                        .clamp(0, frame.view.map_height_tiles as i32 * 1_000 - 1),
                },
            }]
        }
        TargetOrder::AttackGround | TargetOrder::Patrol | TargetOrder::Flare => Vec::new(),
    }
}

fn patrol_orders(
    player: i32,
    selected: &[Actor<'_>],
    members: &BTreeSet<u32>,
    point: Vec2i,
) -> Vec<SimCommand> {
    let mut x = 0_i64;
    let mut y = 0_i64;
    let ids: Vec<_> = selected
        .iter()
        .filter_map(|actor| {
            if !members.contains(&actor.view.id) || !armed(*actor) {
                return None;
            }
            x += i64::from(actor.view.x);
            y += i64::from(actor.view.y);
            Some(actor.view.id)
        })
        .collect();
    let count = ids.len() as i64;
    if count == 0 {
        return Vec::new();
    }
    let home = Vec2i {
        x: ((2 * x + count).div_euclid(2 * count)) as i32,
        y: ((2 * y + count).div_euclid(2 * count)) as i32,
    };
    vec![
        move_order(player, ids.clone(), point, true, false, None, None),
        move_order(player, ids, home, true, true, None, None),
    ]
}
