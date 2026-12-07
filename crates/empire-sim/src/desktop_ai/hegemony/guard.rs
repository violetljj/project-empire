use std::collections::BTreeMap;

use empire_contracts::generated::{RegionValueKind, SIM_TPS, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::{
    objectives::{capture, distance, land_near, point, realm_holds},
    tagged,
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
                realm_holds(view, region)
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
        sites.sort_by_key(|region| (region.owner_player_id != Some(view.player_id), &region.id));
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
