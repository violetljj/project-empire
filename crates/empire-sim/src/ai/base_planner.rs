#[path = "site_districts.rs"]
mod districts;
#[path = "site_geography.rs"]
mod geography;
#[path = "site_search.rs"]
mod search;

use super::battlefield::{distance_to_point, square};
use super::construction_relief::{ConstructionRelief, available_builders};
use super::scout_memory::position;
use super::site_map::{SiteMap, SiteRect, SiteUse};
use super::{KnownHarvestJobs, LandmarkSite, OrderBudget, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use crate::math::milli_to_tile;
use empire_contracts::generated::{AgeId, EntityDef, EntityKind, SIM_TPS, SimCommand, Vec2i};
use search::{Search, SitePurpose, center, fresh_sight, lot_key};
use std::collections::{BTreeMap, BTreeSet};

pub struct BuildRequest<'a, 'view> {
    pub definition: &'a EntityDef,
    pub buildable: &'a [&'a EntityDef],
    pub anchor: Option<&'view Unit>,
    pub inner_city: bool,
    pub field_builders: Option<&'a [&'view Unit]>,
    pub jobs: Option<&'a dyn KnownHarvestJobs>,
    pub scouted_shore: Option<&'a Vec2i>,
}

#[derive(Default, serde::Deserialize, serde::Serialize)]
pub struct BasePlanner {
    attempted: BTreeMap<i64, u32>,
    submitted: BTreeMap<String, Submission>,
    proposed_landmark: Option<Proposal>,
    relief: ConstructionRelief,
    #[serde(skip)]
    cache: Option<SiteCache>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Submission {
    center: Vec2i,
    tick: u32,
    delay: u32,
    probe: usize,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Proposal {
    tile: Vec2i,
    lot: i64,
    tick: u32,
}

struct SiteCache {
    tick: Option<u32>,
    fresh: bool,
    commands: usize,
    sites: SiteMap,
}

impl BasePlanner {
    pub(super) fn capture_save(&self) -> Self {
        Self {
            attempted: self.attempted.clone(),
            submitted: self.submitted.clone(),
            proposed_landmark: self.proposed_landmark.clone(),
            relief: self.relief.clone(),
            cache: None,
        }
    }

    pub fn resume(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        if !frame.own.items().iter().any(|unit| {
            !unit.is_complete
                && frame
                    .definition(unit)
                    .is_some_and(|def| def.kind == EntityKind::Building)
        }) {
            self.relief = ConstructionRelief::default();
            return;
        }
        let sites = SiteCache::prepare(&mut self.cache, frame, budget, false);
        self.relief.resume(frame, budget, sites);
    }

    pub fn build<'view>(
        &mut self,
        frame: &TacticalFrame<'view>,
        budget: &mut OrderBudget<'_>,
        request: BuildRequest<'_, 'view>,
    ) -> bool {
        let def = request.definition;
        let Some(cost) = def.cost.as_ref().filter(|cost| {
            budget.can_issue_order()
                && budget.can_afford(cost)
                && !has_tag(def, "age_landmark")
                && request.buildable.iter().any(|legal| legal.id == def.id)
        }) else {
            return false;
        };
        let tick = frame.view.tick;
        let mut previous = self.submitted.get(&def.id);
        if let Some(last) = previous {
            let elapsed = tick - last.tick;
            if elapsed > 1200
                || frame
                    .own
                    .items()
                    .iter()
                    .any(|unit| unit.def_id == def.id && position(unit) == last.center)
            {
                self.submitted.remove(&def.id);
                previous = None;
            } else if elapsed < last.delay {
                return false;
            }
        }
        let workers = request.field_builders.map_or_else(
            || available_builders(frame, budget),
            |workers| {
                workers
                    .iter()
                    .copied()
                    .filter(|worker| budget.available(worker.id))
                    .collect()
            },
        );
        let probe = previous.map_or(0, |last| last.probe);
        let group_work = request.field_builders.is_none()
            && frame.rules.micro_depth >= 2
            && (def.production.is_some()
                || request.inner_city
                || def
                    .drop_off_resources
                    .as_ref()
                    .is_some_and(|goods| !goods.is_empty()));
        let purpose = if request.field_builders.is_some() {
            SitePurpose::Field
        } else if request.inner_city {
            SitePurpose::Civic
        } else {
            SitePurpose::Ordinary
        };
        let delay = previous.map_or(frame.rules.cadence as u32, |last| {
            (2 * last.delay).min(if geography::is_shore(def) { 80 } else { 600 })
        });
        self.attempted.retain(|_, until| *until > tick);
        let sites = SiteCache::prepare(&mut self.cache, frame, budget, fresh_sight(def, tick));
        let Some(lot) = search::select(
            frame,
            sites,
            &self.attempted,
            Search {
                def,
                workers: &workers,
                anchor: request.anchor,
                purpose,
                landmark_radius: 8000,
                group_work,
                probe,
                scouted_shore: request.scouted_shore,
                jobs: request.jobs,
            },
        ) else {
            return false;
        };
        let center = center(lot.rect);
        let mut helpers: Vec<_> = lot
            .crew
            .into_iter()
            .filter(|worker| {
                worker.id != lot.worker.id && distance_to_point(worker, &center) <= square(11_000)
            })
            .collect();
        helpers.sort_by_key(|worker| (distance_to_point(worker, &center), worker.id));
        let rich = group_work
            && budget.funds().food >= 2 * (cost.food + 200)
            && budget.funds().wood >= 2 * cost.wood;
        let crew_cap =
            (if rich { 8 } else { 5 }).min(2.max(workers.len() / if rich { 2 } else { 3 }));
        let worker_def = frame.definition(lot.worker);
        let cycle = (8 * SIM_TPS as i32)
            .max(worker_def.map_or(20 * SIM_TPS as i32, |worker| worker.train_ticks));
        let target_ticks = if rich { (cycle + 1) / 2 } else { cycle };
        let power_per_tick = |unit| {
            frame
                .definition(unit)
                .and_then(|worker| worker.gatherer.as_ref())
                .map_or(0, |gatherer| gatherer.build_power_per_tick)
        };
        let mut crew = vec![lot.worker.id];
        let mut power = power_per_tick(lot.worker);
        for worker in helpers {
            if crew.len() >= crew_cap || group_work && power * target_ticks >= def.build_ticks {
                break;
            }
            crew.push(worker.id);
            power += power_per_tick(worker);
        }
        if !budget.issue(build_order(frame, def, lot.rect, crew), Some(cost)) {
            return false;
        }
        self.attempted.insert(lot.key, tick + 1200);
        self.submitted.insert(
            def.id.clone(),
            Submission {
                center,
                tick,
                delay,
                probe: probe + 1,
            },
        );
        true
    }

    pub fn build_trap(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        def: &EntityDef,
        points: &[Vec2i],
    ) -> bool {
        let Some(cost) = def
            .cost
            .as_ref()
            .filter(|cost| budget.can_issue_order() && budget.can_afford(cost))
        else {
            return false;
        };
        let workers = available_builders(frame, budget);
        if workers.is_empty() {
            return false;
        }
        let w = def.footprint.tiles_x.unwrap_or(1);
        let h = def.footprint.tiles_y.unwrap_or(1);
        let tick = frame.view.tick;
        let usage = SiteUse {
            producer: false,
            farm: false,
            market: false,
        };
        for point in points {
            let x = milli_to_tile(point.x - (w - 1) * 500);
            let y = milli_to_tile(point.y - (h - 1) * 500);
            if x < 0 || y < 0 || x + w > frame.view.map_width || y + h > frame.view.map_height {
                continue;
            }
            let rect = SiteRect {
                x,
                y,
                width: w,
                height: h,
            };
            let key = lot_key(rect);
            if self.attempted.get(&key).is_some_and(|&until| until > tick) {
                continue;
            }
            let aim = center(rect);
            let builder = workers
                .iter()
                .filter(|worker| {
                    worker.hp * 2 >= worker.max_hp
                        && distance_to_point(worker, &aim) < square(8000)
                        && frame.safe_leg(&position(worker), &aim)
                })
                .min_by_key(|worker| distance_to_point(worker, &aim));
            if let Some(worker) = builder
                && SiteCache::prepare(&mut self.cache, frame, budget, false)
                    .footprint_penalty(rect, usage)
                    == Some(0)
                && budget.issue(build_order(frame, def, rect, vec![worker.id]), Some(cost))
            {
                self.attempted.insert(key, tick + 1200);
                return true;
            }
        }
        false
    }

    pub fn place_landmark(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        def: &EntityDef,
        disabled: &BTreeSet<&str>,
    ) -> Option<LandmarkSite> {
        if !budget.can_issue_order()
            || def.kind != EntityKind::Building
            || disabled.contains(def.id.as_str())
        {
            return None;
        }
        let workers: Vec<_> = available_builders(frame, budget)
            .into_iter()
            .filter(|worker| {
                frame
                    .definition(worker)
                    .is_some_and(|def| has_tag(def, "villager"))
            })
            .collect();
        let healthy: Vec<_> = workers
            .iter()
            .copied()
            .filter(|worker| worker.hp * 2 >= worker.max_hp)
            .collect();
        let workers = if healthy.len() >= 2 {
            &healthy
        } else {
            &workers
        };
        if workers.len() < 2 {
            return None;
        }
        let tick = frame.view.tick;
        self.attempted.retain(|_, until| *until > tick);
        let sites = SiteCache::prepare(&mut self.cache, frame, budget, fresh_sight(def, tick));
        let mut choose = |landmark_radius| {
            search::select(
                frame,
                sites,
                &self.attempted,
                Search {
                    def,
                    workers,
                    anchor: None,
                    purpose: SitePurpose::Landmark,
                    landmark_radius,
                    group_work: false,
                    probe: 0,
                    scouted_shore: None,
                    jobs: None,
                },
            )
        };
        let lot = choose(8000).or_else(|| {
            (frame.view.age != AgeId::Dark)
                .then(|| choose(11_000))
                .flatten()
        })?;
        let landmark_tile = Vec2i {
            x: lot.rect.x,
            y: lot.rect.y,
        };
        let center = center(SiteRect {
            width: def.footprint.tiles_x.unwrap_or(1),
            height: def.footprint.tiles_y.unwrap_or(1),
            ..lot.rect
        });
        let mut helpers: Vec<_> = lot
            .crew
            .into_iter()
            .filter(|worker| worker.id != lot.worker.id)
            .collect();
        helpers.sort_by_key(|worker| (distance_to_point(worker, &center), worker.id));
        let wanted = (frame.workers.len() / 3).clamp(2, 4);
        let builder_ids = std::iter::once(lot.worker.id)
            .chain(helpers.into_iter().take(wanted - 1).map(|w| w.id))
            .collect();
        self.proposed_landmark = Some(Proposal {
            tile: landmark_tile.clone(),
            lot: lot.key,
            tick,
        });
        Some(LandmarkSite {
            landmark_tile,
            builder_ids,
        })
    }

    pub fn finish_decision(&mut self, commands: &[SimCommand]) {
        if let Some(proposal) = self.proposed_landmark.take()
            && commands.iter().any(|command| matches!(command, SimCommand::AdvanceAge { landmark_tile: Some(tile), .. } if *tile == proposal.tile))
        {
            self.attempted.insert(proposal.lot, proposal.tick + 1200);
        }
    }
}

impl SiteCache {
    fn prepare<'a>(
        slot: &'a mut Option<Self>,
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        fresh: bool,
    ) -> &'a mut SiteMap {
        let (w, h) = (frame.view.map_width, frame.view.map_height);
        if slot
            .as_ref()
            .is_none_or(|cache| cache.sites.width != w || cache.sites.height != h)
        {
            *slot = Some(Self {
                tick: None,
                fresh,
                commands: 0,
                sites: SiteMap::new(w, h),
            });
        }
        let cache = slot.as_mut().expect("site map allocated for this view");
        if cache.tick != Some(frame.view.tick) || cache.fresh != fresh {
            cache.sites.observe(frame, fresh);
            cache.tick = Some(frame.view.tick);
            cache.fresh = fresh;
            cache.commands = 0;
        }
        cache.sites.mark_foundations(frame, budget, cache.commands);
        cache.commands = budget.commands().len();
        &mut cache.sites
    }
}

fn build_order(
    frame: &TacticalFrame<'_>,
    def: &EntityDef,
    lot: SiteRect,
    builder_ids: Vec<u32>,
) -> SimCommand {
    SimCommand::Build {
        player_id: frame.view.player_id,
        queued: None,
        builder_ids,
        building_def_id: def.id.clone(),
        tile_x: lot.x,
        tile_y: lot.y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}
