mod cache;
mod deposits;
#[cfg(test)]
mod tests;
use super::{Player, VisibleEntityView, World};
use crate::math::milli_to_tile;
use crate::rules::FogSnapshot;
pub(crate) use cache::PlannerCache;
pub(crate) use deposits::SurveyRow;
use deposits::{Deposits, Resources};
use empire_contracts::{generated::*, map::TerrainType};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt,
    sync::Arc,
};
#[derive(Clone, Debug)]
pub struct PublicSeat {
    pub player_id: i32,
    pub civ_id: String,
    pub team: i32,
    pub defeated: bool,
    pub age: AgeId,
    pub score: i32,
    pub war_weariness: i32,
    pub overlord_id: Option<i32>,
    pub our_stance: DiplomaticStance,
    pub has_truce: bool,
    pub their_stance: DiplomaticStance,
    pub power: i32,
}

#[derive(Clone, Copy, Debug)]
pub struct HegemonyCountdown {
    pub player_id: i32,
    pub economy: Option<i32>,
    pub diplomacy: Option<i32>,
    pub battle: Option<i32>,
}

impl HegemonyCountdown {
    /// Both land clocks can be interrupted by retaking flags. Keep the
    /// individual clocks for the ledger, use the closer deadline in plans.
    pub fn land(&self) -> Option<i32> {
        self.diplomacy.into_iter().chain(self.battle).min()
    }
}

#[derive(Clone)]
struct ViewGeometry(Arc<MapDocument>);

impl fmt::Debug for ViewGeometry {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ViewGeometry")
            .finish_non_exhaustive()
    }
}

#[derive(Clone, Debug)]
pub struct PlayerView {
    pub(crate) conquest: bool,
    pub(crate) inward_muster: bool,
    pub(crate) desktop_city: Option<crate::desktop_ai::economy::CityView>,
    pub(crate) desktop_recruits: Vec<crate::desktop_ai::Recruit>,
    pub(crate) refill_holds: BTreeSet<i32>,
    pub regiments: Vec<RegimentView>,
    pub regions: Option<Vec<RegionView>>,
    pub hegemony_progress: Option<HegemonyProgress>,
    pub hegemony_countdowns: Vec<HegemonyCountdown>,
    geometry: ViewGeometry,
    pub tick: u32,
    pub player_id: i32,
    pub team: i32,
    pub civ_id: String,
    pub age: AgeId,
    pub resources: ResourceBundle,
    pub population: i32,
    pub population_cap: i32,
    pub own_entities: Vec<VisibleEntityView>,
    pub visible_enemies: Vec<VisibleEntityView>,
    pub allied_entities: Vec<VisibleEntityView>,
    pub discovered_resources: Vec<VisibleEntityView>,
    deposits: Option<Deposits>,
    pub visible_objectives: Vec<VisibleEntityView>,
    pub neutral_entities: Vec<VisibleEntityView>,
    pub map_width: i32,
    pub map_height: i32,
    pub fog: FogSnapshot,
    pub researched_tech_ids: BTreeSet<String>,
    pub diplomacy: BTreeMap<i32, DiplomaticStance>,
    pub allied_player_ids: BTreeSet<i32>,
    pub power_ratings: BTreeMap<i32, PlayerPowerBreakdown>,
    pub defeated: bool,
    pub match_ended: bool,
    bridge_tiles: BTreeSet<usize>,
    pub resolved_defs: std::sync::Arc<super::Catalogue>,
    pub build_power_milli: std::sync::Arc<BTreeMap<String, i32>>,
    pub policy_cooldown_ticks: i32,
    pub chosen_age_branches: BTreeMap<String, String>,
    pub season: Option<SeasonId>,
    pub season_progress: Option<(u32, u32)>,
    pub water_frozen: bool,
    pub ticks_until_thaw: Option<u32>,
    winter: Option<std::sync::Arc<[u8]>>,
    pub overlord_campaign: Option<CampaignDirective>,
    pub campaign_army_count: Option<usize>,
    pub own_passengers: BTreeSet<u32>,
    pub strategic_intent: Option<StrategicIntent>,
    pub autopilot_status: Option<String>,
    pub victory_countdown: Option<VictoryCountdown>,
    pub starting_age: Option<AgeId>,
    pub starting_resources_mode: Option<StartingResourcesMode>,
    pub diplomacy_locked: bool,
    pub war_weariness: i32,
    pub overlord_id: Option<i32>,
    pub incoming_offers: Vec<DiplomaticOffer>,
    pub human_offerer_ids: BTreeSet<i32>,
    pub visible_attackers: Vec<i32>,
    pub received_tribute_by_player: BTreeMap<i32, i32>,
    pub military_delegated: bool,
    pub allied_flares: Vec<super::AlliedFlareView>,
    pub other_players: Vec<PublicSeat>,
    pub prestige: i32,
    pub active_edict_id: Option<String>,
    pub edict_cooldown_ticks: i32,
    pub economic_policy_id: Option<String>,
    pub doctrine_id: Option<String>,
    pub prosperity_score: i32,
    pub prosperity_tier: i32,
    pub campaign_directive: Option<CampaignDirective>,
    pub treaty_remaining_ticks: i32,
}

impl PlayerView {
    fn index(&self, x: i32, y: i32) -> Option<usize> {
        (x >= 0 && y >= 0 && x < self.map_width && y < self.map_height)
            .then_some((y as i64 * self.map_width as i64 + x as i64) as usize)
    }
    pub fn is_explored(&self, x: i32, y: i32) -> bool {
        self.index(x, y).is_some_and(|i| self.fog[i] > 0)
    }
    pub fn is_visible(&self, x: i32, y: i32) -> bool {
        self.index(x, y).is_some_and(|i| self.fog[i] == 2)
    }
    pub fn tile_terrain(&self, x: i32, y: i32) -> Option<TerrainType> {
        let tile = self.index(x, y)?;
        (self.fog[tile] != 0).then(|| self.geometry.0.terrain[tile])
    }
    /// A tile's region is public after the tile and its region have been discovered.
    pub fn known_region_id_at(&self, x: i32, y: i32) -> Option<&str> {
        let tile = self.index(x, y)?;
        if self.fog[tile] == 0 {
            return None;
        }
        let geometry = self.geometry.0.territory.as_ref()?;
        let index = usize::try_from(*geometry.tile_region_indices.get(tile)?).ok()?;
        let id = geometry.regions.get(index)?.id.as_str();
        self.regions
            .as_ref()?
            .iter()
            .any(|region| region.id == id)
            .then_some(id)
    }
    pub fn is_bridge_tile(&self, x: i32, y: i32) -> bool {
        self.index(x, y)
            .is_some_and(|i| self.bridge_tiles.contains(&i))
    }
    pub fn tile_elevation(&self, x: i32, y: i32) -> Option<i32> {
        let tile = self.index(x, y)?;
        (self.fog[tile] != 0).then(|| self.geometry.0.elevation[tile])
    }
    /// A live site check needs all three observations from the same tile.
    /// Explored-only ground does not qualify for placing a new foundation.
    pub(crate) fn visible_surface(&self, tile: usize) -> Option<(TerrainType, i32, bool)> {
        (*self.fog.get(tile)? == 2).then(|| {
            (
                self.geometry.0.terrain[tile],
                self.geometry.0.elevation[tile],
                self.bridge_tiles.contains(&tile),
            )
        })
    }
    pub fn crosses_known_ice(&self, from: &Vec2i, to: &Vec2i) -> bool {
        self.winter
            .as_ref()
            .is_some_and(|chart| super::winter::crosses(chart, self.map_width, from, to))
    }
    pub fn living_campaign_member(&self, id: u32) -> bool {
        self.own_passengers.contains(&id)
            || self
                .own_entities
                .binary_search_by_key(&id, |e| e.id)
                .ok()
                .is_some_and(|i| self.own_entities[i].hp > 0)
    }
    pub fn mutually_allied(&self, id: i32) -> bool {
        id == self.player_id || self.allied_player_ids.contains(&id)
    }
    pub fn visible_entities(&self) -> impl Iterator<Item = &VisibleEntityView> {
        self.own_entities
            .iter()
            .chain(&self.visible_enemies)
            .chain(&self.allied_entities)
            .chain(&self.discovered_resources)
            .chain(&self.visible_objectives)
            .chain(&self.neutral_entities)
    }
}

impl World {
    pub fn region_views(&self, viewer: i32) -> Option<Vec<RegionView>> {
        Some(self.territory.as_ref()?.views(self, viewer))
    }

    pub fn visible_region_blockers(&self, viewer: i32) -> impl Iterator<Item = u32> + '_ {
        self.territory
            .iter()
            .flat_map(|territory| territory.blocker_ids(self))
            .filter(move |&id| {
                self.entities.get(id).is_some_and(|entity| {
                    entity.hp > 0
                        && self.render_visible(viewer, entity)
                        && (viewer == -1
                            || self.is_visible(
                                viewer,
                                milli_to_tile(entity.x),
                                milli_to_tile(entity.y),
                            ))
                })
            })
    }

    pub fn hegemony_progress(&self, viewer: i32) -> Option<HegemonyProgress> {
        self.territory.as_ref()?.progress(self, viewer)
    }

    pub fn hegemony_status(&self, viewer: i32) -> Option<crate::rules::HegemonyStatus> {
        self.territory.as_ref()?.status(self, viewer)
    }

    pub fn hegemony_countdowns(&self) -> impl Iterator<Item = HegemonyCountdown> + '_ {
        self.territory
            .iter()
            .flat_map(|territory| territory.countdowns(self.tick))
    }

    pub fn player_view(&self, id: i32) -> Option<PlayerView> {
        let player = self.players.get(&id)?;
        Some(self.build_player_view(id, player, &self.power_ratings(), Resources::Known))
    }

    /// Desktop rendering uses last-seen records for resources outside current sight.
    /// The general and AI views still include surveyed resources for issuing orders.
    pub fn host_player_view(&self, id: i32) -> Option<PlayerView> {
        let player = self.players.get(&id)?;
        let resources = if self.flags.reveal_mode != RevealMode::Visible {
            Resources::Live
        } else {
            Resources::Known
        };
        Some(self.build_player_view(id, player, &self.power_ratings(), resources))
    }

    #[cfg(test)]
    pub(crate) fn player_view_with_ratings(
        &self,
        id: i32,
        ratings: &BTreeMap<i32, PlayerPowerBreakdown>,
    ) -> Option<PlayerView> {
        self.planner_view(id, ratings, Vec::new())
    }

    #[cfg(test)]
    fn planner_view(
        &self,
        id: i32,
        ratings: &BTreeMap<i32, PlayerPowerBreakdown>,
        rows: Vec<VisibleEntityView>,
    ) -> Option<PlayerView> {
        self.planner_view_cached(id, ratings, &mut PlannerCache::cold(rows))
    }

    pub(crate) fn planner_view_cached(
        &self,
        id: i32,
        ratings: &BTreeMap<i32, PlayerPowerBreakdown>,
        cache: &mut PlannerCache,
    ) -> Option<PlayerView> {
        let player = self.players.get(&id)?;
        Some(self.build_player_view(id, player, ratings, Resources::Planner(cache)))
    }

    fn build_player_view(
        &self,
        id: i32,
        p: &Player,
        ratings: &BTreeMap<i32, PlayerPowerBreakdown>,
        resources: Resources<'_>,
    ) -> PlayerView {
        let fog = self.fog.snapshot(id);
        let live = matches!(resources, Resources::Live);
        let sacred_countdown = self
            .victory_countdown
            .as_ref()
            .is_some_and(|c| c.kind == VictoryCountdownKind::SacredSites);
        let (discovered_resources, deposits, mut cache) = match resources {
            Resources::Planner(cache) => {
                let (rows, index) = cache.begin(self, id, &fog, sacred_countdown);
                (rows, Some(index), Some(cache))
            }
            _ => (Vec::new(), None, None),
        };
        let actors = cache
            .as_mut()
            .map_or_else(Default::default, |c| c.take_actors());
        let bridge_tiles = self.nav.bridge_tiles().filter(|&i| fog[i] != 0).collect();
        let mut view = PlayerView {
            conquest: self.config.ruleset == Some(RulesetId::DesktopV1)
                && self.config.victory_mode == Some(VictoryMode::Conquest),
            inward_muster: crate::rules::inward_muster(self),
            desktop_city: None,
            desktop_recruits: Vec::new(),
            refill_holds: BTreeSet::new(),
            regiments: Vec::new(),
            regions: self.region_views(id),
            hegemony_progress: self.hegemony_progress(id),
            hegemony_countdowns: self.hegemony_countdowns().collect(),
            geometry: ViewGeometry(Arc::clone(&self.map)),
            tick: self.tick,
            player_id: id,
            team: p.team,
            civ_id: p.civ_id.clone(),
            age: p.age,
            resources: p.resources.clone(),
            population: p.population,
            population_cap: p.population_cap,
            own_entities: actors.own,
            visible_enemies: actors.enemies,
            allied_entities: actors.allies,
            discovered_resources,
            deposits,
            visible_objectives: actors.objectives,
            neutral_entities: actors.neutrals,
            map_width: self.map.width,
            map_height: self.map.height,
            fog,
            researched_tech_ids: p.researched_tech_ids.clone(),
            diplomacy: p.diplomacy.clone(),
            allied_player_ids: self
                .players
                .keys()
                .copied()
                .filter(|&other| {
                    other != id && !self.players[&other].defeated && self.mutually_allied(id, other)
                })
                .collect(),
            power_ratings: ratings
                .get(&id)
                .map(|own| (id, own.clone()))
                .into_iter()
                .collect(),
            defeated: p.defeated,
            match_ended: self.game_over.is_some(),
            bridge_tiles,
            resolved_defs: std::sync::Arc::clone(&p.resolved_defs),
            build_power_milli: std::sync::Arc::clone(&p.build_power_milli),
            policy_cooldown_ticks: p.policy_cooldown_ticks,
            chosen_age_branches: p.chosen_age_branches.clone(),
            season: self.season.as_ref().map(|s| s.season()),
            season_progress: self.season.as_ref().map(|s| s.progress()),
            water_frozen: self.season.as_ref().is_some_and(|s| s.frozen()),
            ticks_until_thaw: self.season.as_ref().filter(|s| s.frozen()).map(|s| {
                let (elapsed, duration) = s.progress();
                1 + duration * 9 / 10 - elapsed
            }),
            winter: super::winter::observe(self, id),
            overlord_campaign: super::visibility::overlord_theatre(self, id),
            campaign_army_count: p.campaign_directive.as_ref().map(|_| {
                self.entities
                    .owned()
                    .filter(|e| e.owner_id == id && e.hp > 0 && self.actor_profile(e).military)
                    .count()
            }),
            own_passengers: BTreeSet::new(),
            strategic_intent: p.strategic_intent.clone(),
            autopilot_status: p.autopilot_status.clone(),
            victory_countdown: self.victory_countdown.clone(),
            starting_age: self.config.starting_age,
            starting_resources_mode: self.config.starting_resources_mode,
            diplomacy_locked: self.config.diplomacy_locked.unwrap_or(false),
            war_weariness: p.war_weariness,
            overlord_id: p.overlord_id,
            incoming_offers: self
                .terms_offers
                .values()
                .filter(|o| o.to_player_id == id)
                .map(|offer| self.visible_terms(id, offer.clone()))
                .collect(),
            human_offerer_ids: self
                .terms_offers
                .iter()
                .filter(|(offer_id, o)| {
                    o.to_player_id == id && self.human_terms_offer_ids.contains(offer_id)
                })
                .map(|(_, o)| o.from_player_id)
                .collect(),
            visible_attackers: p
                .last_visible_attacks
                .iter()
                .filter(|(_, t)| self.tick.saturating_sub(**t) < 3600)
                .map(|(&id, _)| id)
                .collect(),
            received_tribute_by_player: self
                .recent_tributes
                .iter()
                .filter(|(at, _, to, _)| *to == id && self.tick.saturating_sub(*at) < 3600)
                .fold(BTreeMap::new(), |mut m, &(_, from, _, amount)| {
                    *m.entry(from).or_default() += amount;
                    m
                }),
            military_delegated: self.desktop_delegation(id).map_or_else(
                || {
                    p.is_ai
                        || (p.autopilot_enabled && p.autopilot_mode != Some(AutopilotMode::Economy))
                },
                |delegation| delegation.military,
            ),
            allied_flares: self
                .recent_flares
                .iter()
                .filter(|(f, ids)| ids.contains(&id) && self.mutually_allied(f.player_id, id))
                .map(|(f, _)| f.clone())
                .collect(),
            other_players: Vec::new(),
            prestige: p.prestige,
            active_edict_id: p.active_edict_id.clone(),
            edict_cooldown_ticks: p.edict_cooldown_ticks,
            economic_policy_id: p.economic_policy_id.clone(),
            doctrine_id: p.doctrine_id.clone(),
            prosperity_score: p.prosperity_score,
            prosperity_tier: p.prosperity_tier,
            campaign_directive: p.campaign_directive.clone(),
            treaty_remaining_ticks: self.treaty_remaining_ticks,
        };
        view.other_players = self
            .players
            .values()
            .filter(|o| o.player_id != id)
            .map(|o| PublicSeat {
                player_id: o.player_id,
                civ_id: o.civ_id.clone(),
                team: o.team,
                defeated: o.defeated,
                age: o.age,
                score: o.score,
                war_weariness: o.war_weariness,
                overlord_id: o.overlord_id,
                our_stance: p.stance(o.player_id),
                has_truce: crate::rules::has_truce(p, o.player_id, self.tick),
                their_stance: o.stance(id),
                power: ratings[&o.player_id].total,
            })
            .collect();
        // Visibility is rebuilt for this seat, never inferred from the
        // regiment roster. Size by real slots, not IDs from a saved group.
        let mut members = cache
            .as_mut()
            .map_or_else(Vec::new, |c| std::mem::take(&mut c.members));
        members.clear();
        let mut mark_member = |id: u32| {
            if members.is_empty() {
                members.resize((self.entities.next_id() as usize).div_ceil(64), 0_u64);
            }
            members[id as usize / 64] |= 1 << (id % 64);
        };
        let mut resource_count = 0;
        let mut own_count = 0;
        let mut enemies = 0;
        let mut allies = 0;
        let mut objectives = 0;
        let mut neutrals = 0;
        let mut last_resource = None;
        // Both lists are in entity-ID order. A single merge cursor also
        // rejects a cached page if any new membership falls within its IDs.
        let mut assigned = self
            .regiments
            .iter()
            .flat_map(|r| &r.membership)
            .map(|(&id, &group)| (id, group as i32))
            .peekable();
        let mut next_member = |first: u32| {
            while assigned.peek().is_some_and(|&(id, _)| id < first) {
                assigned.next();
            }
            assigned.peek().copied()
        };
        for (page, (revision, slots)) in self.entities.projection_pages().enumerate() {
            if let Some(index) = &mut cache
                && let Some(end) = index.replay(
                    page,
                    revision,
                    resource_count,
                    next_member((page * super::entity::ProjectionPages::WIDTH + 1) as u32)
                        .map(|(id, _)| id),
                    &mut view,
                )
            {
                resource_count = end;
                continue;
            }
            let start = resource_count;
            let mut candidates = 0;
            let mut pure = cache.is_some() && !sacred_countdown;
            let mut sectors = cache::Sectors::default();
            for e in slots.iter().flatten() {
                // EntityStore needn't mark ordinary unit movement. Even a hidden
                // owned actor precludes reusing this page.
                pure &= e.owner_id == -1;
                // Only a neutral objective can still be reported after death.
                if e.owner_id != -1 && e.action == EntityActionState::Dead {
                    continue;
                }
                let own = e.owner_id == id;
                // Own orders and bodies don't require sight. Only the
                // waystation flags below need an actual observation even
                // on an owned entity. Never substitute ownership for sight.
                let fog = if own {
                    0
                } else {
                    let x = milli_to_tile(e.x);
                    let y = milli_to_tile(e.y);
                    if pure {
                        sectors.mark(x, y);
                    }
                    view.index(x, y).map_or(0, |i| view.fog[i])
                };
                // Outside a sacred countdown, unknown terrain cannot contribute
                // neutral contacts. Reject it before walking definitions and tags.
                if !own && fog == 0 && !sacred_countdown {
                    continue;
                }
                candidates += 1;
                if !own && fog != 2 && e.owner_id != -1 {
                    continue;
                }
                let tags = self.actor_profile(e).tags;
                let visible = fog == 2
                    || (own
                        && tags.waystation
                        && view.is_visible(milli_to_tile(e.x), milli_to_tile(e.y)));
                let objective = e.owner_id == -1 && tags.objective;
                if !objective && e.action == EntityActionState::Dead {
                    // Dead ordinary props contribute nothing at any sight
                    // level. Their next mutation still invalidates the page.
                    candidates -= 1;
                    continue;
                }
                if !objective && e.garrisoned_in_id.is_some() && e.mounted_on_wall_id.is_none() {
                    if e.owner_id == id && e.hp > 0 {
                        view.own_passengers.insert(e.id);
                    }
                    continue;
                }
                let mut deposit = false;
                let (dest, count) = if own {
                    (&mut view.own_entities, &mut own_count)
                } else if e.owner_id == -1 {
                    let countdown_site = sacred_countdown && objective && tags.sacred;
                    if (fog == 0 && !countdown_site)
                        || (objective
                            && visible
                            && (e.action == EntityActionState::Dead
                                || e.garrisoned_in_id.is_some()))
                        || (tags.wildlife.is_some() && !e.resource_felled && !visible)
                    {
                        continue;
                    }
                    if objective {
                        (&mut view.visible_objectives, &mut objectives)
                    } else if tags.wildlife == Some(WildlifeBehaviorDefTemperament::Aggressive)
                        && visible
                    {
                        (&mut view.visible_enemies, &mut enemies)
                    } else if e.resource_remaining.unwrap_or(0) > 0 || (visible && tags.relic) {
                        if live && !visible {
                            // Regiment projection used to run before the host removed these rows.
                            if let Some(groups) = &self.regiments
                                && groups.regiment_id(e.id).is_some()
                            {
                                mark_member(e.id);
                            }
                            continue;
                        }
                        deposit = true;
                        if let Some(index) = &mut cache {
                            index.preserve(page, resource_count, &mut view);
                        }
                        (&mut view.discovered_resources, &mut resource_count)
                    } else if visible {
                        (&mut view.neutral_entities, &mut neutrals)
                    } else {
                        continue;
                    }
                } else if e.stealthed && !crate::combat::is_entity_visible(self, id, e) {
                    continue;
                } else if self.mutually_allied(id, e.owner_id) {
                    (&mut view.allied_entities, &mut allies)
                } else if p.stance(e.owner_id) == DiplomaticStance::Enemy && !tags.herdable {
                    (&mut view.visible_enemies, &mut enemies)
                } else {
                    (&mut view.neutral_entities, &mut neutrals)
                };
                // A visible street belongs to the building, not the observer's
                // construction catalogue. Never refresh a fogged objective.
                let open_passage = tags.arcade
                    && (own || visible)
                    && e.footprint_tiles_x
                        .zip(e.footprint_tiles_y)
                        .is_some_and(|size| {
                            super::plots::open(&self.get_def_for_entity(e).footprint, size)
                        });
                let at = *count;
                *count += 1;
                let item = VisibleEntityView::observe_at(dest, at, e, own, open_passage);
                if tags.quarter_turn && item.footprint_tiles_x.is_none() {
                    let d = self.get_def_for_entity(e);
                    item.footprint_tiles_x = d.footprint.tiles_x;
                    item.footprint_tiles_y = d.footprint.tiles_y;
                }
                item.regiment_id = next_member(e.id)
                    .filter(|&(member, _)| member == e.id)
                    .map(|(_, group)| group);
                if item.regiment_id.is_some() {
                    mark_member(e.id);
                }
                if (own || e.owner_id != -1) && tags.trade {
                    item.trade_cargo_resource = e.trade_cargo_resource.or(Some(ResourceType::Gold));
                }
                if !deposit && tags.sacred {
                    item.sacred_capture_progress = Some(e.sacred_capture_progress);
                }
                if tags.waystation {
                    item.waystation_owner_id = visible.then_some(e.waystation_owner_id).flatten();
                    item.waystation_capture_progress =
                        visible.then_some(e.waystation_capture_progress);
                }
                if !visible && !own && objective {
                    item.hp = item.max_hp;
                    item.action = EntityActionState::Idle;
                    item.is_complete = true;
                    item.construction_work_done = item.construction_work_total;
                    item.resource_remaining = None;
                    item.garrison_count = 0;
                }
                if deposit && let Some(index) = &mut view.deposits {
                    let key = item.def_id.as_str();
                    let solid = match last_resource {
                        Some((id, solid)) if id == key => solid,
                        _ => {
                            let solid = view.resolved_defs.get(key).is_some_and(Deposits::solid);
                            last_resource = Some((e.def_id.as_str(), solid));
                            solid
                        }
                    };
                    // Only ordinary centered deposits are invariant across sight
                    // changes (explored <-> visible). A relic, animal, passage,
                    // regiment or resolved footprint takes the regular path.
                    let cell = index.record(at, item, solid);
                    pure &= cell
                        && e.definition_index == e.base_definition_index
                        && e.resource_remaining.is_some_and(|n| n > 0)
                        && e.footprint_tiles_x.is_none()
                        && tags.wildlife.is_none()
                        && item.regiment_id.is_none();
                }
            }
            if let Some(index) = &mut cache {
                index.record(
                    page,
                    revision,
                    start,
                    resource_count,
                    pure && candidates == resource_count - start,
                    sectors,
                );
            }
        }
        view.own_entities.truncate(own_count);
        view.visible_enemies.truncate(enemies);
        view.allied_entities.truncate(allies);
        view.visible_objectives.truncate(objectives);
        view.neutral_entities.truncate(neutrals);
        view.discovered_resources.truncate(resource_count);
        if let Some(index) = &mut view.deposits {
            index.finish(resource_count);
        }
        if !members.is_empty()
            && let Some(regiments) = &self.regiments
        {
            let seen = |id: u32| {
                members
                    .get(id as usize / 64)
                    .is_some_and(|bits| bits & (1 << (id % 64)) != 0)
            };
            (view.regiments, view.refill_holds) =
                regiments.views_for(self, id, seen, actors.regiments);
        }
        if let Some(index) = cache {
            index.members = members;
        }
        view
    }
}
