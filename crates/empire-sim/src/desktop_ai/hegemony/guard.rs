use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    CombatStance, EntityActionState, RegimentState, RegionValueKind, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::{
    objectives::{capture, distance, land_near, point},
    road, soldier, tagged,
};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(transparent)]
pub(super) struct Posts(BTreeMap<String, GuardPost>);

#[derive(Clone, Debug, Deserialize, Serialize)]
struct GuardPost {
    at: Vec2i,
    surveyed_at: u32,
}

pub(super) struct Station {
    pub region: String,
    pub marker: Vec2i,
    pub approach: Vec2i,
}

/// Only reserve against new assignments. The deputy's retreat orders stay
/// in the command batch, even when a previous tactical claim was cached.
pub(super) fn withdrawals(view: &PlayerView, orders: &[SimCommand]) -> BTreeSet<u32> {
    let own = |&id: &u32| {
        view.own_entities
            .binary_search_by_key(&id, |e| e.id)
            .is_ok()
    };
    let mut reserved: BTreeSet<_> = view
        .regiments
        .iter()
        .filter(|g| matches!(g.state, RegimentState::Routing | RegimentState::Withdrawing))
        .flat_map(|g| g.members.iter().filter_map(|&id| u32::try_from(id).ok()))
        .filter(own)
        .collect();
    // The military deputy can begin a withdrawal on this very beat, before
    // the regiment view reflects its NoAttack + Move pair.
    for order in orders {
        if let SimCommand::SetStance {
            stance: CombatStance::NoAttack,
            entity_ids,
            ..
        } = order
        {
            reserved.extend(entity_ids.iter().copied().filter(own));
        }
    }
    reserved
}

impl Posts {
    pub(super) fn positions(
        &mut self,
        view: &PlayerView,
        route_regions: Option<&[&str]>,
        count: usize,
    ) -> Vec<Station> {
        let markets = route_regions.is_none().then(|| markets(view));
        let mut sites: Vec<_> = view
            .regions
            .iter()
            .flatten()
            .filter(|region| {
                road::guardable(view, region)
                    && route_regions.map_or_else(
                        || {
                            region
                                .values
                                .iter()
                                .any(|value| value.kind == RegionValueKind::TradeChokepoint)
                                || markets.iter().flatten().any(|market| {
                                    distance(market, &capture(region)) <= 16_000_i64.pow(2)
                                })
                        },
                        |route| route.contains(&region.id.as_str()),
                    )
            })
            .collect();
        // Bind units already sitting on pennants before a distant gap can
        // borrow them. A missing guard on the actual completed leg takes
        // precedence over a flag that was only on the surveyed path.
        sites.sort_by_key(|region| {
            let marker = capture(region);
            let staffed = view.own_entities.iter().any(|actor| {
                distance(&point(actor), &marker) <= 5_500_i64.pow(2)
                    && actor.action != EntityActionState::Moving
                    && soldier(view, actor)
                    && view.known_region_id_at(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
                        == Some(region.id.as_str())
            });
            let guarded = region.capture.as_ref().and_then(|c| c.trade_guarded);
            (
                !staffed,
                guarded != Some(false),
                region.owner_player_id != Some(view.player_id),
                &region.id,
            )
        });
        sites
            .into_iter()
            .take(count)
            .map(|region| {
                let observe = || GuardPost {
                    at: land_near(view, &capture(region), true),
                    surveyed_at: view.tick,
                };
                let post = self.0.entry(region.id.clone()).or_insert_with(&observe);
                if view.tick.saturating_sub(post.surveyed_at) >= 20 * SIM_TPS {
                    *post = observe();
                }
                Station {
                    region: region.id.clone(),
                    marker: capture(region),
                    approach: post.at.clone(),
                }
            })
            .collect()
    }
}

fn markets(view: &PlayerView) -> Vec<Vec2i> {
    view.own_entities
        .iter()
        .chain(&view.allied_entities)
        .chain(&view.visible_objectives)
        .filter(|actor| {
            actor.hp > 0
                && actor.is_complete
                && (tagged(view, &actor.def_id, "market")
                    || tagged(view, &actor.def_id, "neutral_market"))
        })
        .map(point)
        .collect()
}
