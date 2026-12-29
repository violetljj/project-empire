//! A seat-local street register. All locations are in milli-tiles. Never use
//! the world's building list or resurrect an errand from an old notice.
use std::collections::BTreeMap;

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, EntityKind, MarketReceipt, ResidentState,
    ResourceType, SIM_TPS, WorkPriority, WorkersView, WorkplaceOutput, WorkplaceStopReason,
};
use empire_sim::{
    economy::{MIN_ROUTE_SQUARED, is_trade_origin, is_trade_post, residents::CityEntityView},
    engine::{PlayerView, VisibleEntityView},
};
use serde::Serialize;

use crate::runner::WorldView;

type Site = (u32, i32, i32);

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(in crate::hud) struct Settlement {
    tps: u32,
    quarters: empire_sim::economy::residents::QuarterView,
    food_threshold: i32,
    market_radius: i32,
    protection_radius: i32,
    tags: empire_sim::economy::residents::HousingTags,
    homes: Vec<Site>,
    markets: Vec<Site>,
    defenses: Vec<Site>,
    #[serde(skip_serializing_if = "Option::is_none")]
    relief_wood_gold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    market_wood_gold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    center: Option<Site>,
    #[serde(skip_serializing_if = "Option::is_none")]
    destination: Option<Site>,
    #[serde(skip_serializing_if = "Option::is_none")]
    move_in: Option<MoveIn>,
    #[serde(skip_serializing_if = "Option::is_none")]
    person: Option<Person>,
    #[serde(skip_serializing_if = "Option::is_none")]
    recovery: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    census: Option<(u32, Option<&'static str>)>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    receipts: Vec<Receipt>,
    jobs: Vec<Post>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    carts: Vec<Site>,
    #[serde(skip_serializing_if = "Option::is_none")]
    caravan: Option<Caravan>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    lost: Vec<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    hunter: Option<Site>,
    #[serde(skip_serializing_if = "Option::is_none")]
    quarry: Option<Site>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    encounters: BTreeMap<String, Encounter>,
    #[serde(skip_serializing_if = "Option::is_none")]
    landmarks: Option<Landmarks>,
    #[serde(skip_serializing_if = "Option::is_none")]
    ward_limit: Option<usize>,
}

/// Only the selected working cart. Cargo on board is not a bank receipt.
#[derive(Clone, Debug, Serialize)]
struct Caravan {
    id: u32,
    loaded: bool,
}

#[derive(Clone, Debug, Serialize)]
struct Landmarks {
    cost: empire_contracts::generated::ResourceBundle,
    prior: i32,
    required: i32,
    branches: BTreeMap<String, String>,
}

#[derive(Clone, Debug, Serialize)]
struct Encounter {
    name: String,
    tags: Vec<String>,
    at: [i32; 2],
}

#[derive(Clone, Debug, Serialize)]
struct MoveIn {
    tick: u32,
    origin: Site,
    home: Site,
    job: Site,
}

#[derive(Clone, Debug, Serialize)]
struct Receipt {
    home: u32,
    #[serde(flatten)]
    receipt: MarketReceipt,
    #[serde(skip_serializing_if = "Option::is_none")]
    steps: Option<i32>,
}

#[derive(Clone, Debug, Serialize)]
struct Person {
    home: Option<Site>,
    job: Option<Site>,
    blocked: bool,
    away: bool,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Post {
    id: u32,
    name: String,
    at: [i32; 2],
    resource: ResourceType,
    default_slots: i32,
    default_priority: WorkPriority,
    #[serde(flatten)]
    workers: WorkersView,
    output: WorkplaceOutput,
    #[serde(skip_serializing_if = "Option::is_none")]
    stop_reason: Option<WorkplaceStopReason>,
    crew: Crew,
}

#[derive(Clone, Debug, Default, Serialize)]
struct Crew {
    hauling: u32,
    walking: u32,
    blocked: u32,
    sheltered: u32,
    drafted: u32,
    away: u32,
}

impl Crew {
    fn include(&mut self, person: &CityEntityView, action: Option<Action>) {
        match person.resident_state {
            Some(ResidentState::Sheltered) => self.sheltered += 1,
            Some(ResidentState::Drafted) => self.drafted += 1,
            _ if person.away => self.away += 1,
            _ if person.blocked => self.blocked += 1,
            Some(ResidentState::Hauling) => self.hauling += 1,
            _ if action == Some(Action::Moving) => self.walking += 1,
            _ => (),
        }
    }
}

fn site(e: &VisibleEntityView) -> Site {
    (e.id, e.x, e.y)
}

fn living(e: &VisibleEntityView) -> bool {
    e.hp > 0 && e.action != Action::Dead && e.is_complete
}

impl Settlement {
    pub(super) fn new(frame: &WorldView, view: &PlayerView, selected: &[u32]) -> Option<Self> {
        let city = frame.city_player.as_ref().filter(|_| !frame.observing)?;
        let ours = |id| {
            let i = view.own_entities.binary_search_by_key(&id, |e| e.id).ok()?;
            let e = &view.own_entities[i];
            (e.owner_id == view.player_id && living(e)).then_some(e)
        };
        let position = |id| ours(id).map(site);
        let chosen = match selected {
            [id] => frame.city_entities.get(id),
            _ => None,
        };
        let person = chosen
            .filter(|s| s.resident_state.is_some())
            .map(|s| Person {
                home: s.home.and_then(position),
                job: s.job.and_then(position),
                blocked: s.blocked,
                away: s.away,
            });
        let mut crew = BTreeMap::<u32, Crew>::new();
        let mut move_in: Option<MoveIn> = None;
        for (&id, worker) in &frame.city_entities {
            let Some(job) = worker.job else { continue };
            let actor = ours(id);
            crew.entry(job)
                .or_default()
                .include(worker, actor.map(|e| e.action));
            if let Some(m) = worker.last_move
                && actor.is_some()
                && frame.tick.saturating_sub(m.tick) < 20 * SIM_TPS
                && move_in.as_ref().is_none_or(|item| item.tick < m.tick)
                && let (Some(origin), Some(home), Some(job)) =
                    (position(m.origin), position(m.home), position(m.job))
            {
                move_in = Some(MoveIn {
                    tick: m.tick,
                    origin,
                    home,
                    job,
                });
            }
        }

        let tags = &city.housing_tags;
        let mut result = Self {
            tps: SIM_TPS,
            quarters: city.quarters.clone(),
            food_threshold: city.food_threshold,
            market_radius: city.market_radius_milli,
            protection_radius: city.protection_radius_milli,
            tags: tags.as_ref().clone(),
            center: None,
            homes: Vec::new(),
            markets: Vec::new(),
            defenses: Vec::new(),
            relief_wood_gold: city.relief_wood_gold,
            market_wood_gold: frame
                .market_quotes
                .as_ref()
                .filter(|_| city.wood_rebuild)
                .map(|(ask, _)| ask.wood),
            receipts: Vec::new(),
            jobs: Vec::new(),
            carts: Vec::new(),
            caravan: None,
            hunter: None,
            quarry: None,
            encounters: BTreeMap::new(),
            ward_limit: frame
                .mechanics
                .as_ref()
                .and_then(|m| m.wards.as_ref())
                .map(|_| empire_sim::mechanics::ward::MAX_TAXABLE_BUILDINGS),
            landmarks: frame
                .local_civilization
                .as_ref()
                .filter(|c| {
                    c.mechanics
                        .as_ref()
                        .is_some_and(|m| m.fortification.is_some() && m.age_progress.is_none())
                })
                .and_then(|_| {
                    frame
                        .age_defs
                        .iter()
                        .find(|a| a.id as u8 == view.age as u8 + 1)
                })
                .map(|age| Landmarks {
                    cost: age.advance_cost.clone(),
                    prior: 0,
                    required: age.required_previous_age_buildings,
                    branches: age
                        .branches
                        .iter()
                        .map(|b| (b.id.clone(), b.subtitle.clone()))
                        .collect(),
                }),
            lost: frame.building_losses.iter().map(|loss| loss.id).collect(),
            destination: None,
            move_in,
            person,
            recovery: chosen.and_then(|s| s.recovery_ticks),
            census: chosen.and_then(|s| s.census),
        };
        let capture = frame
            .local_civilization
            .as_ref()
            .and_then(|civ| civ.mechanics.as_ref()?.capture.as_ref());
        let mut origins = Vec::new();
        for e in &view.own_entities {
            if e.owner_id != view.player_id || !living(e) {
                continue;
            }
            let Some(def) = view.resolved_defs.get(&e.def_id) else {
                continue;
            };
            if def.kind == EntityKind::Unit && def.tags.iter().any(|t| t == "trade") {
                result.carts.push(site(e));
                if selected == [e.id] && e.action == Action::Trading {
                    result.caravan = Some(Caravan {
                        id: e.id,
                        loaded: e.loaded_cart(),
                    });
                }
            }
            if result.hunter.is_none()
                && e.garrisoned_in_id.is_none()
                && capture.is_some_and(|rule| rule.captor_def_ids.contains(&e.def_id))
            {
                result.hunter = Some(site(e));
            }
            if def.kind != EntityKind::Building {
                continue;
            }
            if let Some(age) = &mut result.landmarks
                && def.age == view.age
            {
                age.prior += 1;
            }
            if def.tags.contains(&tags.center) && result.center.is_none() {
                result.center = Some(site(e));
            }
            if def.tags.contains(&tags.market) {
                result.markets.push(site(e));
            }
            if is_trade_origin(def) {
                origins.push((e.x, e.y));
            }
            if def.tags.iter().any(|t| tags.defenses.contains(t)) {
                result.defenses.push(site(e));
            }
            let Some(info) = frame.city_entities.get(&e.id) else {
                continue;
            };
            if info.house_tier.is_some() {
                result.homes.push(site(e));
                if let Some(receipt) = &info.market_receipt {
                    result.receipts.push(Receipt {
                        home: e.id,
                        receipt: receipt.clone(),
                        steps: info.receipt_steps,
                    });
                }
            }
            if let (Some(workers), Some(defaults), Some(output)) =
                (&info.workers, info.defaults, info.output)
            {
                result.jobs.push(Post {
                    id: e.id,
                    name: def.display_name.clone(),
                    at: [e.x, e.y],
                    resource: defaults.resource,
                    default_slots: defaults.slots,
                    default_priority: defaults.priority,
                    workers: workers.clone(),
                    output,
                    stop_reason: info.stop_reason,
                    crew: crew.remove(&e.id).unwrap_or_default(),
                });
            }
        }

        // Only a presently visible *hostile* is a lesson in counterplay.
        // Neither a remembered enemy nor its publicly known civilisation
        // discloses a unit. Show a type once even if the whole army is in view.
        for e in &view.visible_enemies {
            if !living(e)
                || e.garrisoned_in_id.is_some()
                || !view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                || view.diplomacy.get(&e.owner_id) != Some(&DiplomaticStance::Enemy)
                || view
                    .other_players
                    .iter()
                    .any(|p| p.player_id == e.owner_id && (p.has_truce || p.defeated))
            {
                continue;
            }
            let Some(def) = view
                .resolved_defs
                .get(&e.def_id)
                .filter(|d| d.kind == EntityKind::Unit)
            else {
                continue;
            };
            if e.garrisoned_ids.is_empty()
                && view.treaty_remaining_ticks == 0
                && result.quarry.is_none()
                && capture
                    .is_some_and(|rule| !def.tags.iter().any(|t| rule.immune_tags.contains(t)))
            {
                result.quarry = Some(site(e));
            }
            if def.tags.iter().any(|t| t == "unique") && !result.encounters.contains_key(&e.def_id)
            {
                result.encounters.insert(
                    e.def_id.clone(),
                    Encounter {
                        name: def.display_name.clone(),
                        tags: def.tags.clone(),
                        at: [e.x, e.y],
                    },
                );
            }
        }

        // A currently visible neutral/owned waystation is an eligible right-click
        // destination. This is not a prediction of reachability or guarded trade.
        if let Some(&(_, x, y)) = result.carts.first().or(result.markets.first()) {
            result.destination = view
                .visible_entities()
                .filter(|e| {
                    living(e)
                        && (e.owner_id == -1 || e.owner_id == view.player_id)
                        && view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                        && view.resolved_defs.get(&e.def_id).is_some_and(is_trade_post)
                        && origins.iter().any(|&(mx, my)| {
                            let dx = u128::from(mx.abs_diff(e.x));
                            let dy = u128::from(my.abs_diff(e.y));
                            dx * dx + dy * dy >= MIN_ROUTE_SQUARED
                        })
                })
                .min_by_key(|e| {
                    let dx = i64::from(e.x) - i64::from(x);
                    let dy = i64::from(e.y) - i64::from(y);
                    (dx * dx + dy * dy, e.id)
                })
                .map(site);
        }
        Some(result)
    }
}
