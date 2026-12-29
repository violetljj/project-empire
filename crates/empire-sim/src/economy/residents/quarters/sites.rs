use super::super::{alive, sheltering};
use super::{Boroughs, Kind, Point, Reason, Residents, Site, distance};
use crate::{
    economy::{gathering::has_tag, is_trade_origin},
    engine::{Entity, World},
    mechanics::{herd, packable},
};
use empire_contracts::generated::{
    EntityKind, ProductionQueueItemViewKind, ResidentState, SIM_TPS, WorkPriority, WorkplaceOutput,
};
use std::collections::{BTreeMap, BTreeSet};
const RANGE: i64 = 7_000;
const MATURITY: u8 = 30;
const MARKET_WINDOW: u32 = 90 * SIM_TPS;

#[derive(Default)]
struct Block {
    homes: Vec<(u32, Point)>,
    candidates: Vec<(u32, Point, Kind, u8)>,
}

impl Residents {
    fn candidate(&self, w: &World, site: &Entity) -> Option<(Kind, u8)> {
        let def = w.get_def_for_entity(site);
        if is_trade_origin(def) {
            let paid = self
                .quarters
                .get(&site.owner_id)
                .and_then(|q| q.returns.get(&site.id))
                .is_some_and(|&t| w.tick.saturating_sub(t) < MARKET_WINDOW);
            return Some((Kind::Trade, if paid { 2 } else { 0 }));
        }
        if let Some(job) = self.jobs.get(&site.id)
            && job.owner == site.owner_id
            && job.def_id == site.def_id
            && !herd::workplace_only(w, site.owner_id, &site.def_id)
        {
            let rank = match (job.output, job.priority) {
                (WorkplaceOutput::Stopped, _) => 0,
                (_, WorkPriority::High) => 1,
                (_, WorkPriority::Normal) => 4,
                (_, WorkPriority::Low) => 5,
            };
            return Some((Kind::Craft, rank));
        }
        if recruiting_site(def) {
            return Some((Kind::Muster, if recruiting(w, site) { 3 } else { 0 }));
        }
        None
    }

    pub(in crate::economy::residents) fn review_quarters(&mut self, w: &World) {
        let occupied: BTreeSet<_> = self
            .people
            .iter()
            .filter_map(|(&id, p)| {
                let home = p.home?;
                let resident = w.entities.get(id)?;
                (p.draft.is_none()
                    && p.state != ResidentState::Sheltered
                    && !sheltering(resident)
                    && alive(resident)
                    && self.homes.get(&home).is_some_and(|h| h.owner == p.owner))
                .then_some(home)
            })
            .collect();
        let mut blocks: BTreeMap<i32, Block> = BTreeMap::new();
        for e in w.entities.owned() {
            if !e.is_complete
                || !alive(e)
                || w.actor_profile(e).kind != EntityKind::Building
                || w.players.get(&e.owner_id).is_none_or(|p| p.defeated)
                || packable::packing(w, e.id)
            {
                continue;
            }
            let at = [e.x, e.y];
            if occupied.contains(&e.id) {
                blocks.entry(e.owner_id).or_default().homes.push((e.id, at));
            }
            if let Some((kind, rank)) = self.candidate(w, e) {
                blocks
                    .entry(e.owner_id)
                    .or_default()
                    .candidates
                    .push((e.id, at, kind, rank));
            }
        }
        for &owner in self.quarters.keys() {
            blocks.entry(owner).or_default();
        }
        for (owner, block) in blocks {
            self.quarters
                .entry(owner)
                .or_default()
                .review(w.tick, block);
        }
    }

    pub(in crate::economy) fn muster_pct(&self, w: &World, e: &Entity) -> i32 {
        if self
            .quarters
            .get(&e.owner_id)
            .is_some_and(|q| q.active(e.id, Kind::Muster))
            && recruiting(w, e)
        {
            25
        } else {
            0
        }
    }
}

pub(super) fn recruiting_site(def: &empire_contracts::generated::EntityDef) -> bool {
    has_tag(def, "military")
        && def
            .production
            .as_ref()
            .is_some_and(|p| !p.trainable_ids.is_empty())
}
fn recruiting(w: &World, e: &Entity) -> bool {
    e.production_queue.first().is_some_and(|head| {
        head.kind == ProductionQueueItemViewKind::Unit
            && head.progress_ticks < head.total_ticks
            && w.definition(e.owner_id, &head.id)
                .is_some_and(|unit| has_tag(unit, "military"))
    })
}

impl Boroughs {
    fn review(&mut self, tick: u32, block: Block) {
        self.rebuild(tick, &block.homes);
        let mut sites = BTreeMap::new();
        let mut edges = Vec::new();
        for (id, at, kind, rank) in block.candidates {
            let war = self.under_repair(at);
            let mut site = self
                .sites
                .remove(&id)
                .filter(|s| s.at == at && s.kind == kind)
                .unwrap_or(Site {
                    id,
                    at,
                    kind,
                    homes: Vec::new(),
                    ready: 0,
                    active: false,
                    reason: Reason::Idle,
                    since: None,
                });
            site.homes.clear();
            site.reason = if war {
                Reason::War
            } else if rank == 0 {
                Reason::Idle
            } else {
                Reason::Homes
            };
            if !war && rank > 0 {
                for &(home, pos) in &block.homes {
                    if home == id {
                        continue;
                    }
                    let d = distance(at, pos);
                    if d <= RANGE * RANGE {
                        edges.push((rank, d, id, home));
                    }
                }
            }
            sites.insert(id, site);
        }
        self.returns.retain(|id, last| {
            tick.saturating_sub(*last) < MARKET_WINDOW
                && sites.get(id).is_some_and(|s| s.kind == Kind::Trade)
        });
        // Every edge has a total order. An occupied house cannot support
        // two districts. A full site releases further homes to its rivals.
        edges.sort_unstable();
        let mut used = BTreeSet::new();
        for (_, _, id, home) in edges {
            let site = sites.get_mut(&id).expect("edge has a site");
            if site.homes.len() < 2 && used.insert(home) {
                site.homes.push(home);
            }
        }
        for site in sites.values_mut() {
            let backed = site.homes.len() == 2;
            if backed {
                site.ready = site.ready.saturating_add(1).min(MATURITY);
                site.reason = if site.ready == MATURITY {
                    Reason::Active
                } else {
                    Reason::Forming
                };
            } else {
                site.ready = site.ready.saturating_sub(1);
            }
            let active = backed && site.ready == MATURITY;
            if active && !site.active {
                self.note(tick, site.at, site.kind);
                site.since = Some(tick);
            } else if !active {
                site.since = None;
            }
            site.active = active;
        }
        self.sites = sites;
    }
}
