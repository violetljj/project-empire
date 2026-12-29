use std::{
    collections::{BTreeMap, BTreeSet},
    sync::{Arc, Mutex},
};

pub use empire_contracts::generated::{
    DesktopHudOutcome as MatchOutcome, DesktopHudOutcomeReason as OutcomeReason,
    DesktopHudOutcomeResult as MatchResult, DesktopHudSummary as PostMatchSummary,
};
use empire_contracts::{
    generated::{
        AgeDef, CivilizationDef, DesktopCampState, DesktopDelegation, DesktopEntityActivity,
        DesktopHudMechanics, DesktopHudNotice, DesktopHudSaveSlot, HegemonyProgress, MarketPrices,
        ProjectileRenderState, RegionView, ResourceBundle, ResourceType, SimCommand, SimEvent,
        TechDef, Vec2i, VillagerRole,
    },
    map::MapDocument,
};
use empire_sim::{
    economy::residents::{CityEntityView, CityPlayerView},
    engine::World,
};

pub use crate::engine_runner::{Moment, WatchScore};
pub use empire_sim::regiments::Withdrawal;

mod observed_names;
pub use observed_names::ObservedNames;

pub type PendingSaveList = Arc<Mutex<Option<Vec<DesktopHudSaveSlot>>>>;

/// Appearance of an observed actor; never part of authoritative simulation state.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
pub enum ActorLook {
    #[default]
    Plain,
    Captive {
        kneeling: bool,
        former_owner: i32,
    },
    Stage(u8),
    Cold,
    /// The last visible rectangle in world axes and the local plan of its
    /// model. They can differ after a turn, a transfer or a legacy save.
    Court {
        site: [u8; 2],
        model: [u8; 2],
        #[serde(default)]
        passage: bool,
    },
    /// Opening of a visible siege engine's braces, from folded to fully seated.
    /// No target, cooldown or order is included.
    Emplacement(u8),
}

impl ActorLook {
    /// Whether the observed building spans an open lane. This belongs to the
    /// owner's plan, not the viewing player's build menu or the model name.
    pub fn passage(self) -> bool {
        matches!(self, Self::Court { passage: true, .. })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct EntityView {
    pub id: u32,
    pub regiment_id: Option<i32>,
    pub owner_id: i32,
    pub model_index: u32,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub radius_milli: i32,
    pub facing_milli_deg: i32,
    pub activity: DesktopEntityActivity,
    pub look: ActorLook,
    pub hp_permille: i32,
    pub build_permille: Option<i32>,
    pub carrying: Option<ResourceType>,
    /// Visible work is independent of the last cargo (including the first swing).
    pub work_role: Option<VillagerRole>,
    /// Fraction of the worker's capacity, in percent, for pack silhouettes.
    pub load_percent: u8,
    /// Simulation tick at which the death event was emitted.
    pub death_tick: Option<u32>,
}

impl Default for EntityView {
    fn default() -> Self {
        Self {
            id: 0,
            regiment_id: None,
            owner_id: -1,
            model_index: 0,
            x: 0,
            y: 0,
            z: 0,
            radius_milli: 0,
            facing_milli_deg: 0,
            activity: DesktopEntityActivity::Idle,
            look: ActorLook::Plain,
            hp_permille: 1_000,
            build_permille: None,
            carrying: None,
            work_role: None,
            load_percent: 0,
            death_tick: None,
        }
    }
}

/// A building or resource at its last observed position. The horizontal
/// coordinates are world x and z in tiles, and facing is in degrees.
#[derive(Clone, Debug, PartialEq, serde::Deserialize, serde::Serialize)]
pub struct RememberedView {
    pub id: u32,
    #[serde(with = "remembered_definition")]
    pub def_id: Arc<str>,
    /// Index into the same `WorldView::model_ids` table as live entities.
    pub model_index: u32,
    pub owner_id: i32,
    pub x: f32,
    pub z: f32,
    pub facing_deg: f32,
    pub build_permille: Option<i32>,
    /// Frozen at the last observation. Saves from before looks were recorded have no variant.
    #[serde(default)]
    pub look: ActorLook,
}

mod remembered_definition {
    use serde::{Deserialize, Deserializer, Serialize, Serializer};
    use std::sync::Arc;

    pub(super) fn serialize<S: Serializer>(id: &Arc<str>, writer: S) -> Result<S::Ok, S::Error> {
        id.as_ref().serialize(writer)
    }

    pub(super) fn deserialize<'de, D: Deserializer<'de>>(reader: D) -> Result<Arc<str>, D::Error> {
        String::deserialize(reader).map(Arc::from)
    }
}

/// A witnessed combat loss, detached from the live and remembered actor lists.
/// The renderer already owns the last seen model; no hidden pose is sent.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct BuildingLoss {
    pub id: u32,
    pub tick: u32,
}

/// An observed release, tied to a seat-local projectile ID. No destination,
/// aim, lifetime, target or weapon data. Dropped on the first visibility gap.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Launch {
    pub shot: i32,
    pub source: u32,
    pub tick: u32,
    /// First observed head, in host x/y/elevation milli-tiles.
    pub origin: [i32; 3],
}

/// Session-local world projection. Entity IDs are sorted and coordinates are in milli-tiles.
/// Live entities use the x/y plane for the battlefield and z for elevation.
#[derive(Clone, Default)]
pub struct WorldView {
    pub tick: u32,
    pub speed: crate::SimSpeed,
    pub paused: bool,
    /// Spectators use the first seat's camera, fog and HUD, with local orders disabled.
    pub observing: bool,
    /// Checksum captured at the last completed replay checkpoint.
    pub state_hash: u32,
    pub map_width_tiles: u32,
    pub map_height_tiles: u32,
    pub model_ids: Arc<[String]>,
    pub native_map: Option<Arc<MapDocument>>,
    pub local_civilization: Option<Arc<CivilizationDef>>,
    /// Shared, read-only content for the native HUD's command card.
    pub age_defs: Arc<[AgeDef]>,
    pub tech_defs: Arc<[TechDef]>,
    pub civilization_defs: Arc<[CivilizationDef]>,
    pub entities: Vec<EntityView>,
    /// Last second in event order, including ticks skipped by a busy renderer.
    pub building_losses: Arc<Vec<BuildingLoss>>,
    /// Seat-visible flight only. Velocity is displacement over the last observed tick,
    /// in milli-tiles; IDs are local to this observer, not simulation sequence numbers.
    pub projectiles: Vec<ProjectileRenderState>,
    /// Only shots witnessed leaving a visible source can use a weapon socket.
    pub launches: Vec<Launch>,
    /// Last observations on explored tiles that are no longer visible, sorted by ID.
    /// Consecutive views share the immutable slice until a memory enters or leaves it.
    pub remembered: Arc<[RememberedView]>,
    pub player_view: Option<Arc<empire_sim::engine::PlayerView>>,
    /// Current, visible unit titles only; never a rival's research or statistics.
    pub observed_names: ObservedNames,
    pub regions: Option<Vec<RegionView>>,
    pub hegemony_progress: Option<HegemonyProgress>,
    pub hegemony_targets: Option<empire_sim::rules::HegemonyTargets>,
    pub treaty_brief: empire_sim::rules::TreatyBrief,
    pub race_reading: Option<empire_sim::rules::RaceReading>,
    pub flag_guards: BTreeMap<String, usize>,
    /// Non-moving participants on visible flags. Own seat only.
    pub flag_guard_ids: BTreeMap<String, Vec<u32>>,
    pub journal: Arc<Vec<Moment>>,
    pub trial: Option<Arc<empire_sim::rules::TrialReading>>,
    pub watch: Option<WatchScore>,
    pub can_resign: bool,
    pub rematch: Option<crate::skeleton_match::Rematch>,
    pub region_blockers: BTreeSet<u32>,
    /// City details for this seat's homes, workplaces and residents, including its sheltered residents.
    pub city_entities: BTreeMap<u32, CityEntityView>,
    pub city_player: Option<CityPlayerView>,
    /// Local seat only. Never inferred from wallet changes.
    pub harvest: Option<crate::hud::Harvest>,
    /// Actual deposits of the viewing seat, including simultaneous returns.
    /// Runtime-only: never an estimate from cargo disappearance or a wallet.
    pub deliveries: Vec<empire_sim::economy::PaidTrip>,
    /// Visible camp state. Only the local seat receives usable unpack coordinates.
    pub camps: BTreeMap<u32, DesktopCampState>,
    pub unpack_sites: BTreeMap<u32, Vec<Vec2i>>,
    pub packable_building_ids: Arc<[String]>,
    /// Gold per 100 units: ask and net bid for this seat, when a market is open.
    pub market_quotes: Option<(MarketPrices, MarketPrices)>,
    /// Only this seat's own agreements, never the truces between other rulers.
    pub truce_ends: BTreeMap<i32, i32>,
    pub slaughter_choices: BTreeMap<u32, Vec<i32>>,
    pub mechanics: Option<DesktopHudMechanics>,
    pub delegation: Option<DesktopDelegation>,
    pub mechanic_blocked_entities: BTreeSet<String>,
    pub mechanic_blocked_technologies: BTreeSet<String>,
    pub resident_def_id: Option<Arc<str>>,
    pub blocked_resident_training: BTreeSet<u32>,
    pub notices: Vec<DesktopHudNotice>,
    #[doc(hidden)]
    pub pending_saves: Option<PendingSaveList>,
    pub last_under_attack: Option<Vec2i>,
    /// Current quotes for this seat's eligible regiments, calculated by the simulation.
    pub reinforcement_costs: BTreeMap<i32, ResourceBundle>,
    pub reinforcement_hints: BTreeMap<i32, empire_sim::regiments::ReinforcementHint>,
    /// Direction and timing for the viewing player's shaken regiments only.
    pub withdrawal: BTreeMap<i32, Withdrawal>,
    /// This seat's own pending movement orders, never an enemy path or nav mesh.
    pub routes: BTreeMap<u32, crate::input::routes::UnitRoute>,
    pub regiment_rules: Option<Arc<empire_sim::regiments::config::RegimentRules>>,
    /// Number of live entities in the authoritative world, including neutral and hidden entities.
    pub total_entities: usize,
    /// The local seat's result and statistics are frozen at its first terminal event.
    pub outcome: Option<MatchOutcome>,
    pub summary: Option<PostMatchSummary>,
}

impl WorldView {
    pub(crate) fn project_city(&mut self, world: &World) {
        self.city_entities.clear();
        self.blocked_resident_training.clear();
        let Some((city, seat)) = world.residents.as_ref().zip(self.player_view.as_deref()) else {
            self.city_player = None;
            self.resident_def_id = None;
            return;
        };
        self.city_player = Some(city.local_view(world, seat.player_id));
        let resident = city.resident_def_id();
        if self.resident_def_id.as_deref() != Some(resident) {
            self.resident_def_id = Some(Arc::from(resident));
        }
        self.blocked_resident_training
            .extend(seat.own_entities.iter().filter_map(|e| {
                let def = seat.resolved_defs.get(&e.def_id)?;
                city.blocks_training(def, resident).then_some(e.id)
            }));
        for id in seat
            .own_entities
            .iter()
            .map(|entity| entity.id)
            .chain(seat.own_passengers.iter().copied())
        {
            let mut detail = city.entity_view(id);
            if let Some(beds) = detail.capacity
                && let Some(actor) = world.entities.get(id)
            {
                let def = world.get_def_for_entity(actor);
                detail.population_support = city
                    .house_support(id, def, &world.base_defs[&def.id])
                    .filter(|&support| support != beds);
            }
            if detail != CityEntityView::default() {
                self.city_entities.insert(id, detail);
            }
        }
    }
}

/// The simulation owned by the host thread, including its viewer-filtered projection.
pub trait SimRunner: Send + 'static {
    #[doc(hidden)]
    fn save_engine(&mut self) -> Option<&mut crate::EngineRunner> {
        None
    }

    fn match_ended(&self) -> bool {
        false
    }

    /// Advance the currently open tick, accepting its complete command batch in delivery order.
    fn tick(&mut self, commands: &[SimCommand]);

    /// Fill the engine-owned fields of the reusable render buffer. The host supplies the tick
    /// boundary and checksum.
    fn write_view(&self, out: &mut WorldView);

    /// Move the events of the last processed tick into the output in emission order.
    fn take_events(&mut self, out: &mut Vec<SimEvent>);

    /// Replay checksum captured at the engine's checkpoint, or the initial hash before the first
    /// tick.
    fn state_hash(&self) -> u32;

    /// The complete replay batch. Engines with ordinary AI seats can supply their recorded orders
    /// together with the external commands.
    fn take_replay_commands(&mut self, external: Vec<SimCommand>) -> Vec<SimCommand> {
        external
    }
}
