use std::collections::BTreeMap;

use empire_contracts::generated::{EntityDef, ResourceType, SIM_TPS, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::VisibleEntityView;

use super::super::placement::tile;
use super::{Sites, Stalled, actor, available_builder};

pub(super) fn rebuild(sites: &Sites, center: &VisibleEntityView, id: &str) -> Option<SimCommand> {
    let def = sites.view.resolved_defs.get(id)?;
    if let Some(builder) = available_builder(sites, center, &[], &[])
        && let Some(mut order) = sites
            .build_within(def, builder, 6)
            .or_else(|| sites.build(def, tile(builder), 2, 7))
        && let SimCommand::Build { builder_ids, .. } = &mut order
    {
        builder_ids.push(builder.id);
        return Some(order);
    }
    sites.build(def, tile(center), 3, 8)
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Depot {
    def_id: String,
    at: Vec2i,
    staffed: bool,
    #[serde(default)]
    workplace: Option<u32>,
}

impl Depot {
    pub(super) fn staff(&mut self, sites: &Sites) -> Option<Vec<SimCommand>> {
        if self.staffed {
            return None;
        }
        let site = finished(sites, &self.def_id, &self.at)?;
        let posts: Vec<_> = sites
            .city
            .places
            .iter()
            .filter_map(|(&id, place)| {
                let post = actor(sites, id)?;
                let workers = place.workers.as_ref()?;
                let distance =
                    i64::from(site.x - post.x).pow(2) + i64::from(site.y - post.y).pow(2);
                let covered = self.workplace.map_or_else(
                    || {
                        distance <= 14_000_i64.pow(2)
                            && matches!(
                                sites.city.workplaces.get(&post.def_id),
                                Some(ResourceType::Food | ResourceType::Gold)
                            )
                    },
                    |workplace| id == workplace,
                );
                (workers.slots > 0 && covered).then_some((id, workers.slots))
            })
            .collect();
        // A released assignment forgets its blocked delivery route. Restore its original slots
        // with the new receiving point already finished.
        let mut orders = Vec::with_capacity(2 * posts.len());
        orders.extend(posts.iter().map(|&(id, _)| slots_order(sites, id, 0)));
        orders.extend(
            posts
                .into_iter()
                .map(|(id, slots)| slots_order(sites, id, slots)),
        );
        self.staffed = true;
        Some(orders)
    }
}

pub(super) fn build(sites: &Sites, stalled: &[Stalled<'_>]) -> Option<(Depot, SimCommand)> {
    let (anchor, _) = stalled
        .iter()
        .filter_map(|(worker, _)| {
            let resource @ (ResourceType::Food | ResourceType::Gold) = worker.carry_type? else {
                return None;
            };
            (worker.carry_amount > 0).then_some((*worker, resource))
        })
        .min_by_key(|(worker, resource)| (*resource != ResourceType::Food, worker.id))?;
    let def = market(sites)?;
    let builder = available_builder(sites, anchor, &[], &[])?;
    prepare_depot(def, builder.id, None, sites.build_within(def, builder, 6)?)
}

fn market<'a>(sites: &'a Sites) -> Option<&'a EntityDef> {
    sites
        .view
        .resolved_defs
        .values()
        .filter(|def| {
            super::super::tagged(def, "market")
                && sites.city.available.contains(&def.id)
                && sites.affords(def)
        })
        .min_by_key(|def| def.cost.as_ref().map_or(i32::MAX, |cost| cost.wood))
}

fn prepare_depot(
    def: &EntityDef,
    builder: u32,
    workplace: Option<u32>,
    mut order: SimCommand,
) -> Option<(Depot, SimCommand)> {
    let at = prepare_site(def, builder, &mut order)?;
    Some((
        Depot {
            def_id: def.id.clone(),
            at,
            staffed: false,
            workplace,
        },
        order,
    ))
}

fn prepare_site(def: &EntityDef, builder: u32, order: &mut SimCommand) -> Option<Vec2i> {
    let SimCommand::Build {
        builder_ids,
        tile_x,
        tile_y,
        ..
    } = order
    else {
        return None;
    };
    builder_ids.push(builder);
    Some(Vec2i {
        x: 1000 * *tile_x + 500 * def.footprint.tiles_x.unwrap_or(1),
        y: 1000 * *tile_y + 500 * def.footprint.tiles_y.unwrap_or(1),
    })
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Relief {
    trips: BTreeMap<u32, Trip>,
    depot: Option<Depot>,
    moved_worksite: Option<Worksite>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Trip {
    workplace: u32,
    started: u32,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Worksite {
    previous: u32,
    def_id: String,
    at: Vec2i,
    transferred: bool,
}

impl Worksite {
    fn staff(&mut self, sites: &Sites) -> Option<Vec<SimCommand>> {
        if self.transferred {
            return None;
        }
        let opened = finished(sites, &self.def_id, &self.at)?;
        let slots = sites
            .city
            .places
            .get(&self.previous)?
            .workers
            .as_ref()?
            .slots;
        self.transferred = true;
        Some(vec![
            slots_order(sites, self.previous, 0),
            slots_order(sites, opened.id, slots),
        ])
    }
}

impl Relief {
    pub(super) fn orders(&mut self, sites: &Sites, first: &Depot) -> Vec<SimCommand> {
        if !first.staffed {
            return Vec::new();
        }
        if let Some(depot) = &mut self.depot {
            return depot.staff(sites).unwrap_or_default();
        }
        if let Some(worksite) = &mut self.moved_worksite {
            return worksite.staff(sites).unwrap_or_default();
        }
        self.trips
            .retain(|&id, _| actor(sites, id).is_some_and(carrying_food));
        let tick = sites.view.tick;
        for worker in sites
            .view
            .own_entities
            .iter()
            .filter(|worker| carrying_food(worker))
        {
            if self.trips.contains_key(&worker.id) {
                continue;
            }
            // A resident first seen loading beside a food workplace can identify which side
            // needs a receiving point, even after taking a long detour away from it.
            let at = point(worker);
            if let Some(post) = sites
                .city
                .places
                .iter()
                .filter_map(|(&id, place)| {
                    let post = actor(sites, id)?;
                    (post.hp > 0
                        && post.is_complete
                        && place
                            .workers
                            .as_ref()
                            .is_some_and(|workers| workers.slots > 0)
                        && sites.city.workplaces.get(&post.def_id) == Some(&ResourceType::Food)
                        && distance(&at, post) <= 4_500_i64.pow(2))
                    .then_some(post)
                })
                .min_by_key(|post| (distance(&at, post), post.id))
            {
                self.trips.insert(
                    worker.id,
                    Trip {
                        workplace: post.id,
                        started: tick,
                    },
                );
            }
        }
        let blocked = self
            .trips
            .values()
            .filter(|trip| tick.saturating_sub(trip.started) >= 20 * SIM_TPS)
            .filter_map(|trip| actor(sites, trip.workplace))
            .filter(|post| post.hp > 0 && distance(&first.at, post) > 7_000_i64.pow(2))
            .find(|post| !has_local_depot(sites, post));
        let Some(post) = blocked else {
            return Vec::new();
        };
        if let Some(def) = market(sites)
            && let Some(builder) = available_builder(sites, post, &[], &[])
            && let Some(order) =
                sites.build_within_matching(def, builder, 6, |plot| plot.within(post, 5))
            && let Some((depot, order)) = prepare_depot(def, builder.id, Some(post.id), order)
        {
            self.depot = Some(depot);
            return vec![order];
        }
        if let Some(depot) = finished(sites, &first.def_id, &first.at)
            && let Some(def) = sites.view.resolved_defs.get(&post.def_id)
            && let Some(builder) = available_builder(sites, depot, &[], &[])
            && let Some(mut order) =
                sites.build_within_matching(def, builder, 6, |plot| plot.within(depot, 5))
            && let Some(at) = prepare_site(def, builder.id, &mut order)
        {
            self.moved_worksite = Some(Worksite {
                previous: post.id,
                def_id: def.id.clone(),
                at,
                transferred: false,
            });
            return vec![order];
        }
        Vec::new()
    }
}

fn finished<'a>(sites: &'a Sites, def_id: &str, at: &Vec2i) -> Option<&'a VisibleEntityView> {
    sites.view.own_entities.iter().find(|site| {
        site.hp > 0 && site.is_complete && site.def_id == def_id && site.x == at.x && site.y == at.y
    })
}

fn slots_order(sites: &Sites, building_id: u32, slots: i32) -> SimCommand {
    SimCommand::SetWorkerSlots {
        player_id: sites.view.player_id,
        queued: None,
        building_id,
        slots,
    }
}

fn carrying_food(worker: &VisibleEntityView) -> bool {
    worker.hp > 0 && worker.carry_type == Some(ResourceType::Food) && worker.carry_amount > 0
}

fn has_local_depot(sites: &Sites, post: &VisibleEntityView) -> bool {
    let at = point(post);
    sites.view.own_entities.iter().any(|site| {
        site.hp > 0
            && site.is_complete
            && distance(&at, site) <= 5_000_i64.pow(2)
            && sites
                .view
                .resolved_defs
                .get(&site.def_id)
                .is_some_and(|def| {
                    super::super::tagged(def, "market") || super::super::tagged(def, "town_center")
                })
    })
}

fn point(actor: &VisibleEntityView) -> Vec2i {
    Vec2i {
        x: actor.x,
        y: actor.y,
    }
}

fn distance(from: &Vec2i, to: &VisibleEntityView) -> i64 {
    i64::from(from.x - to.x).pow(2) + i64::from(from.y - to.y).pow(2)
}
