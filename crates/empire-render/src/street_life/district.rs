//! Street business is local and non-authoritative. An alarm cannot pass
//! through the fog, a wallet change is not evidence of a delivery, and a
//! wealthy neighbour cannot animate an empty house.
use super::{
    Activity, Door, EntityView, Lane, SIM_TPS, Shape, WorldView, freight,
    visits::{Round, Space, Visit},
};
use bevy::prelude::*;
use empire_contracts::generated::WorkplaceStopReason;
use empire_host::runner::ActorLook;
use std::collections::HashMap;

pub(super) fn visible(view: &WorldView, at: Vec2, extent: Vec2) -> bool {
    let lo = (at - extent).floor().as_ivec2();
    let hi = (at + extent).floor().as_ivec2();
    view.player_view
        .as_ref()
        .is_some_and(|v| (lo.y..=hi.y).all(|y| (lo.x..=hi.x).all(|x| v.is_visible(x, y))))
}

pub(super) fn entity(view: &WorldView, id: u32) -> Option<&EntityView> {
    view.entities
        .binary_search_by_key(&id, |e| e.id)
        .ok()
        .map(|i| &view.entities[i])
}

pub(super) fn open(view: &WorldView, e: &EntityView, alarm: bool) -> bool {
    if alarm
        || e.hp_permille < 600
        || e.death_tick.is_some()
        || e.look == ActorLook::Cold
        || e.build_permille.is_some_and(|v| v < 1000)
    {
        return false;
    }
    if view
        .player_view
        .as_ref()
        .is_none_or(|p| p.player_id != e.owner_id)
    {
        return true;
    }
    if let Some(city) = &view.city_player {
        let n = &city.resident_counts;
        if n.idle + n.working + n.hauling == 0 {
            return false;
        }
    }
    !view.city_entities.get(&e.id).is_some_and(|c| {
        c.stop_reason.is_some()
            || c.residents == Some(0)
            || c.workers.as_ref().is_some_and(|w| w.assigned == 0)
            || c.unmet_needs.as_ref().is_some_and(|v| v.len() >= 2)
    })
}

fn location(e: &EntityView) -> Vec2 {
    Vec2::new(e.x as f32, e.y as f32) * 0.001
}

struct Passer {
    at: Vec2,
    owner: i32,
    cart: bool,
    moving: bool,
    space: Space,
}

pub(super) struct StreetView<'a> {
    pub now: f32,
    pub dt: f32,
    pub view: &'a WorldView,
    previous: &'a WorldView,
    pub owner: Option<i32>,
    bells: Vec<Vec2>,
    evacuated: Vec<Vec2>,
    paid: Vec<u32>,
    threats: Vec<Vec2>,
    traffic: Vec<Passer>,
    pub bays: Vec<super::Bay>,
}

impl<'a> StreetView<'a> {
    pub fn gather(view: &'a WorldView, previous: &'a WorldView, now: f32, dt: f32) -> Self {
        let owner = view.player_view.as_ref().map(|p| p.player_id);
        let bells = view
            .player_view
            .iter()
            .flat_map(|p| p.own_entities.iter())
            .filter(|a| a.town_bell_active)
            .map(|a| Vec2::new(a.x as f32, a.y as f32) * 0.001)
            .collect();
        let mut paid: Vec<_> = view.deliveries.iter().map(|trip| trip.home).collect();
        let mut evacuated = Vec::new();
        for (&id, c) in &view.city_entities {
            if let Some(r) = &c.market_receipt
                && view
                    .tick
                    .checked_sub(r.tick)
                    .is_some_and(|a| a < 24 * SIM_TPS)
            {
                paid.push(r.building_id);
            }
            if c.stop_reason == Some(WorkplaceStopReason::Sheltered)
                && let Some(e) = entity(view, id)
                && Some(e.owner_id) == owner
                && visible(view, location(e), Vec2::ZERO)
            {
                evacuated.push(location(e));
            }
        }
        let mut threats = Vec::new();
        let traffic = view
            .entities
            .iter()
            .filter_map(|e| {
                if e.owner_id < 0 || e.death_tick.is_some() {
                    return None;
                }
                let attack = e.activity == Activity::Attack;
                let moving = e.activity == Activity::Move;
                if !attack && !moving && e.radius_milli >= 850 {
                    return None;
                }
                let at = location(e);
                if !visible(view, at, Vec2::ZERO) {
                    return None;
                }
                if attack {
                    threats.push(at);
                }
                let id = view.model_ids.get(e.model_index as usize)?;
                let cart = freight(id);
                let mounted = !cart
                    && e.build_permille.is_none()
                    && view
                        .player_view
                        .as_ref()?
                        .resolved_defs
                        .get(id)
                        .is_some_and(|d| d.tags.iter().any(|t| t == "cavalry"));
                let radius = e.radius_milli as f32 * 0.001;
                let space = if mounted {
                    let heading =
                        Vec2::from_angle((e.facing_milli_deg as f32 * 0.001).to_radians());
                    Space::saddle(at, heading, radius)
                } else {
                    Space::disc(at, radius + if cart { 0.96 } else { 0.19 })
                };
                Some(Passer {
                    at,
                    owner: e.owner_id,
                    cart,
                    moving,
                    space,
                })
            })
            .collect();
        Self {
            view,
            previous,
            now,
            dt,
            owner,
            bells,
            evacuated,
            paid,
            threats,
            traffic,
            bays: Vec::new(),
        }
    }

    pub(super) fn alarm(&self, e: &EntityView, at: Vec2) -> bool {
        // A bell calls nearby workers, not the whole empire. Match the
        // fourteen-tile catchment in economy/shelter::town_bell. A real
        // evacuation can silence the next block but doesn't chain any farther.
        let lot = location(e);
        (self.owner == Some(e.owner_id)
            && (self
                .bells
                .iter()
                .any(|p| p.distance_squared(lot) <= 14. * 14.)
                || self
                    .evacuated
                    .iter()
                    .any(|p| p.distance_squared(lot) <= 6.25 * 6.25)))
            || (self.previous.tick < self.view.tick
                && entity(self.previous, e.id).is_some_and(|old| {
                    old.owner_id == e.owner_id
                        && old.model_index == e.model_index
                        && old.hp_permille > e.hp_permille
                }))
            || self
                .threats
                .iter()
                .any(|p| p.distance_squared(at).min(p.distance_squared(lot)) < 15.)
    }

    pub fn passing(&self, at: Vec2) -> bool {
        self.traffic
            .iter()
            .any(|p| p.moving && p.at.distance_squared(at) < if p.cart { 4. } else { 1.65 })
    }

    pub fn busy(&self, e: &EntityView, at: Vec2) -> bool {
        (self.owner == Some(e.owner_id) && self.paid.contains(&e.id))
            || self.traffic.iter().any(|p| {
                p.cart && p.moving && p.owner == e.owner_id && p.at.distance_squared(at) < 12.25
            })
    }
}

#[derive(Default)]
pub(super) struct Watch {
    pub shut: f32,
    pub clock: f32,
    reopen: f32,
    started: bool,
    fright: Option<f32>,
}

impl Watch {
    pub fn update(&mut self, street: &StreetView, e: &EntityView, at: Vec2, birds: bool) -> f32 {
        let alarm = street.alarm(e, at);
        let since = self.fright.get_or_insert(-100.);
        if alarm || (birds && street.passing(at)) {
            if street.now - *since > 3.9 {
                *since = street.now;
            } else if street.now - *since > 1.45 {
                *since = street.now - 1.45;
            }
        }
        if alarm {
            let hold = 46 + (((e.id.wrapping_mul(0x9e37_79b9) >> 16) * 58) >> 16);
            self.reopen = street.now + hold as f32 / SIM_TPS as f32;
        }
        let closed = street.now < self.reopen || !open(street.view, e, alarm);
        self.shut = if !self.started {
            self.clock = street.now;
            if closed { 1. } else { 0. }
        } else {
            // A porter cannot slide along the counter while crouching.
            if self.shut <= 0.05 {
                self.clock += street.dt;
            }
            (self.shut + street.dt * if closed { 1.42 } else { -0.83 }).clamp(0., 1.)
        };
        self.started = true;
        street.now - *since
    }
}

fn jitter(seed: u32) -> f32 {
    (seed.wrapping_mul(0x9e37_79b9) >> 16) as f32 / 65536.
}

#[cfg(test)]
mod tests;

type Stop = (u32, bool);
#[derive(Default)]
pub(super) struct Visits {
    trips: HashMap<Stop, Visit>,
    pub buying: HashMap<u32, f32>,
    pub people: Vec<Vec2>,
}

impl Visits {
    pub fn clear(&mut self) {
        self.trips.clear();
        self.people.clear();
        self.buying.clear();
    }

    pub fn people(
        &mut self,
        lanes: &[Lane],
        street: &StreetView,
        style: u8,
        first: bool,
        review: bool,
        mut put: impl FnMut(u32, u8, Shape, Vec2, f32),
    ) {
        let view = street.view;
        self.buying.clear();
        self.people.clear();
        let people = &mut self.people;
        let mut active = Vec::new();
        let Some(city) = view.city_player.as_ref() else {
            self.clear();
            return;
        };
        let stop = |l: &Lane| (l.shop.id, l.counter);
        for choices in lanes.chunk_by(|a, b| stop(a) == stop(b)) {
            let first_lane = &choices[0];
            let key = stop(first_lane);
            let Some(shop) = entity(view, key.0).filter(|e| Some(e.owner_id) == street.owner)
            else {
                continue;
            };
            let old = self.trips.get(&key);
            let offered = |door: Door| -> bool {
                !self
                    .trips
                    .iter()
                    .any(|(other, p)| *other != key && p.away() && p.home == door.id)
                    && entity(view, door.id)
                        .is_some_and(|e| e.owner_id == shop.owner_id && open(view, e, false))
            };
            let bountiful = city.prosperity >= 500 || street.busy(shop, first_lane.shop.at);
            let route = if let Some(p) = old.filter(|p| p.away()) {
                choices.iter().find(|l| l.home.id == p.home)
            } else {
                choices.iter().filter(|l| offered(l.home)).min_by_key(|l| {
                    let paid = view
                        .city_entities
                        .get(&l.home.id)
                        .and_then(|c| c.market_receipt.as_ref())
                        .is_some_and(|r| {
                            r.building_id == shop.id
                                && view
                                    .tick
                                    .checked_sub(r.tick)
                                    .is_some_and(|n| n < 24 * SIM_TPS)
                        });
                    (!paid, old.is_some_and(|p| p.home == l.home.id))
                })
            };
            let Some(lane) = route else { continue };
            let Some(home) = entity(view, lane.home.id).filter(|e| e.owner_id == shop.owner_id)
            else {
                continue;
            };
            if !visible(view, lane.home.at, Vec2::splat(0.31))
                || !visible(view, lane.shop.at, Vec2::splat(0.35))
            {
                continue;
            }
            let seed = home.id.wrapping_mul(151) ^ shop.id;
            let round = Round::new(lane, seed);
            let danger = street.alarm(shop, lane.shop.at)
                || street.alarm(home, lane.home.at)
                || old.and_then(|p| p.centre).is_some_and(|near| {
                    street
                        .threats
                        .iter()
                        .any(|p| p.distance_squared(near) < 10.)
                });
            let visit = self.trips.entry(key).or_insert_with(|| {
                if first && !danger && open(view, shop, false) {
                    Visit::new(home.id, round.duration * jitter(seed))
                } else {
                    let mut v = Visit::new(home.id, 0.);
                    v.wait = 0.27 + 1.9 * jitter(seed);
                    v
                }
            });

            if danger {
                visit.clear_at = street.now + 2.3 + 2.9 * jitter(seed);
            }
            let shelter = danger
                || street.now < visit.clear_at
                || !open(view, shop, false)
                || !open(view, home, false);
            let rest = (if bountiful { 1.8 } else { 5.2 }) + jitter(seed) * 2.6;
            if visit.wait == 0. {
                visit.home = home.id;
            }
            active.push(key);
            if review {
                info!(
                    "street: errand {} -> {} counter={} length={:.2} open={} busy={} from={:.2} to={:.2}",
                    home.id,
                    shop.id,
                    key.1,
                    lane.length,
                    !shelter,
                    bountiful,
                    lane.home.at,
                    lane.shop.at
                );
            }
            let Some(mut pose) = visit.cross(&round, street.dt, shelter, rest, &street.bays) else {
                continue;
            };
            let middle = lane.position(pose.distance, 0.);
            let traffic = street
                .traffic
                .iter()
                .map(|p| p.space)
                .chain(people.iter().map(|&p| Space::disc(p, 0.45)))
                .chain(
                    street
                        .bays
                        .iter()
                        .map(|b| Space::disc(b.nearest(middle), 0.87)),
                );
            let at = visit.make_room(lane, &mut pose, street.dt, traffic);
            if !visible(view, at, Vec2::splat(0.41))
                || street
                    .traffic
                    .iter()
                    .any(|p| p.cart && at.distance_squared(p.at) < 0.205)
                || people.iter().any(|&p| at.distance_squared(p) < 0.058)
            {
                continue;
            }
            people.push(at);
            if review {
                info!(
                    "street: basket {} xz={at:.2} heading={:.2} action={:.2}",
                    home.id, pose.heading, pose.phase
                );
            }
            if key.1
                && let Some(phase) = pose.handover()
            {
                self.buying.insert(key.0, phase);
            }
            put(
                key.0,
                if key.1 { 6 } else { 5 },
                pose.shape(style, (seed & 1) as u8),
                at,
                pose.heading,
            );
        }
        self.trips.retain(|key, _| active.contains(key));
    }
}
