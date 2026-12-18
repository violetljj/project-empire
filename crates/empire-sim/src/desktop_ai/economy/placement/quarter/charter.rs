//! A market charter can extend tenure. Use one forward watch over an
//! inhabited road, then let the next workshops and houses settle around it.
//! A village with no safe, funded site does not spend anything on this plan.
use super::{EntityDef, Plot, Sites, VisibleEntityView, Walk, lot, scan, tagged, tile};
use crate::desktop_ai::economy::settlement::tagged_building;
use empire_contracts::generated::{AgeId, SIM_TPS, SimCommand};
use std::cmp::Reverse;

const SUBURB: i32 = 12;
const FRONTIER: i32 = 20;

fn funded(sites: &Sites, post: &EntityDef, market: &EntityDef) -> bool {
    let (Some(watch), Some(fair)) = (post.cost.as_ref(), market.cost.as_ref()) else {
        return false;
    };
    // Keep half a market in reserve. Never borrow the age-up budget
    // or assume that troops submitted on this beat have already been paid.
    let stock = &sites.view.resources;
    stock.wood >= watch.wood + fair.wood + fair.wood / 2
        && stock.stone >= watch.stone + fair.stone
        && sites.affords(post)
        && sites.affords(market)
}

impl Sites<'_> {
    pub(in crate::desktop_ai::economy) fn charter(
        &self,
        center: &VisibleEntityView,
        homes: i32,
    ) -> Option<SimCommand> {
        if homes < 3
            || self.view.regions.is_none()
            || !self.view.military_delegated
            || !self.view.visible_attackers.is_empty()
            || self.view.age == AgeId::Dark
            || self.view.tick % (5 * SIM_TPS) >= 3 * SIM_TPS
        {
            return None;
        }
        let grant = self.city.rules.as_ref()?.influence.as_ref()?;
        let market = tagged_building(self, "market")?;
        let post = tagged_building(self, "outpost")?;
        if ![market, post]
            .iter()
            .all(|d| grant.anchors.iter().any(|a| a.building_def_id == d.id))
        {
            return None;
        }
        let living = || self.view.own_entities.iter().filter(|e| e.hp > 0);
        let trading: Vec<_> = living().filter(|e| e.def_id == market.id).collect();
        if trading.is_empty() || trading.len() > 2 || trading.iter().any(|e| !e.is_complete) {
            return None;
        }
        let watch = living().find(|e| e.def_id == post.id && !lot(e, post).within(center, 11));
        let town = lot(center, self.view.resolved_defs.get(&center.def_id)?);
        if let Some(watch) = watch {
            if !watch.is_complete
                || !self.affords(market)
                || !self.secure(tile(watch).0, tile(watch).1)
                || trading.iter().any(|e| {
                    !lot(e, market).within(center, SUBURB) && lot(e, market).within(watch, 8)
                })
            {
                return None;
            }
            let streets = Walk::from(self, town, 28);
            let site = self.fairground(center, watch, market, &trading, &streets)?;
            return Some(self.order(market, site));
        }
        if !funded(self, post, market) {
            return None;
        }
        let streets = Walk::from(self, town, 24);
        let candidate = scan(self.view, post, tile(center), Some(center));
        let mut best = None;
        for y in -FRONTIER..=FRONTIER {
            for x in -FRONTIER..=FRONTIER {
                let p = candidate(x, y);
                if p.within(center, 11)
                    || !p.within(center, FRONTIER)
                    || streets.at((p.x, p.y)) > 19
                    || !self.fits(post, p)
                    || self.access_penalty(post, p) > 0
                    || self.courtyard(p) == 2
                    || !p.footprint().all(|(x, y)| self.secure(x, y))
                {
                    continue;
                }
                // Put a lookout off the lane, not in a choke or in an isolated field.
                let clear = (-2..=2)
                    .flat_map(|v| (-2..=2).map(move |u| (p.x + u, p.y + v)))
                    .filter(|&c| streets.at(c) != u8::MAX)
                    .count();
                if clear < 12 {
                    continue;
                }
                let rank = (
                    p.within(center, 15),
                    p.within(center, 13),
                    !trading.iter().any(|e| p.within(e, 8)),
                    trading.iter().any(|e| p.within(e, 4)),
                    Reverse(clear),
                    streets.door(p),
                );
                if best.is_none_or(|(k, _)| rank < k) {
                    best = Some((rank, p));
                }
            }
        }
        best.map(|(_, p)| self.order(post, p))
    }

    fn fairground(
        &self,
        center: &VisibleEntityView,
        watch: &VisibleEntityView,
        market: &EntityDef,
        existing: &[&VisibleEntityView],
        streets: &Walk,
    ) -> Option<Plot> {
        let candidate = scan(self.view, market, tile(watch), Some(watch));
        let mut best = None;
        for y in -10..=10 {
            for x in -10..=10 {
                let p = candidate(x, y);
                if p.within(center, SUBURB)
                    || !p.within(watch, 8)
                    || existing.iter().any(|e| p.within(e, 6))
                    || !self.fits(market, p)
                    || self.access_penalty(market, p) > 0
                    || !p.footprint().all(|(x, y)| self.secure(x, y))
                {
                    continue;
                }
                let walk = Self::frontage(p, streets, streets);
                if walk > 23 {
                    continue;
                }
                let rank = (
                    p.within(center, 16),
                    p.within(center, 14),
                    self.courtyard(p),
                    walk,
                );
                if best.is_none_or(|(k, _)| rank < k) {
                    best = Some((rank, p));
                }
            }
        }
        best.map(|(_, p)| p)
    }

    // Give an outer market a mixture of buyers and jobs, not six mills or
    // a dormitory with no local work. Costs and demand are decided as usual.
    pub(super) fn missing_neighbors(
        &self,
        center: &VisibleEntityView,
        hub: &VisibleEntityView,
        home: bool,
    ) -> bool {
        if lot(hub, &self.view.resolved_defs[&hub.def_id]).within(center, SUBURB) {
            return false;
        }
        self.view
            .own_entities
            .iter()
            .filter(|e| {
                if e.hp <= 0 {
                    return false;
                }
                self.view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                    (if home {
                        tagged(d, "house")
                    } else {
                        self.city.workplaces.contains_key(&d.id)
                    }) && lot(e, d).within(hub, 6)
                })
            })
            .take(3)
            .count()
            < 3
    }
}
