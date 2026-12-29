use super::{
    actor_view,
    last_seen::{self, LastSeen},
    runner::{BuildingLoss, EntityView, SimRunner, WorldView},
};
use empire_contracts::{
    generated::{
        AgeDef, CivilizationDef, DesktopHudNotice, DesktopHudNoticeKind, SimCommand, SimEvent,
        TechDef,
    },
    map::MapDocument,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, EngineError, EngineSave},
};
use serde::de::DeserializeOwned;
use std::{collections::BTreeMap, sync::Arc};

mod endgame;
mod events;
mod journal;
pub use journal::Moment;
mod watch;
pub use watch::WatchScore;
mod notices;
mod projectiles;
#[cfg(test)]
mod projection_tests;
#[cfg(test)]
mod tests;
mod training;

/// Owns one real headless engine on the host thread. A negative viewer selects the observer.
pub struct EngineRunner {
    engine: Engine,
    rules: crate::saves::identity::Rulebook,
    viewer: i32,
    models: Arc<[String]>,
    model_index: BTreeMap<String, u32>,
    map: Arc<MapDocument>,
    local_civilization: Option<Arc<CivilizationDef>>,
    age_defs: Arc<[AgeDef]>,
    tech_defs: Arc<[TechDef]>,
    civilization_defs: Arc<[CivilizationDef]>,
    packable_building_ids: Arc<[String]>,
    corpses: BTreeMap<u32, EntityView>,
    building_losses: Arc<Vec<BuildingLoss>>,
    last_seen: LastSeen,
    /// Sorted by the same observation pass as last_seen. Not part of a save:
    /// new() observes the loaded engine before restoring its hidden records.
    live_ids: Vec<u32>,
    flights: projectiles::Flights,
    scheduled_commands: BTreeMap<u32, Vec<SimCommand>>,
    endgame: endgame::SeatEndgame,
    harvest: crate::hud::HarvestWindow,
    notices: notices::Notices,
    trained: Arc<std::sync::atomic::AtomicU32>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedMatch {
    pub(crate) engine: EngineSave,
    // Only a migrated world needs a second version. Never relabel the
    // engine's old command prefix as a recording made by the current game.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    captured_with: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    rule_stamp: Option<crate::saves::identity::Stamp>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    rule_revision: Option<u16>,
    viewer: i32,
    last_seen: LastSeen,
    scheduled_commands: BTreeMap<u32, Vec<SimCommand>>,
    trained: u32,
    #[serde(default)]
    buildings_built: u32,
    #[serde(default)]
    journal: Vec<Moment>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    watch: Option<watch::Watch>,
}

impl SavedMatch {
    pub(crate) fn rule_revision(&self) -> Option<u16> {
        self.rule_revision
    }

    pub(crate) fn same_rules(&self) -> bool {
        self.rule_revision == Some(crate::saves::identity::RULE_REVISION)
            && self.rule_stamp.is_some()
            && self.capture_version() == Some(crate::saves::identity::active_version(&self.engine))
    }

    pub(crate) fn capture_version(&self) -> Option<&str> {
        self.captured_with
            .as_deref()
            .or(self.engine.replay().simulation_version.as_deref())
    }

    pub(crate) fn viewer(&self) -> i32 {
        self.viewer
    }

    // No invented visibility memory, training notices or pending commands.
    pub(super) fn lab_image(engine: EngineSave, viewer: i32) -> Self {
        Self {
            engine,
            captured_with: None,
            rule_stamp: None,
            rule_revision: None,
            viewer,
            last_seen: LastSeen::default(),
            scheduled_commands: BTreeMap::new(),
            trained: 0,
            buildings_built: 0,
            journal: Vec::new(),
            watch: None,
        }
    }
}

impl EngineRunner {
    pub(crate) fn recorded_moments(&self) -> &[Moment] {
        &self.endgame.journal.entries
    }

    pub fn new(mut engine: Engine, viewer_player_id: i32) -> Self {
        let trained = training::attach(&mut engine, viewer_player_id);
        let models: Arc<[String]> = engine
            .world()
            .registry
            .entities()
            .iter()
            .map(|d| engine.world().base_defs[&d.id].visual_asset_key.clone())
            .collect();
        let model_index = engine
            .world()
            .registry
            .entities()
            .iter()
            .enumerate()
            .map(|(i, d)| (d.id.clone(), i as u32))
            .collect();
        let world = engine.world();
        let map = Arc::clone(&world.map);
        let age_defs = definitions(&world.registry, "ages");
        let tech_defs = definitions(&world.registry, "techs");
        let civilization_defs = definitions(&world.registry, "civilizations");
        let packable_building_ids = world
            .packable_building_ids(viewer_player_id)
            .map(str::to_owned)
            .collect();
        let local_civilization = world
            .players
            .get(&viewer_player_id)
            .and_then(|seat| world.table_row("civilizations", &seat.civ_id))
            .and_then(|row| serde_json::from_value(row.clone()).ok())
            .map(|mut civilization: CivilizationDef| {
                if civilization.mechanics.is_none() {
                    civilization.mechanics =
                        empire_sim::mechanics::civilization_mechanics(world, viewer_player_id);
                }
                Arc::new(civilization)
            });
        let mut runner = Self {
            rules: Default::default(),
            notices: notices::Notices::new(world, viewer_player_id),
            harvest: crate::hud::HarvestWindow::new(world, viewer_player_id),
            engine,
            viewer: viewer_player_id,
            models,
            model_index,
            map,
            local_civilization,
            age_defs,
            tech_defs,
            civilization_defs,
            packable_building_ids,
            corpses: BTreeMap::new(),
            building_losses: Arc::default(),
            last_seen: LastSeen::opening(),
            live_ids: Vec::new(),
            flights: projectiles::Flights::default(),
            scheduled_commands: BTreeMap::new(),
            endgame: endgame::SeatEndgame::default(),
            trained,
        };
        runner.observe_world();
        runner
    }

    pub fn engine(&self) -> &Engine {
        &self.engine
    }

    pub(crate) fn continue_notice_ids_from(&mut self, previous: &Self) {
        self.notices.continue_ids_from(&previous.notices);
    }

    pub(crate) fn push_notice(
        &mut self,
        kind: DesktopHudNoticeKind,
        text: String,
    ) -> &[DesktopHudNotice] {
        self.notices.push(kind, text, None);
        &self.notices.recent
    }

    pub(crate) fn capture_save(&self) -> Result<SavedMatch, EngineError> {
        let engine = self.engine.capture_save()?;
        let version = crate::saves::identity::active_version(&engine);
        Ok(SavedMatch {
            captured_with: (engine.replay().simulation_version.as_deref() != Some(version))
                .then(|| version.to_owned()),
            engine,
            rule_stamp: Some(self.rules.stamp(&self.engine)),
            rule_revision: Some(crate::saves::identity::RULE_REVISION),
            viewer: self.viewer,
            last_seen: self.last_seen.clone(),
            scheduled_commands: self.scheduled_commands.clone(),
            trained: self.trained.load(std::sync::atomic::Ordering::Relaxed),
            buildings_built: self.endgame.buildings_built,
            journal: self.endgame.journal.entries.as_ref().clone(),
            watch: self.endgame.journal.watch,
        })
    }

    pub(crate) fn from_save(
        registry: Arc<ContentRegistry>,
        saved: SavedMatch,
    ) -> Result<Self, EngineError> {
        if saved
            .rule_revision
            .is_some_and(|v| !crate::saves::identity::resumable(v))
        {
            return Err(EngineError(
                "玩法版本不兼容，请使用存档时的游戏包。原件已保留".into(),
            ));
        }
        if saved
            .captured_with
            .as_deref()
            .is_some_and(|v| v != crate::saves::identity::active_version(&saved.engine))
        {
            return Err(EngineError(
                "存档快照的模拟版本不同，请使用保存时的游戏包。原件已保留".into(),
            ));
        }
        let expected = saved.rule_stamp;
        let engine = Engine::from_save(registry, saved.engine)?;
        let mut runner = Self::new(engine, saved.viewer);
        if expected.is_some_and(|stamp| stamp != runner.rules.stamp(&runner.engine)) {
            return Err(EngineError(
                "存档的玩法数据与当前内容包不一致，请使用存档时的游戏包。原件已保留".into(),
            ));
        }
        runner.last_seen = saved.last_seen;
        runner.last_seen.restore_plots(runner.engine.world());
        runner.scheduled_commands = saved.scheduled_commands;
        runner.endgame.buildings_built = saved.buildings_built;
        runner
            .endgame
            .journal
            .restore(saved.journal, runner.engine.world().tick);
        runner.endgame.journal.watch = saved.watch;
        runner
            .trained
            .store(saved.trained, std::sync::atomic::Ordering::Relaxed);
        runner
            .endgame
            .observe(runner.engine.world(), runner.viewer, &[], &runner.trained);
        Ok(runner)
    }

    /// Record the opening scout's actual sight at this stop, before the first simulated tick.
    pub(super) fn observe_scout_position(&mut self, id: u32, x: i32, y: i32) {
        let world = self.engine.world_mut();
        let scout = world
            .entities
            .get_mut(id)
            .expect("opening scout stays alive before the first tick");
        scout.x = x;
        scout.y = y;
        world.update_fog();
        self.observe_world();
    }

    pub(super) fn schedule_commands(&mut self, tick: u32, commands: Vec<SimCommand>) {
        if !commands.is_empty() {
            self.scheduled_commands
                .entry(tick)
                .or_default()
                .extend(commands);
        }
    }

    fn observe_world(&mut self) {
        self.harvest.observe(self.engine.world());
        self.flights.observe(self.engine.world(), self.viewer);
        self.last_seen.observe(
            self.engine.world(),
            self.viewer,
            &self.model_index,
            &mut self.live_ids,
        );
    }
}

fn definitions<T: DeserializeOwned>(registry: &ContentRegistry, table: &str) -> Arc<[T]> {
    registry
        .table(table)
        .unwrap_or_default()
        .iter()
        .filter_map(|row| match serde_json::from_value(row.clone()) {
            Ok(definition) => Some(definition),
            Err(error) => {
                tracing::warn!("HUD cannot read a {table} definition: {error}");
                None
            }
        })
        .collect()
}

impl EngineRunner {
    /// Sample the boundary after the authoritative step and before the host updates its projections.
    pub(crate) fn reject_order(&mut self, player_id: i32, reason: &str) {
        if player_id == self.viewer {
            let world = self.engine.world_mut();
            world.events.push(SimEvent::CommandRejected {
                tick: world.tick,
                player_id,
                reason: reason.to_owned(),
            });
        }
    }

    pub(crate) fn discard_events(&mut self) {
        self.engine.world_mut().events.clear();
    }

    pub fn tick_with_sim_boundary<T>(
        &mut self,
        commands: &[SimCommand],
        boundary: impl FnOnce() -> T,
    ) -> T {
        self.tick_with(commands, Engine::step, boundary)
    }

    pub(crate) fn tick_with_phase_observer<T>(
        &mut self,
        commands: &[SimCommand],
        observe: impl FnMut(empire_sim::engine::TickStage),
        observe_ai: &(dyn Fn(i32, empire_sim::engine::AiStage, bool) + Sync),
        boundary: impl FnOnce() -> T,
    ) -> T {
        self.tick_with(
            commands,
            |engine, input| engine.step_with_tick_observers(input, observe, observe_ai),
            boundary,
        )
    }

    fn tick_with<T>(
        &mut self,
        commands: &[SimCommand],
        step: impl FnOnce(&mut Engine, &[SimCommand]),
        boundary: impl FnOnce() -> T,
    ) -> T {
        // The initial world also carries setup events. Observe only this step's new events.
        let first_event = self.engine.world().events.len();
        if let Some(mut scheduled) = self.scheduled_commands.remove(&self.engine.world().tick) {
            // Scenario orders enter the same authoritative tape as player orders at this boundary.
            scheduled.extend_from_slice(commands);
            step(&mut self.engine, &scheduled);
        } else {
            step(&mut self.engine, commands);
        }
        let sample = boundary();
        let world = self.engine.world();
        let events = &world.events[first_event..];
        self.endgame
            .observe(world, self.viewer, events, &self.trained);
        self.notices.observe(world, self.viewer, events);
        actor_view::update_deaths(
            &mut self.corpses,
            &mut self.building_losses,
            world,
            events,
            self.viewer,
            &self.model_index,
            &self.live_ids,
        );
        self.observe_world();
        sample
    }
}

impl SimRunner for EngineRunner {
    fn save_engine(&mut self) -> Option<&mut Self> {
        Some(self)
    }

    fn tick(&mut self, commands: &[SimCommand]) {
        self.tick_with_sim_boundary(commands, || ());
    }
    fn write_view(&self, out: &mut WorldView) {
        let w = self.engine.world();
        out.total_entities = w.entities.len();
        out.building_losses.clone_from(&self.building_losses);
        out.outcome.clone_from(&self.endgame.outcome);
        out.summary.clone_from(&self.endgame.summary);
        out.journal.clone_from(&self.endgame.journal.entries);
        out.trial = w.trial_reading(self.viewer).map(Arc::new);
        out.can_resign = w.can_resign(self.viewer);
        out.watch = self
            .endgame
            .outcome
            .as_ref()
            .and_then(|_| self.endgame.journal.watch.map(|v| v.score));
        out.rematch =
            self.endgame.outcome.as_ref().and_then(|_| {
                crate::skeleton_match::Rematch::from_engine(&self.engine, self.viewer)
            });
        out.notices.clone_from(&self.notices.recent);
        out.last_under_attack
            .clone_from(&self.notices.last_under_attack);
        out.map_width_tiles = w.map.width as u32;
        out.map_height_tiles = w.map.height as u32;
        out.model_ids = Arc::clone(&self.models);
        out.native_map = Some(Arc::clone(&self.map));
        out.local_civilization.clone_from(&self.local_civilization);
        out.age_defs.clone_from(&self.age_defs);
        out.tech_defs.clone_from(&self.tech_defs);
        out.civilization_defs.clone_from(&self.civilization_defs);
        out.packable_building_ids
            .clone_from(&self.packable_building_ids);
        out.entities.clear();
        out.player_view = w.host_player_view(self.viewer).map(|mut player| {
            player.match_ended = self.match_ended();
            last_seen::hide_unseen_objectives(w, &mut player);
            Arc::new(player)
        });
        out.observed_names.project(w, out.player_view.as_deref());
        out.deliveries.clear();
        if let Some(player) = out.player_view.as_deref()
            && let Some(ledger) = w.analytics.as_ref().and_then(|a| a.treasury(player.player_id))
        {
            out.deliveries.extend(ledger.delivered(w.tick));
        }
        out.regions = match out.player_view.as_deref() {
            Some(player) => player.regions.clone(),
            None => w.region_views(self.viewer),
        };
        out.hegemony_progress = match out.player_view.as_deref() {
            Some(player) => player.hegemony_progress.clone(),
            None => w.hegemony_progress(self.viewer),
        };
        out.hegemony_targets = w.hegemony_targets();
        out.treaty_brief = w.treaty_brief(self.viewer);
        out.flag_guard_ids = out
            .player_view
            .as_deref()
            .map(|view| w.flag_guard_ids(view))
            .unwrap_or_default();
        out.flag_guards = out
            .flag_guard_ids
            .iter()
            .map(|(id, guards)| (id.clone(), guards.len()))
            .collect();
        out.race_reading = out
            .player_view
            .as_deref()
            .and_then(|view| w.race_reading(view));
        out.region_blockers.clear();
        out.region_blockers
            .extend(w.visible_region_blockers(self.viewer));
        out.project_city(w);
        out.harvest = self.harvest.project(out);
        out.mechanics = empire_sim::mechanics::hud(w, self.viewer);
        out.delegation = w.desktop_delegation(self.viewer);
        (
            out.mechanic_blocked_entities,
            out.mechanic_blocked_technologies,
        ) = empire_sim::mechanics::unavailable_content(w, self.viewer);
        out.reinforcement_costs.clear();
        out.reinforcement_hints.clear();
        out.withdrawal.clear();
        crate::input::routes::project(w, out.player_view.as_deref(), &mut out.routes);
        out.regiment_rules = w
            .regiments
            .as_ref()
            .map(|regiments| Arc::clone(&regiments.rules));
        if let Some((regiments, player)) = w.regiments.as_ref().zip(out.player_view.as_deref()) {
            for regiment in &player.regiments {
                if let Ok(id) = u32::try_from(regiment.id)
                    && let Some(cue) = regiments.withdrawal(w, player.player_id, id)
                {
                    out.withdrawal.insert(regiment.id, cue);
                }
                if regiment.members.len() < regiment.size as usize
                    && let Ok(id) = u32::try_from(regiment.id)
                    && let Some(hint) = regiments.reinforcement_hint(w, player, id)
                {
                    if let Some(cost) = &hint.cost {
                        out.reinforcement_costs.insert(regiment.id, cost.clone());
                    }
                    out.reinforcement_hints.insert(regiment.id, hint);
                }
            }
        }
        self.last_seen.publish(&mut out.remembered);
        let project = |e: &empire_sim::engine::Entity| {
            if e.garrisoned_in_id.is_some() && w.is_registered_captive(e.id) {
                return;
            }
            let definition = w.get_def_for_entity(e);
            let mut actor = actor_view::project(e, definition, self.model_index[&e.def_id]);
            actor.look = actor_view::building_look(w, e, definition);
            actor.regiment_id = w
                .regiments
                .as_ref()
                .and_then(|regiments| regiments.regiment_id(e.id));
            out.entities.push(actor);
        };
        if last_seen::tracks_sight(w, self.viewer) {
            self.live_ids
                .iter()
                .filter_map(|&id| w.entities.get(id))
                .for_each(project);
        } else {
            // No fog observations for omniscient viewers. Pay for their full
            // projection only on ticks actually requested by a reader.
            w.entities
                .iter()
                .filter(|e| last_seen::live_actor(w, self.viewer, e))
                .for_each(project);
        }
        self.flights.publish(out);
        out.camps.clear();
        out.unpack_sites.clear();
        for (id, camp, tiles) in w.camp_views(self.viewer, |id| {
            out.entities
                .binary_search_by_key(&id, |actor| actor.id)
                .is_ok()
        }) {
            out.camps.insert(id, camp);
            if !tiles.is_empty() {
                out.unpack_sites.insert(id, tiles);
            }
        }
        out.truce_ends.clear();
        if let Some(viewer) = w.players.get(&self.viewer) {
            out.truce_ends.extend(
                viewer
                    .truces
                    .iter()
                    .filter(|&(_, &until)| until > w.tick as i32),
            );
        }
        out.market_quotes = empire_sim::economy::market_quotes(w, self.viewer);
        out.slaughter_choices = w.slaughter_choices(self.viewer);
        let added_captives = actor_view::append_captives(w, &self.model_index, &mut out.entities);
        if added_captives || !self.corpses.is_empty() {
            out.entities.extend(self.corpses.values().copied());
            out.entities.sort_unstable_by_key(|actor| actor.id);
        }
    }
    fn take_events(&mut self, out: &mut Vec<SimEvent>) {
        let events = std::mem::take(&mut self.engine.world_mut().events);
        let w = self.engine.world();
        if self.viewer < 0 {
            out.extend(events);
            return;
        }
        for event in events {
            if !events::visible(w, self.viewer, &event) {
                continue;
            }
            out.push(match event {
                SimEvent::TermsOffered { tick, offer } => SimEvent::TermsOffered {
                    tick,
                    offer: w.visible_terms(self.viewer, offer),
                },
                event => event,
            });
        }
    }
    fn state_hash(&self) -> u32 {
        self.engine.checkpoint_hash()
    }
    fn match_ended(&self) -> bool {
        let world = self.engine.world();
        world.game_over.is_some() || world.all_players_defeated
    }
    fn take_replay_commands(&mut self, _external: Vec<SimCommand>) -> Vec<SimCommand> {
        self.engine.take_replay_commands()
    }
}
