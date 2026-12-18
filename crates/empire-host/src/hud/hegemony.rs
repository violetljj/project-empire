//! The hegemony ledger for the HUD: the map's public targets and every running clock, each named by
//! civilization and placed relative to this seat. Clocks are public rules (TASK-256); the seat's own
//! standing travels separately in `hegemonyProgress`.

use std::collections::BTreeSet;

use empire_contracts::generated::{CivilizationDef, EntityKind};
use empire_sim::{engine::PlayerView, rules::HegemonyTargets};
use serde::Serialize;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub(super) struct Ledger {
    targets: Targets,
    clocks: Vec<Clock>,
    #[serde(rename = "canTrade", skip_serializing_if = "Option::is_none")]
    can_trade: Option<bool>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Targets {
    #[serde(skip_serializing_if = "Option::is_none")]
    routes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    wealth: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    economy_hold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    region_permille: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    diplomacy_hold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    lead_decay: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    council_tick: Option<u32>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Clock {
    player_id: i32,
    civ: String,
    relation: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    economy: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    diplomacy: Option<i32>,
}

/// Roster access, not today's production queue, age, population or treasury.
/// A scenario can grant traders even where the player cannot train another.
fn can_trade(view: &PlayerView, civs: &[CivilizationDef], blocked: &BTreeSet<String>) -> bool {
    let civ = civs.iter().find(|c| c.id == view.civ_id);
    let enabled = |id: &String| {
        !blocked.contains(id) && civ.is_none_or(|c| !c.disabled_entity_ids.contains(id))
    };
    view.resolved_defs.values().any(|unit| {
        if unit.kind != EntityKind::Unit || !unit.tags.iter().any(|tag| tag == "trade") {
            return false;
        }
        if enabled(&unit.id)
            && view.resolved_defs.values().any(|site| {
                site.kind == EntityKind::Building
                    && site
                        .production
                        .as_ref()
                        .is_some_and(|p| p.trainable_ids.contains(&unit.id))
                    && enabled(&site.id)
                    && !civs.iter().any(|other| {
                        other.id != view.civ_id
                            && (other.unique_building_id.as_ref() == Some(&site.id)
                                || other
                                    .extra_unique_building_ids
                                    .as_ref()
                                    .is_some_and(|ids| ids.contains(&site.id)))
                    })
            })
        {
            return true;
        }
        view.own_entities
            .iter()
            .any(|e| e.hp > 0 && e.def_id == unit.id)
    })
}

/// `None` on maps that play without hegemony.
pub(super) fn ledger(
    targets: Option<HegemonyTargets>,
    view: &PlayerView,
    civs: &[CivilizationDef],
    blocked: &BTreeSet<String>,
) -> Option<Ledger> {
    let t = targets?;
    let civ_name = |player_id: i32| {
        let civ_id = if player_id == view.player_id {
            Some(view.civ_id.as_str())
        } else {
            view.other_players
                .iter()
                .find(|seat| seat.player_id == player_id)
                .map(|seat| seat.civ_id.as_str())
        };
        civ_id.map_or_else(
            || format!("玩家 {}", player_id + 1),
            |id| {
                civs.iter()
                    .find(|civ| civ.id == id)
                    .map_or_else(|| id.to_owned(), |civ| civ.display_name.clone())
            },
        )
    };
    let clocks = view
        .hegemony_countdowns
        .iter()
        .map(|clock| Clock {
            player_id: clock.player_id,
            civ: civ_name(clock.player_id),
            relation: if clock.player_id == view.player_id {
                "own"
            } else if view.allied_player_ids.contains(&clock.player_id) {
                "ally"
            } else {
                "enemy"
            },
            economy: clock.economy,
            diplomacy: clock.diplomacy,
        })
        .collect();
    Some(Ledger {
        targets: Targets {
            routes: t.guarded_trade_routes,
            wealth: t.wealth,
            economy_hold: t.economy_hold_ticks,
            region_permille: t.region_permille,
            diplomacy_hold: t.diplomacy_hold_ticks,
            lead_decay: t.lead_decay,
            council_tick: t.council_tick,
        },
        clocks,
        can_trade: t
            .guarded_trade_routes
            .map(|_| can_trade(view, civs, blocked)),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{SimSpeed, blackwood::TEST_REGISTRY, scenarios};

    #[test]
    fn a_granted_cart_keeps_the_route_playable_even_if_recruitment_is_blocked() {
        let (host, _) =
            scenarios::spawn("hegemony_economy", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
        let frame = host.sample_view().current;
        let mut view = frame.player_view.as_deref().unwrap().clone();
        let signal = |view: &PlayerView, blocked| {
            let ledger = ledger(
                frame.hegemony_targets,
                view,
                &frame.civilization_defs,
                blocked,
            )
            .unwrap();
            assert_eq!(ledger.targets.routes, Some(1));
            ledger.can_trade
        };
        let blocked = BTreeSet::from(["trade_cart".to_owned()]);
        assert_eq!(signal(&view, &blocked), Some(true));
        view.own_entities.retain(|e| e.def_id != "trade_cart");
        assert_eq!(signal(&view, &blocked), Some(false));
        assert_eq!(signal(&view, &frame.mechanic_blocked_entities), Some(true));
    }
}
