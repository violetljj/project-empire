//! Restore a stalled lumber supply for industrial or district towns. Do not
//! reserve timber for troops paid solely in food and gold.
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

use empire_contracts::generated::{
    AgeId, EntityActionState, EntityDef, ResourceType, SIM_TPS, SimCommand,
    SimCommandMarketTradeAction, Vec2i, WorkPriority,
};

use super::{
    Sites, expeditions::housing, recovery::available_builder, settlement::tagged_building, tagged,
};
use crate::engine::VisibleEntityView;

const STALLED_TICKS: u32 = 2 * 60 * SIM_TPS;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Relief {
    stock: Option<i32>,
    since: u32,
}

impl Relief {
    pub(super) fn orders(&mut self, sites: &Sites) -> Vec<SimCommand> {
        let view = sites.view;
        if view.age != AgeId::Imperial
            || !sites
                .city
                .rules
                .as_ref()
                .is_some_and(|r| r.rail.is_some() || r.district.is_some())
        {
            return Vec::new();
        }
        let wood = view.resources.wood;
        if self.stock != Some(wood) {
            self.stock = Some(wood);
            self.since = view.tick;
            return Vec::new();
        }
        if view.tick.saturating_sub(self.since) < STALLED_TICKS {
            return Vec::new();
        }
        self.since = view.tick;
        let Some(needed) = construction_shortfall(sites) else {
            return Vec::new();
        };
        let has_market = view
            .own_entities
            .iter()
            .any(|e| e.is_complete && e.hp > 0 && tagged(&view.resolved_defs[&e.def_id], "market"));
        if has_market {
            // Market lots are 100; the exchange applies the current price and
            // never buys an unaffordable lot.
            let amount = ((needed + 99) / 100) * 100;
            if view.resources.gold >= sites.city.quotes.wood {
                return vec![SimCommand::MarketTrade {
                    player_id: view.player_id,
                    queued: None,
                    action: SimCommandMarketTradeAction::Buy,
                    resource: ResourceType::Wood,
                    amount,
                }];
            }
        }
        let mut orders = clear_haul_lane(sites);
        for site in view.own_entities.iter().filter(|site| {
            site.is_complete
                && site.hp > 0
                && sites.city.workplaces.get(&site.def_id) == Some(&ResourceType::Wood)
        }) {
            let Some(place) = sites.city.places.get(&site.id) else {
                continue;
            };
            let Some(workers) = &place.workers else {
                continue;
            };
            if let Some(max) = place.max_worker_slots
                && workers.slots < max
            {
                orders.push(SimCommand::SetWorkerSlots {
                    player_id: view.player_id,
                    queued: None,
                    building_id: site.id,
                    slots: max,
                });
            }
            if workers.assigned < workers.slots && workers.priority != WorkPriority::High {
                orders.push(SimCommand::SetWorkPriority {
                    player_id: view.player_id,
                    queued: None,
                    building_id: site.id,
                    priority: WorkPriority::High,
                });
            }
        }
        orders
    }
}

// Split a congested queue using ordinary move commands. An already paid foundation
// can also be finished by a builder on its side of the jam, releasing the old crew.
fn clear_haul_lane(sites: &Sites) -> Vec<SimCommand> {
    let view = sites.view;
    let Some(carrier) = view.own_entities.iter().find(|e| {
        e.hp > 0
            && e.carry_amount > 0
            && e.carry_type == Some(ResourceType::Wood)
            && e.action == EntityActionState::Moving
    }) else {
        return Vec::new();
    };
    let distance = |a: &VisibleEntityView, b: &VisibleEntityView| {
        i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
    };
    let mut plots = BTreeSet::new();
    let mut hires = Vec::new();
    let mut aided = BTreeSet::new();
    let mut orders = Vec::new();
    for worker in view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && !e.queued_waypoints && distance(e, carrier) <= 2_500_i64.pow(2))
    {
        let stalled = sites
            .city
            .stopped_workers
            .binary_search_by_key(&worker.id, |(id, _)| *id)
            .ok()
            .map(|i| &sites.city.stopped_workers[i].1);
        let site = worker
            .target_entity_id
            .and_then(|id| view.own_entities.binary_search_by_key(&id, |e| e.id).ok())
            .map(|i| &view.own_entities[i])
            .filter(|site| {
                worker.action == EntityActionState::Building
                    && site.hp > 0
                    && !site.is_complete
                    && distance(worker, site)
                        > i64::from(crate::economy::compute_interact_reach(
                            &view.resolved_defs[&site.def_id],
                            280,
                        ))
                        .pow(2)
            });
        if let Some(site) = site
            && !aided.contains(&site.id)
            && let Some(helper) = available_builder(sites, site, &hires, &[])
            && distance(helper, site) < distance(worker, site)
            && distance(helper, carrier) > 2_500_i64.pow(2)
        {
            hires.push(helper.id);
            aided.insert(site.id);
            orders.push(SimCommand::Gather {
                player_id: view.player_id,
                queued: None,
                entity_ids: vec![helper.id],
                resource_entity_id: site.id,
            });
        }
        let destination = stalled
            .cloned()
            .or_else(|| site.map(|s| Vec2i { x: s.x, y: s.y }));
        if let Some(at) = destination
            && let Some((x, y)) = sites.recovery_detour(worker, &at, &plots)
        {
            plots.insert((x, y));
            orders.push(SimCommand::Move {
                player_id: view.player_id,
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
        }
    }
    orders
}

fn construction_shortfall(sites: &Sites) -> Option<i32> {
    let view = sites.view;
    let missing = |def: &EntityDef| {
        !view
            .own_entities
            .iter()
            .any(|e| e.hp > 0 && e.def_id == def.id)
    };
    let can_train_field_troops = |def: &EntityDef| {
        def.production.as_ref().is_some_and(|p| {
            p.trainable_ids.iter().any(|id| {
                !sites.city.blocked.contains(id)
                    && view
                        .resolved_defs
                        .get(id)
                        .is_some_and(|unit| tagged(unit, "military"))
            })
        })
    };
    let has_producer = view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && can_train_field_troops(&view.resolved_defs[&e.def_id]));
    let market = tagged_building(sites, "market").filter(|def| missing(def));
    let barracks = sites
        .city
        .available
        .iter()
        .filter_map(|id| view.resolved_defs.get(id))
        .filter(|d| {
            !has_producer
                && tagged(d, "barracks")
                && can_train_field_troops(d)
                && d.age as u8 <= view.age as u8
        })
        .min_by_key(|d| d.cost.as_ref().map(|c| c.wood))
        .filter(|d| missing(d));
    let beds = housing::demand(sites)
        .is_some()
        .then(|| tagged_building(sites, "house"))
        .flatten();
    [market, barracks, beds]
        .into_iter()
        .flatten()
        .filter_map(|d| d.cost.as_ref())
        .filter(|c| {
            c.stone <= view.resources.stone
                && c.food <= view.resources.food
                && c.gold <= view.resources.gold
        })
        .map(|c| c.wood - view.resources.wood)
        .filter(|&deficit| deficit > 0)
        .min()
}
