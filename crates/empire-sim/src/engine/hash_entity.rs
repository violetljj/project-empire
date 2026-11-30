use super::hash::{id, ints, point, resources, string, tag};
use super::{Entity, OrderKind, QueuedOrder, World};
use crate::math::StateHasher;
use empire_contracts::generated::*;

/// Digest just this entity's contribution to the authoritative state hash.
pub fn entity_state_hash(e: &Entity, world: &World) -> u32 {
    let mut hash = StateHasher::default();
    entity(&mut hash, e, world);
    hash.digest()
}

pub(super) fn entity(h: &mut StateHasher, e: &Entity, w: &World) {
    h.write_int(e.id as i32);
    h.write_string(&e.def_id);
    ints(h, &[e.owner_id, e.x, e.y, e.hp, e.max_hp]);
    let (x, y) = (
        e.footprint_tiles_x.unwrap_or(1),
        e.footprint_tiles_y.unwrap_or(1),
    );
    if x > 1 || y > 1 {
        h.write_string("span");
        ints(h, &[x, y])
    }
    ints(
        h,
        &[
            e.carry_amount,
            e.gather_accum_milli,
            e.resource_remaining.unwrap_or(-1),
            e.resource_felled as i32,
        ],
    );
    if let Some(p) = &e.wildlife_home {
        ints(
            h,
            &[
                p.x,
                p.y,
                e.wildlife_enraged as i32,
                e.wildlife_returning as i32,
            ],
        );
    }
    if let Some(p) = &e.transport_landing {
        ints(h, &[p.x, p.y])
    }
    tag(h, e.action);
    if e.frozen_locked {
        h.write_string("frozenLocked")
    }
    if e.turret_upgrade.is_some()
        || e.pending_turret_upgrade.is_some()
        || e.stealthed
        || e.ambush_ready
        || e.stake_slow_ticks.is_some()
        || e.stake_cooldown_ticks.is_some()
        || e.last_tactical_attack_tick.is_some()
        || e.tactical_formation.is_some()
    {
        h.write_string("m10b");
        tag(h, e.turret_upgrade);
        tag(h, e.pending_turret_upgrade);
        ints(
            h,
            &[
                e.turret_upgrade_ticks,
                e.turret_upgrade_total_ticks,
                e.turret_cooldown_ticks,
                e.stealthed as i32,
                e.ambush_ready as i32,
                e.last_tactical_attack_tick.unwrap_or(-1),
                e.stake_slow_ticks.unwrap_or(0),
                e.stake_cooldown_ticks.unwrap_or(0),
            ],
        );
        tag(h, e.tactical_formation);
    }
    ints(
        h,
        &[id(e.target_entity_id), id(e.explicit_attack_target_id)],
    );
    if let Some(id) = e.guard_target_id {
        h.write_string("guard");
        h.write_int(id as i32)
    }
    h.write_int(e.command_queue.len() as i32);
    for o in &e.command_queue {
        match o {
            QueuedOrder::Move {
                attack,
                target,
                formation,
                slot,
                facing_milli_deg,
            } => {
                h.write_string(if *attack { "attack_move" } else { "move" });
                ints(h, &[target.x, target.y]);
                tag(h, formation);
                point(h, slot.as_ref());
                if let Some(f) = facing_milli_deg {
                    h.write_string("lineFacing");
                    h.write_int(*f)
                }
            }
            QueuedOrder::Target { kind, target_id } => {
                h.write_string(match kind {
                    OrderKind::Gather => "gather",
                    OrderKind::Build => "build",
                    OrderKind::Attack => "attack",
                    OrderKind::Repair => "repair",
                });
                h.write_int(*target_id as i32)
            }
        }
    }
    ints(
        h,
        &[
            id(e.gather_target_id),
            id(e.drop_off_target_id),
            e.attack_cooldown_ticks,
            e.kill_count,
            e.veteran_rank,
            e.charge_dist_milli,
            e.charge_ready as i32,
            e.bracing as i32,
        ],
    );
    string(h, &e.active_ability_id);
    ints(
        h,
        &[
            e.active_ability_ticks,
            e.ability_cooldown_ticks,
            id(e.convert_target_id),
            e.convert_progress_ticks,
            e.convert_cooldown_ticks,
        ],
    );
    point(h, e.attack_ground_target.as_ref());
    h.write_int(e.last_combat_tick.unwrap_or(-1));
    if let Some(n) = e.disengaging_until {
        h.write_string("disengage");
        h.write_int(n)
    }
    if let Some(s) = &e.siege_deployment {
        h.write_string(s);
        h.write_int(e.siege_transition_tick.unwrap_or(-1))
    }
    if let Some((x, y, n)) = e.momentum {
        ints(h, &[x, y, n])
    }
    ints(
        h,
        &[
            id(e.carrying_relic_id),
            e.relic_count,
            e.sacred_owner_id.unwrap_or(-1),
            e.sacred_capturing_player_id.unwrap_or(-1),
            e.sacred_capture_progress,
        ],
    );
    if let Some(r) = &e.paid_build_cost {
        resources(h, r)
    }
    h.write_int(id(e.garrisoned_in_id));
    if let Some(i) = e.mounted_on_wall_id {
        h.write_string("wallTop");
        h.write_int(i as i32)
    }
    ints(
        h,
        &[
            e.gate_locked as i32,
            e.gate_open as i32,
            e.town_bell_active as i32,
        ],
    );
    tag(h, e.saved_job.map(|s| s.0));
    ints(
        h,
        &[
            id(e.saved_job.map(|s| s.1)),
            id(e.trade_home_market_id),
            id(e.trade_remote_market_id),
        ],
    );
    string(h, &e.trade_leg);
    h.write_int(e.trade_gold_carried);
    tag(h, e.trade_cargo_resource.unwrap_or(ResourceType::Gold));
    ints(
        h,
        &[
            e.waystation_owner_id.unwrap_or(-1),
            e.waystation_capturing_player_id.unwrap_or(-1),
            e.waystation_capture_progress,
        ],
    );
    tag(h, e.landmark_age_target);
    string(h, &e.landmark_branch_id);
    if e.landmark_age_target.is_some() {
        ints(
            h,
            &[
                e.is_complete as i32,
                e.construction_work_done,
                e.construction_work_total,
            ],
        )
    }
    ints(
        h,
        &[
            id(e.garrison_order.map(|o| o.0)),
            id(e.garrison_order.map(|o| o.1)),
            e.garrisoned_ids.len() as i32,
        ],
    );
    for &g in &e.garrisoned_ids {
        h.write_int(g as i32)
    }
    h.write_int(e.production_queue.len() as i32);
    for (i, item) in e.production_queue.iter().enumerate() {
        tag(h, item.kind);
        h.write_string(&item.id);
        if item.kind == ProductionQueueItemViewKind::Age {
            string(h, &item.branch_id)
        }
        ints(h, &[item.progress_ticks, item.total_ticks]);
        if let Some(pay) = e.production_payments.get(i).and_then(Option::as_ref) {
            let cost = match item.kind {
                ProductionQueueItemViewKind::Unit => w
                    .definition(e.owner_id, &item.id)
                    .and_then(|d| d.cost.clone()),
                ProductionQueueItemViewKind::Tech => w
                    .table_row("techs", &item.id)
                    .and_then(|t| serde_json::from_value(t["cost"].clone()).ok())
                    .map(|base| crate::rules::research_cost(w, e.owner_id, &base)),
                ProductionQueueItemViewKind::Age => w
                    .table_row("ages", &item.id)
                    .and_then(|t| serde_json::from_value(t["advanceCost"].clone()).ok()),
            };
            crate::economy::hash_production_payment(Some(pay), e.owner_id, cost.as_ref(), h);
        }
    }
    super::motion_hash::write(h, e);
}
