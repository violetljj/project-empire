#[path = "harvest_selection.rs"]
mod selection;

use super::battlefield::{distance_sq, square};
use super::harvest_scores::{RESOURCE_ORDER, resource_index, resource_key};
use super::resource_priorities::{ceil_quotient, resource_parts};
use super::scout_memory::position;
use super::{
    GatherDemand, HarvestSafety, HarvestSource, KnownHarvestJobs, OrderBudget, SpatialBuckets,
    TacticalFrame, WildlifeRoutes, at_work_face, harvest_trip, lumber_crew, worker_quotas,
};
use crate::engine::VisibleEntityView as Worker;
use empire_contracts::generated::{
    EntityActionState as Action, ResourceType, SIM_TPS, SimCommand, Vec2i,
};
use selection::{Choice, Loads, Selection};
use std::collections::{BTreeMap, BTreeSet};

pub struct HarvestAssignmentInput<'a> {
    pub demand: &'a GatherDemand,
    pub sources: &'a [HarvestSource<'a>],
    pub new_depots: &'a BTreeSet<u32>,
    pub minimum_food_crew: usize,
    pub safety: &'a HarvestSafety,
    pub takeover: bool,
    pub campaign_screen: bool,
}

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct Job {
    kind: ResourceType,
    node: u32,
    started: u32,
    distance: i128,
    remaining: i32,
    checked: u32,
    returning: bool,
    delivered: Option<u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct BlockedJob {
    point: Vec2i,
    until: u32,
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct HarvestAssignments {
    jobs: BTreeMap<u32, Job>,
    blocked: BTreeMap<u32, BlockedJob>,
    unidentified: BTreeMap<u32, u32>,
}

impl KnownHarvestJobs for HarvestAssignments {
    fn job(&self, worker: u32) -> Option<ResourceType> {
        self.jobs.get(&worker).map(|j| j.kind)
    }

    fn node(&self, worker: u32) -> Option<u32> {
        self.jobs.get(&worker).map(|j| j.node)
    }
}

impl HarvestAssignments {
    pub fn remember(&mut self, worker: &Worker, source: &HarvestSource<'_>, tick: u32) {
        self.jobs.insert(
            worker.id,
            Job {
                kind: source.kind,
                node: source.node.id,
                started: tick,
                distance: distance_sq(worker, source.node),
                remaining: source.node.resource_remaining.unwrap_or(0),
                checked: tick,
                returning: false,
                delivered: None,
            },
        );
    }

    pub fn assign(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        input: HarvestAssignmentInput<'_>,
    ) {
        let tick = frame.view.tick;
        let rich =
            frame.rules.micro_depth > 0 && input.sources.iter().any(|source| source.rate_pct > 100);
        let mut workers: Vec<_> = frame
            .workers
            .iter()
            .copied()
            .filter(|u| u.action != Action::Building && budget.available(u.id))
            .collect();
        let live: BTreeSet<_> = frame.workers.iter().map(|w| w.id).collect();
        self.jobs.retain(|&id, _| {
            if !live.contains(&id) {
                self.blocked.remove(&id);
                return false;
            }
            true
        });
        self.unidentified.retain(|id, _| live.contains(id));
        let next_price = frame
            .workers
            .first()
            .and_then(|w| frame.definition(w)?.cost.as_ref().map(|r| r.food));
        let loggers = lumber_crew(
            frame.rules,
            frame.view.age,
            workers.len(),
            budget.funds(),
            next_price,
        );
        let quotas = resource_parts(&worker_quotas(
            workers.len(),
            input.demand,
            input.sources,
            loggers,
            workers.len().min(input.minimum_food_crew),
        ));
        let by_id: BTreeMap<_, _> = input
            .sources
            .iter()
            .map(|source| (source.node.id, source))
            .collect();
        let patches = SpatialBuckets::new(input.sources.iter().collect(), |s| (s.node.x, s.node.y));
        let mut counts = Loads::new(&patches, &by_id, frame.rules.micro_depth >= 2);
        let mut employed = [0i64; 4];
        self.observe_existing(frame, budget, &by_id, &mut counts, &mut employed);
        let max_face = input
            .sources
            .iter()
            .map(|s| s.face_radius)
            .max()
            .unwrap_or(0);
        let adopted = tick + (if input.takeover { 2 } else { 8 }) * SIM_TPS;
        for &worker in &frame.workers {
            if worker.action != Action::Gathering || self.jobs.contains_key(&worker.id) {
                self.unidentified.remove(&worker.id);
                continue;
            }
            let Some(def) = frame.definition(worker) else {
                continue;
            };
            let reach = max_face + def.footprint.radius_milli.unwrap_or(300);
            let faces: Vec<_> = patches
                .near(&position(worker), reach)
                .into_iter()
                .copied()
                .filter(|source| {
                    counts.load(source.node.id) < source.capacity
                        && frame
                            .definition(source.node)
                            .is_some_and(|node| at_work_face(worker, def, source, node))
                })
                .collect();
            let face = faces
                .iter()
                .copied()
                .min_by_key(|s| (distance_sq(worker, s.node), s.node.id))
                .filter(|face| faces.iter().all(|s| s.kind == face.kind));
            if let Some(face) = face {
                self.remember(worker, face, tick);
                self.unidentified.remove(&worker.id);
                counts.change(face.node.id, 1);
                if budget.available(worker.id) {
                    employed[resource_index(face.kind)] += 1;
                }
            } else {
                self.unidentified.entry(worker.id).or_insert(adopted);
            }
        }
        workers.sort_by_key(|u| (self.jobs.contains_key(&u.id), u.id));
        let slots = workers.len() as i64;
        let mut selection = Selection::new(input.sources, frame.rules.micro_depth >= 2 || rich);
        let wildlife = WildlifeRoutes::observe(frame);
        let resources = resource_parts(&frame.view.resources);
        let safe = |from: &Worker, to: &Worker| safe_gather_leg(frame, &wildlife, from, to);
        for worker in workers {
            if worker.action == Action::Returning
                || worker.action == Action::Gathering
                    && self
                        .unidentified
                        .get(&worker.id)
                        .is_some_and(|&until| tick < until)
            {
                continue;
            }
            let Some(def) = frame.definition(worker) else {
                continue;
            };
            let Some(gatherer) = &def.gatherer else {
                continue;
            };
            let job = self.jobs.get(&worker.id).copied();
            let mut current = job.filter(|_| worker.action == Action::Gathering);
            let old_source = current.and_then(|c| by_id.get(&c.node)).copied();
            let mut stalled = false;
            if let (Some(current), Some(old)) = (current.as_mut(), old_source)
                && tick - current.checked >= 160
            {
                let distance = distance_sq(worker, old.node);
                let remaining = old.node.resource_remaining.unwrap_or(0);
                let at_face = frame
                    .definition(old.node)
                    .is_some_and(|d| at_work_face(worker, def, old, d));
                stalled = current
                    .delivered
                    .is_none_or(|delivered| delivered < current.checked)
                    && distance + square(500) >= current.distance
                    && (!at_face || current.remaining == remaining);
                current.distance = distance;
                current.remaining = remaining;
                current.checked = tick;
                self.jobs.insert(worker.id, *current);
                if stalled {
                    self.blocked.insert(
                        worker.id,
                        BlockedJob {
                            point: position(old.node),
                            until: tick + 900,
                        },
                    );
                }
            }
            if let (Some(current), Some(old)) = (current, old_source)
                && !stalled
                && safe(worker, old.node)
            {
                let kind = resource_index(current.kind);
                let stock = resources[kind];
                let surplus = stock >= 300
                    && (0..4).any(|i| quotas[i] > employed[i] && resources[i] * 3 < stock);
                let key = resource_key(current.kind);
                let rate = gatherer
                    .gather_per_tick_milli
                    .get(key)
                    .copied()
                    .unwrap_or(20);
                let wait = if surplus {
                    i64::from(3 * SIM_TPS)
                } else if rate > 0 {
                    ceil_quotient(1000 * i64::from(gatherer.carry_capacity), i64::from(rate))
                        + i64::from(6 * SIM_TPS)
                } else {
                    i64::MAX
                };
                let unloaded = current.delivered == Some(tick);
                let new_depot = frame.rules.micro_depth >= 2
                    && !input.new_depots.is_empty()
                    && !input.new_depots.contains(&old.depot_id);
                let better_ore = rich
                    && unloaded
                    && matches!(current.kind, ResourceType::Gold | ResourceType::Stone);
                let better_wood = frame.rules.micro_depth > 0
                    && current.kind == ResourceType::Wood
                    && unloaded
                    && old.haul > 2200;
                if (new_depot || better_ore || better_wood) && employed[kind] <= quotas[kind] {
                    let mut best = None;
                    let mut price =
                        harvest_trip(worker, def, old, 0, 3).map_or(i64::MAX, |p| p * 94 / 100);
                    for &source in &selection.by_kind[kind] {
                        if !(new_depot && input.new_depots.contains(&source.depot_id)
                            || better_ore && source.rate_pct > old.rate_pct
                            || better_wood && source.haul + 1500 < old.haul)
                        {
                            continue;
                        }
                        let load = counts.load(source.node.id);
                        if load >= source.capacity
                            || i64::from(source.node.resource_remaining.unwrap_or(0))
                                < 3 * i64::from(gatherer.carry_capacity)
                            || !safe(worker, source.node)
                            || source.rate_pct > 100 && input.safety.exposed(source.node, worker, 0)
                        {
                            continue;
                        }
                        if let Some(trip) =
                            harvest_trip(worker, def, source, load, 3).filter(|&trip| trip < price)
                        {
                            best = Some(source);
                            price = trip;
                        }
                    }
                    if let Some(next) = best
                        && gather(frame, budget, worker.id, next.node.id)
                    {
                        counts.change(old.node.id, -1);
                        counts.change(next.node.id, 1);
                        self.remember(worker, next, tick);
                        continue;
                    }
                }
                if employed[kind] <= quotas[kind]
                    || !unloaded && i64::from(tick - current.started) < wait
                {
                    continue;
                }
            }

            let displaced = current.is_none() || old_source.is_none() || stalled;
            let interrupted = input.campaign_screen
                && old_source.is_none()
                && current.is_some_and(|job| {
                    frame
                        .resources
                        .reports()
                        .any(|e| e.id == job.node && e.resource_remaining.unwrap_or(0) > 0)
                });
            let mut needs = RESOURCE_ORDER.map(|kind| {
                let index = resource_index(kind);
                let current_kind = current.is_some_and(|job| job.kind == kind);
                let deficit = quotas[index] - employed[index] + i64::from(current_kind);
                let need = if interrupted && current_kind {
                    2 * slots + 1
                } else if deficit > 0 {
                    deficit
                        + if displaced && job.is_some_and(|job| job.kind == kind) {
                            slots
                        } else {
                            0
                        }
                } else {
                    0
                };
                (kind, need)
            });
            needs.sort_by_key(|&(_, need)| std::cmp::Reverse(need));
            let target = selection.best(
                Choice {
                    worker,
                    definition: def,
                    needs,
                    claimed: current.map(|job| job.node),
                    blocked: self
                        .blocked
                        .get(&worker.id)
                        .filter(|block| block.until > tick),
                    loads: &counts,
                    safety: input.safety,
                },
                safe,
            );
            let Some(target) = target else {
                if let Some(current) = current
                    && let Some(home) = frame.home
                    && old_source.is_none_or(|old| !safe(worker, old.node))
                    && budget.issue(
                        SimCommand::Move {
                            player_id: frame.view.player_id,
                            queued: None,
                            entity_ids: vec![worker.id],
                            target: position(home),
                            formation: None,
                            line_end: None,
                            facing_milli_deg: None,
                        },
                        None,
                    )
                {
                    self.jobs.remove(&worker.id);
                    employed[resource_index(current.kind)] -= 1;
                }
                continue;
            };
            if current.is_some_and(|job| job.node == target.node.id) && !stalled
                || !gather(frame, budget, worker.id, target.node.id)
            {
                continue;
            }
            if let Some(previous) = current {
                employed[resource_index(previous.kind)] -= 1;
                counts.change(previous.node, -1);
            }
            employed[resource_index(target.kind)] += 1;
            counts.change(target.node.id, 1);
            self.remember(worker, target, tick);
        }
    }

    fn observe_existing(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        by_id: &BTreeMap<u32, &HarvestSource<'_>>,
        counts: &mut Loads<'_, '_>,
        employed: &mut [i64; 4],
    ) {
        let tick = frame.view.tick;
        let mut pending = BTreeMap::new();
        for order in budget.commands() {
            if let SimCommand::Gather {
                entity_ids,
                resource_entity_id,
                ..
            } = order
                && let Some(&source) = by_id.get(resource_entity_id)
            {
                pending.extend(entity_ids.iter().map(|&id| (id, source)));
            }
        }
        for &worker in &frame.workers {
            if let Some(&order) = pending.get(&worker.id) {
                counts.change(order.node.id, 1);
                if self.node(worker.id) != Some(order.node.id) {
                    self.remember(worker, order, tick);
                }
                continue;
            }
            if worker.action == Action::Building {
                self.jobs.remove(&worker.id);
            }
            if let Some(job) = self.jobs.get_mut(&worker.id)
                && matches!(worker.action, Action::Gathering | Action::Returning)
            {
                if job.returning && worker.action == Action::Gathering {
                    job.delivered = Some(tick);
                }
                job.returning = worker.action == Action::Returning;
                if budget.available(worker.id) {
                    employed[resource_index(job.kind)] += 1;
                }
                counts.change(job.node, 1);
            }
        }
    }
}

fn gather(frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>, worker: u32, node: u32) -> bool {
    budget.issue(
        SimCommand::Gather {
            player_id: frame.view.player_id,
            queued: None,
            entity_ids: vec![worker],
            resource_entity_id: node,
        },
        None,
    )
}

fn safe_gather_leg(
    frame: &TacticalFrame<'_>,
    animals: &WildlifeRoutes,
    from: &Worker,
    to: &Worker,
) -> bool {
    let (from, to) = (position(from), position(to));
    frame.safe_leg(&from, &to) && animals.lane_open(&from, &to, 600)
}
