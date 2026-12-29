//! The diplomacy roster and incoming terms for the HUD (TASK-249 segment 3): every other realm with its
//! stance, war weariness and power, and the terms sent to this seat with their regional stakes. The
//! buttons themselves stay in the command card's `terms/...` actions, so the host validates them as before.

use empire_contracts::generated::{CivilizationDef, DiplomaticStance, TermsKind};
use empire_sim::engine::PlayerView;
use serde::Serialize;

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Roster {
    #[serde(flatten)]
    brief: empire_sim::rules::TreatyBrief,
    weariness: i32,
    power: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    overlord_id: Option<i32>,
    locked: bool,
    /// Display names of every seat, this one included, for region owners and offers.
    seats: Vec<Seat>,
    rivals: Vec<Rival>,
    offers: Vec<Offer>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Seat {
    player_id: i32,
    civ: String,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Rival {
    player_id: i32,
    civ_id: String,
    civ: String,
    /// war | peace | ally | vassal (ours) | overlord (theirs over us)
    relation: &'static str,
    // An overture is a public stance, not a mutual alliance or a peace treaty.
    our_ally: bool,
    their_ally: bool,
    weariness: i32,
    power: i32,
    defeated: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    overlord_id: Option<i32>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Offer {
    id: i32,
    from: i32,
    civ_id: String,
    kind: &'static str,
    /// The sender is the one yielding (they ask for peace, offer fealty or surrender).
    they_yield: bool,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    cede: Vec<String>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    tribute: Vec<Tribute>,
    #[serde(skip_serializing_if = "Option::is_none")]
    one_off_gold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    rate_pct: Option<i32>,
    expires_tick: i32,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Tribute {
    region_id: String,
    gold: i32,
    ticks: i32,
}

pub(super) fn roster(
    view: &PlayerView,
    civs: &[CivilizationDef],
    brief: &empire_sim::rules::TreatyBrief,
) -> Roster {
    let name = |civ_id: &str| {
        civs.iter()
            .find(|civ| civ.id == civ_id)
            .map_or_else(|| civ_id.to_owned(), |civ| civ.display_name.clone())
    };
    let me = view.player_id;
    let power = |id: i32| view.power_ratings.get(&id).map_or(0, |p| p.total);
    let mut seats = vec![Seat {
        player_id: me,
        civ: name(&view.civ_id),
    }];
    seats.extend(view.other_players.iter().map(|seat| Seat {
        player_id: seat.player_id,
        civ: name(&seat.civ_id),
    }));
    let rivals = view
        .other_players
        .iter()
        .filter(|seat| seat.player_id != me)
        .map(|seat| {
            let relation = if seat.overlord_id == Some(me) {
                "vassal"
            } else if view.overlord_id == Some(seat.player_id) {
                "overlord"
            } else if seat.our_stance == DiplomaticStance::Enemy
                || seat.their_stance == DiplomaticStance::Enemy
            {
                "war"
            } else if view.allied_player_ids.contains(&seat.player_id) {
                "ally"
            } else {
                "peace"
            };
            Rival {
                player_id: seat.player_id,
                civ_id: seat.civ_id.clone(),
                civ: name(&seat.civ_id),
                relation,
                our_ally: seat.our_stance == DiplomaticStance::Ally,
                their_ally: seat.their_stance == DiplomaticStance::Ally,
                weariness: seat.war_weariness,
                power: seat.power,
                defeated: seat.defeated,
                overlord_id: seat.overlord_id,
            }
        })
        .collect();
    let offers = view
        .incoming_offers
        .iter()
        .filter(|offer| {
            offer.to_player_id == me && i64::from(offer.expires_tick) > i64::from(view.tick)
        })
        .map(|offer| {
            let regional = offer.regional_terms.as_ref();
            Offer {
                id: offer.id,
                from: offer.from_player_id,
                civ_id: view
                    .other_players
                    .iter()
                    .find(|seat| seat.player_id == offer.from_player_id)
                    .map_or_else(String::new, |seat| seat.civ_id.clone()),
                kind: match offer.kind {
                    TermsKind::Peace => "peace",
                    TermsKind::Vassalage => "vassalage",
                    TermsKind::Surrender => "surrender",
                },
                they_yield: offer.subject_id == offer.from_player_id,
                cede: regional
                    .and_then(|r| r.cede_region_ids.clone())
                    .unwrap_or_default(),
                tribute: regional
                    .and_then(|r| r.tribute_by_region.as_ref())
                    .map(|payments| {
                        payments
                            .iter()
                            .map(|p| Tribute {
                                region_id: p.region_id.clone(),
                                gold: p.gold,
                                ticks: p.interval_ticks,
                            })
                            .collect()
                    })
                    .unwrap_or_default(),
                one_off_gold: offer.tribute.as_ref().and_then(|gift| gift.gold),
                rate_pct: offer.tribute_rate_pct,
                expires_tick: offer.expires_tick,
            }
        })
        .collect();
    Roster {
        brief: brief.clone(),
        weariness: view.war_weariness,
        power: power(me),
        overlord_id: view.overlord_id,
        locked: view.diplomacy_locked,
        seats,
        rivals,
        offers,
    }
}
