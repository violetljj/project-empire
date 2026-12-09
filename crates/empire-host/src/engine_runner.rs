use super::{
    actor_view,
    last_seen::{self, LastSeen},
    runner::{EntityView, SimRunner, WorldView},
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
mod notices;
#[cfg(test)]
mod tests;
mod training;

/// Owns one real headless engine on the host thread. A negative viewer selects the observer.
pub struct EngineRunner {
    engine: Engine,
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
    last_seen: LastSeen,
    scheduled_commands: BTreeMap<u32, Vec<SimCommand>>,
    endgame: endgame::SeatEndgame,
    notices: notices::Notices,
    trained: Arc<std::sync::atomic::AtomicU32>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedMatch {
    pub(crate) engine: EngineSave,
    viewer: i32,
    last_seen: LastSeen,
    scheduled_commands: BTreeMap<u32, Vec<SimCommand>>,
    trained: u32,
}

impl EngineRunner {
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
            notices: notices::Notices::new(world, viewer_player_id),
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
            last_seen: LastSeen::default(),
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
        Ok(SavedMatch {
            engine: self.engine.capture_save()?,
            viewer: self.viewer,
            last_seen: self.last_seen.clone(),
            scheduled_commands: self.scheduled_commands.clone(),
            trained: self.trained.load(std::sync::atomic::Ordering::Relaxed),
        })
    }

    pub(crate) fn from_save(
        registry: Arc<ContentRegistry>,
        saved: SavedMatch,
    ) -> Result<Self, EngineError> {
        let engine = Engine::from_save(registry, saved.engine)?;
        let mut runner = Self::new(engine, saved.viewer);
        runner.last_seen = saved.last_seen;
        runner.scheduled_commands = saved.scheduled_commands;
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
        self.last_seen
            .observe(self.engine.world(), self.viewer, &self.model_index);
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
        self.endgame.observe(
            world,
            self.viewer,
            &world.events[first_event..],
            &self.trained,
        );
        self.notices
            .observe(world, self.viewer, &world.events[first_event..]);
        actor_view::update_deaths(
            &mut self.corpses,
            self.engine.world(),
            self.viewer,
            &self.model_index,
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
        out.outcome.clone_from(&self.endgame.outcome);
        out.summary.clone_from(&self.endgame.summary);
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
        out.player_view = self.engine.player_view(self.viewer).map(|mut player| {
            player.match_ended = self.match_ended();
            last_seen::hide_live_details(w, &mut player);
            Arc::new(player)
        });
        out.regions = match out.player_view.as_deref() {
            Some(player) => player.regions.clone(),
            None => w.region_views(self.viewer),
        };
        out.hegemony_progress = match out.player_view.as_deref() {
            Some(player) => player.hegemony_progress.clone(),
            None => w.hegemony_progress(self.viewer),
        };
        out.hegemony_targets = w.hegemony_targets();
        out.region_blockers.clear();
        out.region_blockers
            .extend(w.visible_region_blockers(self.viewer));
        out.project_city(w);
        out.mechanics = empire_sim::mechanics::hud(w, self.viewer);
        out.delegation = w.desktop_delegation(self.viewer);
        (
            out.mechanic_blocked_entities,
            out.mechanic_blocked_technologies,
        ) = empire_sim::mechanics::unavailable_content(w, self.viewer);
        out.reinforcement_costs.clear();
        out.regiment_rules = w
            .regiments
            .as_ref()
            .map(|regiments| Arc::clone(&regiments.rules));
        if let Some((regiments, player)) = w.regiments.as_ref().zip(out.player_view.as_deref()) {
            for regiment in &player.regiments {
                if regiment.members.len() < regiment.size as usize
                    && let Ok(id) = u32::try_from(regiment.id)
                    && let Some(cost) = regiments.reinforce_cost(w, player.player_id, id)
                {
                    out.reinforcement_costs.insert(regiment.id, cost);
                }
            }
        }
        self.last_seen.publish(&mut out.remembered);
        for e in w
            .entities
            .iter()
            .filter(|e| last_seen::live_actor(w, self.viewer, e))
            .filter(|e| !(e.garrisoned_in_id.is_some() && w.is_registered_captive(e.id)))
        {
            let definition = w.get_def_for_entity(e);
            let mut actor = actor_view::project(e, definition, self.model_index[&e.def_id]);
            actor.look = actor_view::building_look(w, e, definition);
            actor.regiment_id = w
                .regiments
                .as_ref()
                .and_then(|regiments| regiments.regiment_id(e.id));
            out.entities.push(actor);
        }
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
        out.extend(events.into_iter().filter(|event| {
            if self.viewer < 0 {
                return true;
            }
            match event {
                SimEvent::MercenariesHired { player_id, .. }
                | SimEvent::EstateBonusApplied { player_id, .. }
                | SimEvent::EstateTithePaid { player_id, .. }
                | SimEvent::HerdBorn { player_id, .. }
                | SimEvent::HerdSlaughtered { player_id, .. }
                | SimEvent::PlunderAwarded { player_id, .. }
                | SimEvent::BuildingPacked { player_id, .. }
                | SimEvent::BuildingUnpacked { player_id, .. }
                | SimEvent::AgeBranchSelected { player_id, .. } => *player_id == self.viewer,
                SimEvent::HerdDrivenOff {
                    player_id,
                    former_owner_id,
                    ..
                } => *player_id == self.viewer || *former_owner_id == self.viewer,
                SimEvent::EntitySpawned { owner_id, x, y, .. }
                | SimEvent::EntityDied { owner_id, x, y, .. } => {
                    *owner_id == self.viewer || w.is_visible(self.viewer, x / 1000, y / 1000)
                }
                SimEvent::ResourceDepleted { tile_x, tile_y, .. } => {
                    w.is_visible(self.viewer, *tile_x, *tile_y)
                }
                SimEvent::BuildingCompleted {
                    entity_id,
                    owner_id,
                    ..
                } => {
                    *owner_id == self.viewer
                        || w.entities
                            .get(*entity_id)
                            .is_some_and(|actor| last_seen::live_actor(w, self.viewer, actor))
                }
                SimEvent::TacticalCallout { x, y, .. } => {
                    w.is_visible(self.viewer, x / 1000, y / 1000)
                }
                SimEvent::ChargeBlocked {
                    at,
                    regiment_id,
                    by_regiment_id,
                    ..
                } => {
                    w.is_visible(self.viewer, at.x.div_euclid(1000), at.y.div_euclid(1000))
                        && w.regiments.as_ref().is_some_and(|army| {
                            [regiment_id, by_regiment_id].into_iter().all(|id| {
                                w.entities.iter().any(|actor| {
                                    army.regiment_id(actor.id) == Some(*id)
                                        && w.render_visible(self.viewer, actor)
                                })
                            })
                        })
                }
                SimEvent::UnderAttack { player_id, .. }
                | SimEvent::CommandRejected { player_id, .. } => *player_id == self.viewer,
                SimEvent::MapFlare { player_id, .. } => w.mutually_allied(self.viewer, *player_id),
                SimEvent::TermsOffered { offer, .. } => {
                    offer.to_player_id == self.viewer || offer.from_player_id == self.viewer
                }
                _ => true,
            }
        }));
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
