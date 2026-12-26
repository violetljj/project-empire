use super::{Entity, EntityStore, Projectile};
use crate::{content::ContentRegistry, economy::SeasonClock, math::SeededRng, nav::NavGrid};
use empire_contracts::{generated::*, map::MapDocument};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MatchConfig {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ruleset: Option<RulesetId>,
    pub seed: i64,
    pub map: MapDocument,
    pub players: Vec<ReplayPlayer>,
    pub max_population_cap: Option<i32>,
    pub victory_mode: Option<VictoryMode>,
    pub diplomacy_locked: Option<bool>,
    pub starting_age: Option<AgeId>,
    pub starting_resources_mode: Option<StartingResourcesMode>,
    pub reveal_mode: Option<RevealMode>,
    pub treaty_minutes: Option<i32>,
    pub seasons_enabled: Option<bool>,
    pub retain_history: Option<bool>,
}
#[derive(Debug)]
pub struct EngineError(pub String);
impl std::fmt::Display for EngineError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for EngineError {}
impl From<serde_json::Error> for EngineError {
    fn from(err: serde_json::Error) -> Self {
        Self(err.to_string())
    }
}

#[derive(Clone, Deserialize, Serialize)]
pub struct Player {
    pub player_id: i32,
    pub name: String,
    pub civ_id: String,
    pub team: i32,
    pub color_index: i32,
    pub is_ai: bool,
    pub age: AgeId,
    pub resources: ResourceBundle,
    pub population: i32,
    pub population_cap: i32,
    pub score: i32,
    pub defeated: bool,
    pub researched_tech_ids: BTreeSet<String>,
    #[serde(skip)]
    pub build_power_milli: Arc<BTreeMap<String, i32>>,
    pub strategic_intent: Option<StrategicIntent>,
    pub autopilot_status: Option<String>,
    #[serde(skip)]
    pub resolved_defs: Arc<super::Catalogue>,
    pub diplomacy: BTreeMap<i32, DiplomaticStance>,
    pub auto_reseed_farms: bool,
    pub auto_shelter_villagers: bool,
    pub market_fee_percent: Option<i32>,
    pub war_weariness: i32,
    pub(crate) regional_war: bool,
    pub overlord_id: Option<i32>,
    pub vassal_tax_remainders: Option<ResourceBundle>,
    pub last_hostile_killer_id: Option<i32>,
    pub truces: BTreeMap<i32, i32>,
    pub last_visible_attacks: BTreeMap<i32, u32>,
    pub last_war_contact: BTreeMap<i32, i32>,
    pub autopilot_enabled: bool,
    pub autopilot_mode: Option<AutopilotMode>,
    pub autopilot_difficulty: Option<SimCommandSetPlayerAutopilotDifficulty>,
    pub campaign_directive: Option<CampaignDirective>,
    pub prestige: i32,
    pub economic_policy_id: Option<String>,
    pub doctrine_id: Option<String>,
    pub policy_cooldown_ticks: i32,
    pub prosperity_score: i32,
    pub prosperity_tier: i32,
    pub civ_kill_counter: i32,
    pub civ_kill_progress: BTreeMap<String, i32>,
    pub civ_attack_buff_ticks: i32,
    pub civ_attack_buff_pct: i32,
    pub active_edict_id: Option<String>,
    pub active_edict_ticks: i32,
    pub edict_cooldown_ticks: i32,
    pub chosen_age_branches: BTreeMap<String, String>,
}
impl Player {
    pub fn stance(&self, id: i32) -> DiplomaticStance {
        if id == self.player_id {
            DiplomaticStance::Ally
        } else {
            self.diplomacy
                .get(&id)
                .copied()
                .unwrap_or(DiplomaticStance::Enemy)
        }
    }
    pub(super) fn new(
        cfg: &ReplayPlayer,
        age: AgeId,
        resources: ResourceBundle,
        economic_policy_id: Option<String>,
    ) -> Self {
        Self {
            player_id: cfg.player_id,
            name: cfg.name.clone(),
            civ_id: cfg.civ_id.clone(),
            team: cfg.team,
            color_index: cfg.color_index,
            is_ai: cfg.is_ai,
            age,
            resources,
            economic_policy_id,
            population: 0,
            population_cap: 0,
            score: 0,
            defeated: false,
            researched_tech_ids: BTreeSet::new(),
            build_power_milli: Arc::default(),
            strategic_intent: None,
            autopilot_status: None,
            resolved_defs: Arc::default(),
            diplomacy: BTreeMap::new(),
            auto_reseed_farms: cfg.is_ai,
            auto_shelter_villagers: false,
            market_fee_percent: None,
            war_weariness: 0,
            regional_war: false,
            overlord_id: None,
            vassal_tax_remainders: None,
            last_hostile_killer_id: None,
            truces: BTreeMap::new(),
            last_visible_attacks: BTreeMap::new(),
            last_war_contact: BTreeMap::new(),
            autopilot_enabled: false,
            autopilot_mode: None,
            autopilot_difficulty: None,
            campaign_directive: None,
            prestige: 0,
            doctrine_id: None,
            policy_cooldown_ticks: 0,
            prosperity_score: 0,
            prosperity_tier: 0,
            civ_kill_counter: 0,
            civ_kill_progress: BTreeMap::new(),
            civ_attack_buff_ticks: 0,
            civ_attack_buff_pct: 0,
            active_edict_id: None,
            active_edict_ticks: 0,
            edict_cooldown_ticks: 0,
            chosen_age_branches: BTreeMap::new(),
        }
    }
}
#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct AlliedFlareView {
    pub tick: u32,
    pub player_id: i32,
    pub x: i32,
    pub y: i32,
    pub intent: SimCommandMapFlareIntent,
    pub note: Option<String>,
}
pub struct World {
    pub(crate) delegation: crate::desktop_ai::delegation::Delegation,
    pub(crate) mechanics: Option<crate::mechanics::Mechanics>,
    pub(crate) territory: Option<crate::rules::Territory>,
    pub residents: Option<crate::economy::residents::Residents>,
    pub regiments: Option<crate::regiments::Regiments>,
    pub active_terrain_stakes: Vec<u32>,
    pub forest_cover: Option<Vec<u8>>,
    pub shelter_watches: BTreeMap<i32, crate::economy::ShelterWatch>,
    pub influence_bonuses: BTreeMap<u32, i32>,
    pub unit_attack_bonuses: BTreeMap<u32, i32>,
    pub analytics: Option<super::MatchTracker>,
    pub internal_commands: Vec<SimCommand>,
    pub all_players_defeated: bool,
    pub regicide_kills: BTreeMap<u32, i32>,
    pub recent_tributes: Vec<(u32, i32, i32, i32)>,
    pub tick: u32,
    pub(crate) building_topology_version: u64,
    pub entities: EntityStore,
    pub players: super::IdRows<i32, Player>,
    pub map: Arc<MapDocument>,
    pub registry: Arc<ContentRegistry>,
    pub rng: SeededRng,
    pub queued_facing: Option<i32>,
    pub events: Vec<SimEvent>,
    pub nav: NavGrid,
    pub base_defs: BTreeMap<String, EntityDef>,
    pub(super) definition_ids: BTreeMap<String, u32>,
    pub(super) indexed_definitions: super::definitions::DefinitionTable,
    pub(super) player_definition_offsets: BTreeMap<i32, u32>,
    pub(super) span_defs: BTreeMap<i32, super::span::SpanDefs>,
    pub config: MatchConfig,
    pub flags: DebugFlags,
    pub treaty_remaining_ticks: i32,
    pub market_prices: MarketPrices,
    pub season: Option<SeasonClock>,
    pub carried_farm_ids: BTreeMap<u32, u32>,
    pub projectiles: Vec<Projectile>,
    pub next_projectile_seq: u32,
    pub tactical_callouts: BTreeMap<(String, i32, i32), u32>,
    pub last_attack_alert_tick: BTreeMap<String, u32>,
    pub victory_countdown: Option<VictoryCountdown>,
    pub game_over: Option<SimEvent>,
    pub waystation_vision_changed: bool,
    pub next_terms_offer_id: i32,
    pub terms_offers: BTreeMap<u32, DiplomaticOffer>,
    pub human_terms_offer_ids: BTreeSet<u32>,
    /// Per-party UI receipts only. Never consulted by simulation, hashed or saved.
    pub(crate) treaty_receipts: BTreeMap<i32, Vec<crate::rules::TreatyReceipt>>,
    pub recent_flares: Vec<(AlliedFlareView, Vec<i32>)>,
    pub fog: crate::rules::FogOfWar,
    pub(super) winter_charts: std::sync::Mutex<BTreeMap<i32, super::winter::Chart>>,
}
impl World {
    /// Switch a living resident's role without replacing the entity referenced by its home or job.
    pub(crate) fn change_resident_definition(&mut self, id: u32, def_id: &str) -> bool {
        let Some(entity) = self.entities.get(id).filter(|e| e.hp > 0) else {
            return false;
        };
        let Some(&base) = self.definition_ids.get(def_id) else {
            return false;
        };
        let index = self.seat_definition_index(entity.owner_id, base);
        let target = &self.indexed_definitions[index as usize];
        let Some(health) = target
            .health
            .as_ref()
            .filter(|_| target.kind == EntityKind::Unit)
        else {
            return false;
        };
        let max_hp = crate::combat::veteran_hit_points(health.max_hp, entity.veteran_rank).max(1);
        let hp = i64::from(entity.hp) * i64::from(max_hp) / i64::from(entity.max_hp.max(1));
        // Refit recipes may change stable tags (trade, healer, etc.) while
        // retaining the same entity ID. Match the roster rebuilt on reload.
        let owner = entity.owner_id;
        if entity.definition_index != index && entity.action != EntityActionState::Dead {
            let captured = entity.captured();
            self.entities.rosters.remove(id);
            self.entities.rosters.add(id, owner, target, captured);
        }
        let entity = self.entities.get_mut(id).expect("living resident exists");
        entity.hp = hp.clamp(1, i64::from(max_hp)) as i32;
        entity.max_hp = max_hp;
        entity.def_id.clone_from(&target.id);
        entity.base_definition_index = base;
        entity.definition_index = index;
        true
    }
    #[inline]
    pub fn get_def_for_entity(&self, e: &Entity) -> &EntityDef {
        &self.indexed_definitions[e.definition_index as usize]
    }
    #[inline]
    pub(crate) fn base_def_for_entity(&self, e: &Entity) -> &EntityDef {
        &self.indexed_definitions[e.base_definition_index as usize]
    }

    pub(super) fn seat_definition_index(&self, owner: i32, base: u32) -> u32 {
        self.player_definition_offsets
            .get(&owner)
            .copied()
            .unwrap_or(0)
            + base
    }
    pub(crate) fn change_entity_owner(&mut self, id: u32, owner: i32) -> &mut Entity {
        let e = self.entities.get(id).expect("entity exists");
        let base = e.base_definition_index;
        let span = e.footprint_tiles_x.zip(e.footprint_tiles_y);
        let index = self.court_slot(owner, base, span);
        let e = self.entities.get(id).expect("existing lot");
        if owner != e.owner_id
            && self.get_def_for_entity(e).kind == empire_contracts::generated::EntityKind::Building
            && let Some(mechanics) = &mut self.mechanics
        {
            mechanics.invalidate_districts();
        }
        if (e.owner_id == -1) != (owner == -1) && e.action != EntityActionState::Dead {
            let captured = e.captured();
            self.entities.rosters.remove(id);
            self.entities.rosters.add(
                id,
                owner,
                &self.indexed_definitions[index as usize],
                captured,
            );
        }
        let e = self.entities.get_mut(id).expect("entity exists");
        e.owner_id = owner;
        e.definition_index = index;
        e
    }
    pub fn builder_power_milli(&self, owner: i32, d: &EntityDef) -> Option<i32> {
        let g = d.gatherer.as_ref()?;
        Some(
            self.players
                .get(&owner)
                .and_then(|p| p.build_power_milli.get(&d.id).copied())
                .unwrap_or(g.build_power_per_tick * 1000),
        )
    }
    pub fn definition(&self, owner: i32, id: &str) -> Option<&EntityDef> {
        self.players
            .get(&owner)
            .and_then(|p| p.resolved_defs.get(id))
            .or_else(|| self.base_defs.get(id))
    }
    pub fn mutually_allied(&self, a: i32, b: i32) -> bool {
        self.players
            .get(&a)
            .is_some_and(|p| p.stance(b) == DiplomaticStance::Ally)
            && self
                .players
                .get(&b)
                .is_some_and(|p| p.stance(a) == DiplomaticStance::Ally)
    }
    pub fn table_row(&self, table: &str, id: &str) -> Option<&serde_json::Value> {
        self.registry.row(table, id)
    }
}
