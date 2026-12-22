//! Bounded tactical samples and exact, sparse turning points. No callbacks into the AI.
use empire_contracts::generated::{EntityActionState, EntityKind, SimCommand, SimEvent};
use empire_sim::engine::World;
use serde::Serialize;
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

type Appearance = (i32, String, u8);

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct TeamOffer {
    tick: u32,
    from: i32,
    to: i32,
    subject: i32,
    kind: empire_contracts::generated::TermsKind,
    accepted: Option<bool>,
    resolved_tick: Option<u32>,
}

#[derive(Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Log {
    field: Value,
    actors: BTreeMap<u32, Appearance>,
    changes: BTreeMap<u32, Vec<(u32, Appearance)>>,
    alerts: Value,
    #[serde(skip)]
    signals: super::signals::Signals,
    frames: Vec<Frame>,
    events: Vec<Value>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    team_offers: BTreeMap<i32, TeamOffer>,
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    team_offers_clipped: bool,
    rejections: BTreeMap<i32, BTreeMap<String, u32>>,
    invalid_guards: BTreeMap<i32, u32>,
    commands: BTreeMap<i32, BTreeMap<&'static str, u32>>,
    #[serde(skip)]
    controls: Vec<i32>,
    #[serde(skip)]
    previous: Vec<(i32, i32)>,
    #[serde(skip)]
    clocks: BTreeSet<(i32, &'static str)>,
    #[serde(skip)]
    contact: BTreeSet<i32>,
    #[serde(skip)]
    interval: u32,
}

#[derive(Serialize)]
struct Frame {
    tick: u32,
    stats: Vec<Value>,
    // Positions quantised to quarters of a tile for the report only.
    pieces: Vec<(u32, i32, i32, u8)>,
}

impl Log {
    pub(super) fn new(world: &World, interval: u32, probe: bool) -> Self {
        let map = &world.map;
        let flags = world.region_views(-1).unwrap_or_default();
        let goals = world.hegemony_targets().map(|g| {
            json!({
                "guarded":g.guarded_trade_routes,"wealth":g.wealth,"economy":g.economy_hold_ticks,
                "permille":g.region_permille, "diplomacy":g.diplomacy_hold_ticks,
                "councilTick":g.council_tick
            })
        });
        let mut log = Self {
            interval,
            field: json!({"width":map.width,"height":map.height,"name":map.name,
            "id":map.id,"goals":goals,
            "flags":flags.iter().map(|r| (&r.name,r.capture_tile.x,r.capture_tile.y)).collect::<Vec<_>>(),

            }),
            ..Self::default()
        };
        log.regions(world);
        log.landmarks(world);
        // Compact league summaries need only the last statistics. The
        // zero-tick opening probe still needs exact seat and neutral IDs.
        if interval > 0 {
            let resources = world
                .entities
                .iter()
                .filter(|e| e.owner_id < 0)
                .filter_map(|e| {
                    Some((
                        e.x / 250,
                        e.y / 250,
                        world
                            .get_def_for_entity(e)
                            .resource_node
                            .as_ref()?
                            .resource_type,
                    ))
                })
                .collect::<Vec<_>>();
            log.field["resources"] = json!(resources);
            log.field["bridges"] = json!(map.bridges);
            log.field["terrain"] = json!(
                map.terrain
                    .iter()
                    .map(|t| char::from(b'0' + *t as u8))
                    .collect::<String>()
            );
        }
        if interval > 0 || probe {
            log.frame(world);
        }
        log.signals.sample(world);
        log
    }

    fn regions(&mut self, w: &World) {
        let next: Vec<i32> = w
            .region_views(-1)
            .unwrap_or_default()
            .iter()
            .map(|r| r.controller_player_id.unwrap_or(-1))
            .collect();
        for (flag, &seat) in next.iter().enumerate() {
            if self.controls.get(flag) != Some(&seat) {
                self.events
                    .push(json!({"tick":w.tick,"type":"flag","seat":seat,"flag":flag}));
            }
        }
        self.controls = next;
    }

    fn frame(&mut self, w: &World) {
        let mut pieces = Vec::new();
        let mut armies = BTreeMap::<i32, i32>::new();
        let mut workers = BTreeMap::<i32, i32>::new();
        let mut idle = BTreeMap::<i32, i32>::new();
        for e in w.entities.iter().filter(|e| e.hp > 0) {
            let d = w.get_def_for_entity(e);
            if e.owner_id < 0
                && !d
                    .tags
                    .iter()
                    .any(|tag| matches!(tag.as_str(), "trade" | "market" | "trade_post"))
            {
                continue;
            }
            let role = if d.kind == EntityKind::Building {
                0
            } else if d.gatherer.is_some() {
                1
            } else if d.tags.iter().any(|t| t == "trade") {
                2
            } else if d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty()) {
                3
            } else {
                4
            };
            if role == 1 {
                *workers.entry(e.owner_id).or_default() += 1;
                // Residents can be stationary while actively producing at
                // their workplace, or walking around without an assignment.
                let employment = w
                    .residents
                    .as_ref()
                    .and_then(|r| r.entity_view(e.id).resident_state);
                if employment.map_or(e.action == EntityActionState::Idle, |job| {
                    job == empire_contracts::generated::ResidentState::Idle
                }) {
                    *idle.entry(e.owner_id).or_default() += 1;
                }
            }
            if role == 3 {
                *armies.entry(e.owner_id).or_default() += 1;
            }
            if (self.interval > 0 || w.tick == 0) && e.garrisoned_in_id.is_none() {
                // Drafting, demobilising and capture can change a unit's role
                // or owner without changing its id. Keep the opening immutable.
                let appearance = || (e.owner_id, e.def_id.clone(), role);
                let original = self.actors.entry(e.id).or_insert_with(appearance);
                let current = self
                    .changes
                    .get(&e.id)
                    .and_then(|items| items.last())
                    .map_or(&*original, |(_, value)| value);
                if current.0 != e.owner_id || current.1 != e.def_id || current.2 != role {
                    self.changes
                        .entry(e.id)
                        .or_default()
                        .push((w.tick, appearance()));
                }
                pieces.push((
                    e.id,
                    e.x / 250,
                    e.y / 250,
                    match e.action {
                        EntityActionState::Attacking => 1,
                        EntityActionState::Trading => 2,
                        EntityActionState::Moving => 3,
                        EntityActionState::Idle => 4,
                        _ => 0,
                    },
                ));
            }
        }
        let stats = w.players.iter().map(|(&seat, p)| {
            let goal = w.hegemony_progress(seat);
            let stock = &p.resources;
            json!({"seat":seat,"population":p.population,"cap":p.population_cap,"age":p.age,"score":p.score,
              "army":armies.get(&seat).copied().unwrap_or_default(),
              "workers":workers.get(&seat).copied().unwrap_or_default(),
              "idle":idle.get(&seat).copied().unwrap_or_default(),
              "wealth": goal.as_ref().map(|h|h.economy.wealth).unwrap_or_else(||
                  [stock.food,stock.wood,stock.gold,stock.stone].into_iter().fold(0i32,i32::saturating_add)),
              "guarded":goal.as_ref().map(|h|h.economy.guarded_trade_routes),
              "control":goal.as_ref().and_then(|h|h.diplomacy.controlled_region_milli),
              "stores":stock
            })
        }).collect();
        self.frames.push(Frame {
            tick: w.tick,
            stats,
            pieces,
        });
    }

    // Countdowns in the shared HUD are the earliest per *route*. Read each
    // seat's own clock instead; an opponent's clock must not appear as our lead.
    fn landmarks(&mut self, w: &World) -> bool {
        let mut changed = false;
        let mut controls_changed = false;
        for (i, &seat) in w.players.keys().enumerate() {
            let Some(h) = w.hegemony_progress(seat) else {
                continue;
            };
            let current = (
                h.diplomacy.controlled_region_milli.unwrap_or_default(),
                h.economy.guarded_trade_routes,
            );
            if i == self.previous.len() {
                self.previous.push(current);
            }
            let (control, guarded) = self.previous[i];
            controls_changed |= current.0 != control;
            if current.1 != guarded {
                changed = true;
                self.events
                    .push(json!({"tick":w.tick,"type":"route","seat":seat,"count":current.1}));
            }
            self.previous[i] = current;
        }
        let mut live = BTreeSet::new();
        for c in w.hegemony_countdowns() {
            for (route, left) in [("economy", c.economy), ("diplomacy", c.diplomacy)] {
                if let Some(left) = left {
                    let key = (c.player_id, route);
                    live.insert(key);
                    if !self.clocks.contains(&key) {
                        changed = true;
                        // ETA may already include an upcoming council. Capture
                        // the actual credit instead of deriving it from ETA.
                        let resumed = if route == "diplomacy" {
                            w.hegemony_progress(c.player_id)
                                .and_then(|p| p.diplomacy.held_ticks)
                                .map(|credit| {
                                    // Observer runs after the simulation tick advances.
                                    let fast = w
                                        .hegemony_targets()
                                        .and_then(|t| t.council_tick)
                                        .is_some_and(|at| w.tick > at);
                                    credit > 1 + i32::from(fast)
                                })
                        } else {
                            None
                        };
                        self.events
                            .push(json!({"tick":w.tick,"type":"lead","seat":c.player_id,
                            "route":route,"left":left,"resumed":resumed}));
                    }
                }
            }
        }
        for &(seat, route) in self.clocks.difference(&live) {
            changed = true;
            self.events
                .push(json!({"tick":w.tick,"type":"break","seat":seat,"route":route}));
        }
        self.clocks = live;
        if controls_changed || changed || w.tick.is_multiple_of(20) {
            self.regions(w);
        }
        changed || controls_changed
    }

    pub(super) fn observe(&mut self, w: &World, orders: &[SimCommand]) {
        self.signals.sample(w);
        for order in orders {
            self.signals.order(w, order);
            // Guard accepts mobile wards, not buildings. These orders used
            // to vanish silently, bypassing the CommandRejected event.
            if let SimCommand::Guard {
                player_id,
                target_entity_id,
                ..
            } = order
                && let Some(target) = w.entities.get(*target_entity_id)
                && w.get_def_for_entity(target).kind != EntityKind::Unit
            {
                let count = self.invalid_guards.entry(*player_id).or_default();
                *count += 1;
                if *count == 1 {
                    self.events.push(
                        json!({"type":"invalid_guard","tick":w.tick,"seat":player_id,
                        "def":target.def_id,"x":target.x,"y":target.y}),
                    );
                }
            }
            *self
                .commands
                .entry(order.player_id())
                .or_default()
                .entry(order.wire_type())
                .or_default() += 1;
        }
        let mut landmark = self.landmarks(w);
        for e in &w.events {
            match e {
                // The endgame ledger is strictly two-seat. Keep a separate
                // bounded receipt for team games instead of counting every
                // positive reply as an actual change of status.
                SimEvent::TermsOffered { tick, offer } if w.players.len() > 2 => {
                    if self.team_offers.len() < 2048 {
                        self.team_offers.insert(
                            offer.id,
                            TeamOffer {
                                tick: *tick,
                                from: offer.from_player_id,
                                to: offer.to_player_id,
                                subject: offer.subject_id,
                                kind: offer.kind,
                                accepted: None,
                                resolved_tick: None,
                            },
                        );
                    } else {
                        self.team_offers_clipped = true;
                    }
                }
                SimEvent::TermsResolved {
                    tick,
                    offer_id,
                    accepted,
                    ..
                } => {
                    if let Some(receipt) = self.team_offers.get_mut(offer_id) {
                        receipt.resolved_tick = Some(*tick);
                        receipt.accepted = Some(*accepted);
                    }
                }
                SimEvent::CommandRejected {
                    player_id, reason, ..
                } => {
                    let n = self
                        .rejections
                        .entry(*player_id)
                        .or_default()
                        .entry(reason.clone())
                        .or_default();
                    *n += 1;
                    if *n == 1 {
                        self.events.push(
                            json!({"type":"reject","seat":player_id,"tick":w.tick,"reason":reason}),
                        );
                    }
                }
                SimEvent::UnderAttack {
                    player_id, x, y, ..
                } if self.contact.insert(*player_id) => {
                    landmark = true;
                    self.events
                        .push(json!({"type":"contact","tick":w.tick,"seat":player_id,"x":x,"y":y}));
                }
                SimEvent::EntityDied {
                    owner_id,
                    def_id,
                    x,
                    y,
                    ..
                } if *owner_id >= 0 => {
                    if w.definition(*owner_id, def_id).is_some_and(|d| {
                        d.kind == EntityKind::Unit && d.tags.iter().any(|t| t == "military")
                    }) {
                        self.signals.casualty(*owner_id, w.tick, *x, *y);
                    }
                    self.events.push(json!({"type":"loss","tick":w.tick,"seat":owner_id,"def":def_id,"x":x,"y":y}));
                }
                SimEvent::AgeAdvanced {
                    player_id, new_age, ..
                } => {
                    self.events
                        .push(json!({"type":"age","tick":w.tick,"seat":player_id,"age":new_age}));
                    landmark = true;
                }
                SimEvent::BuildingCompleted {
                    owner_id, def_id, ..
                } => {
                    self.events
                        .push(json!({"type":"built","tick":w.tick,"seat":owner_id,"def":def_id}));
                }
                _ => (),
            }
        }
        if self.interval > 0
            && (w.tick.is_multiple_of(self.interval)
                || (landmark
                    && self
                        .frames
                        .last()
                        .is_some_and(|f| w.tick - f.tick >= self.interval.min(20))))
        {
            self.frame(w);
        }
    }

    pub(super) fn finish(&mut self, world: &World) {
        self.regions(world);
        self.alerts = self.signals.report();
        if self.frames.last().is_none_or(|f| f.tick != world.tick) {
            self.frame(world);
        }
    }
}
