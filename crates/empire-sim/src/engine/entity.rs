use empire_contracts::generated::*;
use std::collections::BTreeMap;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub enum QueuedOrder {
    Move {
        attack: bool,
        target: Vec2i,
        formation: Option<FormationType>,
        slot: Option<Vec2i>,
        facing_milli_deg: Option<i32>,
    },
    Target {
        kind: OrderKind,
        target_id: u32,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
pub enum OrderKind {
    Gather,
    Build,
    Attack,
    Repair,
}

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
// The desktop checkpoint is a named map. An absent optional key and an
// explicit nil both read as None, including in older builds. Preserve all
// Some values (including 0) and the trade fields inspected by replay tools.
pub struct Entity {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub momentum: Option<(i32, i32, i32)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub march_goal: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub motion_hash: Option<super::MotionHash>,
    pub id: u32,
    pub def_id: String,
    pub(super) base_definition_index: u32,
    pub(super) definition_index: u32,
    pub owner_id: i32,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub facing_milli_deg: i32,
    pub hp: i32,
    pub max_hp: i32,
    pub carry_amount: i32,
    pub gather_accum_milli: i32,
    pub construction_work_done: i32,
    pub construction_work_total: i32,
    pub attack_cooldown_ticks: i32,
    pub trade_gold_carried: i32,
    pub kill_count: i32,
    pub veteran_rank: i32,
    pub charge_dist_milli: i32,
    pub active_ability_ticks: i32,
    pub ability_cooldown_ticks: i32,
    pub convert_progress_ticks: i32,
    pub convert_cooldown_ticks: i32,
    pub relic_count: i32,
    pub sacred_capture_progress: i32,
    pub waystation_capture_progress: i32,
    pub turret_upgrade_ticks: i32,
    pub turret_upgrade_total_ticks: i32,
    pub turret_cooldown_ticks: i32,
    pub action: EntityActionState,
    pub stance: CombatStance,
    pub formation: FormationType,
    pub waypoints_revision: u64,
    pub waypoints: Vec<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attack_move_target: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub wildlife_home: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub transport_landing: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rally_point: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attack_ground_target: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub previous_velocity: Option<Vec2i>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub target_entity_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub explicit_attack_target_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub guard_target_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub gather_target_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub drop_off_target_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub carrying_relic_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub garrisoned_in_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub mounted_on_wall_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rally_target_entity_id: Option<u32>,
    pub trade_home_market_id: Option<u32>,
    pub trade_remote_market_id: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub convert_target_id: Option<u32>,
    pub command_queue: Vec<QueuedOrder>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub carry_type: Option<ResourceType>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub trade_cargo_resource: Option<ResourceType>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub villager_role: Option<VillagerRole>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub resource_remaining: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tile_x: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tile_y: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub footprint_tiles_x: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub footprint_tiles_y: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub waystation_owner_id: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub waystation_capturing_player_id: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub sacred_owner_id: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub sacred_capturing_player_id: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub siege_transition_tick: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub last_tactical_attack_tick: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stake_slow_ticks: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stake_cooldown_ticks: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub last_combat_tick: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub disengaging_until: Option<i32>,
    pub is_complete: bool,
    pub resource_felled: bool,
    pub wildlife_enraged: bool,
    pub wildlife_returning: bool,
    pub gate_locked: bool,
    pub gate_open: bool,
    pub town_bell_active: bool,
    pub frozen_locked: bool,
    pub bracing: bool,
    pub charge_ready: bool,
    pub stealthed: bool,
    pub ambush_ready: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub landmark_age_target: Option<AgeId>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub landmark_branch_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub active_ability_id: Option<String>,
    pub trade_leg: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub siege_deployment: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub turret_upgrade: Option<TurretUpgradeId>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pending_turret_upgrade: Option<TurretUpgradeId>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tactical_formation: Option<FormationType>,
    pub production_queue: Vec<ProductionQueueItemView>,
    pub production_payments: Vec<Option<(i32, ResourceBundle)>>,
    pub garrisoned_ids: Vec<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub saved_job: Option<(EntityActionState, u32)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub paid_build_cost: Option<ResourceBundle>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub garrison_order: Option<(u32, u32)>,
}

#[test]
fn checkpoint_can_omit_nil_but_not_an_explicit_zero() -> serde_json::Result<()> {
    let mut entity = Entity::new(1, String::from("unit"), 0, 0);
    entity.stake_cooldown_ticks = Some(0);
    let mut sparse = serde_json::to_value(entity)?;
    assert!(sparse.get("target_entity_id").is_none());
    assert_eq!(sparse["stake_cooldown_ticks"], 0);
    assert!(sparse.get("trade_leg").is_some());
    let restored: Entity = serde_json::from_value(sparse.clone())?;
    assert_eq!(restored.target_entity_id, None);
    assert_eq!(restored.stake_cooldown_ticks, Some(0));
    sparse["target_entity_id"] = serde_json::Value::Null;
    let old: Entity = serde_json::from_value(sparse)?;
    assert_eq!(old.target_entity_id, None);
    assert_eq!(old.stake_cooldown_ticks, Some(0));
    Ok(())
}
impl Entity {
    pub fn cancel_march(&mut self) {
        self.guard_target_id = None;
        self.march_goal = None;
        self.motion_hash = None;
        self.garrison_order = None;
        self.transport_landing = None;
        self.attack_move_target = None;
    }
    pub fn replace_waypoints(&mut self, points: Vec<Vec2i>) {
        self.waypoints = points;
        self.waypoints_revision += 1;
    }
    pub(super) fn new(id: u32, def_id: String, owner_id: i32, base_definition_index: u32) -> Self {
        Self {
            momentum: None,
            march_goal: None,
            motion_hash: None,
            id,
            def_id,
            base_definition_index,
            definition_index: base_definition_index,
            owner_id,
            x: 0,
            y: 0,
            z: 0,
            facing_milli_deg: 0,
            hp: 0,
            max_hp: 0,
            carry_amount: 0,
            gather_accum_milli: 0,
            construction_work_done: 0,
            construction_work_total: 0,
            attack_cooldown_ticks: 0,
            trade_gold_carried: 0,
            kill_count: 0,
            veteran_rank: 0,
            charge_dist_milli: 0,
            active_ability_ticks: 0,
            ability_cooldown_ticks: 0,
            convert_progress_ticks: 0,
            convert_cooldown_ticks: 0,
            relic_count: 0,
            sacred_capture_progress: 0,
            waystation_capture_progress: 0,
            turret_upgrade_ticks: 0,
            turret_upgrade_total_ticks: 0,
            turret_cooldown_ticks: 0,
            action: EntityActionState::Idle,
            stance: CombatStance::StandGround,
            formation: FormationType::Box,
            waypoints_revision: 0,
            waypoints: Vec::new(),
            attack_move_target: None,
            wildlife_home: None,
            transport_landing: None,
            rally_point: None,
            attack_ground_target: None,
            previous_velocity: None,
            target_entity_id: None,
            explicit_attack_target_id: None,
            guard_target_id: None,
            gather_target_id: None,
            drop_off_target_id: None,
            carrying_relic_id: None,
            garrisoned_in_id: None,
            mounted_on_wall_id: None,
            rally_target_entity_id: None,
            trade_home_market_id: None,
            trade_remote_market_id: None,
            convert_target_id: None,
            command_queue: Vec::new(),
            carry_type: None,
            trade_cargo_resource: None,
            villager_role: None,
            resource_remaining: None,
            tile_x: None,
            tile_y: None,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
            waystation_owner_id: None,
            waystation_capturing_player_id: None,
            sacred_owner_id: None,
            sacred_capturing_player_id: None,
            siege_transition_tick: None,
            last_tactical_attack_tick: None,
            stake_slow_ticks: None,
            stake_cooldown_ticks: None,
            last_combat_tick: None,
            disengaging_until: None,
            is_complete: false,
            resource_felled: false,
            wildlife_enraged: false,
            wildlife_returning: false,
            gate_locked: false,
            gate_open: false,
            town_bell_active: false,
            frozen_locked: false,
            bracing: false,
            charge_ready: false,
            stealthed: false,
            ambush_ready: false,
            landmark_age_target: None,
            landmark_branch_id: None,
            active_ability_id: None,
            trade_leg: None,
            siege_deployment: None,
            turret_upgrade: None,
            pending_turret_upgrade: None,
            tactical_formation: None,
            production_queue: Vec::new(),
            production_payments: Vec::new(),
            garrisoned_ids: Vec::new(),
            saved_job: None,
            paid_build_cost: None,
            garrison_order: None,
        }
    }
}

/// IDs are monotonic. Removed slots stay vacant so no surviving identifier shifts.
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub struct EntityStore {
    #[serde(skip)]
    pub(super) rosters: super::roster::Rosters,
    slots: Vec<Option<Entity>>,
    len: usize,
}
impl EntityStore {
    pub fn get(&self, id: u32) -> Option<&Entity> {
        self.slots.get(id.checked_sub(1)? as usize)?.as_ref()
    }
    pub fn get_mut(&mut self, id: u32) -> Option<&mut Entity> {
        self.slots.get_mut(id.checked_sub(1)? as usize)?.as_mut()
    }
    pub fn next_id(&self) -> u32 {
        u32::try_from(self.slots.len() + 1).expect("entity ID space exhausted")
    }
    pub(super) fn insert(&mut self, entity: Entity, def: &EntityDef) {
        assert_eq!(entity.id, self.next_id());
        self.rosters.add(entity.id, entity.owner_id, def);
        self.slots.push(Some(entity));
        self.len += 1;
    }
    pub fn remove(&mut self, id: u32) -> Option<Entity> {
        let old = self.slots.get_mut(id.checked_sub(1)? as usize)?.take()?;
        self.rosters.remove(id);
        if old.action != EntityActionState::Dead {
            self.len -= 1;
        }
        Some(old)
    }
    pub fn iter(&self) -> impl Iterator<Item = &Entity> {
        self.history()
            .filter(|e| e.action != EntityActionState::Dead)
    }
    pub fn iter_mut(&mut self) -> impl Iterator<Item = &mut Entity> {
        self.slots
            .iter_mut()
            .flatten()
            .filter(|e| e.action != EntityActionState::Dead)
    }
    pub(crate) fn for_each_unit_or_building(&mut self, mut visit: impl FnMut(&mut Entity)) {
        for &id in self.rosters.ids(super::Roster::UnitsAndBuildings) {
            visit(
                self.slots[id as usize - 1]
                    .as_mut()
                    .expect("live entity slot"),
            );
        }
    }
    pub fn history(&self) -> impl Iterator<Item = &Entity> {
        self.slots.iter().flatten()
    }
    pub(super) fn mark_dead(&mut self, id: u32) -> Option<Entity> {
        let e = self.get_mut(id)?;
        if e.action == EntityActionState::Dead {
            return None;
        }
        let before = e.clone();
        e.cancel_march();
        e.action = EntityActionState::Dead;
        e.hp = 0;
        self.rosters.remove(id);
        self.len -= 1;
        Some(before)
    }
    pub(super) fn saved_slots_valid(&self) -> bool {
        self.slots.len() < u32::MAX as usize
            && self.slots.iter().enumerate().all(|(index, slot)| {
                slot.as_ref()
                    .is_none_or(|entity| entity.id as usize == index + 1)
            })
            && self.iter().count() == self.len
    }

    pub fn len(&self) -> usize {
        self.len
    }
    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
}

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct Projectile {
    pub id: u32,
    pub owner_id: i32,
    pub source_entity_id: u32,
    pub target_entity_id: Option<u32>,
    pub kind: String,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub start_x: i32,
    pub start_y: i32,
    pub start_z: i32,
    pub target_x: i32,
    pub target_y: i32,
    pub target_z: i32,
    pub arc_height_milli: i32,
    pub elapsed_ticks: i32,
    pub total_ticks: i32,
    pub splash_radius_milli: i32,
    pub friendly_fire: bool,
    pub damage_by_class: BTreeMap<String, i32>,
    pub source_elevation: i32,
    pub ambush: bool,
    pub flank_bonus: bool,
    pub siege: bool,
    pub charge_bonus: i32,
}
