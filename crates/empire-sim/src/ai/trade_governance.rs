use super::battlefield::{distance_sq, distance_to_point, square};
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame, WildlifeRoutes, has_tag};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{MILLI_TILE, normalize_milli};
use empire_contracts::generated::{
    EntityActionState as Action, EntityKind, ResourceBundle, ResourceType, SimCommand, Vec2i,
};
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BTreeSet},
};

const TRADE_MIN: i32 = 8 * MILLI_TILE;
const NEAR_STATION: [(i32, i32); 8] = [
    (4000, 0),
    (2800, 2800),
    (0, 4000),
    (-2800, 2800),
    (-4000, 0),
    (-2800, -2800),
    (0, -4000),
    (2800, -2800),
];

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct TradeGovernance {
    patrol: Option<Patrol>,
    domestic: BTreeMap<u32, bool>,
    retry_at: BTreeMap<u32, u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Patrol {
    unit: u32,
    station: u32,
    last_order: u32,
    last_progress: u32,
    distance: i128,
    arrived: Option<u32>,
    target: Option<Vec2i>,
}

impl TradeGovernance {
    pub fn manage(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        demand: &ResourceBundle,
    ) {
        if frame.rules.micro_depth == 0 {
            return;
        }
        self.claim_station(frame, budget);
        let carts: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| ready(e) && frame.definition(e).is_some_and(|d| has_tag(d, "trade")))
            .collect();
        let active: BTreeSet<_> = carts
            .iter()
            .filter(|e| e.action == Action::Trading)
            .map(|e| e.id)
            .collect();
        self.domestic.retain(|id, _| active.contains(id));
        if carts.is_empty() {
            return;
        }
        let cargo = relief_cargo(frame, demand, &carts);
        let player_id = frame.view.player_id;
        let gold = ResourceType::Gold;
        let kind = |cart: &Unit| cart.trade_cargo_resource.unwrap_or(gold);
        let relief: BTreeSet<_> = if cargo == gold {
            BTreeSet::new()
        } else {
            let mut ordered = carts.clone();
            ordered.sort_by_key(|a| (Reverse(kind(a) == cargo), a.id));
            ordered
                .into_iter()
                .take(carts.len().div_ceil(2))
                .map(|u| u.id)
                .collect()
        };
        for resource in [cargo, gold]
            .into_iter()
            .take(if cargo == gold { 1 } else { 2 })
        {
            let ids: Vec<_> = carts
                .iter()
                .filter(|e| {
                    let wanted = if relief.contains(&e.id) { cargo } else { gold };
                    wanted == resource && kind(e) != resource && budget.available(e.id)
                })
                .map(|e| e.id)
                .collect();
            if !ids.is_empty() {
                budget.issue(
                    SimCommand::SetTradeCargo {
                        player_id,
                        queued: None,
                        entity_ids: ids,
                        resource,
                    },
                    None,
                );
            }
        }
        for cart in carts {
            if cart.action != Action::Idle || !budget.available(cart.id) {
                continue;
            }
            let preference = frame
                .profile
                .is_some_and(|p| p.trade_bias >= 65)
                .then_some(())
                .filter(|_| !self.domestic.is_empty())
                .map(|_| {
                    2 * self.domestic.values().filter(|&&domestic| domestic).count()
                        < self.domestic.len()
                });
            if let Some(remote) = trade_destination(frame, cart, preference)
                && budget.issue(
                    SimCommand::Trade {
                        player_id,
                        queued: None,
                        entity_ids: vec![cart.id],
                        target_market_id: remote.id as i32,
                    },
                    None,
                )
            {
                self.domestic.insert(cart.id, remote.owner_id == player_id);
                break;
            }
        }
    }

    fn claim_station(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        let player_id = frame.view.player_id;
        let tick = frame.view.tick;
        let stations: Vec<_> = frame
            .view
            .visible_objectives
            .iter()
            .filter(|s| {
                ready(s)
                    && s.waystation_owner_id != Some(player_id)
                    && frame
                        .enemy_definition(s)
                        .is_some_and(|d| d.is_trade_waystation == Some(true))
                    && self.retry_at.get(&s.id).is_none_or(|&until| tick >= until)
            })
            .collect();
        if stations.is_empty()
            || frame
                .home
                .is_some_and(|home| !clear_road(frame, &position(home), &position(home)))
        {
            self.patrol = None;
            return;
        }
        let guards: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|unit| {
                matches!(unit.action, Action::Idle | Action::Moving)
                    && unit.hp * 3 >= unit.max_hp * 2
                    && budget.available(unit.id)
                    && frame.definition(unit).is_some_and(|d| {
                        has_tag(d, "military")
                            && !["siege", "king", "ship"].iter().any(|tag| has_tag(d, tag))
                    })
            })
            .collect();
        let safe = |station, guard| clear_road(frame, &position(guard), &position(station));
        let ongoing = self.patrol.as_ref().and_then(|p| {
            let station = stations.iter().copied().find(|s| s.id == p.station)?;
            let guard = guards.iter().copied().find(|g| g.id == p.unit)?;
            safe(station, guard).then_some((station, guard))
        });
        let selected = ongoing.or_else(|| {
            self.patrol = None;
            stations
                .iter()
                .flat_map(|&s| guards.iter().map(move |&g| (s, g)))
                .filter(|&(s, g)| safe(s, g))
                .min_by_key(|(s, g)| (distance_sq(s, g), s.id, g.id))
        });
        let Some((station, guard)) = selected else {
            return;
        };
        let distance = distance_sq(station, guard);
        let mut patrol = self.patrol.take().unwrap_or(Patrol {
            unit: guard.id,
            station: station.id,
            last_order: tick,
            last_progress: tick,
            distance,
            arrived: None,
            target: None,
        });
        if distance + square(400) < patrol.distance {
            patrol.last_progress = tick;
            patrol.distance = distance;
        }
        if tick - patrol.last_progress > 180
            || patrol.arrived.is_some_and(|arrived| tick - arrived > 90)
        {
            self.retry_at.insert(station.id, tick + 400);
            return;
        }
        let routes = WildlifeRoutes::observe(frame);
        let here = position(guard);
        if distance <= square(4400) && routes.lane_open(&here, &here, 1600) {
            if guard.action == Action::Moving
                && !budget.issue(
                    SimCommand::Stop {
                        player_id,
                        queued: None,
                        entity_ids: vec![guard.id],
                    },
                    None,
                )
            {
                self.patrol = ongoing.map(|_| patrol);
                return;
            }
            patrol.arrived.get_or_insert(tick);
            budget.hold(&[guard.id]);
        } else if patrol.target.as_ref().is_some_and(|target| {
            routes.lane_open(&here, target, 1600)
                && (guard.action == Action::Moving || tick - patrol.last_order < 60)
        }) {
            budget.hold(&[guard.id]);
        } else {
            let Some(target) = station_approach(frame, &routes, guard, station) else {
                self.retry_at.insert(station.id, tick + 400);
                return;
            };
            if !budget.issue(
                SimCommand::Move {
                    player_id,
                    queued: None,
                    entity_ids: vec![guard.id],
                    target: target.clone(),
                    formation: None,
                    line_end: None,
                    facing_milli_deg: None,
                },
                None,
            ) {
                self.patrol = ongoing.map(|_| patrol);
                return;
            }
            patrol.last_order = tick;
            patrol.target = Some(target);
        }
        self.patrol = Some(patrol);
    }
}

fn ready(unit: &Unit) -> bool {
    unit.is_complete && unit.action != Action::Dead
}

pub(super) fn trade_destination<'a>(
    frame: &TacticalFrame<'a>,
    from: &Unit,
    prefer_domestic: Option<bool>,
) -> Option<&'a Unit> {
    let markets: Vec<_> = frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|e| ready(e) && frame.definition(e).is_some_and(|d| has_tag(d, "market")))
        .collect();
    if markets.is_empty() {
        return None;
    }
    let domestic = frame.own.items().iter().copied().filter(|e| {
        ready(e)
            && frame.definition(e).is_some_and(|d| {
                d.building_aura
                    .as_ref()
                    .is_some_and(|a| a.is_domestic_trade_hub == Some(true))
            })
    });
    let neutral = frame.view.visible_objectives.iter().filter(|e| {
        ready(e)
            && e.owner_id == -1
            && frame.enemy_definition(e).is_some_and(|d| {
                d.is_trade_waystation == Some(true) || has_tag(d, "neutral_market")
            })
    });
    domestic
        .chain(neutral)
        .filter_map(|remote| {
            let home = markets
                .iter()
                .copied()
                .filter(|m| m.id != remote.id && distance_sq(m, remote) >= square(TRADE_MIN))
                .min_by_key(|m| (distance_sq(from, m), m.id))?;
            let safe = clear_road(frame, &position(from), &position(remote))
                && clear_road(frame, &position(home), &position(remote));
            let preferred = prefer_domestic
                .is_some_and(|want| (remote.owner_id == frame.view.player_id) == want);
            safe.then_some((remote, preferred, distance_sq(home, remote)))
        })
        .max_by_key(|(r, preferred, length)| (*preferred, *length, Reverse(r.id)))
        .map(|(r, _, _)| r)
}

fn relief_cargo(
    frame: &TacticalFrame<'_>,
    demand: &ResourceBundle,
    carts: &[&Unit],
) -> ResourceType {
    let stock = &frame.view.resources;
    [
        (ResourceType::Food, demand.food, stock.food),
        (ResourceType::Wood, demand.wood, stock.wood),
        (ResourceType::Stone, demand.stone, stock.stone),
    ]
    .into_iter()
    .filter_map(|(resource, needed, owned)| {
        let supplying = carts
            .iter()
            .any(|cart| cart.trade_cargo_resource == Some(resource));
        let eligible = stock.gold >= if supplying { 220 } else { 350 };
        (eligible
            && needed > 0
            && (resource != ResourceType::Stone || needed >= 8)
            && owned < if supplying { 180 } else { 100 })
        .then_some((resource, needed * (180 - owned)))
    })
    .min_by_key(|(_, score)| Reverse(*score))
    .map_or(ResourceType::Gold, |(resource, _)| resource)
}

fn clear_road(frame: &TacticalFrame<'_>, from: &Vec2i, to: &Vec2i) -> bool {
    if !frame.safe_leg(from, to) {
        return false;
    }
    let dx = i128::from(to.x) - i128::from(from.x);
    let dy = i128::from(to.y) - i128::from(from.y);
    let length = (dx * dx + dy * dy).max(1);
    !frame.enemies.items().iter().any(|enemy| {
        let Some(combat) = frame
            .enemy_definition(enemy)
            .filter(|d| d.kind == EntityKind::Unit && d.gatherer.is_none())
            .and_then(|d| d.combat.as_ref())
            .filter(|c| !c.weapons.is_empty())
        else {
            return false;
        };
        let reach = combat
            .weapons
            .iter()
            .map(|w| w.max_range_milli + 1500)
            .max()
            .unwrap_or(0)
            .max(5000);
        let x = i128::from(enemy.x) - i128::from(from.x);
        let y = i128::from(enemy.y) - i128::from(from.y);
        let fraction = (1000 * (x * dx + y * dy) / length).clamp(0, 1000);
        (x - fraction * dx / 1000).pow(2) + (y - fraction * dy / 1000).pow(2) <= square(reach)
    })
}

fn station_approach(
    frame: &TacticalFrame<'_>,
    routes: &WildlifeRoutes,
    scout: &Unit,
    station: &Unit,
) -> Option<Vec2i> {
    let (dx, dy) = normalize_milli(scout.x - station.x, scout.y - station.y);
    let target = Vec2i {
        x: station.x + dx * 3,
        y: station.y + dy * 3,
    };
    let here = position(scout);
    let safe =
        |point: &Vec2i| routes.lane_open(&here, point, 1600) && clear_road(frame, &here, point);
    if safe(&target) {
        return Some(target);
    }
    NEAR_STATION
        .into_iter()
        .map(|(dx, dy)| Vec2i {
            x: station.x + dx,
            y: station.y + dy,
        })
        .filter(|p| {
            (0..frame.view.map_width * MILLI_TILE).contains(&p.x)
                && (0..frame.view.map_height * MILLI_TILE).contains(&p.y)
                && safe(p)
        })
        .min_by_key(|p| distance_to_point(scout, p))
}
