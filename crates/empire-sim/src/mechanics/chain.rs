mod validation;
pub(super) use validation::{validate, validate_references};
#[cfg(test)]
mod tests;

use crate::{
    engine::{Entity, World},
    math::StateHasher,
};
use empire_contracts::generated::{
    ChainMechanic, DesktopHudChain, DesktopHudFoundry, DesktopHudFoundryStatus,
    ProductionQueueItemView, ProductionQueueItemViewKind as Kind,
};
use std::collections::BTreeMap;

#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
struct Stock {
    arms: i32,
    produced: i32,
    delivered: i32,
    spent: i32,
    refitted: i32,
}
#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
struct Furnace {
    owner: i32,
    ore: i32,
    arms: i32,
    work: i64,
    burning: bool,
}
#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
pub(super) struct State {
    stock: BTreeMap<i32, Stock>,
    sites: BTreeMap<u32, Furnace>,
}

fn rule(w: &World, owner: i32) -> Option<&ChainMechanic> {
    super::rules(w, owner)?.mechanics.chain.as_ref()
}

impl World {
    /// A paid batch stays hot until it finishes. An idle foundry waits for both ore and firewood.
    pub fn foundry_appearance_cold(&self, entity: &Entity) -> bool {
        let Some(r) = rule(self, entity.owner_id) else {
            return false;
        };
        if entity.hp <= 0 || !entity.is_complete || entity.def_id != r.foundry_def_id {
            return false;
        }
        // The first production beat may not have registered a newly completed furnace yet.
        let site = self
            .mechanics
            .as_ref()
            .and_then(|m| m.chain.sites.get(&entity.id))
            .filter(|f| f.owner == entity.owner_id);
        !site.is_some_and(|f| f.burning)
            && (site.map_or(0, |f| f.ore) < r.ore_per_batch
                || self.players[&entity.owner_id].resources.wood < r.wood_per_batch)
    }
}

pub(crate) fn unit_cost(w: &World, owner: i32, id: &str) -> i32 {
    rule(w, owner)
        .and_then(|r| r.unit_costs.iter().find(|c| c.id == id))
        .map_or(0, |c| c.arms)
}
pub(crate) fn cost(w: &World, owner: i32, id: &str, tech: bool) -> i32 {
    if tech {
        return rule(w, owner)
            .and_then(|r| r.tech_costs.iter().find(|c| c.id == id))
            .map_or(0, |c| c.arms);
    }
    let single = unit_cost(w, owner, id);
    if single == 0 {
        return 0;
    }
    let count = w
        .regiments
        .as_ref()
        .and_then(|_| w.definition(owner, id)?.regiment.as_ref())
        .map_or(1, |r| r.size);
    single.saturating_mul(count)
}
pub(crate) fn balance(w: &World, owner: i32) -> i32 {
    w.mechanics
        .as_ref()
        .and_then(|m| m.chain.stock.get(&owner))
        .map_or(0, |a| a.arms)
}
#[cfg(test)]
pub(crate) fn seed_test_arms(w: &mut World, owner: i32, arms: i32) {
    w.mechanics
        .as_mut()
        .unwrap()
        .chain
        .stock
        .entry(owner)
        .or_default()
        .arms = arms;
}
pub(crate) fn pay(w: &mut World, owner: i32, arms: i32) {
    if arms > 0 {
        let account = w
            .mechanics
            .as_mut()
            .expect("chain")
            .chain
            .stock
            .get_mut(&owner)
            .expect("quoted arms");
        account.arms -= arms;
        account.spent = account.spent.saturating_add(arms);
    }
}
pub(crate) fn refund(w: &mut World, owner: i32, item: &ProductionQueueItemView) {
    if !matches!(item.kind, Kind::Tech | Kind::Unit) {
        return;
    }
    let arms = cost(w, owner, &item.id, item.kind == Kind::Tech);
    if arms > 0
        && let Some(a) = w
            .mechanics
            .as_mut()
            .and_then(|m| m.chain.stock.get_mut(&owner))
    {
        a.arms = a.arms.saturating_add(arms);
        a.spent = a.spent.saturating_sub(arms);
    }
}
pub(super) fn record_refit(w: &mut World, owner: i32) {
    let a = w
        .mechanics
        .as_mut()
        .expect("chain")
        .chain
        .stock
        .entry(owner)
        .or_default();
    a.refitted = a.refitted.saturating_add(1);
}

pub(super) fn ore(w: &mut World, foundry: u32, owner: i32, amount: i32) {
    let f = w
        .mechanics
        .as_mut()
        .expect("chain")
        .chain
        .sites
        .entry(foundry)
        .or_default();
    if f.owner != owner {
        *f = Furnace {
            owner,
            ..Default::default()
        };
    }
    f.ore = f.ore.saturating_add(amount);
}

pub(super) fn rect(w: &World, e: &Entity) -> (i32, i32, i32, i32) {
    let fp = &w.get_def_for_entity(e).footprint;
    let (x, y) = (
        e.tile_x.unwrap_or(e.x / 1000),
        e.tile_y.unwrap_or(e.y / 1000),
    );
    (
        x,
        y,
        x + e.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1) - 1,
        y + e.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1) - 1,
    )
}
/// Manhattan distance of the closest occupied tiles. Sharing a full edge is distance one.
pub(super) fn gap(a: (i32, i32, i32, i32), b: (i32, i32, i32, i32)) -> i32 {
    (a.0 - b.2).max(b.0 - a.2).max(0) + (a.1 - b.3).max(b.1 - a.3).max(0)
}

type Footprint = (i32, i32, i32, i32);
struct Workshop {
    id: u32,
    foundry: bool,
    armory: bool,
    at: Footprint,
}
fn workshops(w: &World, owner: i32, r: &ChainMechanic) -> Vec<Workshop> {
    w.entities
        .owned()
        .filter(|e| {
            e.owner_id == owner
                && e.hp > 0
                && e.is_complete
                && (e.def_id == r.foundry_def_id
                    || e.def_id == r.armory_def_id
                    || e.tile_x.is_some()
                        && w.get_def_for_entity(e)
                            .tags
                            .iter()
                            .any(|t| t == "forge_support"))
        })
        .map(|e| Workshop {
            id: e.id,
            foundry: e.def_id == r.foundry_def_id,
            armory: e.def_id == r.armory_def_id,
            at: rect(w, e),
        })
        .collect()
}
fn neighbors(site: &Workshop, workshops: &[Workshop]) -> (i64, bool) {
    let mut count = 0;
    let mut armory = false;
    for other in workshops {
        if site.id != other.id && gap(site.at, other.at) == 1 {
            count += 1;
            // A support workshop lends hammers, but cannot receive finished arms.
            armory |= other.armory;
        }
    }
    (count, armory)
}

pub(super) fn step(w: &mut World) {
    if !w.tick.is_multiple_of(5) {
        return;
    }
    let seats: Vec<_> = w
        .mechanics
        .as_ref()
        .expect("mechanics")
        .seats
        .iter()
        .filter(|(_, s)| s.mechanics.chain.is_some())
        .map(|(&id, s)| (id, s.clone()))
        .collect();
    if seats.is_empty() {
        return;
    }
    let mut state = std::mem::take(&mut w.mechanics.as_mut().expect("mechanics").chain);
    state.sites.retain(|id, f| {
        w.entities.get(*id).is_some_and(|e| {
            e.hp > 0
                && e.owner_id == f.owner
                && rule(w, f.owner).is_some_and(|r| r.foundry_def_id == e.def_id)
        })
    });
    for (o, s) in seats {
        let r = s.mechanics.chain.as_ref().expect("filtered chain");
        let workshops = workshops(w, o, r);
        for site in workshops.iter().filter(|s| s.foundry) {
            let f = state.sites.entry(site.id).or_default();
            f.owner = o;
            let (neighbors, armory) = neighbors(site, &workshops);
            // Finished arms wait inside this furnace until they can be handed across to an armory.
            if armory && f.arms > 0 {
                let a = state.stock.entry(o).or_default();
                a.arms = a.arms.saturating_add(f.arms);
                a.delivered = a.delivered.saturating_add(f.arms);
                f.arms = 0;
            }
            if !f.burning {
                // The furnace chars its own firewood; charcoal is not a second tradable stage.
                let stock = &mut w.players.get_mut(&o).expect("owner").resources;
                if f.ore < r.ore_per_batch || stock.wood < r.wood_per_batch {
                    continue;
                }
                f.ore -= r.ore_per_batch;
                stock.wood -= r.wood_per_batch;
                f.burning = true;
                f.work = 0;
                continue;
            }
            f.work += 5 * (10_000 + i64::from(r.adjacency_bonus_bps) * neighbors);
            if f.work >= i64::from(r.batch_ticks) * 10_000 {
                f.burning = false;
                f.work = 0;
                f.arms = f.arms.saturating_add(r.arms_per_batch);
                let a = state.stock.entry(o).or_default();
                a.produced = a.produced.saturating_add(r.arms_per_batch);
            }
        }
    }
    w.mechanics.as_mut().expect("mechanics").chain = state;
}

pub(super) fn hud(w: &World, owner: i32) -> Option<DesktopHudChain> {
    let r = rule(w, owner)?;
    let s = &w.mechanics.as_ref()?.chain;
    let empty = Stock::default();
    let a = s.stock.get(&owner).unwrap_or(&empty);
    let workshops = workshops(w, owner, r);
    let foundries = workshops
        .iter()
        .filter(|site| site.foundry)
        .map(|site| {
            let f = s.sites.get(&site.id).filter(|f| f.owner == owner);
            let ore = f.map_or(0, |f| f.ore);
            let status = if f.is_some_and(|f| f.burning) {
                DesktopHudFoundryStatus::Smelting
            } else if ore < r.ore_per_batch {
                DesktopHudFoundryStatus::WaitingOre
            } else if w.players[&owner].resources.wood < r.wood_per_batch {
                DesktopHudFoundryStatus::WaitingCharcoal
            } else {
                DesktopHudFoundryStatus::Ready
            };
            DesktopHudFoundry {
                entity_id: site.id,
                ore,
                status,
                connected_armory: neighbors(site, &workshops).1,
                arms: f.map_or(0, |f| f.arms),
                progress_ticks: f.map_or(0, |f| (f.work / 10_000) as i32),
            }
        })
        .collect();
    Some(DesktopHudChain {
        arms: a.arms,
        produced: a.produced,
        delivered: a.delivered,
        spent: a.spent,
        refitted: a.refitted,
        foundries,
    })
}

impl State {
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.sites.is_empty() && self.stock.is_empty() {
            return;
        }
        h.write_string("chain");
        h.write_int(self.stock.len() as i32);
        for (&o, a) in &self.stock {
            for n in [o, a.arms, a.produced, a.delivered, a.spent, a.refitted] {
                h.write_int(n);
            }
        }
        h.write_int(self.sites.len() as i32);
        for (&id, f) in &self.sites {
            for n in [
                id as i32,
                f.owner,
                f.ore,
                f.arms,
                f.work as i32,
                (f.work >> 32) as i32,
                i32::from(f.burning),
            ] {
                h.write_int(n);
            }
        }
    }
}
