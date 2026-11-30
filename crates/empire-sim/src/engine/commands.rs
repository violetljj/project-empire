use super::{EngineError, World, setup::placement};
use crate::nav::{TravelProfile, clear_sweep};
use empire_contracts::generated::*;
use std::collections::BTreeSet;
impl World {
    pub fn set_age(&mut self, owner: i32, age: AgeId) -> Result<(), EngineError> {
        let p = self
            .players
            .get_mut(&owner)
            .ok_or_else(|| EngineError(format!("unknown player {owner}")))?;
        let advancing = (age as u8) > (p.age as u8);
        p.age = age;
        self.rebuild_resolved_defs(owner)?;
        self.recompute_populations();
        if let Some(tracker) = &mut self.analytics {
            tracker.record_age(owner, age, self.tick);
        }
        self.events.push(SimEvent::AgeAdvanced {
            tick: self.tick,
            player_id: owner,
            new_age: age,
        });
        if advancing {
            crate::rules::on_civ_age_up(self, owner);
        }
        Ok(())
    }
}
fn spawn_tile(w: &World, def: &EntityDef, owner: i32, tx: i32, ty: i32) -> Option<(i32, i32)> {
    let fp = &def.footprint;
    let (width, height) = (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1));
    let (mx, my) = (w.map.width - width, w.map.height - height);
    if mx < 0 || my < 0 {
        return None;
    }
    let x0 = tx.clamp(0, mx);
    let y0 = ty.clamp(0, my);
    let seat = w.players.get(&owner).map(|p| p.team);
    let mut occupied = BTreeSet::new();
    for e in w.entities.iter().filter(|e| e.garrisoned_in_id.is_none()) {
        let other = &w.get_def_for_entity(e).footprint;
        let x = e.tile_x.unwrap_or(e.x / 1000);
        let y = e.tile_y.unwrap_or(e.y / 1000);
        for yy in y..y + e.footprint_tiles_y.or(other.tiles_y).unwrap_or(1) {
            for xx in x..x + e.footprint_tiles_x.or(other.tiles_x).unwrap_or(1) {
                occupied.insert((xx, yy));
            }
        }
    }
    let fits = |x: i32, y: i32| {
        if def.kind == EntityKind::Building && !w.nav.can_place_building(x, y, width, height, None)
        {
            return false;
        }
        if (y..y + height).any(|yy| {
            (x..x + width).any(|xx| {
                occupied.contains(&(xx, yy))
                    || !w.nav.is_walkable(xx, yy, fp.passability_mask, seat, None)
            })
        }) {
            return false;
        }
        let p = Vec2i {
            x: x * 1000 + 500,
            y: y * 1000 + 500,
        };
        fp.shape != EntityDefFootprintShape::Circle
            || clear_sweep(
                &w.nav,
                &p,
                &p,
                TravelProfile {
                    mask: fp.passability_mask,
                    team: seat,
                    radius: fp.radius_milli.unwrap_or(0),
                    excluded_tiles: None,
                },
            )
    };
    if fits(x0, y0) {
        return Some((x0, y0));
    }
    let mut best = None;
    let mut d = i64::MAX;
    for y in 0..=my {
        for x in 0..=mx {
            let dd = i64::from(x - x0).pow(2) + i64::from(y - y0).pow(2);
            if dd < d && fits(x, y) {
                best = Some((x, y));
                d = dd;
            }
        }
    }
    best
}
pub(super) fn execute(w: &mut World, cmd: &SimCommand) {
    let pid = cmd.player_id();
    let Some(player) = w.players.get_mut(&pid) else {
        return;
    };
    match cmd {
        SimCommand::DebugGrantResources { resources: r, .. } => {
            player.resources.food += r.food;
            player.resources.wood += r.wood;
            player.resources.gold += r.gold;
            player.resources.stone += r.stone;
        }
        SimCommand::DebugSetFlags {
            instant_build,
            reveal_mode,
            ..
        } => {
            if let Some(v) = instant_build {
                w.flags.instant_build = *v
            }
            if let Some(v) = reveal_mode {
                w.flags.reveal_mode = *v
            }
        }
        SimCommand::DebugSetAge { age, .. } => {
            if player.age != *age {
                let ages = w.registry.table("ages").unwrap_or_default();
                let resources = &mut player.resources;
                for e in w.entities.iter_mut().filter(|e| e.owner_id == pid) {
                    for i in (0..e.production_queue.len()).rev() {
                        let q = &e.production_queue[i];
                        if q.kind == ProductionQueueItemViewKind::Age {
                            if let Some(cost) =
                                ages.iter().find(|a| a["id"] == q.id).and_then(|a| {
                                    serde_json::from_value::<ResourceBundle>(
                                        a["advanceCost"].clone(),
                                    )
                                    .ok()
                                })
                            {
                                resources.food += cost.food;
                                resources.wood += cost.wood;
                                resources.gold += cost.gold;
                                resources.stone += cost.stone;
                            }
                            e.production_queue.remove(i);
                            if i < e.production_payments.len() {
                                e.production_payments.remove(i);
                            }
                        }
                    }
                }
            }
            w.set_age(pid, *age).expect("validated player");
        }
        SimCommand::DebugSpawnEntity {
            owner_id,
            def_id,
            tile_x,
            tile_y,
            complete,
            ..
        } => {
            if *owner_id != -1 && !w.players.contains_key(owner_id) {
                return;
            }
            if let Some(d) = w.definition(*owner_id, def_id)
                && let Some((x, y)) = spawn_tile(w, d, *owner_id, *tile_x, *tile_y)
            {
                let p = placement(def_id, *owner_id, x, y);
                if w.spawn_entity_at_tile(&p, complete.unwrap_or(true)).is_ok() {
                    w.recompute_populations();
                }
            }
        }
        SimCommand::DebugKillEntities { entity_ids, .. }
        | SimCommand::DeleteEntity { entity_ids, .. } => {
            for &id in entity_ids.iter().collect::<BTreeSet<_>>() {
                if !matches!(cmd, SimCommand::DebugKillEntities { .. }) {
                    let Some(e) = w
                        .entities
                        .get(id)
                        .filter(|e| e.owner_id == pid && e.action != EntityActionState::Dead)
                    else {
                        continue;
                    };
                    let d = w.get_def_for_entity(e);
                    if d.tags.iter().any(|t| t == "king") {
                        continue;
                    }
                    if d.kind == EntityKind::Building
                        && !e.is_complete
                        && let Some(cost) = e.paid_build_cost.as_ref().or(d.cost.as_ref())
                    {
                        let remain = i64::from(
                            (e.construction_work_total - e.construction_work_done).max(0),
                        );
                        let total = i64::from(e.construction_work_total.max(1));
                        let refund = |n: i32| (i64::from(n) * remain / total) as i32;
                        let amounts = (
                            refund(cost.food),
                            refund(cost.wood),
                            refund(cost.gold),
                            refund(cost.stone),
                        );
                        let p = w.players.get_mut(&pid).expect("seat");
                        p.resources.food += amounts.0;
                        p.resources.wood += amounts.1;
                        p.resources.gold += amounts.2;
                        p.resources.stone += amounts.3;
                    }
                }
                if w.entities
                    .get(id)
                    .is_some_and(|e| e.action != EntityActionState::Dead)
                {
                    w.kill_entity(id);
                }
            }
            w.recompute_populations();
        }
        SimCommand::SetRally {
            building_ids,
            target,
            target_entity_id,
            ..
        } => {
            if !w
                .nav
                .in_bounds(target.x.div_euclid(1000), target.y.div_euclid(1000))
            {
                return;
            }
            let target_id = target_entity_id.and_then(|id| {
                let e = w.entities.get(id)?;
                if e.action == EntityActionState::Dead
                    || e.garrisoned_in_id.is_some() && e.mounted_on_wall_id.is_none()
                {
                    return None;
                }
                let x = e.x / 1000;
                let y = e.y / 1000;
                let d = w.get_def_for_entity(e);
                let known = w.flags.reveal_mode == RevealMode::Visible
                    || w.is_visible(pid, x, y)
                    || (d.kind != EntityKind::Unit
                        && (d.wildlife_behavior.is_none() || e.resource_felled)
                        && (w.flags.reveal_mode != RevealMode::Normal
                            || w.fog
                                .grid(pid)
                                .get((y * w.map.width + x) as usize)
                                .is_some_and(|&f| f != 0)));
                (w.mutually_allied(pid, e.owner_id)
                    || known && crate::combat::is_entity_visible(w, pid, e))
                .then_some(id)
            });
            for &id in building_ids {
                if w.entities.get(id as u32).is_some_and(|e| {
                    e.owner_id == pid && e.is_complete && e.action != EntityActionState::Dead && {
                        let d = w.get_def_for_entity(e);
                        d.kind == EntityKind::Building
                            && (d
                                .production
                                .as_ref()
                                .is_some_and(|p| !p.trainable_ids.is_empty())
                                || d.tags.iter().any(|t| t == "castle"))
                    }
                }) && let Some(e) = w.entities.get_mut(id as u32)
                {
                    e.rally_point = Some(target.clone());
                    e.rally_target_entity_id = target_id;
                }
            }
        }
        SimCommand::SetStance {
            entity_ids, stance, ..
        } => {
            for &id in entity_ids {
                if let Some(e) = w.entities.get_mut(id)
                    && e.owner_id == pid
                {
                    e.stance = *stance;
                }
            }
        }
        SimCommand::SetFormation {
            entity_ids,
            formation,
            ..
        } => {
            for &id in entity_ids {
                if let Some(e) = w.entities.get_mut(id)
                    && e.owner_id == pid
                    && e.action != EntityActionState::Dead
                {
                    e.tactical_formation = Some(*formation);
                    e.formation = *formation;
                    e.garrison_order = None;
                    e.transport_landing = None;
                }
            }
        }
        SimCommand::Stop { entity_ids, .. } => {
            for &id in entity_ids {
                if let Some(e) = w.entities.get_mut(id)
                    && e.owner_id == pid
                    && e.action != EntityActionState::Dead
                {
                    e.action = EntityActionState::Idle;
                    e.waypoints.clear();
                    e.target_entity_id = None;
                    e.explicit_attack_target_id = None;
                    e.gather_target_id = None;
                    e.drop_off_target_id = None;
                    e.guard_target_id = None;
                    e.attack_move_target = None;
                    e.attack_ground_target = None;
                    e.command_queue.clear();
                    e.transport_landing = None;
                    e.garrison_order = None;
                    e.motion_hash = None;
                }
            }
        }
        SimCommand::ToggleAutoReseed { enabled, .. } => player.auto_reseed_farms = *enabled,
        SimCommand::ToggleAutoShelter { enabled, .. } => player.auto_shelter_villagers = *enabled,
        SimCommand::SetPlayerAutopilot {
            enabled,
            mode,
            difficulty,
            ..
        } => {
            let mode = mode.unwrap_or(AutopilotMode::Full);
            if *enabled
                && mode != AutopilotMode::Military
                && (!player.autopilot_enabled
                    || player.autopilot_mode == Some(AutopilotMode::Military))
            {
                player.auto_reseed_farms = true
            }
            if !enabled
                || player.autopilot_mode != Some(mode)
                || !player.autopilot_enabled
                || player.autopilot_difficulty
                    != Some(
                        difficulty.unwrap_or(SimCommandSetPlayerAutopilotDifficulty::Grandmaster),
                    )
            {
                player.autopilot_status = None;
            }
            player.autopilot_mode = Some(mode);
            player.autopilot_enabled = *enabled;
            if *enabled {
                player.autopilot_difficulty =
                    Some(difficulty.unwrap_or(SimCommandSetPlayerAutopilotDifficulty::Grandmaster));
            }
        }
        SimCommand::Guard {
            entity_ids,
            target_entity_id,
            ..
        } => super::garrison::assign_guard(w, pid, entity_ids, *target_entity_id),
        SimCommand::Garrison {
            entity_ids,
            building_id,
            ..
        } => super::garrison::assign(w, pid, entity_ids, *building_id),
        SimCommand::Ungarrison {
            building_id,
            target,
            ..
        } => super::garrison::unload(w, pid, *building_id, target.as_ref()),
        SimCommand::SetCampaignDirective { directive, .. } => {
            let army = w
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == pid
                        && w.get_def_for_entity(e).tags.iter().any(|t| t == "military")
                })
                .count() as i32;
            w.players.get_mut(&pid).expect("seat").campaign_directive =
                directive.as_ref().map(|d| CampaignDirective {
                    kind: d.kind,
                    x: d.x.clamp(0, w.map.width * 1000 - 1),
                    y: d.y.clamp(0, w.map.height * 1000 - 1),
                    radius_tiles: d.radius_tiles.unwrap_or(10),
                    retreat_loss_pct: d.retreat_loss_pct.unwrap_or(35),
                    avoid_castles: d.avoid_castles.unwrap_or(true),
                    issued_tick: w.tick as i32,
                    initial_army_count: army,
                });
        }
        _ => {}
    }
}
