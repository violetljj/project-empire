use std::collections::BTreeMap;

use empire_contracts::generated::{AgeId, DiplomaticStance, SIM_TPS, SimCommand};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, PublicSeat};

use super::{Personality, Route, soldier};

const DECLARATION_RETRY: u32 = 45 * SIM_TPS;

#[derive(Clone, Copy, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
pub(super) struct Intent {
    pub route: Option<Route>,
    pub rival: Option<i32>,
    pub intercept: bool,
    #[serde(default)]
    pub settle_frontier: bool,
}

impl Intent {
    pub fn is_stockpiling(self) -> bool {
        self.route == Some(Route::Economy) && !self.intercept
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Strategy {
    pursuit: Option<Route>,
    campaign: Option<i32>,
    last_attempts: BTreeMap<i32, u32>,
    last_progress: u32,
    held: Option<i32>,
    age: Option<AgeId>,
    since_age: u32,
    previous_age_ticks: Option<u32>,
}

impl Strategy {
    pub fn intent(
        &mut self,
        view: &PlayerView,
        policy: Personality,
        conquest_only: bool,
        deliberate: bool,
    ) -> Intent {
        if let Some((_, rival, route)) = threat(view) {
            return Intent {
                route: Some(route),
                rival: Some(rival),
                intercept: true,
                settle_frontier: false,
            };
        }
        if deliberate {
            self.observe(view);
            let cohort = self.previous_age_ticks.unwrap_or(policy.stalemate_ticks);
            let stale_after = cohort
                .max(policy.stalemate_ticks / 2)
                .min(policy.stalemate_ticks.saturating_mul(2));
            let stalemate = view.tick.saturating_sub(self.last_progress) >= stale_after;
            if !conquest_only && (leading(view, policy.lead_permille) || stalemate) {
                self.pursuit.get_or_insert(policy.route);
            }
            if view.tick >= policy.mobilize_ticks
                && view.treaty_remaining_ticks <= 0
                && view.overlord_id.is_none()
                && !view.diplomacy_locked
            {
                self.campaign = choose_rival(view, policy, self.pursuit, self.campaign);
            } else {
                self.campaign = None;
            }
        }
        if view.tick < policy.mobilize_ticks || view.treaty_remaining_ticks > 0 {
            return Intent::default();
        }
        Intent {
            route: self.pursuit,
            rival: self.campaign,
            intercept: false,
            settle_frontier: false,
        }
    }

    fn observe(&mut self, view: &PlayerView) {
        let held = view
            .hegemony_progress
            .as_ref()
            .map(|p| p.diplomacy.controlled_regions);
        if self.held != held {
            self.held = held;
            self.last_progress = view.tick;
        }
        if self.age != Some(view.age) {
            if self.age.is_some() {
                self.previous_age_ticks = Some(view.tick.saturating_sub(self.since_age));
            }
            self.age = Some(view.age);
            self.since_age = view.tick;
            self.last_progress = view.tick;
        }
    }

    pub fn declare(&mut self, view: &PlayerView, rival: i32, urgent: bool) -> Option<SimCommand> {
        if !view.military_delegated
            || !urgent && !mobilized(view)
            || view.diplomacy_locked
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
            || view
                .other_players
                .iter()
                .find(|seat| seat.player_id == rival)
                .is_none_or(|seat| !rival_seat(view, seat) || hostile(seat))
            || self
                .last_attempts
                .get(&rival)
                .is_some_and(|at| view.tick.saturating_sub(*at) < DECLARATION_RETRY)
        {
            return None;
        }
        self.last_attempts.insert(rival, view.tick);
        Some(SimCommand::SetDiplomacy {
            player_id: view.player_id,
            queued: None,
            target_player_id: rival,
            stance: DiplomaticStance::Enemy,
        })
    }
}

fn threat(view: &PlayerView) -> Option<(i32, i32, Route)> {
    view.hegemony_countdowns
        .iter()
        .filter(|clock| {
            view.other_players.iter().any(|seat| {
                seat.player_id == clock.player_id
                    && !seat.defeated
                    && !view.mutually_allied(seat.player_id)
            })
        })
        .flat_map(|clock| {
            [
                (clock.economy, Route::Economy),
                (clock.diplomacy, Route::Diplomacy),
            ]
            .into_iter()
            .filter_map(move |(remaining, route)| Some((remaining?, clock.player_id, route)))
        })
        .min_by_key(|&(remaining, seat, route)| (remaining, seat, route == Route::Diplomacy))
}

fn leading(view: &PlayerView, margin: i32) -> bool {
    view.other_players
        .iter()
        .filter(|seat| rival_seat(view, seat))
        .map(|seat| seat.power)
        .max()
        .is_some_and(|rival| ahead(own_power(view), rival, margin))
}

fn own_power(view: &PlayerView) -> i32 {
    view.power_ratings
        .get(&view.player_id)
        .map_or(0, |own| own.total)
}

fn ahead(own: i32, their: i32, margin: i32) -> bool {
    i64::from(own) * 1000 > i64::from(their) * i64::from(1000 + margin)
}

pub(super) fn hostile(rival: &PublicSeat) -> bool {
    rival.our_stance == DiplomaticStance::Enemy || rival.their_stance == DiplomaticStance::Enemy
}

fn rival_seat(view: &PlayerView, rival: &PublicSeat) -> bool {
    !rival.defeated && rival.overlord_id.is_none() && !view.mutually_allied(rival.player_id)
}

fn choose_rival(
    view: &PlayerView,
    policy: Personality,
    pursuit: Option<Route>,
    current: Option<i32>,
) -> Option<i32> {
    let rivals = view
        .other_players
        .iter()
        .filter(|seat| rival_seat(view, seat));
    let power = own_power(view);
    let regions = view.regions.as_deref().unwrap_or_default();
    let disputed = |rival| {
        regions.iter().any(|region| {
            matches!((region.owner_player_id, region.controller_player_id),
            (Some(legal), Some(occupier)) if legal != occupier &&
                (legal == view.player_id && occupier == rival
                    || occupier == view.player_id && legal == rival))
        })
    };
    if let Some(rival) = rivals
        .clone()
        .find(|seat| Some(seat.player_id) == current && hostile(seat))
    {
        return Some(rival.player_id);
    }
    rivals
        .filter(|rival| {
            disputed(rival.player_id)
                || ahead(power, rival.power, policy.war_lead_permille)
                || hostile(rival) && pursuit == Some(Route::Diplomacy)
        })
        .min_by_key(|rival| {
            (
                !disputed(rival.player_id),
                !hostile(rival),
                rival.power,
                rival.player_id,
            )
        })
        .map(|rival| rival.player_id)
}

fn mobilized(view: &PlayerView) -> bool {
    view.own_entities
        .iter()
        .filter(|actor| soldier(view, actor))
        .take(3)
        .count()
        >= 3
}
