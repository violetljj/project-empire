use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{
    economy::{contains, is_trade_origin},
    engine::{PlayerView, VisibleEntityView},
};

use super::{
    Lane, TRADE_RANGE, distance, domestic, live, origin, point, road::blocks_road, tagged,
};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Construction {
    active: Option<Foundation>,
    blocked: Vec<Vec2i>,
    stalled_departures: Vec<(Vec2i, u32)>,
    next_alternative: u32,
    public_depot: Option<(Vec2i, u32)>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Foundation {
    at: Vec2i,
    def_id: String,
    work: i32,
    checked_at: u32,
    #[serde(default)]
    closest_crew: Option<i64>,
    tried: Vec<u32>,
}

impl Construction {
    pub(super) fn can_expand_public(&self, view: &PlayerView) -> bool {
        self.active.is_none()
            && self.public_depot.as_ref().is_none_or(|(at, retry)| {
                view.tick >= *retry
                    && !view
                        .own_entities
                        .iter()
                        .any(|e| e.hp > 0 && e.x == at.x && e.y == at.y && origin(view, e))
            })
    }

    pub(super) fn start_public(&mut self, view: &PlayerView, order: &SimCommand) {
        self.started(view, order);
        // One optional frontier depot, not a row of markets. The cooldown
        // outlives the foundation, e.g. when raiders burn a completed site.
        self.public_depot = self
            .active
            .as_ref()
            .map(|plan| (plan.at.clone(), view.tick.saturating_add(3 * 60 * SIM_TPS)));
    }

    pub(super) fn started(&mut self, view: &PlayerView, order: &SimCommand) {
        let SimCommand::Build {
            building_def_id,
            tile_x,
            tile_y,
            builder_ids,
            ..
        } = order
        else {
            return;
        };
        let def = &view.resolved_defs[building_def_id];
        let at = Vec2i {
            x: *tile_x * 1000 + 500 * def.footprint.tiles_x.unwrap_or(1),
            y: *tile_y * 1000 + 500 * def.footprint.tiles_y.unwrap_or(1),
        };
        let closest_crew = view
            .own_entities
            .iter()
            .filter(|actor| builder_ids.contains(&actor.id))
            .map(|actor| distance(&point(actor), &at))
            .min();
        self.active = Some(Foundation {
            at,
            def_id: building_def_id.clone(),
            work: 0,
            checked_at: view.tick,
            closest_crew,
            tried: builder_ids.clone(),
        });
    }

    pub(super) fn upkeep(&mut self, view: &PlayerView) -> Vec<SimCommand> {
        self.stalled_departures
            .retain(|(_, retry)| view.tick < *retry);
        let Some(plan) = &mut self.active else {
            return Vec::new();
        };
        let site = view.own_entities.iter().find(|actor| {
            actor.hp > 0
                && actor.def_id == plan.def_id
                && actor.x == plan.at.x
                && actor.y == plan.at.y
        });
        let Some(site) = site.filter(|site| !site.is_complete) else {
            self.active = None;
            return Vec::new();
        };
        if site.construction_work_done != plan.work {
            plan.checked_at = view.tick;
            plan.work = site.construction_work_done;
            return Vec::new();
        }
        if view.tick.saturating_sub(plan.checked_at) < 24 * SIM_TPS {
            return Vec::new();
        }
        let crew: Vec<_> = view
            .own_entities
            .iter()
            .filter(|actor| {
                actor.action == EntityActionState::Building
                    && actor.target_entity_id == Some(site.id)
            })
            .collect();
        // A walk to the border can take longer than a construction timeout.
        // Zero work while the crew is closing in is not a blocked departure.
        let closest = crew
            .iter()
            .map(|actor| distance(&point(actor), &plan.at))
            .min();
        if let Some(now) = closest
            && plan.closest_crew.is_none_or(|old| now < old)
        {
            plan.closest_crew = Some(now);
            plan.checked_at = view.tick;
            return Vec::new();
        }
        if plan.work == 0 && plan.tried.len() >= 3 {
            self.blocked.push(plan.at.clone());
            self.active = None;
            return vec![SimCommand::DeleteEntity {
                player_id: view.player_id,
                queued: None,
                entity_ids: vec![site.id],
            }];
        }
        // Nearby residents can share the same blocked exit. Give a resident on
        // another side of town a chance to reach the site.
        for actor in &crew {
            let at = point(actor);
            if !self
                .stalled_departures
                .iter()
                .any(|(other, _)| distance(&at, other) <= 4_000_i64.pow(2))
            {
                self.stalled_departures
                    .push((at, view.tick + 3 * 60 * SIM_TPS));
            }
        }
        let Some(worker) = builder(view, &plan.at, &plan.tried, &self.stalled_departures) else {
            return Vec::new();
        };
        let mut orders = Vec::with_capacity(2);
        if !crew.is_empty() {
            orders.push(SimCommand::Stop {
                player_id: view.player_id,
                queued: None,
                entity_ids: crew.iter().map(|actor| actor.id).collect(),
            });
        }
        orders.push(SimCommand::Gather {
            player_id: view.player_id,
            queued: None,
            entity_ids: vec![worker.id],
            resource_entity_id: site.id,
        });
        plan.checked_at = view.tick;
        plan.closest_crew = Some(distance(&point(worker), &plan.at));
        plan.tried.push(worker.id);
        orders
    }
}

pub(super) fn expand(
    view: &PlayerView,
    lane: &Lane,
    first: &VisibleEntityView,
    limit: u8,
    alternate: bool,
    construction: &mut Construction,
    active_roads: &[(Vec2i, Vec2i)],
) -> Option<SimCommand> {
    if construction.active.is_some() {
        return None;
    }
    let mut sites: [Vec<_>; 2] = Default::default();
    for market in view
        .own_entities
        .iter()
        .filter(|actor| actor.hp > 0 && origin(view, actor))
    {
        if let Some(side) = lane.near_border(view, &point(market)) {
            sites[side].push(market);
        }
    }
    if sites.iter().flatten().any(|site| !site.is_complete) {
        return None;
    }
    let hubs = |side: usize| {
        sites[side]
            .iter()
            .filter(|site| view.resolved_defs.get(&site.def_id).is_some_and(domestic))
            .count()
    };
    let first_region = view.known_region_id_at(first.x.div_euclid(1000), first.y.div_euclid(1000));
    let first_side = usize::from(first_region == Some(lane.regions[1].as_str()));
    let hub_side = if hubs(first_side) > 0 || hubs(1 - first_side) == 0 {
        first_side
    } else {
        1 - first_side
    };
    let source_side = 1 - hub_side;
    let mut count = [0; 2];
    count[hub_side] = hubs(hub_side);
    count[source_side] = sites[source_side].len();
    let mut maximum = [0; 2];
    maximum[hub_side] = usize::from(limit.min(if alternate { 3 } else { 2 }));
    maximum[source_side] = usize::from(limit.div_ceil(2));
    let priority = if count[hub_side] == 0 || count[source_side] != 0 && count[hub_side] < 2 {
        hub_side
    } else {
        source_side
    };
    // Spread the markets across both sides before adding more to either end.
    let regular = [priority, 1 - priority]
        .into_iter()
        .filter(|&side| count[side] < maximum[side])
        .find_map(|side| {
            place(
                view,
                lane,
                SiteSearch {
                    side,
                    domestic: side == hub_side,
                    near_border: true,
                },
                &sites[1 - side],
                construction,
                active_roads,
            )
        });
    // On dry maps the city wells may cover both local markets but not the
    // owned crossing. Extend the legal build area before retrying.
    if regular.is_none()
        && limit == 1
        && active_roads.is_empty()
        && let Some(anchor) = [priority, 1 - priority]
            .into_iter()
            .filter(|&side| count[side] < maximum[side])
            .find_map(|side| expand_influence(view, lane, side, construction))
    {
        return Some(anchor);
    }
    if regular.is_some() || !alternate || view.tick < construction.next_alternative {
        return regular;
    }
    construction.next_alternative = view.tick.saturating_add(30 * SIM_TPS);
    let markets = view
        .own_entities
        .iter()
        .filter(|market| live(market) && origin(view, market));
    if markets.clone().any(|market| {
        lane.side(view, &point(market)) == Some(source_side)
            && view.resolved_defs.get(&market.def_id).is_some_and(domestic)
    }) {
        return None;
    }
    // A hub on the other bank lets the existing markets send carts in the reverse
    // direction and opens new circuits when their exits keep jamming.
    let partners: Vec<_> = markets
        .filter(|market| lane.side(view, &point(market)) == Some(hub_side))
        .collect();
    place(
        view,
        lane,
        SiteSearch {
            side: source_side,
            domestic: true,
            near_border: false,
        },
        &partners,
        construction,
        active_roads,
    )
}

fn expand_influence(
    view: &PlayerView,
    lane: &Lane,
    side: usize,
    construction: &Construction,
) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    let influence = city.rules.as_ref()?.influence.as_ref()?;
    let anchor = influence.anchors.iter().find(|anchor| {
        influence
            .exempt_building_def_ids
            .contains(&anchor.building_def_id)
    })?;
    let def = view.resolved_defs.get(&anchor.building_def_id)?;
    if !city.available.contains(&def.id)
        || def.age as u8 > view.age as u8
        || !contains(&view.resources, def.cost.as_ref()?)
    {
        return None;
    }
    let nearby: Vec<_> = view
        .own_entities
        .iter()
        .filter(|actor| actor.hp > 0 && actor.def_id == def.id)
        .map(point)
        .collect();
    let at = &lane.markets[side];
    let center = Vec2i {
        x: at.x * 1000 + 500,
        y: at.y * 1000 + 500,
    };
    if nearby
        .iter()
        .any(|other| distance(other, &center) <= (i64::from(anchor.radius_tiles - 3) * 1000).pow(2))
    {
        return None;
    }
    let w = def.footprint.tiles_x.unwrap_or(1);
    let h = def.footprint.tiles_y.unwrap_or(1);
    let mut order = super::super::preparation::build_matching(view, def, at, 3..=8, |x, y| {
        let site = Vec2i {
            x: x * 1000 + 500 * (w % 2),
            y: y * 1000 + 500 * (h % 2),
        };
        (lane.near_border(view, &site) == Some(side)
            && !construction.blocked.contains(&site)
            && nearby.iter().all(|other| {
                distance(&site, other) >= (i64::from(anchor.radius_tiles) * 750).pow(2)
            }))
        .then_some(lane.market_clearance_cost(view, x, y))
    })?;
    assign_builder(view, def, &mut order, construction)?;
    Some(order)
}

pub(super) fn outpost(
    view: &PlayerView,
    lane: &Lane,
    partner: &VisibleEntityView,
    construction: &Construction,
) -> Option<SimCommand> {
    if construction.active.is_some() {
        return None;
    }
    place(
        view,
        lane,
        SiteSearch {
            side: 0,
            domestic: false,
            near_border: false,
        },
        &[partner],
        construction,
        &[],
    )
}

struct SiteSearch {
    side: usize,
    domestic: bool,
    near_border: bool,
}

fn place(
    view: &PlayerView,
    lane: &Lane,
    search: SiteSearch,
    partners: &[&VisibleEntityView],
    construction: &Construction,
    active_roads: &[(Vec2i, Vec2i)],
) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    let with_tag = |def: &&EntityDef| {
        def.kind == EntityKind::Building
            && city.available.contains(&def.id)
            && def.age as u8 <= view.age as u8
            && def
                .cost
                .as_ref()
                .is_some_and(|cost| contains(&view.resources, cost))
    };
    let def = view
        .resolved_defs
        .values()
        .filter(with_tag)
        .filter(|def| {
            if search.domestic {
                domestic(def)
            } else {
                is_trade_origin(def) && def.production.is_some()
            }
        })
        .min_by_key(|def| {
            def.cost
                .as_ref()
                .map_or(i32::MAX, |cost| cost.wood + cost.gold)
        })?;
    let w = def.footprint.tiles_x.unwrap_or(1);
    let h = def.footprint.tiles_y.unwrap_or(1);
    let neighboring_markets: Vec<_> = view
        .own_entities
        .iter()
        .filter(|site| site.hp > 0 && origin(view, site))
        .map(|site| {
            let existing = &view.resolved_defs[&site.def_id].footprint;
            let width = site.footprint_tiles_x.or(existing.tiles_x).unwrap_or(1);
            let height = site.footprint_tiles_y.or(existing.tiles_y).unwrap_or(1);
            (site.id, point(site), width, height)
        })
        .collect();
    let mut order = super::super::preparation::build_matching(
        view,
        def,
        &lane.markets[search.side],
        0..=if search.near_border { 9 } else { 13 },
        |x, y| {
            let at = Vec2i {
                x: x * 1000 + 500 * (w % 2),
                y: y * 1000 + 500 * (h % 2),
            };
            let side = if search.near_border {
                lane.near_border(view, &at)
            } else {
                lane.side(view, &at)
            };
            if side != Some(search.side)
                || construction.blocked.contains(&at)
                || neighboring_markets
                    .iter()
                    .any(|(_, market, width, height)| {
                        (market.x - at.x).abs() < (w + width) * 500 + 1000
                            && (market.y - at.y).abs() < (h + height) * 500 + 1000
                    })
                || active_roads
                    .iter()
                    .any(|(from, to)| blocks_road(from, to, &at, w, h))
            {
                return None;
            }
            let unconfirmed =
                super::public::missing_tile(view, x - w / 2, y - h / 2, w, h).is_some();
            let clearance = lane.market_clearance_cost(view, x, y) + 256 * u32::from(unconfirmed);
            if partners.is_empty() {
                return Some(clearance);
            }
            let corridor = partners
                .iter()
                .filter(|market| {
                    search.domestic
                        || market.owner_id != view.player_id
                        || view.resolved_defs.get(&market.def_id).is_some_and(domestic)
                })
                .filter_map(|market| {
                    let partner = point(market);
                    if distance(&at, &partner) < TRADE_RANGE.pow(2)
                        || neighboring_markets.iter().any(|(id, site, w, h)| {
                            *id != market.id && blocks_road(&at, &partner, site, *w, *h)
                        })
                    {
                        return None;
                    }
                    let cost = lane.route_cost(view, &at, &partner);
                    if !search.domestic && !search.near_border {
                        // The outpost shortlist gets a real surveyed path
                        // before ordering. Prefer a clear line, but don't
                        // reject a ford just off that line on sight.
                        cost.or(Some((24, 0, distance(&at, &partner))))
                    } else {
                        cost
                    }
                })
                .map(|(edges, unseen, _)| edges + 2 * unseen)
                .min()?;
            Some(clearance + corridor)
        },
    )?;
    assign_builder(view, def, &mut order, construction)?;
    Some(order)
}

fn assign_builder(
    view: &PlayerView,
    def: &EntityDef,
    order: &mut SimCommand,
    construction: &Construction,
) -> Option<()> {
    let SimCommand::Build {
        builder_ids,
        tile_x,
        tile_y,
        ..
    } = order
    else {
        return None;
    };
    let at = Vec2i {
        x: *tile_x * 1000 + 500 * def.footprint.tiles_x.unwrap_or(1),
        y: *tile_y * 1000 + 500 * def.footprint.tiles_y.unwrap_or(1),
    };
    builder_ids.push(builder(view, &at, &[], &construction.stalled_departures)?.id);
    Some(())
}

fn builder<'a>(
    view: &'a PlayerView,
    at: &Vec2i,
    tried: &[u32],
    stalled_departures: &[(Vec2i, u32)],
) -> Option<&'a VisibleEntityView> {
    view.own_entities
        .iter()
        .filter(|actor| {
            live(actor)
                && !actor.queued_waypoints
                && !matches!(
                    actor.action,
                    EntityActionState::Building | EntityActionState::Repairing
                )
                && !tried.contains(&actor.id)
                && tagged(view, &actor.def_id, "villager")
        })
        .min_by_key(|actor| {
            let origin = point(actor);
            let blocked = stalled_departures
                .iter()
                .any(|(area, _)| distance(&origin, area) <= 6_000_i64.pow(2));
            (blocked, distance(&origin, at), actor.id)
        })
}
