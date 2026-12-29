mod council;
mod counterweight;
mod grievance;
mod negotiation;
mod persona;
mod progress;
pub(super) use council::Operation;
pub(super) use negotiation::intercept_terms;

use negotiation::Proposal;
use std::collections::BTreeMap;

use empire_contracts::generated::{
    AgeId, DiplomaticStance, SIM_TPS, SimCommand, SimCommandProposeTermsKind,
};
use serde::{Deserialize, Serialize};

use crate::engine::{PlayerView, PublicSeat};

use super::{Personality, Route, objectives::stronghold, soldier};

const DECLARATION_RETRY: u32 = 45 * SIM_TPS;
const BREAK_STALEMATE: u32 = 20 * 60 * SIM_TPS;

#[derive(Clone, Copy, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
pub(super) struct Intent {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub operation: Option<Operation>,
    pub route: Option<Route>,
    pub rival: Option<i32>,
    pub intercept: bool,
    #[serde(default)]
    pub settle_frontier: bool,
    #[serde(default)]
    pub stalled: bool,
}

impl Intent {
    pub fn is_stockpiling(self) -> bool {
        self.route == Some(Route::Economy) && !self.intercept
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Strategy {
    progress: progress::Progress,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    grievance: Option<grievance::Occupation>,
    pursuit: Option<Route>,
    campaign: Option<i32>,
    last_attempts: BTreeMap<i32, u32>,
    last_progress: u32,
    held: Option<i32>,
    age: Option<AgeId>,
    since_age: u32,
    previous_age_ticks: Option<u32>,
    last_interception: Option<(i32, Route, u32)>,
    last_proposal: BTreeMap<i32, Proposal>,
}

impl Strategy {
    pub fn intent(
        &mut self,
        view: &PlayerView,
        policy: Personality,
        conquest_only: bool,
        deliberate: bool,
    ) -> Intent {
        if deliberate {
            self.observe(view);
        }
        if view.treaty_remaining_ticks > 0 {
            self.last_interception = None;
            return Intent::default();
        }
        // A slower rival cannot force us off our own winning road. Use the
        // per-seat public clocks, not the shared HUD's fastest-per-route fields.
        let lead = race(view);
        if let Some((_, seat, route)) = lead {
            if seat != view.player_id {
                self.last_interception = Some((seat, route, view.tick));
                return Intent {
                    route: Some(route),
                    rival: Some(seat),
                    intercept: true,
                    ..Intent::default()
                };
            }
            self.last_interception = None;
            if route == Route::Economy && !conquest_only {
                return Intent {
                    route: Some(route),
                    ..Intent::default()
                };
            }
        } else if let Some((seat, route, seen)) = self.last_interception
            && view.tick.saturating_sub(seen) < 10 * SIM_TPS
            && view
                .other_players
                .iter()
                .any(|s| s.player_id == seat && rival_seat(view, s) && hostile(s))
        {
            // Don't turn a column around on every brief tie or cart delay.
            // A fresh public leader (including us) always takes precedence.
            return Intent {
                route: Some(route),
                rival: Some(seat),
                intercept: true,
                ..Intent::default()
            };
        }
        if deliberate {
            let cohort = self.previous_age_ticks.unwrap_or(policy.stalemate_ticks);
            let stale_after = cohort
                .max(policy.stalemate_ticks / 2)
                .min(policy.stalemate_ticks.saturating_mul(2));
            let stalemate = view.tick.saturating_sub(self.last_progress) >= stale_after;
            if !conquest_only && (leading(view, policy.lead_permille) || stalemate) {
                self.pursuit.get_or_insert(policy.route);
            }
            if view.tick >= policy.mobilize_ticks && view.overlord_id.is_none() {
                self.campaign = choose_rival(
                    view,
                    policy,
                    self.pursuit,
                    self.campaign,
                    self.recent_occupier(view),
                );
                if self.campaign.is_none() && self.stalled(view) {
                    // A deadlock is not a reason to wait forever for the usual
                    // power lead. Use the same public rival information as a campaign.
                    self.campaign = view
                        .other_players
                        .iter()
                        .filter(|rival| rival_seat(view, rival))
                        .min_by_key(|rival| (!hostile(rival), rival.power, rival.player_id))
                        .map(|rival| rival.player_id);
                }
            } else {
                self.campaign = None;
            }
        }
        if view.tick < policy.mobilize_ticks && lead.is_none() {
            return Intent::default();
        }
        Intent {
            route: lead.map(|(_, _, route)| route).or(self.pursuit),
            rival: self.campaign.filter(|id| {
                view.other_players
                    .iter()
                    .any(|p| p.player_id == *id && rival_seat(view, p))
            }),
            stalled: lead.is_none() && self.stalled(view),
            ..Intent::default()
        }
    }

    pub(super) fn breach_due(
        &self,
        view: &PlayerView,
        intent: Intent,
        policy: Personality,
    ) -> bool {
        let Some(rival) = intent.rival else {
            return false;
        };
        let escort = usize::from(policy.campaign_units.div_ceil(2));
        if !matches!(view.age, AgeId::Castle | AgeId::Imperial)
            || view.tick < policy.mobilize_ticks
            || intent.route == Some(Route::Economy)
            || view
                .hegemony_countdowns
                .iter()
                .any(|c| c.player_id == view.player_id)
            || !view
                .other_players
                .iter()
                .any(|s| s.player_id == rival && rival_seat(view, s) && hostile(s))
            || !mobilized(view, escort)
        {
            return false;
        }
        view.visible_enemies
            .iter()
            .any(|e| e.owner_id == rival && stronghold(view, e))
            || view.tick.saturating_sub(self.last_progress) >= policy.stalemate_ticks
                && view
                    .regions
                    .iter()
                    .flatten()
                    .any(|r| r.controller_player_id == Some(rival))
    }

    pub(super) fn stalled(&self, view: &PlayerView) -> bool {
        view.hegemony_progress.is_some()
            && view.tick.saturating_sub(self.last_progress) >= BREAK_STALEMATE
    }

    fn observe(&mut self, view: &PlayerView) {
        self.close_negotiations(view);
        self.remember_occupation(view);
        // Oscillating over one occupied outpost is not a breakthrough. Track
        // the best weighted control actually attained, not every loss/recapture.
        let control = view.hegemony_progress.as_ref().map(|p| {
            p.diplomacy
                .controlled_region_milli
                .unwrap_or(p.diplomacy.controlled_regions * 1000)
        });
        if let Some(held) = control
            && self.held.is_none_or(|best| held > best)
        {
            self.held = Some(held);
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

    pub fn declare(
        &mut self,
        view: &PlayerView,
        rival: i32,
        urgent: bool,
        minimum_units: usize,
    ) -> Option<SimCommand> {
        if !view.military_delegated
            || !urgent && !mobilized(view, minimum_units)
            || view.diplomacy_locked
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
            || view
                .other_players
                .iter()
                .find(|seat| seat.player_id == rival)
                // A declaration is unilateral. Their hostility alone does
                // not put their visible carts in our military target list.
                .is_none_or(|seat| {
                    !rival_seat(view, seat) || seat.our_stance == DiplomaticStance::Enemy
                })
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

fn race(view: &PlayerView) -> Option<(i32, i32, Route)> {
    fastest(
        view.hegemony_countdowns
            .iter()
            .filter(|clock| {
                clock.player_id == view.player_id
                    || view
                        .other_players
                        .iter()
                        .any(|seat| seat.player_id == clock.player_id && rival_seat(view, seat))
            })
            .map(|clock| (clock.player_id, clock.economy, clock.diplomacy)),
    )
}

fn fastest(
    clocks: impl Iterator<Item = (i32, Option<i32>, Option<i32>)>,
) -> Option<(i32, i32, Route)> {
    // The actual endgame resolves simultaneous finishes by seat then economy.
    clocks
        .flat_map(|(seat, economy, diplomacy)| {
            [(economy, Route::Economy), (diplomacy, Route::Diplomacy)]
                .into_iter()
                .filter_map(move |(remaining, route)| Some((remaining?, seat, route)))
        })
        .min_by_key(|&(remaining, seat, route)| (remaining, seat, route == Route::Diplomacy))
}

pub(super) fn exhausted_submission(view: &PlayerView) -> Option<(i32, SimCommand)> {
    // This is negotiated vassalage for an exhausted surviving army, not
    // surrender-on-collapse. Never pre-empt a viable victory or a truce.
    if view.tick < 60 * 60 * SIM_TPS
        || view.war_weariness < 90
        || view.diplomacy_locked
        || view.treaty_remaining_ticks > 0
        || view.overlord_id.is_some()
        || !view.own_entities.iter().any(|actor| soldier(view, actor))
        || view.hegemony_progress.as_ref().is_some_and(|progress| {
            progress.diplomacy.threshold_met || progress.economy.threshold_met
        })
    {
        return None;
    }
    let power = i64::from(own_power(view));
    let rival = view
        .other_players
        .iter()
        .filter(|rival| {
            rival_seat(view, rival) && hostile(rival) && i64::from(rival.power) * 4 >= power * 5
        })
        .max_by_key(|rival| (rival.power, std::cmp::Reverse(rival.player_id)))?;
    if view.other_players.iter().any(|ally| {
        !ally.defeated
            && ally.overlord_id.is_none()
            && ally.power >= rival.power
            && view.mutually_allied(ally.player_id)
    }) {
        return None;
    }
    Some((
        rival.player_id,
        SimCommand::ProposeTerms {
            player_id: view.player_id,
            queued: None,
            target_player_id: rival.player_id,
            kind: SimCommandProposeTermsKind::Vassalage,
            subject_id: view.player_id,
        },
    ))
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
    !rival.defeated
        && !rival.has_truce
        && (!view.diplomacy_locked || hostile(rival))
        && rival.overlord_id.is_none()
        && view.overlord_id != Some(rival.player_id)
        && !view.mutually_allied(rival.player_id)
}

fn choose_rival(
    view: &PlayerView,
    policy: Personality,
    pursuit: Option<Route>,
    current: Option<i32>,
    recent: Option<i32>,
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
                || hostile(rival) && (view.conquest || pursuit == Some(Route::Diplomacy))
        })
        .min_by_key(|rival| {
            (
                !disputed(rival.player_id),
                !hostile(rival),
                recent != Some(rival.player_id),
                rival.power,
                rival.player_id,
            )
        })
        .map(|rival| rival.player_id)
}

fn mobilized(view: &PlayerView, minimum_units: usize) -> bool {
    view.own_entities
        .iter()
        .filter(|actor| soldier(view, actor))
        .take(minimum_units)
        .count()
        >= minimum_units
}

#[test]
fn a_slower_enemy_clock_does_not_lure_guards_away_from_a_winning_route() {
    assert_eq!(
        fastest([(1, None, Some(25)), (0, Some(7), None)].into_iter()),
        Some((7, 0, Route::Economy))
    );
    assert_eq!(
        fastest([(1, Some(7), None), (0, None, Some(7))].into_iter()),
        Some((7, 0, Route::Diplomacy))
    );
    assert_eq!(
        fastest([(0, Some(9), None), (1, Some(6), Some(6))].into_iter()),
        Some((6, 1, Route::Economy))
    );
}
