use empire_contracts::generated::{SIM_TPS, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, VisibleEntityView};

use super::super::objectives::land_near;
use super::{TRADE_RANGE, distance, point};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Stage {
    pub cart: u32,
    pub pair: (u32, u32),
    pub until: u32,
}

pub(super) fn closest_home<'a>(
    home: &[&'a VisibleEntityView],
    from: &Vec2i,
    remote: &VisibleEntityView,
    reachable: impl Fn(&VisibleEntityView, &VisibleEntityView) -> bool,
) -> Option<&'a VisibleEntityView> {
    home.iter()
        .copied()
        .filter(|source| {
            distance(&point(source), &point(remote)) >= TRADE_RANGE.pow(2)
                && reachable(source, remote)
        })
        .min_by_key(|source| (distance(&point(source), from), source.id))
}

pub(super) fn stage<Score: Ord + Copy>(
    view: &PlayerView,
    cart: &VisibleEntityView,
    home: &[&VisibleEntityView],
    remotes: &[&VisibleEntityView],
    quality: impl Fn(&VisibleEntityView, &VisibleEntityView) -> Option<Score>,
    eligible: impl Fn(u32, u32) -> bool,
    reachable: impl Fn(&VisibleEntityView, &VisibleEntityView) -> bool,
) -> Option<(Stage, SimCommand)> {
    let at = point(cart);
    let (_, source, remote) = home
        .iter()
        .copied()
        .filter(|market| distance(&point(market), &at) > 2_500_i64.pow(2))
        .flat_map(|source| remotes.iter().map(move |&remote| (source, remote)))
        .filter(|(source, remote)| eligible(source.id, remote.id))
        .filter_map(|(source, remote)| Some((quality(source, remote)?, source, remote)))
        .max_by_key(|(score, source, remote)| {
            (*score, std::cmp::Reverse((source.id, remote.id)))
        })?;
    // Trade selects the nearest eligible home market to the cart's current position.
    let target = land_near(view, &point(source), true);
    if closest_home(home, &target, remote, reachable)?.id != source.id {
        return None;
    }
    Some((
        Stage {
            cart: cart.id,
            pair: super::pair(source.id, remote.id),
            until: view.tick.saturating_add(40 * SIM_TPS),
        },
        SimCommand::Move {
            player_id: view.player_id,
            queued: None,
            entity_ids: vec![cart.id],
            target,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    ))
}
