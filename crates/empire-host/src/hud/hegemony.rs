//! The hegemony ledger for the HUD: the map's public targets and every running clock, each named by
//! civilization and placed relative to this seat. Clocks are public rules (TASK-256); the seat's own
//! standing travels separately in `hegemonyProgress`.

use empire_contracts::generated::CivilizationDef;
use empire_sim::{engine::PlayerView, rules::HegemonyTargets};
use serde::Serialize;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub(super) struct Ledger {
    targets: Targets,
    clocks: Vec<Clock>,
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

/// `None` on maps that play without hegemony.
pub(super) fn ledger(
    targets: Option<HegemonyTargets>,
    view: &PlayerView,
    civs: &[CivilizationDef],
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
        },
        clocks,
    })
}
