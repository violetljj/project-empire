use std::collections::BTreeMap;

use empire_contracts::generated::{
    EntityActionState, ResourceType, SIM_TPS, SimCommand, WorkPriority,
};
use serde::{Deserialize, Serialize};

use crate::engine::VisibleEntityView;

use super::placement::{Sites, tile};

const OBSERVATION_TICKS: u32 = 60 * SIM_TPS;
const RECOVERY_TICKS: u32 = 5 * OBSERVATION_TICKS;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Recovery {
    pre_raid_sites: BTreeMap<String, usize>,
    last_sheltered_at: Option<u32>,
    stopped: BTreeMap<u32, ([i32; 2], u32)>,
    uncrewed: Option<(u32, u32)>,
    rematched: bool,
    relocated: bool,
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
            self.last_sheltered_at = Some(tick);
            self.stopped.clear();
            self.uncrewed = None;
            return Vec::new();
        }
        if self.last_sheltered_at.is_none() {
            self.pre_raid_sites = site_counts(sites, true);
            return Vec::new();
        }

        let mut orders = self.rematch(sites);
        if let Some(order) = self.replace_lost_site(sites, center) {
            orders.push(order);
        } else if let Some((old, replacement)) = self.relocate_uncrewed(sites, center) {
            orders.push(SimCommand::DeleteEntity {
                player_id: sites.view.player_id,
                queued: None,
                entity_ids: vec![old],
            });
            orders.push(replacement);
        }
        orders
    }

    fn rematch(&mut self, sites: &Sites) -> Vec<SimCommand> {
        if self.rematched {
            return Vec::new();
        }
        let tick = sites.view.tick;
        let waiting = &sites.city.stopped_workers;
        self.stopped
            .retain(|id, _| waiting.binary_search(id).is_ok());
        let mut stalled_builders = Vec::new();
        let mut stalled = 0;
        for worker in waiting.iter().filter_map(|id| actor(sites, *id)) {
            let pos = [worker.x, worker.y];
            let entry = self.stopped.entry(worker.id).or_insert((pos, tick));
            if entry.0 != pos {
                *entry = (pos, tick);
            }
            if tick.saturating_sub(entry.1) >= OBSERVATION_TICKS {
                stalled += 1;
                if worker.action == EntityActionState::Building {
                    stalled_builders.push(worker.id);
                }
            }
        }
        if stalled < 2 {
            return Vec::new();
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
        let current = site_counts(sites, false);
        self.pre_raid_sites.iter().find_map(|(id, &expected)| {
            if current.get(id).copied().unwrap_or(0) < expected {
                recovery_build(sites, center, id)
            } else {
                None
            }
        })
    }

    fn relocate_uncrewed(
        &mut self,
        sites: &Sites,
        center: &VisibleEntityView,
    ) -> Option<(u32, SimCommand)> {
        if self.relocated {
            return None;
        }
        let candidate = sites.view.own_entities.iter().find(|site| {
            site.hp > 0
                && !site.is_complete
                && site.construction_work_done == 0
                && essential(sites, &site.def_id)
                && !sites.view.own_entities.iter().any(|worker| {
                    worker.action == EntityActionState::Building
                        && worker.target_entity_id == Some(site.id)
                })
        });
        let Some(site) = candidate else {
            self.uncrewed = None;
            return None;
        };
        let tick = sites.view.tick;
        if self.uncrewed.is_none_or(|(id, _)| id != site.id) {
            self.uncrewed = Some((site.id, tick));
        }
        if sites.city.idle_workers.is_empty()
            || self
                .uncrewed
                .is_none_or(|(_, since)| tick.saturating_sub(since) < OBSERVATION_TICKS)
        {
            return None;
        }
        // A foundation with no work invested refunds its cost. Start on the side
        // where an idle resident is available to build it.
        let replacement = recovery_build(sites, center, &site.def_id)?;
        self.relocated = true;
        Some((site.id, replacement))
    }
}

fn actor<'a>(sites: &'a Sites, id: u32) -> Option<&'a VisibleEntityView> {
    let own = &sites.view.own_entities;
    own.binary_search_by_key(&id, |worker| worker.id)
        .ok()
        .map(|index| &own[index])
}

fn essential(sites: &Sites, id: &str) -> bool {
    matches!(
        sites.city.workplaces.get(id),
        Some(ResourceType::Food | ResourceType::Gold)
    )
}

fn site_counts(sites: &Sites, completed_only: bool) -> BTreeMap<String, usize> {
    let mut count = BTreeMap::new();
    for site in sites.view.own_entities.iter().filter(|site| {
        site.hp > 0 && (!completed_only || site.is_complete) && essential(sites, &site.def_id)
    }) {
        *count.entry(site.def_id.clone()).or_default() += 1;
    }
    count
}

fn recovery_build(sites: &Sites, center: &VisibleEntityView, id: &str) -> Option<SimCommand> {
    let def = sites.view.resolved_defs.get(id)?;
    let idle = sites
        .city
        .idle_workers
        .iter()
        .filter_map(|id| actor(sites, *id))
        .min_by_key(|worker| {
            (
                i64::from(worker.x - center.x).pow(2) + i64::from(worker.y - center.y).pow(2),
                worker.id,
            )
        });
    if let Some(builder) = idle
        && let Some(mut order) = sites.build(def, tile(builder), 2, 5)
        && let SimCommand::Build { builder_ids, .. } = &mut order
    {
        builder_ids.push(builder.id);
        return Some(order);
    }
    sites.build(def, tile(center), 3, 8)
}
