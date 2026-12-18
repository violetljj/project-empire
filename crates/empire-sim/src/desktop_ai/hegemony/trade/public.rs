//! A secondary trade plan needs a real partner, not just two ordinary markets.
//! Never divert the army to guard an unbuilt road or a half-value occupation.
use super::{
    EntityActionState, Lane, PlayerView, Routes, SIM_TPS, SimCommand, TRADE_RANGE, Vec2i,
    VisibleEntityView, distance, live, market, point, public_path, road, tagged,
};

pub(super) fn partner(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    if actor.owner_id < 0 {
        view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
            def.is_trade_waystation == Some(true) || tagged(view, &def.id, "neutral_market")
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

fn district<'a>(view: &'a PlayerView, actor: &VisibleEntityView) -> Option<&'a str> {
    let at = tile(actor);
    view.known_region_id_at(at.x, at.y)
}

impl Routes {
    // Losing a market or an intervening district invalidates the cached plan
    // immediately. A remembered neutral post is a valid partner until disproved.
    fn current_passage(&self, view: &PlayerView) -> bool {
        let (Some(lane), Some(path)) = (&self.lane, &self.passage) else {
            return false;
        };
        let regions = view.regions.as_deref().unwrap_or_default();
        path.districts.iter().all(|id| {
            regions
                .iter()
                .any(|r| &r.id == id && road::guardable(view, r))
        }) && view.own_entities.iter().any(|e| {
            e.id == path.pair.0
                && live(e)
                && tile(e) == lane.markets[0]
                && tagged(view, &e.def_id, "market")
        }) && view
            .visible_objectives
            .iter()
            .chain(&view.allied_entities)
            .any(|e| {
                e.id == path.pair.1 && live(e) && tile(e) == lane.markets[1] && partner(view, e)
            })
    }

    pub(in super::super) fn in_service(&self, view: &PlayerView) -> bool {
        self.carts.keys().any(|id| {
            view.own_entities
                .binary_search_by_key(id, |e| e.id)
                .is_ok_and(|i| view.own_entities[i].action == EntityActionState::Trading)
        }) && self.current_passage(view)
            && self
                .lane
                .as_ref()
                .is_some_and(|lane| lane.active(view, view.regions.as_deref().unwrap_or_default()))
    }

    pub(super) fn public_lane(
        &mut self,
        view: &PlayerView,
        home: &[&VisibleEntityView],
        commands: &mut Vec<SimCommand>,
    ) -> bool {
        if view.tick < self.next_survey && (self.lane.is_none() || self.current_passage(view)) {
            return self.lane.is_some();
        }
        self.next_survey = view.tick.saturating_add(30 * SIM_TPS);
        let regions = view.regions.as_deref().unwrap_or_default();
        let partners = view
            .visible_objectives
            .iter()
            .chain(&view.allied_entities)
            .filter(|e| live(e) && partner(view, e))
            .filter_map(|e| {
                let id = district(view, e)?;
                let end = regions
                    .iter()
                    .find(|r| r.id == id && road::guardable(view, r))?;
                Some((e, end))
            });
        let mut best = None;
        for (remote, end) in partners.clone() {
            for source in home {
                let Some(start) = district(view, source) else {
                    continue;
                };
                if start == end.id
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
                    // Prefer a usable alternative over a stalled route. Keep the
                    // old lane if all candidates failed so review can expire its ban.
                    let active = self.carts.values().any(|pair| *pair == path.pair);
                    let failed = self.watch.tracks_failed_route(source.id, remote.id);
                    let key = (failed, !active, path.steps, path.districts.len(), path.pair);
                    if best.as_ref().is_none_or(|(old, _, _)| key < *old) {
                        best = Some((key, lane, path));
                    }
                }
            }
        }
        let (lane, passage) = best.map(|(_, lane, path)| (lane, path)).unzip();
        if self.lane.as_ref().map(|l| &l.regions) != lane.as_ref().map(|l| &l.regions) {
            self.watch = Default::default();
        }
        if self.passage.as_ref().map(|p| p.pair) != passage.as_ref().map(|p| p.pair) {
            self.carts.clear();
            self.staging = None;
        }
        self.lane = lane;
        self.passage = passage;
        if self.lane.is_some() {
            return true;
        }
        if commands.iter().any(|order| {
            matches!(
                order,
                SimCommand::Build { .. } | SimCommand::AdvanceAge { .. }
            )
        }) {
            return false;
        }
        let repairs = self.construction.upkeep(view);
        if !repairs.is_empty() {
            commands.extend(repairs);
            return false;
        }
        if view
            .own_entities
            .iter()
            .any(|e| !e.is_complete && e.hp > 0 && tagged(view, &e.def_id, "market"))
        {
            return false;
        }
        for (remote, end) in partners {
            for start in regions {
                if start.id != end.id
                    && road::guardable(view, start)
                    && let Some(lane) = road::survey(view, start, end)
                    && let Some(order) = market::outpost(view, &lane, remote, &self.construction)
                    && public_path::can_connect(view, &order, remote)
                {
                    self.construction.started(view, &order);
                    commands.push(order);
                    return false;
                }
            }
        }
        false
    }
}
