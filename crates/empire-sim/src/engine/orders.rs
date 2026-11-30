use super::{Entity, OrderKind, QueuedOrder, World};
use empire_contracts::generated::*;
use std::collections::BTreeSet;
pub(super) fn active(w: &World, e: &Entity) -> bool {
    let live = |id: Option<u32>| {
        id.and_then(|id| w.entities.get(id)).filter(|t| {
            t.action != EntityActionState::Dead
                && (t.garrisoned_in_id.is_none() || t.mounted_on_wall_id.is_some())
        })
    };
    match e.action {
        EntityActionState::Idle => {
            !e.waypoints.is_empty()
                || live(e.target_entity_id).is_some()
                || live(e.gather_target_id).is_some()
                || e.garrison_order.is_some()
                || e.transport_landing.is_some()
        }
        EntityActionState::Moving => {
            !e.waypoints.is_empty()
                || e.target_entity_id.is_some()
                || e.garrison_order.is_some()
                || e.transport_landing.is_some()
        }
        EntityActionState::Building => {
            live(e.target_entity_id).is_some_and(|s| !s.is_complete && s.owner_id == e.owner_id)
        }
        EntityActionState::Repairing => live(e.target_entity_id).is_some_and(|s| s.hp < s.max_hp),
        EntityActionState::Attacking => {
            e.attack_ground_target.is_some()
                || e.attack_move_target.is_some()
                || live(e.target_entity_id).is_some_and(|t| t.hp > 0)
        }
        EntityActionState::Gathering => live(e.gather_target_id).is_some(),
        _ => true,
    }
}
fn selection(c: &mut SimCommand) -> Option<(&mut Vec<u32>, bool)> {
    use SimCommand::*;
    match c {
        Move {
            entity_ids, queued, ..
        }
        | AttackMove {
            entity_ids, queued, ..
        }
        | AttackTarget {
            entity_ids, queued, ..
        }
        | Gather {
            entity_ids, queued, ..
        }
        | Repair {
            entity_ids, queued, ..
        }
        | SetStance {
            entity_ids, queued, ..
        }
        | SetFormation {
            entity_ids, queued, ..
        }
        | Garrison {
            entity_ids, queued, ..
        }
        | Guard {
            entity_ids, queued, ..
        }
        | Stop {
            entity_ids, queued, ..
        }
        | AttackGround {
            entity_ids, queued, ..
        }
        | DeleteEntity {
            entity_ids, queued, ..
        }
        | UseAbility {
            entity_ids, queued, ..
        }
        | Trade {
            entity_ids, queued, ..
        }
        | SetTradeCargo {
            entity_ids, queued, ..
        } => Some((entity_ids, queued.unwrap_or(false))),
        _ => None,
    }
}
fn queued(c: &SimCommand) -> Option<QueuedOrder> {
    match c {
        SimCommand::Move {
            target, formation, ..
        }
        | SimCommand::AttackMove {
            target, formation, ..
        } => Some(QueuedOrder::Move {
            attack: matches!(c, SimCommand::AttackMove { .. }),
            target: target.clone(),
            formation: *formation,
            slot: None,
            facing_milli_deg: None,
        }),
        SimCommand::Gather {
            resource_entity_id, ..
        } => Some(QueuedOrder::Target {
            kind: OrderKind::Gather,
            target_id: *resource_entity_id,
        }),
        SimCommand::AttackTarget {
            target_entity_id, ..
        } => Some(QueuedOrder::Target {
            kind: OrderKind::Attack,
            target_id: *target_entity_id,
        }),
        SimCommand::Repair {
            target_entity_id, ..
        } => Some(QueuedOrder::Target {
            kind: OrderKind::Repair,
            target_id: *target_entity_id,
        }),
        _ => None,
    }
}
pub(super) fn prepare(w: &mut World, raw: &SimCommand) -> Option<SimCommand> {
    let mut cmd = raw.clone();
    let pid = cmd.player_id();
    let clamp = |p: &mut Vec2i| {
        p.x = p.x.clamp(0, w.map.width * 1000 - 1);
        p.y = p.y.clamp(0, w.map.height * 1000 - 1);
    };
    match &mut cmd {
        SimCommand::Move {
            target, line_end, ..
        }
        | SimCommand::AttackMove {
            target, line_end, ..
        } => {
            clamp(target);
            if let Some(p) = line_end {
                clamp(p);
            }
        }
        SimCommand::Ungarrison {
            target: Some(p), ..
        } => clamp(p),
        _ => {}
    }
    if let SimCommand::AttackTarget {
        target_entity_id, ..
    } = &cmd
        && let (Some(target), Some(p)) = (w.entities.get(*target_entity_id), w.players.get(&pid))
        && (p
            .truces
            .get(&target.owner_id)
            .is_some_and(|&expiry| expiry > w.tick as i32)
            || w.treaty_remaining_ticks > 0
                && target.owner_id != pid
                && w.players.contains_key(&target.owner_id)
                && p.stance(target.owner_id) != DiplomaticStance::Ally)
    {
        return None;
    }
    let order = queued(&cmd);
    if let Some((ids, shift)) = selection(&mut cmd) {
        if let (true, Some(o)) = (shift, order) {
            let mut now = Vec::new();
            for id in ids.iter().copied().collect::<BTreeSet<_>>() {
                let Some(e) = w.entities.get(id) else {
                    continue;
                };
                if e.owner_id != pid
                    || e.action == EntityActionState::Dead
                    || (e.garrisoned_in_id.is_some()
                        && (e.mounted_on_wall_id.is_none()
                            || !matches!(
                                o,
                                QueuedOrder::Target {
                                    kind: OrderKind::Attack,
                                    ..
                                }
                            )))
                {
                    continue;
                }
                if e.command_queue.is_empty()
                    && e.action == EntityActionState::Idle
                    && !active(w, e)
                {
                    now.push(id)
                } else if e.command_queue.len() < 16 {
                    w.entities
                        .get_mut(id)
                        .expect("selected unit")
                        .command_queue
                        .push(o.clone());
                }
            }
            *ids = now;
            if ids.is_empty() {
                return None;
            }
        } else if !shift {
            for id in ids {
                if let Some(e) = w.entities.get_mut(*id)
                    && e.owner_id == pid
                {
                    e.command_queue.clear();
                }
            }
        }
    }
    Some(cmd)
}
pub(super) fn next_order(w: &mut World, id: u32, first: bool) -> Option<SimCommand> {
    let e = w.entities.get(id)?;
    if e.action == EntityActionState::Dead
        || e.command_queue.is_empty()
        || e.garrisoned_in_id.is_some() && e.mounted_on_wall_id.is_none()
        || active(w, e)
    {
        return None;
    }
    if first {
        if e.mounted_on_wall_id.is_some()
            && !matches!(
                e.command_queue[0],
                QueuedOrder::Target {
                    kind: OrderKind::Attack,
                    ..
                }
            )
        {
            return None;
        }
        let e = w.entities.get_mut(id)?;
        e.cancel_march();
        e.replace_waypoints(Vec::new());
        e.target_entity_id = None;
        e.explicit_attack_target_id = None;
        e.gather_target_id = None;
        e.drop_off_target_id = None;
        e.action = EntityActionState::Idle;
    }
    loop {
        let e = w.entities.get_mut(id)?;
        if e.command_queue.is_empty() {
            return None;
        }
        let item = e.command_queue.remove(0);
        let player_id = e.owner_id;
        let entity_ids = vec![id];
        let queued = None;
        let cmd = match item {
            QueuedOrder::Move {
                attack,
                target,
                slot,
                formation,
                facing_milli_deg,
            } => {
                let target = slot.unwrap_or(target);
                if attack {
                    SimCommand::AttackMove {
                        player_id,
                        queued,
                        entity_ids,
                        target,
                        line_end: None,
                        formation,
                        facing_milli_deg,
                    }
                } else {
                    SimCommand::Move {
                        player_id,
                        queued,
                        entity_ids,
                        target,
                        line_end: None,
                        formation,
                        facing_milli_deg,
                    }
                }
            }
            QueuedOrder::Target { kind, target_id } => {
                let Some(t) = w.entities.get(target_id) else {
                    continue;
                };
                if t.action == EntityActionState::Dead
                    || (t.garrisoned_in_id.is_some() && t.mounted_on_wall_id.is_none())
                    || (kind == OrderKind::Build && (t.owner_id != player_id || t.is_complete))
                {
                    continue;
                }
                match kind {
                    OrderKind::Gather | OrderKind::Build => SimCommand::Gather {
                        player_id,
                        entity_ids,
                        queued,
                        resource_entity_id: target_id,
                    },
                    OrderKind::Attack => SimCommand::AttackTarget {
                        player_id,
                        entity_ids,
                        queued,
                        target_entity_id: target_id,
                    },
                    OrderKind::Repair => SimCommand::Repair {
                        player_id,
                        entity_ids,
                        queued,
                        target_entity_id: target_id,
                    },
                }
            }
        };
        return Some(cmd);
    }
}
