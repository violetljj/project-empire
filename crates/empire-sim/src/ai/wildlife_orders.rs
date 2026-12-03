#[path = "wildlife_hunters.rs"]
mod hunters;

use hunters::protected_hunter;

use super::battlefield::{distance_sq, movement_speed, square};
use super::resource_priorities::ceil_quotient;
use super::scout_memory::position;
use super::{
    OrderBudget, SpatialBuckets, TacticalFrame, WildlifeRoutes, carcass, has_tag, primary_weapon,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, ResourceType, SimCommand, TechDef,
    WildlifeBehaviorDefTemperament as Temperament,
};
use std::cmp::Reverse;
use std::collections::BTreeSet;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct WildlifeOrders {
    hunt: Option<Hunt>,
    shelter: Option<Shelter>,
    fire_support: Option<(u32, u32, u32)>,
    flight: Option<(u32, u32)>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Hunt {
    target: u32,
    party: BTreeSet<u32>,
    workers: BTreeSet<u32>,
    ordered: u32,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Shelter {
    target: u32,
    host: u32,
    crew: Vec<u32>,
    since: u32,
}

#[derive(Clone, Copy)]
struct Sighting<'a> {
    unit: &'a Unit,
    definition: &'a EntityDef,
    aggro: i32,
}

impl WildlifeOrders {
    pub fn run<'a>(
        &mut self,
        frame: &'a TacticalFrame<'a>,
        budget: &mut OrderBudget<'_>,
        techs: &[TechDef],
        crisis: bool,
    ) {
        let Some(home) = frame.home.filter(|_| !crisis) else {
            self.hunt = None;
            return;
        };
        let (predators, mut boars) = sightings(frame);
        let routes = WildlifeRoutes::observe(frame);
        self.protect_hunters(frame, budget, &boars);
        let tick = frame.view.tick;
        let player_id = frame.view.player_id;
        if let Some(last) = &self.hunt
            && let Some(body) = frame
                .resources
                .reports()
                .find(|e| e.id == last.target && carcass(e))
            && routes.lane_open(&position(home), &position(body), 600)
        {
            let limit = frame
                .definition(body)
                .and_then(|d| d.resource_node.as_ref())
                .map_or(0, |r| r.max_gatherers) as usize;
            let harvesters: Vec<_> = frame
                .workers
                .iter()
                .filter(|w| {
                    last.workers.contains(&w.id)
                        && budget.available(w.id)
                        && frame.safe_leg(&position(w), &position(body))
                        && routes.lane_open(&position(w), &position(body), 600)
                })
                .take(limit)
                .map(|w| w.id)
                .collect();
            if !harvesters.is_empty()
                && !budget.issue(
                    SimCommand::Gather {
                        player_id,
                        queued: None,
                        entity_ids: harvesters,
                        resource_entity_id: body.id,
                    },
                    None,
                )
            {
                return;
            }
        }
        if let Some((runner, _)) = self.flight.filter(|(_, issued)| tick - issued < 180)
            && frame.army.iter().any(|u| {
                u.id == runner && u.action == Action::Moving && distance_sq(u, home) > square(4500)
            })
        {
            budget.hold(&[runner]);
        }
        if predators.is_empty() && boars.is_empty() {
            self.hunt = None;
            return;
        }
        let soldiers = SpatialBuckets::new(frame.army.clone(), |u| (u.x, u.y));
        if self.watch_predators(frame, budget, home, &soldiers, predators) {
            return;
        }
        let previous_target = self.hunt.as_ref().map(|h| h.target);
        boars.sort_by_key(|s| {
            (
                Reverse(previous_target == Some(s.unit.id)),
                distance_sq(s.unit, home),
                s.unit.id,
            )
        });
        let workers = SpatialBuckets::new(frame.workers.clone(), |u| (u.x, u.y));
        for Sighting {
            unit: boar,
            definition,
            ..
        } in boars
        {
            if distance_sq(boar, home) > square(10_000)
                || !frame.safe_leg(&position(home), &position(boar))
                || !routes.lane_open(&position(home), &position(boar), 600)
            {
                continue;
            }
            let last = self.hunt.as_ref();
            let continuing = last.is_some_and(|h| h.target == boar.id);
            let crew = nearby(frame, &workers, boar, 8000, 5, |worker| {
                budget.available(worker.id)
                    && worker.hp * 2 >= worker.max_hp
                    && frame
                        .definition(worker)
                        .is_some_and(|def| primary_weapon(def).is_some())
                    && (matches!(worker.action, Action::Idle | Action::Gathering)
                        || continuing && last.is_some_and(|h| h.workers.contains(&worker.id)))
                    && routes.lane_open(&position(worker), &position(boar), 600)
            });
            if !continuing
                && (crew.is_empty()
                    || crew.len() < 3 && !crew.iter().all(|w| protected_hunter(frame, w, techs)))
            {
                continue;
            }
            let mut party = nearby(frame, &soldiers, boar, 9000, 2, |unit| {
                soldier(frame, budget, unit)
            });
            let covered = self.cover_from_forts(
                frame,
                budget,
                boar,
                definition.footprint.radius_milli.unwrap_or(0),
            );
            if crew.len() < 3 && !continuing && party.is_empty() && !covered {
                continue;
            }
            party.extend(crew.iter().copied());
            if !party.is_empty() {
                self.engage(frame, budget, boar.id, &party, &crew);
            }
            return;
        }
        self.hunt = None;
    }

    fn watch_predators(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        home: &Unit,
        soldiers: &SpatialBuckets<&Unit>,
        predators: Vec<Sighting<'_>>,
    ) -> bool {
        if predators.is_empty() {
            return false;
        }
        let tick = frame.view.tick;
        let resources = SpatialBuckets::new(frame.resources.reports().collect(), |e| (e.x, e.y));
        let mut threats: Vec<_> = predators
            .iter()
            .map(|p| {
                let ore = resources.nearest(
                    &position(p.unit),
                    None,
                    |unit| {
                        frame.definition(unit).is_some_and(|d| {
                            has_tag(d, "relic")
                                || d.resource_node.as_ref().is_some_and(|r| {
                                    matches!(
                                        r.resource_type,
                                        ResourceType::Gold | ResourceType::Stone
                                    )
                                })
                        })
                    },
                    |a, b| a.id < b.id,
                );
                let distance = ore.map_or_else(
                    || distance_sq(home, p.unit),
                    |ore| distance_sq(ore, p.unit).min(distance_sq(home, p.unit)),
                );
                (*p, distance)
            })
            .collect();
        threats.sort_by_key(|(p, d)| (*d, p.unit.id));
        for (p, distance) in threats {
            let patrol = nearby(frame, soldiers, p.unit, 13_000, 4, |u| {
                soldier(frame, budget, u)
            });
            let Some(&lead) = patrol.first() else {
                continue;
            };
            let pack = predators
                .iter()
                .filter(|other| distance_sq(p.unit, other.unit) <= square(other.aggro + 2000))
                .count();
            let local = distance_sq(home, p.unit) <= square(10_000)
                || frame
                    .workers
                    .iter()
                    .any(|w| distance_sq(w, p.unit) < square(6500));
            if distance <= square(p.aggro + 2400)
                && (local || patrol.len() >= 2)
                && patrol.len() >= pack
                && can_clear(frame, p, &patrol)
            {
                self.engage(frame, budget, p.unit.id, &patrol, &[]);
                return true;
            }
            if distance_sq(lead, p.unit) > square(p.aggro + 1500) {
                continue;
            }
            if lead.action == Action::Moving
                && self
                    .flight
                    .is_some_and(|(id, issued)| id == lead.id && tick - issued < 60)
            {
                budget.hold(&[lead.id]);
                return true;
            }
            if frame.safe_leg(&position(lead), &position(home))
                && budget.issue(
                    SimCommand::Move {
                        player_id: frame.view.player_id,
                        queued: None,
                        entity_ids: vec![lead.id],
                        target: position(home),
                        formation: None,
                        line_end: None,
                        facing_milli_deg: None,
                    },
                    None,
                )
            {
                self.flight = Some((lead.id, tick));
                return true;
            }
        }
        false
    }

    fn engage(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        target: u32,
        party: &[&Unit],
        workers: &[&Unit],
    ) {
        let tick = frame.view.tick;
        let ids: Vec<_> = party.iter().map(|u| u.id).collect();
        let last = self.hunt.as_ref().filter(|h| h.target == target);
        if last.is_some_and(|h| {
            ids.len() == h.party.len()
                && ids.iter().all(|id| h.party.contains(id))
                && (party.iter().all(|u| u.action == Action::Attacking) || tick - h.ordered < 60)
        }) {
            budget.hold(&ids);
        } else if attack(frame, budget, ids.clone(), target) {
            let mut known = last.map_or_else(BTreeSet::new, |h| h.workers.clone());
            known.extend(workers.iter().map(|u| u.id));
            self.hunt = Some(Hunt {
                target,
                party: ids.into_iter().collect(),
                workers: known,
                ordered: tick,
            });
        }
    }
}

fn sightings<'a>(frame: &'a TacticalFrame<'a>) -> (Vec<Sighting<'a>>, Vec<Sighting<'a>>) {
    let mut predators = Vec::new();
    let mut boars = Vec::new();
    let mut seen = BTreeSet::new();
    for unit in frame
        .resources
        .animals()
        .chain(frame.enemies.items().iter().copied())
        .chain(&frame.view.visible_objectives)
    {
        if unit.owner_id != -1 || unit.action == Action::Dead || carcass(unit) {
            continue;
        }
        let Some(definition) = frame
            .definition(unit)
            .filter(|d| d.health.is_some() && primary_weapon(d).is_some())
        else {
            continue;
        };
        let Some(behavior) = &definition.wildlife_behavior else {
            continue;
        };
        if !seen.insert(unit.id) {
            continue;
        }
        let value = Sighting {
            unit,
            definition,
            aggro: behavior.aggro_radius_milli,
        };
        if behavior.temperament == Temperament::Aggressive {
            predators.push(value);
        } else if behavior.temperament == Temperament::Retaliatory
            && unit.resource_remaining.unwrap_or(0) > 0
            && definition
                .resource_node
                .as_ref()
                .is_some_and(|n| n.resource_type == ResourceType::Food)
        {
            boars.push(value);
        }
    }
    (predators, boars)
}

fn soldier(frame: &TacticalFrame<'_>, budget: &OrderBudget<'_>, unit: &Unit) -> bool {
    budget.available(unit.id)
        && frame
            .definition(unit)
            .is_some_and(|d| primary_weapon(d).is_some() && !has_tag(d, "siege"))
}

fn nearby<'a>(
    frame: &TacticalFrame<'_>,
    group: &SpatialBuckets<&'a Unit>,
    target: &Unit,
    radius: i32,
    count: usize,
    accept: impl Fn(&Unit) -> bool,
) -> Vec<&'a Unit> {
    let mut units: Vec<_> = group
        .near(&position(target), radius)
        .into_iter()
        .copied()
        .filter(|u| accept(u) && frame.safe_leg(&position(u), &position(target)))
        .collect();
    units.sort_by_key(|u| (distance_sq(u, target), u.id));
    units.truncate(count);
    units
}

fn can_clear(frame: &TacticalFrame<'_>, predator: Sighting<'_>, patrol: &[&Unit]) -> bool {
    let lead = patrol[0];
    let Some(bite) = primary_weapon(predator.definition) else {
        return false;
    };
    let damage = estimated_strike(bite, frame.definition(lead));
    let ticks = (ceil_quotient(i64::from(lead.hp), damage) - 1) * i64::from(bite.reload_ticks);
    let total: i64 = patrol
        .iter()
        .filter_map(|u| {
            let fighter = frame.definition(u)?;
            let weapon = primary_weapon(fighter)?;
            let gap = (u.x - lead.x).abs().max((u.y - lead.y).abs());
            let arrive =
                i64::from((gap - weapon.max_range_milli).max(0) / movement_speed(fighter).max(1));
            let hits = (1 + (ticks - arrive).div_euclid(i64::from(weapon.reload_ticks))).max(0);
            Some(hits * estimated_strike(weapon, Some(predator.definition)))
        })
        .sum();
    total >= i64::from(predator.unit.hp)
}

fn estimated_strike(
    weapon: &empire_contracts::generated::WeaponDef,
    target: Option<&EntityDef>,
) -> i64 {
    weapon
        .damage_by_class
        .iter()
        .filter_map(|(class, &attack)| {
            let armor = target.and_then(|d| d.health.as_ref()?.armor_by_class.get(class));
            (armor.is_some() || matches!(class.as_str(), "melee" | "pierce" | "fire"))
                .then_some(i64::from((attack - armor.copied().unwrap_or(0)).max(0)))
        })
        .sum::<i64>()
        .max(1)
}

fn attack(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    ids: Vec<u32>,
    target: u32,
) -> bool {
    budget.issue(
        SimCommand::AttackTarget {
            player_id: frame.view.player_id,
            queued: None,
            entity_ids: ids,
            target_entity_id: target,
        },
        None,
    )
}
