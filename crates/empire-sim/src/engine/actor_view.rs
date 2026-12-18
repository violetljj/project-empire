use super::Entity;
use empire_contracts::generated::*;
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct VisibleEntityView {
    pub id: u32,
    pub regiment_id: Option<i32>,
    pub def_id: String,
    pub owner_id: i32,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub hp: i32,
    pub max_hp: i32,
    pub facing_milli_deg: i32,
    pub action: EntityActionState,
    pub is_complete: bool,
    pub construction_work_done: i32,
    pub construction_work_total: i32,
    pub resource_remaining: Option<i32>,
    pub target_entity_id: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub guard_target_id: Option<u32>,
    pub gather_target_id: Option<u32>,
    pub garrisoned_in_id: Option<u32>,
    pub production_queue: Vec<ProductionQueueItemView>,
    pub garrisoned_ids: Vec<u32>,
    pub footprint_tiles_x: Option<i32>,
    pub footprint_tiles_y: Option<i32>,
    /// Current observation only. Old scout reports are not a live street map.
    #[serde(skip)]
    pub(crate) open_passage: bool,
    pub carry_type: Option<ResourceType>,
    pub carry_amount: i32,
    pub garrison_count: usize,
    pub mounted_on_wall_id: Option<u32>,
    pub town_bell_active: bool,
    pub wildlife_enraged: bool,
    pub queued_waypoints: bool,
    pub stance: CombatStance,
    pub formation: FormationType,
    pub attack_cooldown_ticks: i32,
    pub resource_felled: bool,
    pub relic_count: i32,
    pub carrying_relic_id: Option<u32>,
    pub turret_upgrade: Option<TurretUpgradeId>,
    pub sacred_capture_progress: Option<i32>,
    pub waystation_capture_progress: Option<i32>,
    pub sacred_owner_id: Option<i32>,
    pub waystation_owner_id: Option<i32>,
    pub trade_cargo_resource: Option<ResourceType>,
    pub work_target_id: Option<u32>,
    pub rally_point: Option<Vec2i>,
    pub rally_target_entity_id: Option<u32>,
}
impl VisibleEntityView {
    pub(super) fn observe(e: &Entity, own: bool, open_passage: bool) -> Self {
        Self {
            id: e.id,
            regiment_id: None,
            def_id: e.def_id.clone(),
            owner_id: e.owner_id,
            x: e.x,
            y: e.y,
            z: e.z,
            hp: e.hp,
            max_hp: e.max_hp,
            facing_milli_deg: e.facing_milli_deg,
            action: e.action,
            is_complete: e.is_complete,
            construction_work_done: e.construction_work_done,
            construction_work_total: e.construction_work_total,
            resource_remaining: e.resource_remaining,
            target_entity_id: own.then_some(e.target_entity_id).flatten(),
            guard_target_id: own.then_some(e.guard_target_id).flatten(),
            gather_target_id: own.then_some(e.gather_target_id).flatten(),
            garrisoned_in_id: e.garrisoned_in_id,
            production_queue: if own {
                e.production_queue.clone()
            } else {
                Vec::new()
            },
            garrisoned_ids: if own {
                e.garrisoned_ids.clone()
            } else {
                Vec::new()
            },
            footprint_tiles_x: e.footprint_tiles_x,
            footprint_tiles_y: e.footprint_tiles_y,
            open_passage,
            carry_type: own.then_some(e.carry_type).flatten(),
            carry_amount: if own { e.carry_amount } else { 0 },
            garrison_count: e.garrisoned_ids.len(),
            mounted_on_wall_id: e.mounted_on_wall_id,
            town_bell_active: e.town_bell_active,
            wildlife_enraged: e.wildlife_enraged,
            queued_waypoints: own && !e.command_queue.is_empty(),
            stance: e.stance,
            formation: e.formation,
            attack_cooldown_ticks: if own { e.attack_cooldown_ticks } else { 0 },
            resource_felled: e.resource_felled,
            relic_count: e.relic_count,
            carrying_relic_id: e.carrying_relic_id,
            turret_upgrade: e.turret_upgrade,
            sacred_capture_progress: e
                .sacred_owner_id
                .is_some()
                .then_some(e.sacred_capture_progress),
            waystation_capture_progress: e
                .waystation_owner_id
                .is_some()
                .then_some(e.waystation_capture_progress),
            sacred_owner_id: e.sacred_owner_id,
            waystation_owner_id: e.waystation_owner_id,
            trade_cargo_resource: e.trade_cargo_resource,
            work_target_id: if own {
                match e.action {
                    EntityActionState::Returning => e.drop_off_target_id,
                    EntityActionState::Building => e.target_entity_id,
                    _ => e.gather_target_id,
                }
            } else {
                None
            },
            rally_point: own.then(|| e.rally_point.clone()).flatten(),
            rally_target_entity_id: own.then_some(e.rally_target_entity_id).flatten(),
        }
    }
}
