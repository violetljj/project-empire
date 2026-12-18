//! One resident can put the street back in service after a raid. This is a
//! normal Repair order, never a draft, post change or direct grant of health.
use std::{cmp::Reverse, collections::VecDeque};

use empire_contracts::generated::{
    EntityActionState as Action, EntityKind, ResourceType, SIM_TPS, SimCommand, WorkPriority,
    WorkplaceOutput,
};
use serde::{Deserialize, Serialize};

use super::{Sites, placement::tile, settlement::tagged_building, tagged};
use crate::engine::{PlayerView, VisibleEntityView as Actor};

#[cfg(test)]
mod tests;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Crew {
    active: Option<Job>,
    retry: u32,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Job {
    worker: u32,
    site: u32,
    hp: i32,
    since: u32,
}

fn own(view: &PlayerView, id: u32) -> Option<&Actor> {
    let i = view.own_entities.binary_search_by_key(&id, |e| e.id).ok()?;
    Some(&view.own_entities[i])
}

impl Crew {
    pub(super) fn order(&mut self, sites: &Sites) -> Option<SimCommand> {
        let v = sites.view;
        if let Some(mut job) = self.active.take()
            && let Some(worker) = own(v, job.worker)
            && worker.action == Action::Repairing
            && worker.target_entity_id == Some(job.site)
            && !worker.queued_waypoints
            && let Some(site) = own(v, job.site)
        {
            // A new wall or a blocked approach must not tie up the post forever.
            // Never stop a different assignment or a player's queued follow-up.
            if site.hp > job.hp {
                job.hp = site.hp;
                job.since = v.tick;
            }
            if v.tick.saturating_sub(job.since) >= 16 * SIM_TPS {
                self.retry = v.tick + 30 * SIM_TPS;
                return Some(SimCommand::Stop {
                    player_id: v.player_id,
                    queued: None,
                    entity_ids: vec![job.worker],
                });
            }
            self.active = Some(job);
            return None;
        }
        if v.tick < self.retry
            || (sites.city.idle_workers.is_empty() && sites.city.relief_posts.is_empty())
            || v.own_entities
                .iter()
                .any(|e| e.town_bell_active || e.action == Action::Repairing)
        {
            return None;
        }
        let mut damaged: Vec<_> = v
            .own_entities
            .iter()
            .filter_map(|site| {
                let damage = site.max_hp - site.hp;
                if site.hp <= 0
                    || damage * 10 < site.max_hp
                    || !site.is_complete
                    || site.garrisoned_in_id.is_some()
                    || site.action == Action::Packing
                {
                    return None;
                }
                let def = v.resolved_defs.get(&site.def_id)?;
                if def.kind != EntityKind::Building {
                    return None;
                }
                let residents = sites
                    .city
                    .places
                    .get(&site.id)
                    .and_then(|p| p.residents)
                    .unwrap_or(0);
                if residents == 0 && !tagged(def, "market") {
                    return None;
                }
                // Reserve the full bill (25 missing HP per wood, 100 per stone)
                // and keep a new household's worth of timber for displaced people.
                let cost = def.cost.as_ref()?;
                if cost.wood > 0 {
                    let reserve = tagged_building(sites, "house")
                        .and_then(|d| d.cost.as_ref())
                        .map_or(0, |c| c.wood);
                    if v.resources.wood < reserve + (damage + 24) / 25 {
                        return None;
                    }
                }
                if cost.stone > 0 && v.resources.stone < (damage + 99) / 100 {
                    return None;
                }
                let paid = residents == 0
                    && sites.city.places.values().any(|p| {
                        p.market_receipt
                            .as_ref()
                            .is_some_and(|r| r.building_id == site.id)
                    });
                let urgent = 5 * site.hp < 3 * site.max_hp;
                let useful = residents > 0
                    || paid
                    || sites.city.trading_homes.contains(&site.id)
                    || !site.production_queue.is_empty();
                let rank = (urgent, useful, paid, residents, damage * 1000 / site.max_hp);
                Some((Reverse(rank), site, urgent || useful))
            })
            .collect();
        if damaged.is_empty() {
            return None;
        }
        damaged.sort_unstable_by_key(|(rank, site, _)| (*rank, site.id));
        let risks = threats(v);
        for (_, site, lend) in damaged {
            if let Some(worker) = nearby(sites, site, lend, &risks) {
                self.active = Some(Job {
                    worker,
                    site: site.id,
                    hp: site.hp,
                    since: v.tick,
                });
                self.retry = v.tick + 8 * SIM_TPS;
                return Some(SimCommand::Repair {
                    player_id: v.player_id,
                    queued: None,
                    entity_ids: vec![worker],
                    target_entity_id: site.id,
                });
            }
        }
        None
    }
}

fn available(v: &PlayerView, e: &Actor) -> bool {
    e.action == Action::Idle
        && e.hp > 0
        && e.is_complete
        && !e.queued_waypoints
        && e.carry_amount == 0
        && e.target_entity_id.is_none()
        && e.guard_target_id.is_none()
        && e.gather_target_id.is_none()
        && e.garrisoned_in_id.is_none()
        && !v.own_passengers.contains(&e.id)
        && v.resolved_defs.get(&e.def_id).is_some_and(|d| {
            d.locomotion
                .as_ref()
                .is_some_and(|m| m.speed_milli_per_tick > 0)
                && d.gatherer.as_ref().is_some_and(|g| {
                    v.build_power_milli
                        .get(&d.id)
                        .copied()
                        .unwrap_or(g.build_power_per_tick * 1000)
                        * 3
                        >= 2_000
                })
        })
}

fn can_lend(sites: &Sites, post: u32) -> bool {
    let Some(job) = sites.city.places.get(&post) else {
        return false;
    };
    let Some(building) = own(sites.view, post) else {
        return false;
    };
    let stock = &sites.view.resources;
    job.output == Some(WorkplaceOutput::Normal)
        && job
            .workers
            .as_ref()
            .is_some_and(|w| w.assigned >= 2 && w.priority != WorkPriority::High)
        && match sites.city.workplaces.get(&building.def_id) {
            Some(ResourceType::Wood) => stock.wood >= 150,
            Some(ResourceType::Gold) => stock.gold >= 100,
            Some(ResourceType::Stone) => stock.stone >= 100,
            _ => false,
        }
}

fn threats(v: &PlayerView) -> Vec<(i32, i32, i64)> {
    v.visible_enemies
        .iter()
        .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none())
        .filter_map(|e| {
            let weapons = &v.resolved_defs.get(&e.def_id)?.combat.as_ref()?.weapons;
            let range = weapons
                .iter()
                .map(|w| w.max_range_milli + w.splash_radius_milli)
                .max()?;
            Some((e.x, e.y, i64::from((range + 2000).max(8000)).pow(2)))
        })
        .collect()
}

/// A short, fully observed walk to a real shop wall, not a straight-line
/// guess through houses, water or the empty middle of an arcade.
fn nearby(sites: &Sites, site: &Actor, lend: bool, risks: &[(i32, i32, i64)]) -> Option<u32> {
    let v = sites.view;
    let safe = |x, y| {
        !risks
            .iter()
            .any(|&(a, b, r)| i64::from(x - a).pow(2) + i64::from(y - b).pow(2) <= r)
    };
    if !safe(site.x, site.y) {
        return None;
    }
    let f = &v.resolved_defs.get(&site.def_id)?.footprint;
    let w = site.footprint_tiles_x.or(f.tiles_x)?;
    let h = site.footprint_tiles_y.or(f.tiles_y)?;
    let x = (site.x - 500 * w).div_euclid(1000);
    let y = (site.y - 500 * h).div_euclid(1000);
    // Include the ring of doors, then at most WALK further steps. Keep this
    // local to the building rather than clearing a full map for each estimate.
    const WALK: i32 = 9;
    const MARGIN: i32 = WALK + 1;
    let stride = w + 2 * MARGIN;
    let mut queue = VecDeque::new();
    let mut seen = vec![false; (stride * (h + 2 * MARGIN)) as usize];
    let mut offer = |tx: i32, ty: i32, steps, queue: &mut VecDeque<_>| {
        let i = ((ty - y + MARGIN) * stride + tx - x + MARGIN) as usize;
        if !std::mem::replace(&mut seen[i], true)
            && sites.open_street(tx, ty)
            && !v.is_bridge_tile(tx, ty)
            && safe(tx * 1000 + 500, ty * 1000 + 500)
        {
            queue.push_back((tx, ty, steps));
        }
    };
    let mut doors = |(left, top, width, height)| {
        for dx in left..left + width {
            offer(dx, top - 1, 0, &mut queue);
            offer(dx, top + height, 0, &mut queue);
        }
        for dy in top..top + height {
            offer(left - 1, dy, 0, &mut queue);
            offer(left + width, dy, 0, &mut queue);
        }
    };
    if crate::engine::plots::open(f, (w, h)) {
        for wing in crate::engine::plots::wings((x, y), (w, h)) {
            doors(wing);
        }
    } else {
        doors((x, y, w, h));
    }
    let mut crew = Vec::new();
    let mut consider = |id, borrowed| {
        if let Some(e) = own(v, id)
            && available(v, e)
            && safe(e.x, e.y)
        {
            crew.push((tile(e), borrowed, id));
        }
    };
    for &id in &sites.city.idle_workers {
        consider(id, false);
    }
    if lend {
        for &(id, post) in &sites.city.relief_posts {
            if can_lend(sites, post) {
                consider(id, true);
            }
        }
    }
    if crew.is_empty() {
        return None;
    }
    let mut best = None;
    while let Some((x, y, steps)) = queue.pop_front() {
        if matches!(best, Some((false, distance, _)) if steps > distance) {
            break;
        }
        for &(at, borrowed, id) in &crew {
            if at == (x, y) && (!borrowed || steps <= 8) {
                best =
                    Some(best.map_or((borrowed, steps, id), |old| (borrowed, steps, id).min(old)));
            }
        }
        if steps < WALK {
            for (tx, ty) in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)] {
                offer(tx, ty, steps + 1, &mut queue);
            }
        }
    }
    best.map(|(_, _, id)| id)
}
