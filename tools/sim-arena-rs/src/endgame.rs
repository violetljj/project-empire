//! Read-only observer for the three regional victory routes. It never issues a command.
mod pressure;

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityKind, PlunderMechanicRewardsTrigger, SIM_TPS,
    SimCommand, SimEvent, TermsKind,
};
use empire_sim::engine::{Engine, Phase, TickSystem, World};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::sync::{Arc, Mutex};

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Report {
    thresholds: Thresholds,
    seats: [Seat; 2],
    regions: Vec<Region>,
    #[serde(default)]
    pressure: pressure::Timeline,
    // Include rejected / outstanding offers: an offered cession is not a transfer.
    offers: BTreeMap<i32, Offer>,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Thresholds {
    region_permille: Option<i32>,
    diplomacy_hold: Option<i32>,
    guarded_routes: Option<i32>,
    wealth: Option<i32>,
    economy_hold: Option<i32>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Offer {
    kind: TermsKind,
    #[serde(default)]
    from: Option<i32>,
    subject: i32,
    beneficiary: i32,
    offered_tick: u32,
    cessions: Vec<String>,
    resolved_tick: Option<u32>,
    accepted: Option<bool>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Region {
    id: String,
    owner: Option<i32>,
    controller: Option<i32>,
    control_weight: i32,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Seat {
    max_guarded_routes: i32,
    max_wealth: i32,
    max_wealth_with_guard: Option<i32>,
    max_economy_hold: i32,
    #[serde(default)]
    max_economy_hold_with_active_cart: u32,
    #[serde(default)]
    first_guarded_tick: Option<u32>,
    max_diplomacy_hold: i32,
    first_diplomacy_tick: Option<u32>,
    routes_met_ticks: u32,
    wealth_met_ticks: u32,
    guarded_routes: i32,
    wealth: i32,
    defeated: bool,
    overlord: Option<i32>,
    power: i32,
    war_weariness: i32,
    military_units: usize,
    producing_buildings: usize,
    peak_active_trade_pairs_sampled: usize,
    #[serde(default)]
    active_trade_samples: u32,
    #[serde(default)]
    cross_region_trade_samples: u32,
    #[serde(default)]
    trade_samples: u32,
    #[serde(default)]
    max_collapse_ticks: u32,
    #[serde(default)]
    first_plunder_tick: Option<u32>,
    #[serde(default)]
    second_plunder_tick: Option<u32>,
    #[serde(default)]
    first_plunder_target: Option<String>,
    #[serde(default)]
    first_hostile_tick: Option<u32>,
    #[serde(default)]
    first_opening_raid_order_tick: Option<u32>,
}

#[derive(Default)]
struct Ledger {
    cursor: usize,
    report: Report,
    collapse_ticks: [u32; 2],
    active_hold_ticks: [u32; 2],
}

impl Ledger {
    fn events(&mut self, world: &World) {
        // Fast matches clear this tick's buffer after ObserveTick; replay-recording matches append.
        let start = if world.config.retain_history == Some(false) {
            0
        } else {
            self.cursor
        };
        for event in &world.events[start..] {
            match event {
                SimEvent::PlunderAwarded {
                    tick,
                    player_id,
                    target_id,
                    ..
                } if let Some(seat) = self.report.seats.get_mut(*player_id as usize) => {
                    if seat.first_plunder_tick.is_some() {
                        seat.second_plunder_tick.get_or_insert(*tick);
                    } else {
                        seat.first_plunder_tick = Some(*tick);
                        seat.first_plunder_target = world
                            .entities
                            .get(*target_id as u32)
                            .map(|target| target.def_id.clone());
                    }
                }
                SimEvent::DiplomacyChanged {
                    tick,
                    player_id,
                    target_player_id,
                    stance: DiplomaticStance::Enemy,
                } => {
                    for id in [*player_id, *target_player_id] {
                        if let Some(seat) = self.report.seats.get_mut(id as usize) {
                            seat.first_hostile_tick.get_or_insert(*tick);
                        }
                    }
                }
                SimEvent::TermsOffered { tick, offer } => {
                    let beneficiary = if offer.subject_id == offer.from_player_id {
                        offer.to_player_id
                    } else {
                        offer.from_player_id
                    };
                    self.report.offers.insert(
                        offer.id,
                        Offer {
                            kind: offer.kind,
                            from: Some(offer.from_player_id),
                            subject: offer.subject_id,
                            beneficiary,
                            offered_tick: *tick,
                            cessions: offer
                                .regional_terms
                                .iter()
                                .flat_map(|terms| terms.cede_region_ids.iter().flatten().cloned())
                                .collect(),
                            accepted: None,
                            resolved_tick: None,
                        },
                    );
                }
                SimEvent::TermsResolved {
                    tick,
                    offer_id,
                    accepted,
                    ..
                } => {
                    let offer = self
                        .report
                        .offers
                        .get_mut(offer_id)
                        .expect("a resolution follows its offer in the same match");
                    offer.accepted = Some(*accepted);
                    offer.resolved_tick = Some(*tick);
                }
                _ => {}
            }
        }
        self.cursor = world.events.len();
    }

    fn step(&mut self, world: &World) {
        if world.tick.is_multiple_of(60 * SIM_TPS) {
            self.report.pressure.sample(world);
        }
        let mut holding = [false; 2];
        for (id, seat) in self.report.seats.iter_mut().enumerate() {
            let Some(progress) = world.hegemony_progress(id as i32) else {
                continue;
            };
            // The HUD countdown is the earliest public ETA, not this seat's.
            // Use actual credit (the council can change the rate). Only old
            // 1x rules need the fallback to the seat's own public clock.
            let credit = progress.diplomacy.held_ticks.or_else(|| {
                let hold = self.report.thresholds.diplomacy_hold?;
                let clock = world
                    .hegemony_countdowns()
                    .find(|c| c.player_id == id as i32)?;
                Some(hold - clock.diplomacy?)
            });
            if let Some(credit) = credit.filter(|&ticks| ticks > 0) {
                seat.first_diplomacy_tick.get_or_insert(world.tick);
                seat.max_diplomacy_hold = seat.max_diplomacy_hold.max(credit);
            }
            let economy = progress.economy;
            holding[id] = economy.held_ticks > 0;
            let thresholds = &self.report.thresholds;
            seat.guarded_routes = economy.guarded_trade_routes;
            seat.wealth = economy.wealth;
            seat.max_guarded_routes = seat.max_guarded_routes.max(seat.guarded_routes);
            seat.max_wealth = seat.max_wealth.max(seat.wealth);
            seat.max_economy_hold = seat.max_economy_hold.max(economy.held_ticks);
            if thresholds
                .guarded_routes
                .is_some_and(|min| seat.guarded_routes >= min)
            {
                seat.first_guarded_tick.get_or_insert(world.tick);
                seat.routes_met_ticks += 1;
                seat.max_wealth_with_guard =
                    Some(seat.max_wealth_with_guard.unwrap_or(0).max(seat.wealth));
            }
            if thresholds.wealth.is_some_and(|min| seat.wealth >= min) {
                seat.wealth_met_ticks += 1;
            }
            let owner = id as i32;
            let player = &world.players[&owner];
            let collapsed = !player.defeated
                && player.war_weariness >= 90
                && !world.entities.iter().any(|actor| {
                    if actor.owner_id != owner || actor.hp <= 0 {
                        return false;
                    }
                    let def = world.get_def_for_entity(actor);
                    military(def)
                        || def.kind == EntityKind::Building
                            && actor.is_complete
                            && def.production.as_ref().is_some_and(|queue| {
                                queue
                                    .trainable_ids
                                    .iter()
                                    .any(|id| world.definition(owner, id).is_some_and(military))
                            })
                });
            let elapsed = &mut self.collapse_ticks[id];
            *elapsed = if collapsed { *elapsed + 1 } else { 0 };
            seat.max_collapse_ticks = seat.max_collapse_ticks.max(*elapsed);
        }
        let sample = world.tick.is_multiple_of(64) || world.game_over.is_some();
        let crosses_region = if sample || holding.contains(&true) {
            self.trade_pairs(world, sample)
        } else {
            [false; 2]
        };
        for (id, seat) in self.report.seats.iter_mut().enumerate() {
            let active = &mut self.active_hold_ticks[id];
            *active = if holding[id] && crosses_region[id] {
                *active + 1
            } else {
                0
            };
            seat.max_economy_hold_with_active_cart =
                seat.max_economy_hold_with_active_cart.max(*active);
        }
    }

    fn trade_pairs(&mut self, world: &World, sample: bool) -> [bool; 2] {
        let mut pairs = [
            std::collections::BTreeSet::new(),
            std::collections::BTreeSet::new(),
        ];
        let mut crosses_region = [false; 2];
        let territory = world.map.territory.as_ref();
        let region = |id| {
            let market = world
                .entities
                .get(id)
                .filter(|e| e.hp > 0 && e.is_complete)?;
            let (x, y) = (market.x.div_euclid(1000), market.y.div_euclid(1000));
            territory?
                .tile_region_indices
                .get((y * world.map.width + x) as usize)
        };
        for cart in world.entities.iter().filter(|cart| {
            cart.hp > 0
                && cart.garrisoned_in_id.is_none()
                && cart.action == EntityActionState::Trading
                && cart.trade_leg.is_some()
        }) {
            if let (Some(a), Some(b), Some(seat)) = (
                cart.trade_home_market_id,
                cart.trade_remote_market_id,
                pairs.get_mut(cart.owner_id as usize),
            ) {
                if sample {
                    seat.insert((a.min(b), a.max(b)));
                }
                if let (Some(home), Some(remote)) = (region(a), region(b)) {
                    crosses_region[cart.owner_id as usize] |= home != remote;
                }
            }
        }
        if !sample {
            return crosses_region;
        }
        for ((seat, active), cross_region) in
            self.report.seats.iter_mut().zip(pairs).zip(crosses_region)
        {
            seat.trade_samples += 1;
            seat.active_trade_samples += u32::from(!active.is_empty());
            seat.cross_region_trade_samples += u32::from(cross_region);
            seat.peak_active_trade_pairs_sampled =
                seat.peak_active_trade_pairs_sampled.max(active.len());
        }
        crosses_region
    }
}

fn military(def: &empire_contracts::generated::EntityDef) -> bool {
    def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "military")
}

#[derive(Clone)]
pub(super) struct Observer(Arc<Mutex<Ledger>>);

pub(super) fn attach(engine: &mut Engine) -> Observer {
    let mut ledger = Ledger::default();
    ledger.report.pressure.before(engine.world());
    if let Some(t) = engine.world().hegemony_targets() {
        ledger.report.thresholds = Thresholds {
            guarded_routes: t.guarded_trade_routes,
            wealth: t.wealth,
            economy_hold: t.economy_hold_ticks,
            region_permille: t.region_permille,
            diplomacy_hold: t.diplomacy_hold_ticks,
        };
    }
    let observer = Observer(Arc::new(Mutex::new(ledger)));
    engine.add_system(observer.clone());
    observer
}

impl TickSystem for Observer {
    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            // This is the last opportunity to read the complete fast-mode event buffer.
            Phase::ObserveTick => self.0.lock().expect("arena observer").events(world),
            // The engine advances the regional clocks in Terms, *after* ObserveTick.
            Phase::Terms => self.0.lock().expect("arena observer").step(world),
            _ => {}
        }
    }
}

impl Observer {
    pub(super) fn opening_orders(&self, world: &World, commands: &[SimCommand]) {
        let tick = world.tick.saturating_sub(1);
        if tick >= 5 * 60 * SIM_TPS {
            return;
        }
        let mut ledger = self.0.lock().expect("arena observer");
        for command in commands {
            let SimCommand::AttackTarget {
                player_id,
                entity_ids,
                target_entity_id,
                ..
            } = command
            else {
                continue;
            };
            let Some(seat) = ledger.report.seats.get_mut(*player_id as usize) else {
                continue;
            };
            let Some(target) = world.entities.get(*target_entity_id) else {
                continue;
            };
            if seat.first_opening_raid_order_tick.is_some()
                || target.owner_id < 0
                || target.owner_id == *player_id
                || !entity_ids.iter().any(|&id| {
                    world.entities.get(id).is_some_and(|unit| {
                        world
                            .get_def_for_entity(unit)
                            .tags
                            .iter()
                            .any(|tag| tag == "cavalry")
                    })
                })
            {
                continue;
            }
            if empire_sim::mechanics::civilization_mechanics(world, *player_id)
                .and_then(|mechanics| mechanics.plunder)
                .is_some_and(|plunder| {
                    plunder.rewards.iter().any(|reward| {
                        reward.trigger == PlunderMechanicRewardsTrigger::RaidResource
                            && reward.target_def_ids.contains(&target.def_id)
                    })
                })
            {
                seat.first_opening_raid_order_tick = Some(tick);
            }
        }
    }

    pub(super) fn finish(self, world: &World) -> Report {
        let mut ledger = self.0.lock().expect("arena observer");
        ledger.events(world);
        let report = &mut ledger.report;
        report.pressure.after(world);
        // Spectator view: do not mistake one seat's fog memory for legal or actual control.
        report.regions = world
            .region_views(-1)
            .into_iter()
            .flatten()
            .map(|region| Region {
                id: region.id,
                owner: region.owner_player_id,
                controller: region.controller_player_id,
                control_weight: if region.controller_player_id.is_none() {
                    0
                } else {
                    region.occupied_value_permille.unwrap_or(1000)
                },
            })
            .collect();
        let power = world.power_ratings();
        for (id, seat) in report.seats.iter_mut().enumerate() {
            let p = &world.players[&(id as i32)];
            seat.defeated = p.defeated;
            seat.overlord = p.overlord_id;
            seat.power = power[&(id as i32)].total;
            seat.war_weariness = p.war_weariness;
            for entity in world
                .entities
                .iter()
                .filter(|unit| unit.hp > 0 && unit.owner_id == id as i32)
            {
                let def = world.get_def_for_entity(entity);
                seat.military_units += usize::from(
                    def.kind == EntityKind::Unit && def.tags.iter().any(|t| t == "military"),
                );
                seat.producing_buildings += usize::from(
                    def.kind == EntityKind::Building
                        && entity.is_complete
                        && def
                            .production
                            .as_ref()
                            .is_some_and(|p| !p.trainable_ids.is_empty()),
                );
            }
        }
        std::mem::take(report)
    }
}
