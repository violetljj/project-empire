//! Builds the local-seat HUD payload and validates its advertised command buttons.

mod card;
mod details;
mod diplomacy;
mod harvest;
mod hegemony;
mod opening;
mod realm;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    AgeBranchMechanic, AgeId, DesktopHudAction, DesktopHudActionKind, DesktopHudActionRequest,
    DesktopHudSaveSlot, DesktopHudSelectionItem, DesktopHudState, EntityActionState, EntityKind,
    MarketPrices, ProductionQueueItemViewKind as QueueKind, SimCommand, Vec2i,
};
use serde::Serialize;
use serde_json::Value;

use crate::{
    input::TargetOrder,
    runner::{PendingSaveList, WorldView},
};

use card::command_card;
pub use harvest::Harvest;
pub(crate) use harvest::HarvestWindow;

#[derive(Clone, Copy, Debug, Default)]
pub struct HudContext {
    pub local_player_id: Option<i32>,
    pub read_only: bool,
}

pub fn decode_action(message: &str) -> Option<DesktopHudActionRequest> {
    let mut data: Value = serde_json::from_str(message).ok()?;
    let envelope = data.as_object_mut()?;
    if envelope.remove("type")?.as_str() != Some("action")
        || envelope.iter().any(|(key, value)| {
            !matches!(key.as_str(), "actionId" | "slot" | "name")
                || value.as_str().is_none_or(str::is_empty)
        })
    {
        return None;
    }
    let request: DesktopHudActionRequest = serde_json::from_value(data).ok()?;
    let needs_slot = matches!(
        request.action_id.as_str(),
        "save_game" | "load_game" | "delete_save"
    );
    (needs_slot == request.slot.is_some()
        && (request.name.is_none() || request.action_id == "save_game"))
        .then_some(request)
}

/// Clock and end-screen buttons also work for spectators without a command card.
pub fn apply_match_action(
    request: &DesktopHudActionRequest,
    host: &crate::runtime::HostRuntime,
) -> Option<bool> {
    match request.action_id.as_str() {
        "save_game" => {
            return Some(
                request
                    .slot
                    .clone()
                    .is_some_and(|slot| host.save_game(slot, request.name.clone()).is_ok()),
            );
        }
        "load_game" => {
            return Some(
                request
                    .slot
                    .clone()
                    .is_some_and(|slot| host.load_game(slot).is_ok()),
            );
        }
        "delete_save" => {
            return Some(
                request
                    .slot
                    .clone()
                    .is_some_and(|slot| host.delete_save(slot).is_ok()),
            );
        }
        "list_saves" => return Some(host.list_saves().is_ok()),
        _ => {}
    }
    let action = request.action_id.strip_prefix("match/")?;
    Some(match action {
        "pause" => host.toggle_pause().is_ok(),
        "exit" => host.request_lobby(),
        "again" | "swap" | "reroll" | "chapter" => host.request_rematch(action),
        s if s.starts_with("map/") || s.starts_with("civ/") => host.request_rematch(s),
        _ => action
            .strip_prefix("speed/")
            .and_then(crate::SimSpeed::parse_multiplier)
            .is_some_and(|speed| host.set_speed(speed).is_ok()),
    })
}

#[derive(Clone, Copy)]
pub enum MenuAction {
    Open,
    Resume,
    Quit,
    Surrender,
}

pub fn apply_menu_action(action: MenuAction, host: &crate::runtime::HostRuntime) -> bool {
    match action {
        MenuAction::Open => host.set_paused(true).is_ok(),
        MenuAction::Resume => host.set_paused(false).is_ok(),
        MenuAction::Quit => {
            host.leave_for_lobby();
            true
        }
        MenuAction::Surrender => {
            let frame = host.sample_view().current;
            let Some(view) = frame.player_view.as_deref() else {
                return false;
            };
            if !frame.can_resign || frame.observing || view.defeated || view.match_ended {
                return false;
            }
            let command = SimCommand::Resign {
                player_id: view.player_id,
                queued: None,
            };
            host.submit(command).is_ok() && host.set_paused(false).is_ok()
        }
    }
}

pub struct HudState {
    pub tick: u32,
    pub rally_applied: bool,
    enabled: bool,
    town_center: Option<i32>,
    rally_target: Option<Vec2i>,
    rally_point: Option<Vec2i>,
    state: DesktopHudState,
    pending_saves: Option<PendingSaveList>,
    names: BTreeMap<String, String>,
    /// Which page of the build card each offered building sits on (`build_page`).
    build_pages: BTreeMap<String, &'static str>,
    harvest: Option<Harvest>,
    // A sale's cost is the goods tendered. Its proceeds come from the same
    // viewer-specific quote as the action, not from parsing the localized label.
    market_bid: Option<MarketPrices>,
    // Only selected orders with a non-wallet blocker. Never used to resolve an action.
    order_notes: BTreeMap<String, String>,
    hegemony: Option<hegemony::Ledger>,
    race_reading: Option<empire_sim::rules::RaceReading>,
    flag_guards: BTreeMap<String, usize>,
    journal: std::sync::Arc<Vec<crate::runner::Moment>>,
    trial: Option<std::sync::Arc<empire_sim::rules::TrialReading>>,
    watch: Option<crate::runner::WatchScore>,
    can_resign: bool,
    rematch: bool,
    variations: Option<crate::skeleton_match::Variations>,
    diplomacy: diplomacy::Roster,
    realm: realm::Realm,
    /// Civilization names for the save list, sent alongside it.
    civilizations: std::sync::Arc<[empire_contracts::generated::CivilizationDef]>,
    effects: Vec<HudAction>,
}

#[derive(Clone, Debug)]
pub enum HudAction {
    Command(SimCommand),
    Commands(Vec<SimCommand>),
    Build(String),
    Landmark(String, SimCommand),
    UnpackCamp {
        entity_id: u32,
        building_def_id: String,
    },
    Target(HudTarget),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum IdleSelection {
    Villager,
    Military,
}

impl IdleSelection {
    pub fn tag(self) -> &'static str {
        match self {
            Self::Villager => "villager",
            Self::Military => "military",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HudTarget {
    Order(TargetOrder),
    SelectIdle(IdleSelection),
}

impl From<TargetOrder> for HudTarget {
    fn from(order: TargetOrder) -> Self {
        Self::Order(order)
    }
}

#[derive(Default)]
pub struct CancelGate {
    tick: Option<u32>,
    buildings: BTreeSet<u32>,
}

impl CancelGate {
    fn claim(&mut self, tick: u32, building_id: u32) -> bool {
        if self.tick != Some(tick) {
            self.tick = Some(tick);
            self.buildings.clear();
        }
        self.buildings.insert(building_id)
    }
}

impl HudState {
    pub fn for_frame(
        frame: &WorldView,
        selected_ids: &[u32],
        context: Option<HudContext>,
    ) -> Option<Self> {
        Self::for_frame_with_hover(frame, selected_ids, None, context)
    }

    pub fn for_frame_with_hover(
        frame: &WorldView,
        selected_ids: &[u32],
        hovered_id: Option<u32>,
        context: Option<HudContext>,
    ) -> Option<Self> {
        let view = frame
            .player_view
            .as_deref()
            .filter(|view| view.tick == frame.tick)?;
        let enabled = !frame.observing
            && !view.defeated
            && !view.match_ended
            && context.is_none_or(|cx| {
                !cx.read_only && cx.local_player_id.is_none_or(|id| id == view.player_id)
            });
        let ids: BTreeSet<_> = selected_ids.iter().copied().collect();
        let selected: Vec<_> = if ids.is_empty() {
            Vec::new()
        } else {
            view.visible_entities()
                .filter(|e| ids.contains(&e.id))
                .collect()
        };
        let mut names = BTreeMap::new();
        let selection = selected
            .iter()
            .filter_map(|e| {
                let def = view.resolved_defs.get(&e.def_id)?;
                if e.owner_id >= 0 && e.owner_id != view.player_id && def.kind == EntityKind::Unit {
                    // Distinct seats can upgrade the very same base unit.
                    // Keep our production and roster labels separate.
                    names
                        .entry(format!("seen/{}/{}", e.owner_id, e.def_id))
                        .or_insert_with(|| {
                            frame
                                .observed_unit_name(e.id)
                                .unwrap_or("他国部队")
                                .to_owned()
                        });
                } else {
                    names
                        .entry(e.def_id.clone())
                        .or_insert_with(|| def.display_name.clone());
                }
                // A camp on the move is named for the building it carries (TASK-249).
                if let Some(camp) = frame.camps.get(&e.id)
                    && let Some(building) = view.resolved_defs.get(&camp.building_def_id)
                {
                    names
                        .entry(camp.building_def_id.clone())
                        .or_insert_with(|| building.display_name.clone());
                }
                let kind = def.kind;
                let city = frame.city_entities.get(&e.id).cloned().unwrap_or_default();
                let wildlife = def.wildlife_behavior.as_ref().filter(|_| {
                    e.owner_id == -1
                        && !e.resource_felled
                        && view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                });
                let (stock, ground) =
                    details::survey_node(view, e, def, frame.resident_def_id.is_some());
                Some(DesktopHudSelectionItem {
                    stock,
                    ground,
                    wildlife: wildlife.cloned(),
                    wildlife_enraged: wildlife.and(e.wildlife_enraged.then_some(true)),
                    regiment_id: e.regiment_id,
                    workers: city.workers,
                    output: city.output,
                    stop_reason: city.stop_reason,
                    residents: city.residents,
                    capacity: city.capacity,
                    population_support: city.population_support,
                    house_tier: city.house_tier,
                    market_receipt: city.market_receipt,
                    unmet_needs: city.unmet_needs,
                    resident_state: city.resident_state,
                    draft_group_id: city.draft_group_id,
                    camp: frame.camps.get(&e.id).cloned(),
                    entity_id: e.id,
                    owner_id: e.owner_id,
                    def_id: e.def_id.clone(),
                    kind,
                    hp_permille: permille(e.hp, e.max_hp),
                    build_permille: (kind == EntityKind::Building && !e.is_complete)
                        .then(|| permille(e.construction_work_done, e.construction_work_total)),
                })
            })
            .collect();
        let inspect = details::inspect(frame, view, &selected);
        let engagement_forecast = details::engagement_forecast(frame, view, &selected, hovered_id);
        let idle = details::idle_counts(frame, view);
        let alive = |e: &&empire_sim::engine::VisibleEntityView| {
            e.hp > 0 && e.action != EntityActionState::Dead
        };
        // Another seat's entity gets no orders, only what can be offered for it (a subversion quote).
        let foreign = selected
            .iter()
            .copied()
            .filter(|e| e.owner_id != view.player_id && alive(e))
            .collect::<Vec<_>>();
        let selected = selected
            .into_iter()
            .filter(|e| e.owner_id == view.player_id && alive(e))
            .collect::<Vec<_>>();
        let card = command_card(frame, view, &selected, &foreign, &idle, enabled);
        let market_bid = frame.market_quotes.as_ref().and_then(|(_, bid)| {
            card.effects
                .iter()
                .any(|effect| matches!(effect, HudAction::Command(SimCommand::MarketTrade { .. })))
                .then(|| bid.clone())
        });
        for queued in &card.queue {
            let item = &queued.item;
            if names.contains_key(&item.id) {
                continue;
            }
            let name = match item.kind {
                QueueKind::Unit => view
                    .resolved_defs
                    .get(&item.id)
                    .map(|def| &def.display_name),
                QueueKind::Tech => frame
                    .tech_defs
                    .iter()
                    .find(|tech| tech.id == item.id)
                    .map(|tech| &tech.display_name),
                QueueKind::Age => frame
                    .age_defs
                    .iter()
                    .find(|age| age_key(age.id) == item.id)
                    .map(|age| &age.display_name),
            };
            if let Some(name) = name {
                names.insert(item.id.clone(), name.clone());
            }
        }

        let realm = realm::Realm::new(frame, view, selected_ids);
        realm.unit_names(frame.mechanics.as_ref(), view, &mut names);

        let center = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "town_center" && e.is_complete);
        let town_center = center.and_then(|e| i32::try_from(e.id).ok());
        let rally_target = center.map(|e| Vec2i {
            x: e.x,
            y: (e.y + 3_000).min(view.map_height * 1_000 - 500),
        });
        let rally_point = center.and_then(|e| e.rally_point.as_ref());
        let rally_applied = rally_point.is_some_and(|point| rally_target.as_ref() == Some(point));
        let city = frame
            .city_player
            .as_ref()
            .filter(|_| details::has_town_center(view));
        let branches = realm.rules().and_then(|rules| rules.age_branch.as_ref());
        let build_pages = card
            .actions
            .iter()
            .filter_map(|action| action.id.strip_prefix("build/"))
            .filter_map(|id| view.resolved_defs.get(id))
            .map(|def| (def.id.clone(), build_page(&def.id, &def.tags, branches)))
            .collect();
        Some(Self {
            tick: view.tick,
            town_center,
            rally_applied,
            enabled,
            rally_target,
            rally_point: rally_point.cloned(),
            state: DesktopHudState {
                regiments: view.regiments.clone(),
                regions: frame.regions.clone(),
                hegemony_progress: frame.hegemony_progress.clone(),
                engagement_forecast,
                prosperity: city.map(|city| city.prosperity),
                need_gaps: city.map(|city| city.need_gaps.clone()),
                resident_counts: city.map(|city| city.resident_counts.clone()),
                workforce_target: city.and_then(|city| city.workforce_target),
                tick: view.tick,
                speed: f64::from(frame.speed.multiplier()),
                paused: frame.paused,
                outcome: frame.outcome.clone(),
                summary: frame.summary.clone(),
                player_id: view.player_id,
                age: view.age,
                resources: view.resources.clone(),
                population: view.population,
                population_cap: view.population_cap,
                match_ended: view.match_ended,
                defeated: view.defeated,
                selection,
                production_queue: card.queue,
                actions: card.actions,
                notices: frame.notices.clone(),
                mechanics: frame.mechanics.clone(),
                influence_anchor_state: realm.anchor_state(view),
                first_home: city.and_then(|_| opening::first_home(view, frame.mechanics.as_ref())),
                delegation: frame.delegation.clone(),
                saves: None,
                inspect,
                civ_id: Some(view.civ_id.clone()),
                idle: Some(idle),
            },
            pending_saves: frame.pending_saves.clone(),
            build_pages,
            names,
            harvest: frame.harvest.clone(),
            market_bid,
            order_notes: card.order_notes,
            race_reading: frame.race_reading,
            flag_guards: frame.flag_guards.clone(),
            journal: std::sync::Arc::clone(&frame.journal),
            trial: frame.trial.clone(),
            watch: frame.watch,
            can_resign: frame.can_resign && !frame.observing,
            rematch: frame.rematch.is_some() && !frame.observing,
            variations: frame
                .rematch
                .as_ref()
                .filter(|_| !frame.observing && frame.outcome.is_some())
                .map(|plan| plan.variations(&frame.civilization_defs)),
            hegemony: hegemony::ledger(
                frame.hegemony_targets,
                view,
                &frame.civilization_defs,
                &frame.mechanic_blocked_entities,
            )
            .map(|ledger| ledger.with_march(view, &ids, &frame.flag_guard_ids)),
            diplomacy: diplomacy::roster(view, &frame.civilization_defs, &frame.treaty_brief),
            realm,
            civilizations: std::sync::Arc::clone(&frame.civilization_defs),
            effects: card.effects,
        })
    }

    pub fn wire(&self) -> String {
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Wire<'a> {
            #[serde(rename = "type")]
            kind: &'static str,
            #[serde(flatten)]
            state: &'a DesktopHudState,
            tps: u32,
            #[serde(skip_serializing_if = "Option::is_none")]
            saves: Option<Vec<DesktopHudSaveSlot>>,
            #[serde(skip_serializing_if = "Option::is_none")]
            civ_names: Option<BTreeMap<&'a str, &'a str>>,
            names: &'a BTreeMap<String, String>,
            #[serde(skip_serializing_if = "BTreeMap::is_empty")]
            build_pages: &'a BTreeMap<String, &'static str>,
            #[serde(skip_serializing_if = "Option::is_none")]
            harvest: Option<&'a Harvest>,
            #[serde(skip_serializing_if = "Option::is_none")]
            market_bid: Option<&'a MarketPrices>,
            #[serde(skip_serializing_if = "BTreeMap::is_empty")]
            order_notes: &'a BTreeMap<String, String>,
            #[serde(skip_serializing_if = "Option::is_none")]
            hegemony: Option<&'a hegemony::Ledger>,
            #[serde(skip_serializing_if = "Option::is_none")]
            race_reading: Option<empire_sim::rules::RaceReading>,
            #[serde(skip_serializing_if = "BTreeMap::is_empty")]
            flag_guards: &'a BTreeMap<String, usize>,
            #[serde(skip_serializing_if = "Option::is_none")]
            journal: Option<&'a [crate::runner::Moment]>,
            #[serde(skip_serializing_if = "Option::is_none")]
            trial: Option<&'a empire_sim::rules::TrialReading>,
            #[serde(skip_serializing_if = "Option::is_none")]
            trial_hold: Option<bool>,
            #[serde(skip_serializing_if = "Option::is_none")]
            watch: Option<crate::runner::WatchScore>,
            can_resign: bool,
            #[serde(skip_serializing_if = "Vec::is_empty")]
            bulletins: Vec<&'a crate::runner::Moment>,
            rematch: bool,
            #[serde(skip_serializing_if = "Option::is_none")]
            variations: Option<&'a crate::skeleton_match::Variations>,
            diplomacy: &'a diplomacy::Roster,
            #[serde(skip_serializing_if = "Option::is_none")]
            settlement: Option<&'a realm::Settlement>,
            #[serde(skip_serializing_if = "Option::is_none")]
            civ_mechanics: Option<&'a empire_contracts::generated::CivMechanics>,
            #[serde(skip_serializing_if = "BTreeMap::is_empty")]
            places: &'a BTreeMap<u32, [f32; 2]>,
            town_center: Option<i32>,
            rally_target: &'a Option<Vec2i>,
            rally_point: &'a Option<Vec2i>,
        }
        let saves = self.pending_saves.as_ref().and_then(|pending| {
            pending
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .take()
        });
        let civ_names = saves.as_ref().map(|_| {
            self.civilizations
                .iter()
                .map(|civ| (civ.id.as_str(), civ.display_name.as_str()))
                .collect()
        });
        serde_json::to_string(&Wire {
            kind: "state",
            state: &self.state,
            tps: empire_contracts::generated::SIM_TPS,
            saves,
            civ_names,
            names: &self.names,
            build_pages: &self.build_pages,
            harvest: self.harvest.as_ref(),
            market_bid: self.market_bid.as_ref(),
            order_notes: &self.order_notes,
            hegemony: self.hegemony.as_ref(),
            race_reading: self.race_reading,
            flag_guards: &self.flag_guards,
            journal: self.state.outcome.as_ref().map(|_| self.journal.as_slice()),
            trial: self.trial.as_deref(),
            trial_hold: self.trial.as_ref().map(|_| self.trial_hold().is_some()),
            watch: self.watch,
            can_resign: self.can_resign,
            bulletins: self
                .journal
                .iter()
                .rev()
                .filter(|entry| entry.bulletin())
                .take(6)
                .collect(),
            rematch: self.rematch,
            variations: self.variations.as_ref(),
            diplomacy: &self.diplomacy,
            settlement: self.realm.settlement.as_ref(),
            civ_mechanics: self.realm.rules(),
            places: self.realm.places(),
            town_center: self.town_center,
            rally_target: &self.rally_target,
            rally_point: &self.rally_point,
        })
        .expect("HUD state consists of serializable contract fields")
    }

    pub fn permits(&self, command: &SimCommand) -> bool {
        if !self.enabled || command.player_id() != self.state.player_id {
            return false;
        }
        match command {
            SimCommand::SetDelegation { queued, .. } => {
                self.state.delegation.is_some() && !queued.unwrap_or(false)
            }
            SimCommand::SetRally {
                building_ids,
                target,
                target_entity_id: None,
                ..
            } => {
                building_ids.len() == 1
                    && self.town_center == building_ids.first().copied()
                    && self.rally_target.as_ref() == Some(target)
            }
            _ => false,
        }
    }

    fn effect(&self, accepts: impl Fn(&DesktopHudAction) -> bool) -> Option<&HudAction> {
        self.state
            .actions
            .iter()
            .zip(&self.effects)
            .find(|(button, _)| button.enabled && accepts(button))
            .map(|(_, effect)| effect)
    }

    pub fn payload(&self) -> &DesktopHudState {
        &self.state
    }

    fn trial_hold(&self) -> Option<&HudAction> {
        let trial = self.trial.as_deref()?;
        let action = self.effect(|button| button.id == "stance/stand_ground")?;
        let HudAction::Command(SimCommand::SetStance { entity_ids, .. }) = action else {
            return None;
        };
        trial.can_offer_hold(entity_ids).then_some(action)
    }

    pub fn resolve_hotkey(&self, hotkey: &str) -> Option<&HudAction> {
        self.effect(|button| {
            matches!(
                button.kind,
                DesktopHudActionKind::Train
                    | DesktopHudActionKind::Build
                    | DesktopHudActionKind::Research
                    | DesktopHudActionKind::Draft
                    | DesktopHudActionKind::Stance
            ) && button.hotkey.as_deref() == Some(hotkey)
        })
    }

    /// Resolve a click using this local seat, selection, and queue at the current tick.
    pub fn resolve(
        &self,
        request: &DesktopHudActionRequest,
        cancellations: &mut CancelGate,
    ) -> Option<&HudAction> {
        // Recheck the current recipients, not just the card that was on
        // screen when the pointer went down. D is still a normal order.
        if request.action_id == "trial/hold" {
            return self.trial_hold();
        }
        let action = self.effect(|button| button.id == request.action_id)?;
        if let HudAction::Command(SimCommand::CancelTrain { building_id, .. }) = action
            && !cancellations.claim(self.tick, *building_id)
        {
            return None;
        }
        Some(action)
    }
}

fn permille(value: i32, limit: i32) -> i32 {
    (i64::from(value) * 1_000 / i64::from(limit.max(1))).clamp(0, 1_000) as i32
}

fn age_key(age: AgeId) -> &'static str {
    match age {
        AgeId::Dark => "dark",
        AgeId::Feudal => "feudal",
        AgeId::Castle => "castle",
        AgeId::Imperial => "imperial",
    }
}

#[cfg(test)]
mod tests;

/// The build card's pages, as the browser HUD had them (eco, tech, mil, def) plus the civilization's own.
fn build_page(id: &str, tags: &[String], branches: Option<&AgeBranchMechanic>) -> &'static str {
    let has = |tag: &str| tags.iter().any(|t| t == tag);
    // The card has already filtered locked rewards. Give both sides of an
    // oath the same destination, even when a reward only has a role tag.
    let oath_reward = branches
        .into_iter()
        .flat_map(|rule| &rule.transitions)
        .flat_map(|stage| &stage.choices)
        .any(|choice| choice.unlock_entity_def_ids.iter().any(|key| key == id));
    if has("unique_building") || oath_reward {
        "civ"
    } else if ["defense", "wall", "gate", "tower"].into_iter().any(has) {
        "def"
    } else if has("military") {
        "mil"
    } else if has("tech") || has("religious") {
        "tech"
    } else {
        "eco"
    }
}
