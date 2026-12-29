use super::Entity;
use empire_contracts::generated::*;

#[derive(Clone, Copy, Default)]
pub(super) struct ObservationTags {
    pub(super) objective: bool,
    pub(super) sacred: bool,
    pub(super) trade: bool,
    pub(super) herdable: bool,
    pub(super) relic: bool,
    pub(super) waystation: bool,
    pub(super) quarter_turn: bool,
    pub(super) arcade: bool,
    pub(super) wildlife: Option<WildlifeBehaviorDefTemperament>,
}

// Owner, visibility and orders still come from each observation, not this row.
impl From<&EntityDef> for ObservationTags {
    fn from(def: &EntityDef) -> Self {
        let mut tags = ObservationTags {
            waystation: def.is_trade_waystation.unwrap_or(false),
            quarter_turn: def.footprint.quarter_turn == Some(true),
            arcade: def.footprint.arcade_width.is_some(),
            wildlife: def.wildlife_behavior.as_ref().map(|w| w.temperament),
            ..Default::default()
        };
        for tag in &def.tags {
            match tag.as_str() {
                "neutral_market" => tags.objective = true,
                "sacred_site" => tags.sacred = true,
                "trade" => tags.trade = true,
                "herdable" => tags.herdable = true,
                "relic" => tags.relic = true,
                _ => {}
            }
        }
        tags.objective |= tags.sacred || tags.waystation;
        tags
    }
}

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
    /// Seat-local current observation. A commodity choice is public;
    /// whether this shipment is actually loaded is private to its owner.
    #[serde(skip)]
    pub(crate) loaded_cart: bool,
    /// Our receiving door, only while loaded. Not a route, order target or
    /// scout memory: this seat-local hint disappears on delivery/cancellation.
    #[serde(skip)]
    pub receiving_market: Option<u32>,
    /// End of our current move only. Never expose another seat's route or
    /// persist it in a scout report.
    #[serde(skip)]
    pub(crate) march_goal: Option<Vec2i>,
    pub work_target_id: Option<u32>,
    pub rally_point: Option<Vec2i>,
    pub rally_target_entity_id: Option<u32>,
}
impl VisibleEntityView {
    /// This flag is only observed on our own cart, never derived from the
    /// public cargo preference or a remembered market.
    pub fn loaded_cart(&self) -> bool {
        self.loaded_cart
    }

    pub(super) fn observe(e: &Entity, own: bool, open_passage: bool) -> Self {
        Self::project(
            e,
            own,
            open_passage,
            e.def_id.clone(),
            if own {
                e.production_queue.clone()
            } else {
                Vec::new()
            },
            if own {
                e.garrisoned_ids.clone()
            } else {
                Vec::new()
            },
        )
    }

    pub(super) fn observe_at<'a>(
        rows: &'a mut Vec<Self>,
        at: usize,
        e: &Entity,
        own: bool,
        open_passage: bool,
    ) -> &'a mut Self {
        if at == rows.len() {
            rows.push(Self::observe(e, own, open_passage));
            return &mut rows[at];
        }
        let row = &mut rows[at];
        if row.def_id != e.def_id {
            row.def_id.clone_from(&e.def_id);
        }
        if own && !e.production_queue.is_empty() {
            refresh_queue(&mut row.production_queue, &e.production_queue);
        } else {
            row.production_queue.clear();
        }
        if own && !e.garrisoned_ids.is_empty() {
            row.garrisoned_ids.clone_from(&e.garrisoned_ids);
        } else {
            row.garrisoned_ids.clear();
        }
        *row = Self::project(
            e,
            own,
            open_passage,
            std::mem::take(&mut row.def_id),
            std::mem::take(&mut row.production_queue),
            std::mem::take(&mut row.garrisoned_ids),
        );
        row
    }

    /// Keep one exhaustive field list for both new and recycled observations.
    /// Inline the plain field writes into the destination, not the vector work.
    #[inline(always)]
    fn project(
        e: &Entity,
        own: bool,
        open_passage: bool,
        def_id: String,
        production_queue: Vec<ProductionQueueItemView>,
        garrisoned_ids: Vec<u32>,
    ) -> Self {
        let loaded_cart = own && e.action == EntityActionState::Trading && e.trade_gold_carried > 0;
        Self {
            id: e.id,
            regiment_id: None,
            def_id,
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
            production_queue,
            garrisoned_ids,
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
            march_goal: if own && e.action == EntityActionState::Moving {
                e.waypoints.last().cloned()
            } else {
                None
            },
            loaded_cart,
            receiving_market: loaded_cart.then_some(e.trade_home_market_id).flatten(),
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

// Queue progress changes much more frequently than its IDs. The derived
// clone_from of a queue item would allocate fresh strings even for progress.
fn refresh_queue(rows: &mut Vec<ProductionQueueItemView>, current: &[ProductionQueueItemView]) {
    rows.truncate(current.len());
    for (row, item) in rows.iter_mut().zip(current) {
        let ProductionQueueItemView {
            kind,
            id,
            branch_id,
            progress_ticks,
            total_ticks,
        } = item;
        row.kind = *kind;
        if row.id != *id {
            row.id.clone_from(id);
        }
        if row.branch_id != *branch_id {
            row.branch_id.clone_from(branch_id);
        }
        row.progress_ticks = *progress_ticks;
        row.total_ticks = *total_ticks;
    }
    rows.extend_from_slice(&current[rows.len()..]);
}

#[test]
fn observation_tags_match_direct_checks_for_all_definitions() {
    let engine = super::audit::desktop(&["aegis_kingdom"]);
    for def in engine.world().indexed_definitions.iter() {
        let tagged = |key: &str| def.tags.iter().any(|t| t == key);
        let tags = ObservationTags::from(def);
        assert_eq!(tags.trade, tagged("trade"));
        assert_eq!(tags.sacred, tagged("sacred_site"));
        assert_eq!(tags.relic, tagged("relic"));
        assert_eq!(tags.herdable, tagged("herdable"));
        assert_eq!(tags.waystation, def.is_trade_waystation == Some(true));
        assert_eq!(tags.quarter_turn, def.footprint.quarter_turn == Some(true));
        assert_eq!(tags.arcade, def.footprint.arcade_width.is_some());
        assert_eq!(
            tags.wildlife,
            def.wildlife_behavior.as_ref().map(|w| w.temperament)
        );
        assert_eq!(
            tags.objective,
            tagged("neutral_market")
                || tagged("sacred_site")
                || def.is_trade_waystation == Some(true)
        );
    }
}

#[test]
fn reused_observations_follow_queue_progress_replacements_and_changes_of_viewer() {
    let mut actor = Entity::new(9, "town_center".into(), 0, 0);
    actor.garrisoned_ids = vec![3, 4];
    actor.production_queue.push(ProductionQueueItemView {
        id: "feudal".into(),
        branch_id: Some("civil_court".into()),
        kind: ProductionQueueItemViewKind::Age,
        progress_ticks: 1,
        total_ticks: 30,
    });
    let mut rows = Vec::new();
    let mut compare = |e: &Entity, own: bool| {
        let direct = VisibleEntityView::observe(e, own, own);
        let row = VisibleEntityView::observe_at(&mut rows, 0, e, own, own);
        assert_eq!(format!("{direct:?}"), format!("{row:?}"));
    };
    compare(&actor, true);
    actor.production_queue[0].progress_ticks += 1;
    compare(&actor, true);
    actor.production_queue.push(ProductionQueueItemView {
        id: "archer".into(),
        branch_id: None,
        kind: ProductionQueueItemViewKind::Unit,
        progress_ticks: 0,
        total_ticks: 21,
    });
    compare(&actor, true);
    actor.production_queue.remove(0);
    actor.garrisoned_ids.clear();
    compare(&actor, true);
    compare(&actor, false);
    compare(&actor, true);
    actor.production_queue.clear();
    compare(&actor, true);
}

#[test]
fn trade_inspection_never_publishes_loaded_carts() {
    let mut actor = Entity::new(65, "trade_cart".into(), 0, 0);
    actor.action = EntityActionState::Trading;
    actor.trade_gold_carried = 80;
    actor.trade_home_market_id = Some(79);
    let own = VisibleEntityView::observe(&actor, true, false);
    let rival = VisibleEntityView::observe(&actor, false, false);
    assert!(own.loaded_cart() && !rival.loaded_cart());
    assert_eq!(own.receiving_market, Some(79));
    assert_eq!(rival.receiving_market, None);
    let encoded = serde_json::to_value(own).unwrap();
    assert!(encoded.get("loaded_cart").is_none());
    let restored: VisibleEntityView = serde_json::from_value(encoded).unwrap();
    assert!(!restored.loaded_cart && restored.receiving_market.is_none());
    actor.trade_gold_carried = 0;
    let empty = VisibleEntityView::observe(&actor, true, false);
    assert!(!empty.loaded_cart && empty.receiving_market.is_none());
}

#[test]
fn march_destination_is_a_current_observation_for_the_owner_only() {
    let mut actor = Entity::new(83, "trade_cart".into(), 0, 0);
    let goal = Vec2i { x: 1500, y: 3500 };
    actor.action = EntityActionState::Moving;
    actor.replace_waypoints(vec![Vec2i { x: 1500, y: 2500 }, goal.clone()]);
    let own = VisibleEntityView::observe(&actor, true, false);
    assert_eq!(own.march_goal.as_ref(), Some(&goal));
    assert!(
        serde_json::to_value(own)
            .unwrap()
            .get("march_goal")
            .is_none()
    );
    assert!(
        VisibleEntityView::observe(&actor, false, false)
            .march_goal
            .is_none()
    );
    actor.action = EntityActionState::Idle;
    assert!(
        VisibleEntityView::observe(&actor, true, false)
            .march_goal
            .is_none()
    );
}
