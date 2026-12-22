mod charter;
mod dispatch;
mod market;
mod public;
mod public_path;
#[cfg(test)]
mod tests;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    AgeId, EntityActionState, EntityDef, ProductionQueueItemViewKind, ResourceBundle, SIM_TPS,
    SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{
    economy::{contains, is_trade_origin},
    engine::{PlayerView, VisibleEntityView},
};

use super::{
    Personality, Route,
    objectives::{distance, point},
    road::{self, Lane},
    soldier, tagged,
    trade_watch::Watch,
};

const TRADE_RANGE: i64 = 8_000;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Routes {
    carts: BTreeMap<u32, (u32, u32)>,
    lane: Option<Lane>,
    #[serde(skip_serializing_if = "Option::is_none")]
    passage: Option<public_path::Passage>,
    next_survey: u32,
    next_exchange: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    next_charter: Option<u32>,
    next_lane_review: u32,
    survey_at: Option<Vec2i>,
    failed_lookouts: Vec<(Vec2i, u32)>,
    watch: Watch,
    staging: Option<dispatch::Stage>,
    construction: market::Construction,
}

pub(super) fn protect_stock(view: &PlayerView, reserve: u8, commands: &mut Vec<SimCommand>) {
    if !commands
        .iter()
        .any(|order| matches!(order, SimCommand::Train { .. } | SimCommand::Build { .. }))
    {
        return;
    }
    let reserve = usize::from(reserve);
    let has_guard = view
        .own_entities
        .iter()
        .filter(|actor| soldier(view, actor))
        .take(reserve)
        .count()
        >= reserve;
    if !has_guard {
        return;
    }
    commands.retain(|order| match order {
        SimCommand::Train { unit_def_id, .. } => !tagged(view, unit_def_id, "military"),
        SimCommand::Build {
            building_def_id, ..
        } => !tagged(view, building_def_id, "military"),
        _ => true,
    });
}

impl Routes {
    pub fn has_lane(&self) -> bool {
        self.lane.is_some()
    }

    pub fn guard_regions(&self) -> Option<Vec<&str>> {
        let lane = self.lane.as_ref()?;
        let mut regions: BTreeSet<_> = lane.regions.iter().map(String::as_str).collect();
        if let Some(passage) = &self.passage {
            regions.extend(passage.districts.iter().map(String::as_str));
        }
        regions.extend(self.watch.visited_regions());
        Some(regions.into_iter().collect())
    }

    pub fn survey_at(&self) -> Option<&Vec2i> {
        self.survey_at.as_ref()
    }

    pub fn observe_crossings<'a>(&mut self, cart_region: impl Fn(u32) -> Option<&'a str>) {
        if let Some(lane) = &self.lane {
            self.watch.note_crossings(lane, &self.carts, cart_region);
        }
    }

    pub fn plan(
        &mut self,
        view: &PlayerView,
        personality: Personality,
        market_age_cost: Option<&ResourceBundle>,
        commands: &mut Vec<SimCommand>,
    ) {
        self.manage(view, personality, market_age_cost, commands, false);
    }

    pub(super) fn manage(
        &mut self,
        view: &PlayerView,
        personality: Personality,
        market_age_cost: Option<&ResourceBundle>,
        commands: &mut Vec<SimCommand>,
        dispatch_only: bool,
    ) {
        let ledger = view
            .hegemony_progress
            .as_ref()
            .map(|progress| &progress.economy);
        let holding = ledger.is_some_and(|progress| progress.held_ticks > 0);
        let first_guarded = ledger.is_some_and(|progress| progress.guarded_trade_routes >= 1);
        let supplemental = personality.route == Route::Diplomacy;
        let route_limit = if first_guarded && !supplemental {
            personality.caravans
        } else {
            1
        };
        let home: Vec<_> = view
            .own_entities
            .iter()
            .filter(|actor| live(actor) && origin(view, actor))
            .collect();
        let regions = view.regions.as_deref().unwrap_or_default();
        if self.watch.missing_carts(view, &mut self.carts) {
            self.next_survey = view.tick;
        }
        if self
            .lane
            .as_ref()
            .is_some_and(|lane| !lane.active(view, regions))
        {
            self.lane = None;
            self.passage = None;
            self.carts.clear();
            self.next_survey = view.tick;
            self.watch.clear_assignments();
            self.staging = None;
            self.failed_lookouts.clear();
        }
        if dispatch_only {
            if !supplemental || !self.can_resume(view) {
                return;
            }
        } else if supplemental && !self.public_lane(view, &home, commands) {
            return;
        }
        let Some(&first) = home.first() else {
            if let Some(order) = unlock_market(view, market_age_cost, commands) {
                commands.push(order);
            }
            return;
        };
        // A trading polity can have a domestic loop long before an eligible
        // road. Survey completed pairs too, instead of only projects near the
        // boundary chosen before the second market was built.
        if !supplemental
            && !first_guarded
            && !holding
            && self.carts.is_empty()
            && self.staging.is_none()
            && view.tick >= self.next_exchange
        {
            self.next_exchange = view.tick.saturating_add(30 * SIM_TPS);
            self.existing_crossing(view, &home);
        }
        if self.lane.is_none() && view.tick >= self.next_survey {
            self.failed_lookouts
                .retain(|(_, retry_at)| view.tick < *retry_at);
            if let Some(at) = self.survey_at.take()
                && !view.is_visible(at.x.div_euclid(1000), at.y.div_euclid(1000))
            {
                self.failed_lookouts
                    .push((at, view.tick.saturating_add(4 * 60 * SIM_TPS)));
            }
            self.lane = road::find(view, regions, None);
            self.next_survey = view.tick.saturating_add(600);
            self.next_lane_review = view.tick.saturating_add(3 * 60 * SIM_TPS);
            self.survey_at = if self.lane.is_none() {
                road::lookout(view, regions, &self.failed_lookouts)
            } else {
                None
            };
        }
        if !supplemental
            && view.tick >= self.next_lane_review
            && self.watch.needs_alternative_market()
            && view.hegemony_progress.as_ref().is_some_and(|progress| {
                progress.diplomacy.controlled_regions >= 3
                    && progress.economy.guarded_trade_routes == 0
            })
            && let Some(previous) = &self.lane
        {
            self.next_lane_review = view.tick.saturating_add(3 * 60 * SIM_TPS);
            if let Some(alternative) = road::find(view, regions, Some(&previous.regions)) {
                self.lane = Some(alternative);
                self.passage = None;
                self.carts.clear();
                self.watch.clear_assignments();
                self.staging = None;
            }
        }
        let Some(lane) = self.lane.as_ref() else {
            return;
        };
        self.survey_at = None;
        if self.carts.len() < usize::from(route_limit)
            && let Some(at) = lane.markets.iter().find(|tile| {
                !view.is_explored(tile.x, tile.y)
                    && !home.iter().any(|market| {
                        i64::from(market.x - tile.x * 1000 - 500).pow(2)
                            + i64::from(market.y - tile.y * 1000 - 500).pow(2)
                            <= 7_000_i64.pow(2)
                    })
            })
        {
            self.survey_at = Some(Vec2i {
                x: at.x * 1000 + 500,
                y: at.y * 1000 + 500,
            });
        }
        let networks = commercial_networks(view);
        let connected = |home: u32, remote: u32| {
            networks.iter().any(|group| {
                group.entity_ids.len() > 1
                    && group.entity_ids.contains(&home)
                    && group.entity_ids.contains(&remote)
            })
        };
        let reachable = |source: &VisibleEntityView, remote: &VisibleEntityView| {
            public::partner(view, remote) || connected(source.id, remote.id)
        };
        let quality = |source: &VisibleEntityView, remote: &VisibleEntityView| {
            if !reachable(source, remote) {
                return None;
            }
            let (from, to) = (point(source), point(remote));
            let length = distance(&from, &to);
            if length >= TRADE_RANGE.pow(2)
                && matches!(
                    (lane.side(view, &from), lane.side(view, &to)),
                    (Some(a), Some(b)) if a != b
                )
            {
                // The primary economy can also use a surveyed bend; changing
                // council priorities should not turn a working ford into a wall.
                let surveyed = self
                    .passage
                    .as_ref()
                    .filter(|p| p.pair == (source.id, remote.id));
                let cost = if let Some(p) = surveyed {
                    Some((0, p.steps, length))
                } else if supplemental {
                    None
                } else {
                    lane.route_cost(view, &from, &to)
                };
                cost.map(|cost| {
                    let local = lane.near_border(view, &from).is_some()
                        && lane.near_border(view, &to).is_some();
                    std::cmp::Reverse((!local, cost))
                })
            } else {
                None
            }
        };
        let remotes: Vec<_> = view
            .own_entities
            .iter()
            .chain(&view.allied_entities)
            .chain(&view.visible_objectives)
            .filter(|actor| {
                live(actor)
                    && (public::partner(view, actor)
                        || actor.owner_id == view.player_id
                            && !networks.is_empty()
                            && origin(view, actor)
                            && networks.iter().any(|group| {
                                group.entity_ids.len() > 1 && group.entity_ids.contains(&actor.id)
                            }))
            })
            .collect();
        let cart = |actor: &VisibleEntityView| live(actor) && tagged(view, &actor.def_id, "trade");
        self.carts.retain(|&id, entry| {
            let (a, b) = *entry;
            view.own_entities
                .binary_search_by_key(&id, |actor| actor.id)
                .ok()
                .is_some_and(|i| {
                    cart(&view.own_entities[i])
                        && view.own_entities[i].action == EntityActionState::Trading
                })
                && home.iter().any(|actor| actor.id == a)
                && remotes.iter().any(|actor| actor.id == b)
        });
        let stopped = self.watch.review(view, lane, &mut self.carts, commands);
        if supplemental && !stopped.is_empty() {
            // Let the fallback move land. On the next beat, resurvey for a
            // different depot instead of hiring a second cart for a bad road.
            self.next_survey = view.tick;
            return;
        }
        let available = |a, b| !self.watch.tracks_failed_route(a, b);
        let mut used: BTreeSet<_> = self.carts.values().map(|&(a, b)| pair(a, b)).collect();
        self.staging = self.staging.take().filter(|stage| {
            view.tick < stage.until
                && view
                    .own_entities
                    .binary_search_by_key(&stage.cart, |actor| actor.id)
                    .ok()
                    .is_some_and(|index| {
                        view.own_entities[index].action == EntityActionState::Moving
                    })
        });
        if let Some(stage) = &self.staging {
            used.insert(stage.pair);
        }
        for actor in view.own_entities.iter().filter(|actor| {
            cart(actor)
                && !actor.loaded_cart
                && actor.action != EntityActionState::Moving
                && (!dispatch_only || actor.action == EntityActionState::Idle)
                && !stopped.contains(&actor.id)
        }) {
            if used.len() >= usize::from(route_limit) {
                break;
            }
            // Keep working routes when another market becomes available. Watch releases
            // the assignment if the cart stalls or leaves the guarded corridor.
            if self.carts.contains_key(&actor.id) {
                continue;
            }
            let choice = remotes
                .iter()
                .filter_map(|market| {
                    let start = dispatch::closest_home(&home, &point(actor), market, reachable)?;
                    let key = pair(start.id, market.id);
                    let score = quality(start, market)?;
                    (!used.contains(&key) && available(start.id, market.id))
                        .then_some((start.id, market.id, score))
                })
                .max_by_key(|&(a, b, score)| (score, std::cmp::Reverse((a, b))));
            if let Some((source, remote, _)) = choice
                && let Ok(target_market_id) = i32::try_from(remote)
            {
                used.insert(pair(source, remote));
                self.carts.insert(actor.id, (source, remote));
                commands.push(SimCommand::Trade {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: vec![actor.id],
                    target_market_id,
                });
            } else if self.staging.is_none()
                && let Some((stage, order)) = dispatch::stage(
                    view,
                    actor,
                    &home,
                    &remotes,
                    quality,
                    |a, b| !used.contains(&pair(a, b)) && available(a, b),
                    reachable,
                )
            {
                used.insert(stage.pair);
                self.staging = Some(stage);
                commands.push(order);
            }
        }
        if dispatch_only || holding || !first_guarded && !used.is_empty() {
            // Keep spare carts working through the countdown without spending its stockpile.
            return;
        }
        let repairs = self.construction.upkeep(view);
        if !repairs.is_empty() {
            commands.extend(repairs);
            return;
        }
        let active_roads: Vec<_> = self
            .carts
            .values()
            .filter_map(|&(source, remote)| {
                let from = home.iter().find(|market| market.id == source)?;
                let to = remotes.iter().find(|market| market.id == remote)?;
                Some((point(from), point(to)))
            })
            .collect();
        let ready_pair = home.iter().any(|source| {
            remotes.iter().any(|remote| {
                available(source.id, remote.id)
                    && !used.contains(&pair(source.id, remote.id))
                    && quality(source, remote).is_some()
            })
        });
        if !supplemental
            && view.hegemony_progress.as_ref().is_none_or(|progress| {
                progress.economy.guarded_trade_routes < i32::from(personality.caravans)
            })
            && (first_guarded || !ready_pair)
            && !commands
                .iter()
                .any(|order| matches!(order, SimCommand::Build { .. }))
            && let Some(build) = market::expand(
                view,
                lane,
                first,
                route_limit,
                self.watch.needs_alternative_market(),
                &mut self.construction,
                &active_roads,
            )
        {
            if let Some(at) = public::inspection(view, &build) {
                self.survey_at = Some(at);
                return;
            }
            self.construction.started(view, &build);
            commands.push(build);
            return;
        }
        if used.len() >= usize::from(route_limit) {
            return;
        }
        // The local deputy can commission at a different origin. Both
        // budgets must honour the same outstanding purchases. Dispatching
        // a cart already in the field (above) remains free.
        let queued = crate::desktop_ai::economy::queued_caravans(view);
        if !first_guarded
            && (queued != 0
                || view
                    .own_entities
                    .iter()
                    .any(|actor| cart(actor) && !stopped.contains(&actor.id)))
        {
            return;
        }
        if commands.iter().any(|order| {
            matches!(
                order,
                SimCommand::AdvanceAge { .. } | SimCommand::Train { .. }
            )
        }) {
            return;
        }
        if queued + view.own_entities.iter().filter(|actor| cart(actor)).count()
            >= usize::from(personality.caravans) + 3
        {
            return;
        }
        let choice = home
            .iter()
            .filter_map(|market| {
                if !market.production_queue.is_empty() {
                    return None;
                }
                let caravan = caravan_for(view, &market.def_id, &view.resources, true)?;
                let score = remotes
                    .iter()
                    .filter(|remote| {
                        distance(&point(remote), &point(market)) >= TRADE_RANGE.pow(2)
                            && !used.contains(&pair(market.id, remote.id))
                            && available(market.id, remote.id)
                    })
                    .filter_map(|remote| quality(market, remote))
                    .max()?;
                Some((score, market.id, caravan))
            })
            .max_by_key(|&(score, id, _)| (score, std::cmp::Reverse(id)));
        if let Some((_, building_id, caravan)) = choice {
            commands.push(SimCommand::Train {
                player_id: view.player_id,
                queued: None,
                building_id,
                unit_def_id: caravan.id.clone(),
                count: 1,
            });
        }
    }
}

fn caravan_for<'a>(
    view: &'a PlayerView,
    market: &str,
    funds: &ResourceBundle,
    hiring: bool,
) -> Option<&'a EntityDef> {
    let producer = view.resolved_defs.get(market)?.production.as_ref()?;
    producer.trainable_ids.iter().find_map(|id| {
        let def = view.resolved_defs.get(id)?;
        (tagged(view, id, "trade")
            && def.age as u8 <= view.age as u8
            && view
                .desktop_city
                .as_ref()
                .is_none_or(|city| !city.blocked.contains(id))
            && (!hiring || view.population + def.population_cost <= view.population_cap)
            && def.cost.as_ref().is_some_and(|cost| contains(funds, cost)))
        .then_some(def)
    })
}

fn unlock_market(
    view: &PlayerView,
    cost: Option<&ResourceBundle>,
    commands: &[SimCommand],
) -> Option<SimCommand> {
    if view.age != AgeId::Dark
        || view
            .desktop_city
            .as_ref()?
            .rules
            .as_ref()
            .is_some_and(|rules| rules.age_progress.is_some())
        || !contains(&view.resources, cost?)
        || commands
            .iter()
            .any(|order| matches!(order, SimCommand::AdvanceAge { .. }))
    {
        return None;
    }
    let town = view
        .own_entities
        .iter()
        .find(|actor| live(actor) && tagged(view, &actor.def_id, "town_center"))?;
    if town
        .production_queue
        .iter()
        .any(|item| item.kind == ProductionQueueItemViewKind::Age)
    {
        return None;
    }
    Some(SimCommand::AdvanceAge {
        player_id: view.player_id,
        queued: None,
        building_id: town.id,
        target_age: AgeId::Feudal,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    })
}

fn live(actor: &VisibleEntityView) -> bool {
    actor.hp > 0 && actor.is_complete && actor.garrisoned_in_id.is_none()
}

fn origin(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    view.resolved_defs
        .get(&actor.def_id)
        .is_some_and(is_trade_origin)
}

fn commercial_networks(view: &PlayerView) -> &[empire_contracts::generated::DesktopHudNetwork] {
    view.desktop_city
        .as_ref()
        .filter(|city| {
            city.rules
                .as_ref()
                .and_then(|rules| rules.network.as_ref())
                .is_some_and(|rule| rule.trade_bonus_per_node_bps > 0)
        })
        .and_then(|city| city.mechanics.as_ref()?.networks.as_deref())
        .unwrap_or_default()
}

fn domestic(def: &EntityDef) -> bool {
    def.building_aura
        .as_ref()
        .is_some_and(|aura| aura.is_domestic_trade_hub == Some(true))
}

fn pair(a: u32, b: u32) -> (u32, u32) {
    (a.min(b), a.max(b))
}
