use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, ResourceType, SIM_TPS, SimCommand, Vec2i, WorkPriority,
};
use serde::{Deserialize, Serialize};

use crate::engine::VisibleEntityView;

use super::placement::Sites;

mod supply;

type Stalled<'a> = (&'a VisibleEntityView, &'a Vec2i);

const OBSERVATION_TICKS: u32 = 60 * SIM_TPS;
const RECOVERY_TICKS: u32 = 5 * OBSERVATION_TICKS;
const STALLED_FOUNDATION_TICKS: u32 = 20 * SIM_TPS;
const STALLED_ROUTE_TICKS: u32 = 18 * SIM_TPS;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Recovery {
    pre_raid_sites: BTreeMap<String, usize>,
    pre_raid_slots: BTreeMap<String, i32>,
    next_inventory: u32,
    last_sheltered_at: Option<u32>,
    stopped: BTreeMap<u32, ([i32; 2], u32)>,
    foundations: BTreeMap<u32, Foundation>,
    rematched: bool,
    sheltering: bool,
    rebuilt: bool,
    route_retries: u8,
    depot: Option<supply::Depot>,
    relief: supply::Relief,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Foundation {
    work: i32,
    checked_at: u32,
    attempted: Vec<u32>,
}

impl Recovery {
    pub(super) fn orders(&mut self, sites: &Sites, center: &VisibleEntityView) -> Vec<SimCommand> {
        let tick = sites.view.tick;
        if self
            .last_sheltered_at
            .is_some_and(|last| tick.saturating_sub(last) > RECOVERY_TICKS)
        {
            *self = Self::default();
        }
        if sites.city.city.resident_counts.sheltered > 0 {
            if !self.sheltering {
                self.stopped.clear();
                self.foundations.clear();
                self.rematched = false;
                self.route_retries = 0;
                self.depot = None;
                self.relief = supply::Relief::default();
            }
            self.sheltering = true;
            self.last_sheltered_at = Some(tick);
            return Vec::new();
        }
        self.sheltering = false;
        if self.last_sheltered_at.is_none() {
            if tick < self.next_inventory && sites.view.visible_attackers.is_empty() {
                return Vec::new();
            }
            self.next_inventory = tick.saturating_add(6 * SIM_TPS);
            let current = site_counts(sites);
            let lost_under_fire = !sites.view.visible_attackers.is_empty()
                && self
                    .pre_raid_sites
                    .iter()
                    .any(|(id, count)| current.get(id).copied().unwrap_or_default() < *count);
            if !lost_under_fire {
                self.pre_raid_sites = current;
                self.pre_raid_slots = slot_counts(sites);
                return Vec::new();
            }
            self.last_sheltered_at = Some(tick);
        }

        let mut orders = self
            .depot
            .as_mut()
            .and_then(|depot| depot.staff(sites))
            .unwrap_or_default();
        if orders.is_empty() {
            orders = self.rematch(sites);
        }
        if orders.is_empty()
            && let Some(depot) = &self.depot
        {
            orders = self.relief.orders(sites, depot);
        }
        if let Some(order) = self.replace_lost_site(sites, center) {
            self.rebuilt = true;
            orders.push(order);
        } else {
            if self.rebuilt
                && let Some(order) = self.reopen_slots(sites)
            {
                orders.push(order);
            }
            if orders.is_empty() {
                self.resume_foundation(sites, center, &mut orders);
            }
        }
        orders
    }

    fn rematch(&mut self, sites: &Sites) -> Vec<SimCommand> {
        if self.rematched && !self.rebuilt {
            return Vec::new();
        }
        let tick = sites.view.tick;
        let waiting = &sites.city.stopped_workers;
        self.stopped
            .retain(|id, _| waiting.binary_search_by_key(id, |(id, _)| *id).is_ok());
        let mut stalled = Vec::new();
        let delay = if self.rebuilt {
            STALLED_ROUTE_TICKS
        } else {
            OBSERVATION_TICKS
        };
        for (id, waypoint) in waiting {
            let Some(worker) = actor(sites, *id) else {
                continue;
            };
            let pos = [worker.x, worker.y];
            let entry = self.stopped.entry(worker.id).or_insert((pos, tick));
            if entry.0 != pos {
                *entry = (pos, tick);
            }
            if tick.saturating_sub(entry.1) >= delay {
                stalled.push((worker, waypoint));
            }
        }
        if stalled.len() < 2 {
            return Vec::new();
        }
        if self.rebuilt {
            if self.route_retries >= 3 {
                return Vec::new();
            }
            self.route_retries += 1;
            self.stopped.clear();
            if self.route_retries >= 2
                && self.depot.is_none()
                && let Some((depot, order)) = supply::build(sites, &stalled)
            {
                self.depot = Some(depot);
                return vec![order];
            }
            return clear_delivery_lanes(sites, &stalled);
        }

        // Evacuees keep their former posts. Release the posts together so they can
        // return to nearby work from the side of town where the shelter left them.
        let mut slots: Vec<_> = sites
            .city
            .places
            .iter()
            .filter_map(|(&id, place)| {
                let workers = place.workers.as_ref().filter(|workers| workers.slots > 0)?;
                let priority = match workers.priority {
                    WorkPriority::High => 0,
                    WorkPriority::Normal => 1,
                    WorkPriority::Low => 2,
                };
                Some((priority, id, workers.slots))
            })
            .collect();
        slots.sort_unstable();
        let player_id = sites.view.player_id;
        let set_slots = |building_id, slots| SimCommand::SetWorkerSlots {
            player_id,
            queued: None,
            building_id,
            slots,
        };
        let mut orders = Vec::with_capacity(2 * slots.len() + 1);
        let stalled_builders: Vec<_> = stalled
            .iter()
            .filter(|(worker, _)| worker.action == EntityActionState::Building)
            .map(|(worker, _)| worker.id)
            .collect();
        if !stalled_builders.is_empty() {
            orders.push(SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids: stalled_builders,
            });
        }
        orders.extend(slots.iter().map(|&(_, id, _)| set_slots(id, 0)));
        orders.extend(slots.into_iter().map(|(_, id, slots)| set_slots(id, slots)));
        self.rematched = true;
        self.stopped.clear();
        orders
    }

    fn replace_lost_site(&self, sites: &Sites, center: &VisibleEntityView) -> Option<SimCommand> {
        let current = site_counts(sites);
        self.pre_raid_sites
            .iter()
            .filter(|(id, expected)| current.get(*id).copied().unwrap_or(0) < **expected)
            .min_by_key(|(id, _)| (workplace_rank(sites, id), id.as_str()))
            .and_then(|(id, _)| supply::rebuild(sites, center, id))
    }

    fn reopen_slots(&self, sites: &Sites) -> Option<SimCommand> {
        let current = slot_counts(sites);
        sites
            .city
            .places
            .iter()
            .filter_map(|(&id, place)| {
                let workers = place.workers.as_ref()?;
                let room = place.max_worker_slots? - workers.slots;
                let site = actor(sites, id)?;
                let deficit = self.pre_raid_slots.get(&site.def_id)?
                    - current.get(&site.def_id).copied().unwrap_or(0);
                (room > 0 && deficit > 0).then_some((
                    workplace_rank(sites, &site.def_id),
                    id,
                    workers.slots + deficit.min(room),
                ))
            })
            .min()
            .map(|(_, building_id, slots)| SimCommand::SetWorkerSlots {
                player_id: sites.view.player_id,
                queued: None,
                building_id,
                slots,
            })
    }

    fn resume_foundation(
        &mut self,
        sites: &Sites,
        center: &VisibleEntityView,
        orders: &mut Vec<SimCommand>,
    ) {
        let is_foundation = |site: &VisibleEntityView| {
            site.hp > 0 && !site.is_complete && sites.city.workplaces.contains_key(&site.def_id)
        };
        self.foundations
            .retain(|&id, _| actor(sites, id).is_some_and(is_foundation));
        let tick = sites.view.tick;
        let mut stalled = None;
        for site in sites
            .view
            .own_entities
            .iter()
            .filter(|site| is_foundation(site))
        {
            let work = site.construction_work_done;
            let history = self
                .foundations
                .entry(site.id)
                .or_insert_with(|| Foundation {
                    work,
                    checked_at: tick,
                    attempted: Vec::new(),
                });
            if history.work != work {
                history.work = work;
                history.checked_at = tick;
                history.attempted.clear();
            }
            let key = (workplace_rank(sites, &site.def_id), site.id);
            if tick.saturating_sub(history.checked_at) >= STALLED_FOUNDATION_TICKS
                && stalled.is_none_or(|(best, _)| key < best)
            {
                stalled = Some((key, site));
            }
        }
        let Some((_, site)) = stalled else {
            return;
        };
        let state = self
            .foundations
            .get_mut(&site.id)
            .expect("observed foundation");
        let crew: Vec<_> = sites
            .view
            .own_entities
            .iter()
            .filter(|worker| {
                worker.action == EntityActionState::Building
                    && worker.target_entity_id == Some(site.id)
            })
            .map(|worker| worker.id)
            .collect();
        if site.construction_work_done == 0
            && state.attempted.len() >= 2
            && let Some(replacement) = supply::rebuild(sites, center, &site.def_id)
        {
            orders.push(SimCommand::DeleteEntity {
                player_id: sites.view.player_id,
                queued: None,
                entity_ids: vec![site.id],
            });
            orders.push(replacement);
            return;
        }
        let Some(replacement) = available_builder(sites, site, &crew, &state.attempted) else {
            return;
        };
        if !crew.is_empty() {
            orders.push(SimCommand::Stop {
                player_id: sites.view.player_id,
                queued: None,
                entity_ids: crew,
            });
        }
        // Gather on an unfinished owned building is the regular construction-assist order.
        orders.push(SimCommand::Gather {
            player_id: sites.view.player_id,
            queued: None,
            entity_ids: vec![replacement.id],
            resource_entity_id: site.id,
        });
        state.checked_at = tick;
        state.attempted.push(replacement.id);
    }
}

fn clear_delivery_lanes(sites: &Sites, workers: &[Stalled<'_>]) -> Vec<SimCommand> {
    // Send each trapped resident to a nearby side tile so the next normal delivery
    // route starts clear of the queue. Keep their job and carried resources.
    let mut reserved = BTreeSet::new();
    let mut commands = Vec::new();
    let mut stop = Vec::new();
    let player_id = sites.view.player_id;
    for (worker, waypoint) in workers {
        if worker.action != EntityActionState::Building
            && let Some((x, y)) = sites.recovery_detour(worker, waypoint, &reserved)
        {
            reserved.insert((x, y));
            commands.push(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids: vec![worker.id],
                target: Vec2i {
                    x: x * 1000 + 500,
                    y: y * 1000 + 500,
                },
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        } else {
            stop.push(worker.id);
        }
    }
    if !stop.is_empty() {
        commands.push(SimCommand::Stop {
            player_id,
            queued: None,
            entity_ids: stop,
        });
    }
    commands
}

fn actor<'a>(sites: &'a Sites, id: u32) -> Option<&'a VisibleEntityView> {
    let own = &sites.view.own_entities;
    own.binary_search_by_key(&id, |worker| worker.id)
        .ok()
        .map(|index| &own[index])
}

fn workplace_rank(sites: &Sites, id: &str) -> u8 {
    match sites.city.workplaces.get(id) {
        Some(ResourceType::Food) => 0,
        Some(ResourceType::Gold) => 1,
        _ => 2,
    }
}

fn site_counts(sites: &Sites) -> BTreeMap<String, usize> {
    let mut count = BTreeMap::new();
    for site in sites
        .view
        .own_entities
        .iter()
        .filter(|site| site.hp > 0 && sites.city.workplaces.contains_key(&site.def_id))
    {
        *count.entry(site.def_id.clone()).or_default() += 1;
    }
    count
}

fn slot_counts(sites: &Sites) -> BTreeMap<String, i32> {
    let mut counts = BTreeMap::new();
    for (&id, place) in &sites.city.places {
        if let Some(workers) = &place.workers
            && let Some(site) = actor(sites, id)
        {
            *counts.entry(site.def_id.clone()).or_default() += workers.slots;
        }
    }
    counts
}

pub(super) fn available_builder<'a>(
    sites: &'a Sites,
    anchor: &VisibleEntityView,
    crew: &[u32],
    attempted: &[u32],
) -> Option<&'a VisibleEntityView> {
    sites
        .view
        .own_entities
        .iter()
        .filter(|worker| {
            worker.hp > 0
                && worker.is_complete
                && worker.garrisoned_in_id.is_none()
                && !worker.queued_waypoints
                && !crew.contains(&worker.id)
                && !attempted.contains(&worker.id)
                && !matches!(
                    worker.action,
                    EntityActionState::Building | EntityActionState::Repairing
                )
                && sites
                    .view
                    .resolved_defs
                    .get(&worker.def_id)
                    .is_some_and(|def| def.gatherer.is_some() && super::tagged(def, "villager"))
        })
        .min_by_key(|worker| {
            let idle = sites.city.idle_workers.binary_search(&worker.id).is_ok();
            let distance =
                i64::from(worker.x - anchor.x).pow(2) + i64::from(worker.y - anchor.y).pow(2);
            (
                distance + i64::from(!idle) * 3_000_i64.pow(2),
                worker.carry_amount > 0,
                worker.id,
            )
        })
}
