//! A secondary trade plan needs a real partner, not just two ordinary markets.
//! Never divert the army to guard an unbuilt road or a half-value occupation.
use super::{
    EntityActionState, Lane, PlayerView, Routes, SIM_TPS, SimCommand, TRADE_RANGE, Vec2i,
    VisibleEntityView, caravan_for, distance, domestic, live, market, origin, point, public_path,
    road, tagged,
};
use crate::economy::is_trade_post;
use empire_contracts::generated::RegionView;

pub(super) fn partner(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    if actor.owner_id == view.player_id || actor.owner_id == -1 {
        view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
            is_trade_post(def) || actor.owner_id == view.player_id && domestic(def)
        })
    } else {
        view.mutually_allied(actor.owner_id) && tagged(view, &actor.def_id, "market")
    }
}

fn tile(actor: &VisibleEntityView) -> Vec2i {
    Vec2i {
        x: actor.x.div_euclid(1000),
        y: actor.y.div_euclid(1000),
    }
}

pub(super) fn district<'a>(view: &'a PlayerView, actor: &VisibleEntityView) -> Option<&'a str> {
    let at = tile(actor);
    view.known_region_id_at(at.x, at.y)
}

fn partners(view: &PlayerView) -> impl Iterator<Item = &VisibleEntityView> {
    view.visible_objectives
        .iter()
        .chain(&view.allied_entities)
        .chain(&view.own_entities)
        .filter(move |e| live(e) && partner(view, e))
}

// One extra flag needs another detachment even if the shortcut looks cheap.
fn exposure(steps: u32, districts: &[String]) -> u32 {
    steps + 8 * districts.len().saturating_sub(2) as u32
}

// A frontier market can be occupied again between visits. An explored
// square is enough to shortlist it, not to order a distant crew to build.
pub(super) fn missing_tile(view: &PlayerView, x: i32, y: i32, w: i32, h: i32) -> Option<Vec2i> {
    (y..y + h)
        .flat_map(|j| (x..x + w).map(move |i| (i, j)))
        .find(|&(i, j)| !view.is_visible(i, j))
        .map(|(i, j)| Vec2i {
            x: i * 1000 + 500,
            y: j * 1000 + 500,
        })
}

pub(super) fn inspection(view: &PlayerView, order: &SimCommand) -> Option<Vec2i> {
    let SimCommand::Build {
        tile_x,
        tile_y,
        footprint_tiles_x,
        footprint_tiles_y,
        building_def_id,
        ..
    } = order
    else {
        return None;
    };
    let shape = &view.resolved_defs.get(building_def_id)?.footprint;
    missing_tile(
        view,
        *tile_x,
        *tile_y,
        footprint_tiles_x.or(shape.tiles_x).unwrap_or(1),
        footprint_tiles_y.or(shape.tiles_y).unwrap_or(1),
    )
}

fn funded(view: &PlayerView, order: &SimCommand) -> bool {
    let SimCommand::Build {
        building_def_id, ..
    } = order
    else {
        return false;
    };
    let depot = &view.resolved_defs[building_def_id];
    let Some(cost) = depot.cost.as_ref() else {
        return false;
    };
    let mut remaining = view.resources.clone();
    crate::economy::spend(&mut remaining, cost);
    view.own_entities.iter().any(|e| {
        live(e)
            && (tagged(view, &e.def_id, "trade")
                || e.production_queue
                    .iter()
                    .any(|item| tagged(view, &item.id, "trade")))
    }) || caravan_for(view, building_def_id, &remaining, false).is_some()
}

pub(super) fn linked(view: &PlayerView, home: u32, remote: &VisibleEntityView) -> bool {
    partner(view, remote)
        || super::commercial_networks(view)
            .iter()
            .any(|g| g.entity_ids.contains(&home) && g.entity_ids.contains(&remote.id))
}

impl Routes {
    // A trading polity can run its existing fleet even while the council
    // holds a flag race. It gets no free markets, escorts or map knowledge.
    pub(in super::super) fn seek_existing(&mut self, view: &PlayerView) {
        if self.lane.is_some()
            || view.tick < self.next_exchange
            || !view
                .own_entities
                .iter()
                .any(|e| live(e) && tagged(view, &e.def_id, "trade"))
        {
            return;
        }
        let home: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| live(e) && origin(view, e))
            .collect();
        if !home.is_empty() {
            self.next_exchange = view.tick.saturating_add(30 * SIM_TPS);
            self.existing_crossing(view, &home);
        }
    }

    pub(super) fn existing_crossing(&mut self, view: &PlayerView, home: &[&VisibleEntityView]) {
        self.watch.expire(view.tick);
        let regions = view.regions.as_deref().unwrap_or_default();
        let candidates: Vec<_> = partners(view)
            .chain(home.iter().copied().filter(|m| !partner(view, m)))
            .filter_map(|e| {
                let id = district(view, e)?;
                let region = regions
                    .iter()
                    .find(|r| r.id == id && road::guardable(view, r))?;
                Some((e, region))
            })
            .collect();
        if let Some((lane, path)) = self.surveyed(view, home, &candidates) {
            self.lane = Some(lane);
            self.passage = Some(path);
            self.survey_at = None;
            self.next_lane_review = view.tick.saturating_add(3 * 60 * SIM_TPS);
        } else {
            // Never carry a stale approval over a change of control.
            self.passage = None;
        }
    }

    fn surveyed(
        &self,
        view: &PlayerView,
        home: &[&VisibleEntityView],
        candidates: &[(&VisibleEntityView, &RegionView)],
    ) -> Option<(Lane, public_path::Passage)> {
        let regions = view.regions.as_deref().unwrap_or_default();
        let mut best = None;
        for &(remote, end) in candidates {
            for source in home {
                let Some(start) = district(view, source) else {
                    continue;
                };
                if start == end.id
                    || !linked(view, source.id, remote)
                    || self.watch.tracks_failed_route(source.id, remote.id)
                    || distance(&point(source), &point(remote)) < TRADE_RANGE.pow(2)
                    || !regions
                        .iter()
                        .any(|r| r.id == start && road::guardable(view, r))
                {
                    continue;
                }
                let lane = Lane {
                    regions: [start.to_owned(), end.id.clone()],
                    markets: [tile(source), tile(remote)],
                };
                if let Some(path) = public_path::survey(view, source, remote) {
                    let key = (exposure(path.steps, &path.districts), path.steps, path.pair);
                    if best.as_ref().is_none_or(|(old, _, _)| key < *old) {
                        best = Some((key, lane, path));
                    }
                }
            }
        }
        best.map(|(_, lane, path)| (lane, path))
    }

    // Losing a market or an intervening district invalidates the cached plan
    // immediately. A remembered neutral post is a valid partner until disproved.
    pub(super) fn current_passage(&self, view: &PlayerView) -> bool {
        let (Some(lane), Some(path)) = (&self.lane, &self.passage) else {
            return false;
        };
        let regions = view.regions.as_deref().unwrap_or_default();
        lane.active(view, regions)
            && path.districts.iter().all(|id| {
                regions
                    .iter()
                    .any(|r| &r.id == id && road::guardable(view, r))
            })
            && view.own_entities.iter().any(|e| {
                e.id == path.pair.0 && live(e) && tile(e) == lane.markets[0] && origin(view, e)
            })
            && partners(view).any(|e| e.id == path.pair.1 && tile(e) == lane.markets[1])
    }

    // During a counterattack, operate a completed passage without surveying,
    // building, hiring, or interrupting an unrelated cart already earning gold.
    pub(in super::super) fn can_resume(&self, view: &PlayerView) -> bool {
        self.current_passage(view)
            && view.own_entities.iter().any(|e| {
                live(e)
                    && tagged(view, &e.def_id, "trade")
                    && (e.action == EntityActionState::Idle || self.carts.contains_key(&e.id))
            })
    }

    fn running(&self, view: &PlayerView) -> bool {
        self.carts.keys().any(|id| {
            view.own_entities
                .binary_search_by_key(id, |e| e.id)
                .is_ok_and(|i| view.own_entities[i].action == EntityActionState::Trading)
        })
    }

    pub(in super::super) fn in_service(&self, view: &PlayerView) -> bool {
        self.running(view) && self.current_passage(view)
    }

    /// A completed crossing in the viewer's ledger also covers roads run
    /// by the economy deputy, including a domestic rather than public pair.
    pub(in super::super) fn working_stops<'a>(
        &'a self,
        view: &'a PlayerView,
    ) -> Option<Vec<&'a str>> {
        let regions = view.regions.as_deref()?;
        let mut stops = std::collections::BTreeSet::new();
        if self.running(view)
            && self.passage.as_ref().map_or_else(
                || {
                    self.lane
                        .as_ref()
                        .is_some_and(|lane| lane.active(view, regions))
                },
                |_| self.current_passage(view),
            )
        {
            stops.extend(self.guard_regions()?);
        }
        if view.own_entities.iter().any(|e| {
            live(e) && e.action == EntityActionState::Trading && tagged(view, &e.def_id, "trade")
        }) {
            stops.extend(
                regions
                    .iter()
                    .filter(|r| {
                        road::guardable(view, r)
                            && r.capture
                                .as_ref()
                                .is_some_and(|c| c.trade_guarded.is_some())
                    })
                    .map(|r| r.id.as_str()),
            );
        }
        (!stops.is_empty()).then(|| stops.into_iter().collect())
    }

    pub(super) fn public_lane(
        &mut self,
        view: &PlayerView,
        home: &[&VisibleEntityView],
        commands: &mut Vec<SimCommand>,
    ) -> bool {
        self.watch.expire(view.tick);
        if self.in_service(view) {
            // A completed or outbound run is better evidence than a fresh
            // path around today's crowd. Watch still checks its real progress.
            return true;
        }
        if view.tick < self.next_survey && (self.lane.is_none() || self.current_passage(view)) {
            return self.lane.is_some();
        }
        self.next_survey = view.tick.saturating_add(30 * SIM_TPS);
        self.survey_at = None;
        let regions = view.regions.as_deref().unwrap_or_default();
        let partners: Vec<_> = partners(view)
            .filter_map(|e| {
                let id = district(view, e)?;
                let end = regions
                    .iter()
                    .find(|r| r.id == id && road::guardable(view, r))?;
                Some((e, end))
            })
            .collect();
        let mut best = self.surveyed(view, home, &partners);
        let existing = best
            .as_ref()
            .map(|(_, path)| exposure(path.steps, &path.districts));
        if !partners.is_empty()
            && existing.is_none_or(|cost| cost > 30)
            && self.prepare_depot(view, &partners, existing, commands)
        {
            best = None;
        }
        let (lane, passage) = best.unzip();
        if self.passage.as_ref().map(|p| p.pair) != passage.as_ref().map(|p| p.pair) {
            self.watch.clear_assignments();
            self.carts.clear();
            self.staging = None;
        }
        self.lane = lane;
        self.passage = passage;
        self.lane.is_some()
    }

    fn prepare_depot(
        &mut self,
        view: &PlayerView,
        partners: &[(&VisibleEntityView, &RegionView)],
        existing: Option<u32>,
        commands: &mut Vec<SimCommand>,
    ) -> bool {
        let repairs = self.construction.upkeep(view);
        if !repairs.is_empty() {
            commands.extend(repairs);
            return true;
        }
        if view
            .own_entities
            .iter()
            .any(|e| !e.is_complete && e.hp > 0 && origin(view, e))
        {
            return true;
        }
        if !self.construction.can_expand_public(view)
            || self.staging.is_some()
            || commands.iter().any(|order| {
                matches!(
                    order,
                    SimCommand::Build { .. } | SimCommand::AdvanceAge { .. }
                )
            })
        {
            return false;
        }
        let mut best = None;
        for &(remote, end) in partners {
            if end.capture.as_ref().is_some_and(|c| c.contested) {
                continue;
            }
            for start in view.regions.iter().flatten() {
                if start.id == end.id
                    || !road::guardable(view, start)
                    || start.capture.as_ref().is_some_and(|c| c.contested)
                {
                    continue;
                }
                let Some(lane) = road::survey(view, start, end) else {
                    continue;
                };
                let Some(order) = market::outpost(view, &lane, remote, &self.construction) else {
                    continue;
                };
                if funded(view, &order)
                    && let Some((steps, districts)) = public_path::connection(view, &order, remote)
                {
                    let score = exposure(steps, &districts);
                    // Don't spend a second market to save only a few steps.
                    if existing.is_none_or(|old| score + 12 <= old)
                        && best.as_ref().is_none_or(|(old, _)| score < *old)
                    {
                        best = Some((score, order));
                    }
                }
            }
        }
        let Some((_, order)) = best else {
            return false;
        };
        if let Some(at) = inspection(view, &order) {
            self.survey_at = Some(at);
            return false;
        }
        self.construction.start_public(view, &order);
        commands.push(order);
        true
    }
}
