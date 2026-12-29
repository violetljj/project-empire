use std::{
    collections::{BTreeMap, BTreeSet},
    sync::OnceLock,
};

use empire_contracts::generated::{DesktopDelegation, EntityKind, SimCommand};
use serde::{Deserialize, Serialize};

use crate::{
    engine::{AiStage, EngineError, PlannerCache, PlayerView, World},
    regiments::{Regiments, config::RegimentRules},
};

use super::{
    Persona,
    difficulty::{Budget, Profile},
    diplomacy, economy, military,
    military::recruitment,
    profiles::Profiles,
};
use diplomacy::surrender::{self, Surrender};

#[cfg(test)]
mod persona_tests;
mod receipts;
#[cfg(test)]
mod visibility_tests;

#[path = "hegemony/mod.rs"]
mod hegemony;
#[path = "river_campaign.rs"]
pub(super) mod river_campaign;

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Seat {
    #[serde(skip)]
    projection: PlannerCache,
    #[serde(skip)]
    menu: economy::MenuCache,
    economy: economy::Controller,
    military: military::Controller,
    diplomacy: diplomacy::Controller,
    military_orders: BTreeSet<u32>,
    #[serde(default)]
    river: river_campaign::Campaign,
    #[serde(default)]
    home_defense: economy::garrison::Defense,
    #[serde(default)]
    hegemony: hegemony::Controller,
    #[serde(default)]
    surrender: Surrender,
    #[serde(default)]
    budget: Budget,
    #[serde(default, skip_serializing_if = "Persona::is_native")]
    persona: Persona,
}

struct DecisionBeat {
    ready: DesktopDelegation,
    release_army: bool,
    profile: Profile,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(crate) struct Coordinator {
    seats: BTreeMap<i32, Seat>,
}

impl Coordinator {
    pub(crate) fn new(world: &World) -> Result<Self, EngineError> {
        Self::with_personas(world, &[])
    }

    pub(crate) fn personas(&self) -> Vec<(i32, Persona)> {
        self.seats
            .iter()
            .filter(|(_, seat)| !seat.persona.is_native())
            .map(|(&owner, seat)| (owner, seat.persona))
            .collect()
    }

    pub(crate) fn with_personas(
        world: &World,
        choices: &[(i32, Persona)],
    ) -> Result<Self, EngineError> {
        let mut personas = BTreeMap::new();
        for &(owner, persona) in choices {
            if !world.players.get(&owner).is_some_and(|p| p.is_ai)
                || personas.insert(owner, persona).is_some()
            {
                return Err(EngineError(format!(
                    "invalid or duplicate AI seat: {owner}"
                )));
            }
        }
        let override_profiles = Profiles::registry_override(&world.registry)?;
        let occupation = world.territory.as_ref().map(|t| t.occupation_rules());
        let occupied_cession_cost =
            occupation.and_then(|rules| rules.occupied_cession_cost_permille);
        let home_supply = occupation.is_some_and(|rules| rules.reinforce_owned_region_only);
        let hegemony_profiles = hegemony::Profiles::load(&world.registry)?;
        // Static, published map targets only; never ask which player is closest.
        let targets = world.hegemony_targets();
        let profiles = match &override_profiles {
            Some(profiles) => profiles,
            None => Profiles::bundled(),
        };
        let seats = world
            .players
            .values()
            .map(|player| {
                let persona = personas.get(&player.player_id).copied().unwrap_or_default();
                let mut profile = profiles.for_civilization(&player.civ_id);
                persona.temper(&mut profile);
                (
                    player.player_id,
                    Seat {
                        projection: PlannerCache::default(),
                        menu: economy::MenuCache::default(),
                        persona,
                        economy: economy::Controller::default(),
                        military: military::Controller::new(profile.military)
                            .with_home_supply(home_supply),
                        diplomacy: diplomacy::Controller::new(profile.diplomacy)
                            .with_occupation_cost(occupied_cession_cost),
                        military_orders: BTreeSet::new(),
                        river: Default::default(),
                        home_defense: Default::default(),
                        hegemony: hegemony::Controller::new(
                            &hegemony_profiles,
                            &player.civ_id,
                            world.config.victory_mode,
                            persona,
                            targets,
                        ),
                        surrender: Surrender::default(),
                        budget: Budget::default(),
                    },
                )
            })
            .collect();
        Ok(Self { seats })
    }

    pub(crate) fn decide(
        &mut self,
        world: &World,
        external: &[SimCommand],
        returned: &[i32],
        observe: Option<&(dyn Fn(i32, AiStage, bool) + Sync)>,
        overridden: impl Fn(i32) -> bool,
    ) -> Vec<SimCommand> {
        let Some(regiments) = world.regiments.as_ref() else {
            return Vec::new();
        };
        self.forget_manual_orders(external, regiments);
        let jobs: Vec<_> = self
            .seats
            .iter_mut()
            .filter_map(|(&owner, seat)| {
                let player = world.players.get(&owner)?;
                if player.defeated || overridden(owner) {
                    return None;
                }
                // Observe only the seat's own forces every tick; a rebuilt
                // producer or recruit must reset the clock between diplomacy beats.
                if player.is_ai && world.territory.is_some() {
                    let collapsed = player.war_weariness >= surrender::MIN_WEARINESS
                        && !has_military_recovery(world, owner);
                    seat.surrender.observe(world.tick, collapsed);
                }
                let profile = Profile::for_seat(&world.config.players, owner);
                let ready = world
                    .delegation
                    .ready(world.tick, owner, player.is_ai, profile);
                seat.hegemony.observe_trade(|id| {
                    let cart = world.entities.get(id)?;
                    if cart.owner_id != owner || cart.trade_leg.is_none() {
                        return None;
                    }
                    let map = &world.map;
                    let regions = map.territory.as_ref()?;
                    let (x, y) = (cart.x.div_euclid(1000), cart.y.div_euclid(1000));
                    let index = regions.tile_region_indices[(y * map.width + x) as usize];
                    Some(regions.regions[index as usize].id.as_str())
                });
                let release_army = returned.binary_search(&owner).is_ok();
                (ready.economy || ready.military || ready.diplomacy || release_army).then_some((
                    owner,
                    seat,
                    player.is_ai,
                    DecisionBeat {
                        ready,
                        release_army,
                        profile,
                    },
                ))
            })
            .collect();
        // Every eligible seat reads the same frozen world. Share only the ratings
        // already published through PlayerView, without changing any seat's fog.
        let ratings = OnceLock::new();
        let run = |(owner, seat, configured_ai, beat): (i32, &mut Seat, bool, DecisionBeat)| {
            let DecisionBeat {
                ref ready,
                profile,
                release_army,
            } = beat;
            let limited = configured_ai && !release_army;
            let remaining = if limited {
                seat.budget
                    .remaining(world.tick, profile.commands_per_minute)
            } else {
                u32::MAX
            };
            if remaining == 0 {
                return Vec::new();
            }
            let diplomatic_beat = ready.diplomacy;
            let protect_home = profile.protect_home(world.tick);
            let river_military = (!protect_home && ready.military || diplomatic_beat)
                && crate::mechanics::civilization_rules(world, owner).is_some_and(|r| {
                    r.mechanics.capture.is_some()
                        || r.mechanics.landing_buff.is_some()
                        || diplomatic_beat && r.mechanics.subvert.is_some()
                });
            let mark = |stage, entering| {
                if let Some(observe) = observe {
                    observe(owner, stage, entering);
                }
            };
            mark(AiStage::View, true);
            mark(AiStage::Ratings, true);
            let ratings = ratings.get_or_init(|| world.power_ratings());
            mark(AiStage::Ratings, false);
            mark(AiStage::Projection, true);
            let mut projection = std::mem::take(&mut seat.projection);
            let mut menu = std::mem::take(&mut seat.menu);
            let mut view = world.planner_view_cached(owner, ratings, &mut projection);
            mark(AiStage::Projection, false);
            if let Some(view) = &mut view {
                if ready.economy || river_military {
                    mark(AiStage::Economy, true);
                    view.desktop_city = menu.observe(world, view);
                    mark(AiStage::Economy, false);
                }
                if ready.military
                    && profile.muster_due(
                        view.tick,
                        owner,
                        world.delegation.view(owner, configured_ai).economy,
                    )
                {
                    mark(AiStage::Recruitment, true);
                    view.desktop_recruits = recruitment::observe(world, view);
                    mark(AiStage::Recruitment, false);
                }
            }
            mark(AiStage::View, false);
            view.map_or_else(Vec::new, |mut view| {
                if let Some(observe) = observe {
                    observe(owner, AiStage::Planning, true);
                }
                // Commit whole command batches. A declined stance/march pair or
                // training order must not update the corresponding plan or cooldown.
                let saved_budget = std::mem::take(&mut seat.budget);
                let previous = limited.then(|| seat.clone());
                let protect_official = ready.economy && view.military_delegated;
                let visible_blockers = if ready.military && !protect_home {
                    let specialist = crate::mechanics::civilization_rules(world, owner)
                        .is_some_and(|rules| {
                            rules.mechanics.ward.is_some()
                                || rules.mechanics.mercenary.is_some()
                                || rules.mechanics.district.is_some()
                                || rules.mechanics.rail.is_some()
                        });
                    (specialist
                        || profile.patrol_active(&view)
                        || seat.hegemony.needs_late_reconnaissance(&view))
                    .then(|| world.visible_region_blockers(owner).collect::<Vec<_>>())
                } else {
                    None
                };
                let mut commands = hegemony::decide(
                    seat,
                    &view,
                    &regiments.rules,
                    &beat,
                    visible_blockers.as_deref(),
                    world
                        .delegation
                        .view(owner, world.players[&owner].is_ai)
                        .diplomacy,
                );
                if ready.economy && view.military_delegated && world.players[&owner].is_ai {
                    seat.hegemony.keep_exit(&view, &mut commands);
                }
                if protect_official && let Some(escort) = economy::ward::protect(&view) {
                    seat.military_orders.extend(order_recipients(&escort));
                    commands.push(escort);
                }
                if !protect_home && seat.river.active(&view) {
                    let field = seat.hegemony.field_claims(&view, &commands);
                    seat.river.orders(
                        &view,
                        &mut commands,
                        &mut seat.military_orders,
                        diplomatic_beat,
                        &field,
                    );
                }
                let reserved =
                    seat.home_defense
                        .orders(&view, ready.economy, diplomatic_beat, &mut commands);
                if !reserved.is_empty() {
                    seat.military_orders.extend(reserved);
                }
                if diplomatic_beat {
                    let own_offers = world.terms_offers.values().filter(|offer| {
                        offer.from_player_id == owner || offer.to_player_id == owner
                    });
                    seat.surrender.plan(&view, own_offers, &mut commands);
                    if configured_ai {
                        diplomacy::answer_alliance(&view, &mut commands);
                    }
                }
                if let Some(observe) = observe {
                    observe(owner, AiStage::Planning, false);
                }
                receipts::reconcile(&view, &regiments.rules, &mut seat.military, &mut commands);
                if configured_ai
                    && !release_army
                    && commands.len() < remaining as usize
                    && let Some(crowd) = profile.rally_crowd
                    && let Some(order) = hegemony::field_rally(&view, &commands, crowd)
                {
                    commands.push(order);
                }
                if view.military_delegated && world.players[&owner].is_ai {
                    seat.hegemony
                        .review_watch(&view, ready.economy, &mut commands);
                }
                seat.budget = saved_budget;
                if let Some(previous) = previous {
                    if commands.len() > remaining as usize {
                        let budget = std::mem::take(&mut seat.budget);
                        *seat = previous;
                        seat.budget = budget;
                        commands.clear();
                    } else {
                        seat.budget.record(view.tick, commands.len() as u32);
                    }
                }
                if let Some(city) = view.desktop_city.take() {
                    menu.recycle(city);
                }
                seat.menu = menu;
                projection.recycle(view);
                seat.projection = projection;
                commands
            })
        };
        let orders = if jobs.len() <= 1 || crate::batch::is_single_threaded() {
            jobs.into_iter().flat_map(run).collect()
        } else {
            // The jobs were collected in seat order. Keep that order when emitting commands.
            std::thread::scope(|scope| {
                let run = &run;
                jobs.into_iter()
                    .map(|job| scope.spawn(move || run(job)))
                    .collect::<Vec<_>>()
                    .into_iter()
                    .flat_map(|job| job.join().expect("desktop seat worker"))
                    .collect()
            })
        };
        // Player orders execute after this decision and can replace an order from the same tick.
        self.forget_manual_orders(external, regiments);
        orders
    }

    fn forget_manual_orders(&mut self, external: &[SimCommand], regiments: &Regiments) {
        for command in external {
            let ids = order_recipients(command);
            if ids.is_empty() {
                continue;
            }
            let Some(seat) = self.seats.get_mut(&command.player_id()) else {
                continue;
            };
            let groups: BTreeSet<_> = ids
                .iter()
                .filter_map(|&id| regiments.regiment_id(id))
                .collect();
            seat.military_orders.retain(|id| {
                !ids.contains(id)
                    && regiments
                        .regiment_id(*id)
                        .is_none_or(|group| !groups.contains(&group))
            });
        }
    }
}

fn has_military_recovery(world: &World, owner: i32) -> bool {
    world
        .entities
        .owned()
        .filter(|actor| actor.owner_id == owner && actor.hp > 0)
        .any(|actor| {
            let def = world.get_def_for_entity(actor);
            surrender::military(def)
                || actor.is_complete
                    && def.kind == EntityKind::Building
                    && def.production.as_ref().is_some_and(|producer| {
                        producer
                            .trainable_ids
                            .iter()
                            .any(|id| world.definition(owner, id).is_some_and(surrender::military))
                    })
        })
}

impl Seat {
    fn decide(
        &mut self,
        view: &PlayerView,
        rules: &RegimentRules,
        beat: &DecisionBeat,
    ) -> Vec<SimCommand> {
        let DecisionBeat {
            ready,
            release_army,
            profile,
        } = beat;
        let protect_home = profile.protect_home(view.tick);
        let mut commands = Vec::new();
        if *release_army {
            self.military.reset_orders();
            let owned = |id| {
                view.own_entities
                    .binary_search_by_key(&id, |actor| actor.id)
                    .is_ok()
            };
            let entity_ids: Vec<_> = std::mem::take(&mut self.military_orders)
                .into_iter()
                .filter(|&id| owned(id))
                .collect();
            if !entity_ids.is_empty() {
                commands.push(SimCommand::Stop {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids,
                });
            }
        }
        let mut raid = None;
        if ready.economy {
            for order in self.economy.decide_at(view, protect_home, self.persona) {
                if matches!(order, SimCommand::AttackTarget { .. }) {
                    // The economy identifies profitable raids. The military deputy owns combat
                    // orders and hands their units back when the player reclaims the army.
                    if view.military_delegated {
                        raid = Some(order);
                    }
                } else if view.military_delegated
                    || !matches!(&order, SimCommand::Train { unit_def_id, .. }
                    if view.desktop_city.as_ref().and_then(|city| city.rules.as_ref())
                        .and_then(|rules| rules.ward.as_ref())
                        .is_none_or(|ward| &ward.official_def_id != unit_def_id))
                {
                    commands.push(order);
                }
            }
        }
        if let Some(order) = raid {
            self.military_orders
                .extend(order_recipients(&order).iter().copied());
            commands.push(order);
        }
        if ready.military {
            let result = self.military.decide_at(view, rules, *profile, &commands);
            if !view.desktop_recruits.is_empty()
                // Both deputies quote the same pre-order food, herd and beds.
                // A committed training order has first claim on that budget.
                && !commands.iter().any(|order| matches!(order, SimCommand::Train { .. }))
                && !result
                    .commands
                    .iter()
                    .any(|order| matches!(order, SimCommand::Reinforce { .. }))
                && let Some(train) = recruitment::train(view, rules, *profile)
            {
                commands.push(train);
            }
            self.military_orders.retain(|&id| {
                view.own_entities
                    .binary_search_by_key(&id, |actor| actor.id)
                    .is_ok()
            });
            self.military_orders
                .extend(result.commands.iter().flat_map(order_recipients).copied());
            commands.extend(result.commands);
        }
        if ready.diplomacy {
            commands.extend(
                self.diplomacy
                    .decide_at(view, profile.review_peace && !self.hegemony.conquest_only),
            );
        }
        commands
    }
}

fn order_recipients(command: &SimCommand) -> &[u32] {
    match command {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::AttackGround { entity_ids, .. }
        | SimCommand::Guard { entity_ids, .. }
        | SimCommand::Garrison { entity_ids, .. }
        | SimCommand::Gather { entity_ids, .. }
        | SimCommand::Repair { entity_ids, .. }
        | SimCommand::Trade { entity_ids, .. }
        | SimCommand::DeleteEntity { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. } => entity_ids,
        _ => &[],
    }
}
