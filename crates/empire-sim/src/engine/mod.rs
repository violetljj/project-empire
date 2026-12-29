//! Headless fixed-tick engine. System registration preserves the TS phase order.
mod analytics;
#[cfg(test)]
mod audit;
mod battles;
mod chronicle;
mod heroes;
#[cfg(test)]
mod tests;
pub use analytics::MatchTracker;
mod actor_view;
mod by_entity;
pub(crate) use by_entity::ByEntity;
pub use by_entity::IdRows;
#[cfg(test)]
mod bench;
mod catalogue;
mod commands;
pub use catalogue::Catalogue;
mod definitions;
pub(crate) use definitions::ActorProfile;
mod deputy;
mod desktop;
mod dispatch;
mod entity;
mod formation_queue;
mod garrison;
mod hash;
mod hash_entity;
mod hash_tag;
mod interaction;
mod kits;
mod lifecycle;
mod motion_hash;
pub(crate) mod muster;
mod orders;
mod power;
mod transport;
pub(crate) use interaction::trade_faces;
pub use interaction::{can_interact, interaction_path};
mod replay;
pub use replay::{open_replay, play_replay};
pub mod plots;
mod resolve;
mod roster;
pub(crate) use resolve::round_content_value;
pub(crate) use roster::Roster;
pub(crate) mod save;
pub use save::{ControllerSave, EngineSave, SystemSave};
mod setup;
mod span;
mod view;
mod visibility;
mod winter;
mod world;
pub use actor_view::VisibleEntityView;
pub use entity::{Entity, EntityStore, OrderKind, Projectile, QueuedOrder};
pub use hash_entity::entity_state_hash;
pub use motion_hash::{HashWord, MotionHash, write as write_movement_hash};
pub use view::{HegemonyCountdown, PlayerView, PublicSeat};
pub(crate) use view::{PlannerCache, SurveyRow};
pub use world::{AlliedFlareView, EngineError, MatchConfig, Player, World};

use crate::content::ContentRegistry;
use empire_contracts::generated::*;
use std::{collections::BTreeMap, sync::Arc};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Phase {
    Seasons,
    GarrisonOrders,
    BuildingAuras,
    Influence,
    Economy,
    Depth,
    TradeAndGates,
    Production,
    TurretUpgrades,
    CivHooks,
    BeforeCombat,
    Combat,
    Relics,
    Regiments,
    Wildlife,
    Movement,
    Fog,
    AutoShelter,
    WarWeariness,
    Victory,
    AbilityEdicts,
    Treaty,
    ObserveTick,
    Terms,
}

/// Boundaries of a tick. Observers may measure them externally; the engine never reads a clock.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TickStage {
    Ai,
    Commands,
    Rules(Phase),
    Navigation(NavigationStage),
    Economy(EconomyStage),
    Finish,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EconomyStage {
    Workers,
    Residents,
    Mechanics,
    Shelter,
    Attendance,
}

/// Boundaries inside the movement phase. Workers and state never read the timer.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NavigationStage {
    Spatial,
    Prepare,
    Traffic,
    Steering,
    Avoidance,
    Contacts,
    Apply,
}

/// Per-seat desktop decision spans. The callbacks only fire when a caller profiles a tick.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AiStage {
    View,
    // Nested spans within View, not independent additions to tick time.
    Ratings,
    Projection,
    Economy,
    Recruitment,
    Planning,
}

const PIPELINE: &[Phase] = &[
    Phase::Seasons,
    Phase::GarrisonOrders,
    Phase::BuildingAuras,
    Phase::Influence,
    Phase::Economy,
    Phase::Depth,
    Phase::TradeAndGates,
    Phase::Production,
    Phase::TurretUpgrades,
    Phase::CivHooks,
    Phase::BeforeCombat,
    Phase::Combat,
    Phase::Relics,
    Phase::Regiments,
    Phase::Wildlife,
    Phase::Movement,
    Phase::Fog,
    Phase::AutoShelter,
    Phase::WarWeariness,
    Phase::Victory,
    Phase::AbilityEdicts,
    Phase::Treaty,
    Phase::ObserveTick,
];
pub trait TickSystem: Send {
    fn run(&mut self, phase: Phase, world: &mut World);
    #[doc(hidden)]
    fn run_profiled(
        &mut self,
        phase: Phase,
        world: &mut World,
        _observe: &mut dyn FnMut(TickStage),
    ) {
        self.run(phase, world);
    }
    fn command(&mut self, _cmd: &SimCommand, _world: &mut World) -> bool {
        false
    }
    #[doc(hidden)]
    fn save_state(&self) -> Option<SystemSave> {
        None
    }
}
pub trait SeatController: Send {
    fn should_decide(&self, _tick: u32, _player_id: i32) -> bool {
        true
    }
    fn decide(&mut self, view: &PlayerView) -> Vec<SimCommand>;
    fn take_strategic_intent(&mut self) -> Option<StrategicIntent> {
        None
    }
    #[doc(hidden)]
    fn save_state(&self) -> Option<ControllerSave> {
        None
    }
}
type ControllerFactory = Box<dyn Fn(AIDifficulty) -> Box<dyn SeatController> + Send>;
pub struct Engine {
    factory: Option<ControllerFactory>,
    uses_opening_factory: bool,
    desktop_ai: Option<crate::desktop_ai::coordinator::Coordinator>,
    world: World,
    systems: Vec<Box<dyn TickSystem>>,
    controllers: BTreeMap<i32, Box<dyn SeatController>>,
    recording_version: &'static str,
    command_log: Vec<TickCommandBundle>,
    checksums: Vec<ReplayChecksum>,
    last_recorded: Vec<SimCommand>,
    checkpoint: u32,
}
impl Engine {
    pub fn new(registry: Arc<ContentRegistry>, config: MatchConfig) -> Result<Self, EngineError> {
        let world = setup::assemble(registry, config)?;
        let checkpoint = hash::state_hash(&world);
        Ok(Self {
            recording_version: replay::version(world.config.ruleset),
            world,
            systems: Vec::new(),
            controllers: BTreeMap::new(),
            factory: None,
            uses_opening_factory: false,
            desktop_ai: None,
            command_log: Vec::new(),
            checksums: Vec::new(),
            last_recorded: Vec::new(),
            checkpoint,
        })
    }

    /// Start a playable native match with gameplay systems and configured AI seats.
    pub fn new_live(
        registry: Arc<ContentRegistry>,
        config: MatchConfig,
    ) -> Result<Self, EngineError> {
        let catalog = (config.ruleset != Some(RulesetId::DesktopV1))
            .then(|| crate::ai::AiCatalog::from_registry(&registry))
            .transpose()?;
        let mut engine = Self::new(registry, config)?;
        engine.install_gameplay_systems();
        if let Some(catalog) = catalog {
            engine.install_opening_factory(Arc::new(catalog));
            engine.install_configured_ai();
        } else {
            engine.desktop_ai = Some(crate::desktop_ai::coordinator::Coordinator::new(
                &engine.world,
            )?);
        }
        Ok(engine)
    }

    /// Install the standard phase pipeline on a fresh engine, including one opened for replay.
    pub fn install_gameplay_systems(&mut self) {
        if self.world.regiments.is_some() {
            self.add_system(crate::regiments::RegimentSystem);
        }
        self.add_system(crate::economy::EconomySystem::default());
        self.add_system(crate::rules::RulesSystem);
        self.add_system(crate::nav::MovementSystem::default());
        self.add_system(crate::combat::CombatSystem::default());
    }

    pub fn world(&self) -> &World {
        &self.world
    }
    pub fn world_mut(&mut self) -> &mut World {
        &mut self.world
    }
    pub fn state_hash(&self) -> u32 {
        hash::state_hash(&self.world)
    }
    /// Last sampled replay checkpoint; outcome-only steps do not sample one.
    pub fn checkpoint_hash(&self) -> u32 {
        self.checkpoint
    }
    pub fn player_view(&self, id: i32) -> Option<PlayerView> {
        self.world.player_view(id)
    }
    pub fn add_system(&mut self, system: impl TickSystem + 'static) {
        self.systems.push(Box::new(system));
    }
    pub fn set_controller_factory(
        &mut self,
        factory: impl Fn(AIDifficulty) -> Box<dyn SeatController> + Send + 'static,
    ) {
        self.factory = Some(Box::new(factory));
        self.uses_opening_factory = false;
    }
    fn install_opening_factory(&mut self, catalog: Arc<crate::ai::AiCatalog>) {
        self.set_controller_factory(move |difficulty| {
            Box::new(crate::ai::OpeningController::new(
                Arc::clone(&catalog),
                difficulty,
            ))
        });
        self.uses_opening_factory = true;
    }
    pub fn install_configured_ai(&mut self) {
        let Some(make) = self.factory.as_ref() else {
            return;
        };
        for p in self.world.config.players.iter().filter(|p| p.is_ai) {
            let diff = match p
                .ai_difficulty
                .unwrap_or(ReplayPlayerAiDifficulty::Standard)
            {
                ReplayPlayerAiDifficulty::Casual => AIDifficulty::Casual,
                ReplayPlayerAiDifficulty::Standard => AIDifficulty::Standard,
                ReplayPlayerAiDifficulty::Hard => AIDifficulty::Hard,
                ReplayPlayerAiDifficulty::Grandmaster => AIDifficulty::Grandmaster,
            };
            self.controllers.insert(p.player_id, make(diff));
        }
    }
    pub fn set_controller(&mut self, id: i32, controller: impl SeatController + 'static) {
        self.controllers.insert(id, Box::new(controller));
    }
    pub fn take_replay_commands(&mut self) -> Vec<SimCommand> {
        std::mem::take(&mut self.last_recorded)
    }
    fn phase<const PROFILED: bool>(&mut self, phase: Phase, observe: &mut dyn FnMut(TickStage)) {
        for s in &mut self.systems {
            if PROFILED && matches!(phase, Phase::Movement | Phase::Economy | Phase::AutoShelter) {
                s.run_profiled(phase, &mut self.world, observe);
            } else {
                s.run(phase, &mut self.world);
            }
        }
        for cmd in std::mem::take(&mut self.world.internal_commands) {
            self.dispatch(&cmd);
        }
    }
    pub fn step(&mut self, external: &[SimCommand]) {
        self.step_inner::<false>(external, None, |_| {}, true);
    }

    /// Autonomous, outcome-only games have no reader for the every-100-tick
    /// replay checksum. Keep the complete tick (including recorded orders)
    /// and let the caller take the final state hash. Recording engines always
    /// keep their checkpoints, even when advanced through this entry point.
    pub fn step_for_outcome(&mut self) {
        self.step_inner::<false>(&[], None, |_| {}, false);
    }

    /// Observe each active desktop seat before and after its decision. The observer lives only
    /// for this step and stays outside the simulation's saved state and decisions.
    pub fn step_with_ai_observer(
        &mut self,
        external: &[SimCommand],
        observe: &(dyn Fn(i32, bool) + Sync),
    ) {
        let planning = |seat, stage, begin| {
            if stage == AiStage::Planning {
                observe(seat, begin);
            }
        };
        self.step_inner::<false>(external, Some(&planning), |_| {}, true);
    }

    /// Observe the start of each stage for this tick, without changing the saved engine state.
    pub fn step_with_phase_observer(
        &mut self,
        external: &[SimCommand],
        observe_stage: impl FnMut(TickStage),
    ) {
        self.step_inner::<true>(external, None, observe_stage, true);
    }

    /// Capture simulation phases and the parallel seat spans without merging their durations.
    pub fn step_with_tick_observers(
        &mut self,
        external: &[SimCommand],
        observe_stage: impl FnMut(TickStage),
        observe_ai: &(dyn Fn(i32, AiStage, bool) + Sync),
    ) {
        self.step_inner::<true>(external, Some(observe_ai), observe_stage, true);
    }

    /// Profile exactly the autonomous path, without adding unused checkpoint
    /// work to unrecorded matches. Recording engines still retain every hash.
    pub fn step_for_outcome_with_observers(
        &mut self,
        observe_stage: impl FnMut(TickStage),
        observe_ai: &(dyn Fn(i32, AiStage, bool) + Sync),
    ) {
        self.step_inner::<true>(&[], Some(observe_ai), observe_stage, false);
    }

    fn step_inner<const PROFILED: bool>(
        &mut self,
        external: &[SimCommand],
        observe: Option<&(dyn Fn(i32, AiStage, bool) + Sync)>,
        mut observe_stage: impl FnMut(TickStage),
        sample_checkpoint: bool,
    ) {
        if self.world.config.ruleset != Some(RulesetId::DesktopV1) {
            for c in external
                .iter()
                .filter(|c| matches!(c, SimCommand::SetPlayerAutopilot { .. }))
            {
                self.dispatch(c)
            }
        }
        // Manual orders run last for desktop seats. The recorded order is the applied order.
        observe_stage(TickStage::Ai);
        let mut recorded = self.desktop_commands(external, observe);
        recorded.extend_from_slice(external);
        let mut deputies = Vec::new();
        for (&pid, controller) in &mut self.controllers {
            let Some(seat) = self.world.players.get(&pid) else {
                continue;
            };
            if seat.defeated || !controller.should_decide(self.world.tick, pid) {
                continue;
            }
            let Some(view) = self.world.player_view(pid) else {
                continue;
            };
            let orders = controller.decide(&view).into_iter().filter(|o| {
                o.player_id() == pid
                    && !matches!(
                        o,
                        SimCommand::SetPlayerAutopilot { .. } | SimCommand::SetDelegation { .. }
                    )
                    && !o.wire_type().starts_with("debug_")
            });
            let delegated = seat.autopilot_enabled;
            let orders: Vec<_> = if delegated {
                orders
                    .filter_map(|c| deputy::filter(&self.world, pid, c))
                    .collect()
            } else {
                orders.collect()
            };
            let p = self.world.players.get_mut(&pid).expect("controller seat");
            if !orders.is_empty() {
                p.autopilot_status = Some(deputy::describe(&orders).to_owned());
            }
            if let Some(intent) = controller.take_strategic_intent() {
                p.strategic_intent = Some(intent);
            }
            if delegated {
                deputies.extend(orders);
            } else {
                recorded.extend(orders);
            }
        }
        observe_stage(TickStage::Commands);
        if self.world.config.retain_history != Some(false) && !recorded.is_empty() {
            self.command_log.push(TickCommandBundle {
                tick: self.world.tick,
                commands: recorded.clone(),
            });
        }
        for c in recorded
            .iter()
            .filter(|c| {
                !matches!(
                    c,
                    SimCommand::SetPlayerAutopilot { .. } | SimCommand::SetDelegation { .. }
                )
            })
            .chain(&deputies)
        {
            self.dispatch(c)
        }
        self.last_recorded = recorded;
        self.world.waystation_vision_changed = false;
        for &p in PIPELINE {
            if p == Phase::Fog
                && !self.world.tick.is_multiple_of(2)
                && !self.world.waystation_vision_changed
            {
                continue;
            }
            if p == Phase::Victory && self.world.game_over.is_some() {
                continue;
            }
            observe_stage(TickStage::Rules(p));
            if p == Phase::Fog {
                self.world.update_fog();
            }
            if p == Phase::GarrisonOrders {
                garrison::step(&mut self.world);
            }
            self.phase::<PROFILED>(p, &mut observe_stage);
            if p == Phase::Regiments {
                for order in crate::regiments::cohesion::fallbacks(&self.world) {
                    self.dispatch_order(&order);
                }
            }
            if matches!(
                p,
                Phase::BeforeCombat | Phase::Regiments | Phase::ObserveTick
            ) && let Some(mut tracker) = self.world.analytics.take()
            {
                tracker.observe_phase(p, &self.world);
                self.world.analytics = Some(tracker);
            }
            if p == Phase::Victory {
                self.world.regicide_kills.clear();
            }
            if p == Phase::Movement {
                let ready: Vec<_> = self
                    .world
                    .entities
                    .roster(Roster::Actors)
                    .filter(|e| !e.command_queue.is_empty())
                    .map(|e| e.id)
                    .collect();
                for id in ready {
                    let mut first = true;
                    while let Some(c) = orders::next_order(&mut self.world, id, first) {
                        first = false;
                        self.world.queued_facing = formation_queue::deferred_facing(&c);
                        self.direct(&c);
                        self.world.queued_facing = None;
                    }
                }
            }
        }
        observe_stage(TickStage::Finish);
        if (self.world.game_over.is_some() || (self.world.tick + 1).is_multiple_of(600))
            && let Some(mut a) = self.world.analytics.take()
        {
            a.step(&self.world);
            self.world.analytics = Some(a);
        }
        if self.world.tick.is_multiple_of(100)
            && (sample_checkpoint || self.world.config.retain_history != Some(false))
        {
            self.checkpoint = self.state_hash();
            if self.world.config.retain_history != Some(false) {
                self.checksums.push(ReplayChecksum {
                    tick: self.world.tick,
                    state_hash: self.checkpoint,
                });
            }
        }
        if self.world.config.retain_history == Some(false) {
            self.world.events.clear();
        }
        self.world.tick += 1;
        self.phase::<false>(Phase::Terms, &mut |_| {});
    }
    pub fn match_analytics(&self) -> MatchAnalytics {
        self.world.analytics.as_ref().map_or_else(
            || MatchAnalytics {
                final_tick: match self.world.game_over {
                    Some(SimEvent::GameOver { tick, .. }) => tick,
                    _ => self.world.tick,
                },
                sample_interval_ticks: 600,
                players: Vec::new(),
                chronicle: None,
                historical_landmarks: None,
                heroic_dossiers: None,
            },
            |a| a.report(self.world.tick),
        )
    }
    pub fn run_until_victory(&mut self, end_tick: u32) {
        while self.world.tick < end_tick
            && self.world.game_over.is_none()
            && !self.world.all_players_defeated
        {
            self.step(&[]);
        }
    }
    pub fn export_replay(&self) -> Result<ReplayDocument, EngineError> {
        if self.world.config.retain_history == Some(false) {
            return Err(EngineError("replay recording disabled".into()));
        }
        Ok(self.replay_from_tape(self.command_log.clone(), self.checksums.clone()))
    }

    /// Build a replay from applied command batches and checkpoint hashes collected by
    /// a headless host. It need not retain the event timeline or desktop scoreboard.
    pub fn replay_from_tape(
        &self,
        command_log: Vec<TickCommandBundle>,
        checksums: Vec<ReplayChecksum>,
    ) -> ReplayDocument {
        let w = &self.world;
        let cfg = &w.config;
        ReplayDocument {
            ruleset: cfg.ruleset,
            format_version: 1,
            simulation_version: Some(self.recording_version.into()),
            seed: cfg.seed,
            pack_ids: w.registry.pack_ids().to_vec(),
            map_template_id: w.map.template_id.clone(),
            map_size_tiles: w.map.width,
            players: cfg.players.clone(),
            command_log,
            checksums,
            victory_mode: cfg.victory_mode,
            max_population_cap: cfg.max_population_cap,
            diplomacy_locked: cfg.diplomacy_locked,
            starting_age: cfg.starting_age,
            starting_resources_mode: cfg.starting_resources_mode,
            reveal_mode: cfg.reveal_mode,
            treaty_minutes: cfg.treaty_minutes,
            seasons_enabled: cfg.seasons_enabled,
            spawn_layout: None,
            final_tick: Some(w.tick),
        }
    }
}
