use super::super::{
    OrderBudget, TacticalFrame, age_rank,
    battlefield::{distance_sq, square},
    has_tag,
    scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, FormationType, SimCommand,
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default)]
pub(super) struct FishingFleet {
    previous_hulls: BTreeSet<u32>,
    queues: Vec<(u32, DockOrder)>,
    orders: BTreeMap<u32, FishingOrder>,
    avoided: BTreeMap<u32, BTreeMap<u32, u32>>,
    fled: BTreeMap<u32, u32>,
}

struct DockOrder {
    unit: String,
    population: i32,
    due: u32,
    previous_id: u32,
}

struct FishingOrder {
    school: u32,
    ordered: u32,
    best: i128,
    progress: u32,
    phase: Action,
    remaining: i32,
}

pub(super) struct FishingWaters<'a> {
    pub docks: &'a [&'a Unit],
    pub ships: &'a [&'a Unit],
    pub schools: &'a [&'a Unit],
    pub enemies: &'a [&'a Unit],
    pub reserve: i32,
    pub home_fishery: bool,
    pub disabled: &'a BTreeSet<&'a str>,
}

impl FishingFleet {
    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        waters: FishingWaters<'_>,
    ) {
        if waters.docks.is_empty() && waters.ships.is_empty() && self.queues.is_empty() {
            return;
        }
        self.settle_queues(frame, &waters);
        let boats: Vec<_> = waters
            .ships
            .iter()
            .copied()
            .filter(|boat| frame.definition(boat).is_some_and(fishing_boat))
            .collect();
        self.assign_schools(frame, budget, &waters, &boats);
        self.produce(frame, budget, &waters, boats.len());
    }

    // Match each newly observed hull to at most one order, even with several active docks.
    fn settle_queues(&mut self, frame: &TacticalFrame<'_>, waters: &FishingWaters<'_>) {
        let mut arrivals: BTreeMap<_, _> = waters
            .ships
            .iter()
            .copied()
            .filter(|boat| !self.previous_hulls.contains(&boat.id))
            .map(|boat| (boat.id, boat))
            .collect();
        self.previous_hulls = waters.ships.iter().map(|unit| unit.id).collect();
        self.queues.retain(|(id, order)| {
            let Some(dock) = waters.docks.iter().find(|dock| dock.id == *id) else {
                return false;
            };
            let arrived = arrivals
                .values()
                .filter(|boat| boat.id > order.previous_id && boat.def_id == order.unit)
                .min_by_key(|boat| (distance_sq(dock, boat), boat.id))
                .map(|boat| boat.id);
            if let Some(arrived) = arrived {
                arrivals.remove(&arrived);
                return false;
            }
            frame.view.tick <= order.due
                || frame.view.population + order.population > frame.view.population_cap
        });
    }

    fn assign_schools(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        waters: &FishingWaters<'_>,
        boats: &[&Unit],
    ) {
        let tick = frame.view.tick;
        let player_id = frame.view.player_id;
        let hulls: BTreeSet<_> = boats.iter().map(|b| b.id).collect();
        self.orders.retain(|id, _| hulls.contains(id));
        self.avoided.retain(|id, schools| {
            schools.retain(|_, until| tick < *until);
            hulls.contains(id) && !schools.is_empty()
        });
        self.fled
            .retain(|id, until| hulls.contains(id) && tick < *until);
        let mut loads = BTreeMap::new();
        for order in self.orders.values() {
            *loads.entry(order.school).or_insert(0) += 1;
        }
        let mut groups: Vec<(&Unit, Vec<&Unit>)> = Vec::new();
        let mut stranded = Vec::new();
        for &boat in boats {
            if !budget.available(boat.id) || self.fled.contains_key(&boat.id) {
                continue;
            }
            let port = waters
                .docks
                .iter()
                .copied()
                .min_by_key(|dock| (distance_sq(boat, dock), dock.id));
            if let Some(refuge) = port.filter(|dock| distance_sq(boat, dock) > square(2600))
                && under_attack(frame, waters.enemies, boat)
            {
                if budget.issue(
                    SimCommand::Move {
                        player_id,
                        queued: None,
                        entity_ids: vec![boat.id],
                        target: position(refuge),
                        formation: Some(FormationType::Line),
                        line_end: None,
                        facing_milli_deg: None,
                    },
                    None,
                ) {
                    self.orders.remove(&boat.id);
                    self.fled.insert(boat.id, tick + 70);
                }
                continue;
            }
            if let Some(order) = self.orders.get_mut(&boat.id) {
                let previous = waters
                    .schools
                    .iter()
                    .copied()
                    .find(|node| node.id == order.school);
                if previous.is_some() || boat.action == Action::Returning {
                    let destination = if boat.action == Action::Returning {
                        port.or(previous)
                    } else {
                        previous
                    };
                    let gap = destination.map_or(0, |target| distance_sq(boat, target));
                    let remaining = previous
                        .and_then(|node| node.resource_remaining)
                        .unwrap_or(0);
                    let harvesting = boat.action == Action::Gathering
                        && gap <= square(2200)
                        && remaining < order.remaining;
                    if order.phase != boat.action || gap + square(450) < order.best || harvesting {
                        order.progress = tick;
                        order.best = gap;
                        order.phase = boat.action;
                    }
                    order.remaining = remaining;
                    if boat.action != Action::Idle && tick - order.progress < 240
                        || tick - order.ordered < 50
                    {
                        continue;
                    }
                    self.avoided
                        .entry(boat.id)
                        .or_default()
                        .insert(order.school, tick + 480);
                }
            } else if boat.action == Action::Returning {
                continue;
            }
            let previous = self.orders.remove(&boat.id);
            if let Some(order) = &previous {
                *loads.entry(order.school).or_insert(1) -= 1;
            }
            let school = waters
                .schools
                .iter()
                .copied()
                .filter(|node| {
                    let avoided = self
                        .avoided
                        .get(&boat.id)
                        .is_some_and(|marks| marks.contains_key(&node.id));
                    !avoided
                        && loads.get(&node.id).copied().unwrap_or(0) < capacity(frame, node)
                        && !waters
                            .enemies
                            .iter()
                            .any(|enemy| distance_sq(enemy, node) < square(6000))
                })
                .min_by_key(|node| {
                    let haul = waters
                        .docks
                        .iter()
                        .map(|dock| distance_sq(dock, node))
                        .min()
                        .unwrap_or(0);
                    let load = i128::from(loads.get(&node.id).copied().unwrap_or(0));
                    (distance_sq(boat, node) + load * 2_000_000 + haul, node.id)
                });
            let Some(school) = school else {
                if previous.is_some() && !matches!(boat.action, Action::Idle | Action::Returning) {
                    stranded.push(boat.id);
                }
                continue;
            };
            if let Some((_, group)) = groups.iter_mut().find(|(node, _)| node.id == school.id) {
                group.push(boat);
            } else {
                groups.push((school, vec![boat]));
            }
            *loads.entry(school.id).or_insert(0) += 1;
        }
        for (school, group) in groups {
            if budget.issue(
                SimCommand::Gather {
                    player_id,
                    queued: None,
                    resource_entity_id: school.id,
                    entity_ids: group.iter().map(|boat| boat.id).collect(),
                },
                None,
            ) {
                for boat in group {
                    self.orders.insert(
                        boat.id,
                        FishingOrder {
                            school: school.id,
                            ordered: tick,
                            best: distance_sq(boat, school),
                            progress: tick,
                            phase: Action::Gathering,
                            remaining: school.resource_remaining.unwrap_or(0),
                        },
                    );
                }
            }
        }
        if !stranded.is_empty() {
            budget.issue(
                SimCommand::Stop {
                    player_id,
                    queued: None,
                    entity_ids: stranded,
                },
                None,
            );
        }
        budget.hold(&boats.iter().map(|boat| boat.id).collect::<Vec<_>>());
    }

    fn produce(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        waters: &FishingWaters<'_>,
        boats: usize,
    ) {
        let goal = 6
            .min(3.max(2 * waters.schools.len()))
            .min(
                waters
                    .schools
                    .iter()
                    .map(|node| capacity(frame, node).max(0) as usize)
                    .sum(),
            )
            .min(if waters.reserve == 0 { 6 } else { 2 });
        for &dock in waters.docks {
            let boats_due = boats + self.queues.len();
            if boats_due >= goal
                || self.queues.iter().any(|(host, _)| *host == dock.id)
                || !budget.available(dock.id)
            {
                continue;
            }
            let room = frame.view.population_cap
                - frame.view.population
                - self
                    .queues
                    .iter()
                    .map(|(_, order)| order.population)
                    .sum::<i32>();
            let Some(yard) = frame.definition(dock).and_then(|d| d.production.as_ref()) else {
                continue;
            };
            let wanted = yard
                .trainable_ids
                .iter()
                .filter(|id| !waters.disabled.contains(id.as_str()))
                .filter_map(|id| frame.view.resolved_defs.get(id))
                .find(|unit| {
                    fishing_boat(unit)
                        && age_rank(unit.age) <= age_rank(frame.view.age)
                        && unit.population_cost <= room
                        && unit.cost.as_ref().is_some_and(|price| {
                            budget.can_afford(price)
                                && (waters.home_fishery && boats_due == 0
                                    || budget.funds().wood >= price.wood + waters.reserve)
                        })
                });
            let Some(unit) = wanted else { continue };
            if budget.issue(
                SimCommand::Train {
                    player_id: frame.view.player_id,
                    queued: None,
                    building_id: dock.id,
                    unit_def_id: unit.id.clone(),
                    count: 1,
                },
                unit.cost.as_ref(),
            ) {
                let previous_id = waters
                    .ships
                    .iter()
                    .filter(|boat| boat.def_id == unit.id)
                    .map(|boat| boat.id)
                    .max()
                    .unwrap_or(0);
                self.queues.push((
                    dock.id,
                    DockOrder {
                        unit: unit.id.clone(),
                        population: unit.population_cost,
                        previous_id,
                        due: frame.view.tick + (unit.train_ticks + unit.train_ticks.max(80)) as u32,
                    },
                ));
            }
        }
    }
}

fn fishing_boat(def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit && has_tag(def, "ship") && def.gatherer.is_some()
}

pub(super) fn fighting_ship(def: &EntityDef) -> bool {
    has_tag(def, "ship")
        && def.gatherer.is_none()
        && !has_tag(def, "transport")
        && def.garrison.as_ref().is_none_or(|bays| bays.capacity == 0)
        && def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
}

fn capacity(frame: &TacticalFrame<'_>, school: &Unit) -> i32 {
    frame
        .definition(school)
        .and_then(|d| d.resource_node.as_ref())
        .map_or(0, |node| node.max_gatherers)
}

fn under_attack(frame: &TacticalFrame<'_>, enemies: &[&Unit], boat: &Unit) -> bool {
    enemies.iter().any(|enemy| {
        frame
            .view
            .visible_enemies
            .iter()
            .any(|view| view.id == enemy.id)
            && frame
                .enemy_definition(enemy)
                .and_then(|d| d.combat.as_ref())
                .is_some_and(|combat| {
                    combat.weapons.iter().any(|weapon| {
                        distance_sq(enemy, boat) < square(weapon.max_range_milli + 1200)
                    })
                })
    })
}
