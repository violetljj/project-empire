use empire_contracts::generated::{SIM_TICK_MS, SimEvent, SimEventPlayerDefeatedReason as Defeat};
use empire_sim::engine::World;
use std::sync::atomic::{AtomicU32, Ordering};

use crate::runner::{MatchOutcome, MatchResult, OutcomeReason as Reason, PostMatchSummary};

#[derive(Default)]
pub(super) struct SeatEndgame {
    pub outcome: Option<MatchOutcome>,
    pub summary: Option<PostMatchSummary>,
    last_opponent_defeat: Option<(u32, Defeat)>,
    buildings_built: u32,
}

impl SeatEndgame {
    pub fn observe(
        &mut self,
        world: &World,
        viewer: i32,
        events: &[SimEvent],
        trained: &AtomicU32,
    ) {
        let Some(seat) = world.players.get(&viewer) else {
            return;
        };
        if self.outcome.is_some() {
            return;
        }
        let mut local_defeat = None;
        for event in events {
            if matches!(event, SimEvent::BuildingCompleted { owner_id, .. } if *owner_id == viewer)
            {
                self.buildings_built += 1;
            }
            if let SimEvent::PlayerDefeated {
                player_id,
                reason,
                tick,
                ..
            } = event
            {
                if *player_id == viewer {
                    local_defeat = Some((*tick, *reason));
                } else if !world.mutually_allied(viewer, *player_id) {
                    self.last_opponent_defeat = Some((*tick, *reason));
                }
            }
        }

        let game_over = match &world.game_over {
            Some(SimEvent::GameOver {
                tick,
                winner_team,
                reason,
            }) => {
                let reason = match reason.as_str() {
                    // A capitulation can occur after the victory phase, at the next tick boundary.
                    "conquest" if self.last_opponent_defeat == Some((*tick, Defeat::Surrender)) => {
                        Reason::Surrender
                    }
                    "conquest" => Reason::Conquest,
                    "economic_hegemony" => Reason::EconomicHegemony,
                    "diplomatic_hegemony" => Reason::DiplomaticHegemony,
                    "regicide" => Reason::Regicide,
                    "wonder" => Reason::Wonder,
                    "relics" => Reason::Relic,
                    "sacred_sites" => Reason::SacredSites,
                    _ => return,
                };
                let won = !seat.defeated
                    && (seat.team == *winner_team
                        || world.players.values().any(|p| {
                            !p.defeated
                                && p.team == *winner_team
                                && world.mutually_allied(viewer, p.player_id)
                        }));
                Some(MatchOutcome {
                    result: if won {
                        MatchResult::Victory
                    } else {
                        MatchResult::Defeat
                    },
                    reason,
                    tick: *tick,
                })
            }
            _ => None,
        };
        self.outcome = local_defeat
            .map(|(tick, cause)| MatchOutcome {
                result: MatchResult::Defeat,
                reason: match cause {
                    Defeat::Conquest => Reason::Conquest,
                    Defeat::Regicide => Reason::Regicide,
                    Defeat::Surrender => Reason::Surrender,
                    Defeat::Countdown => {
                        game_over
                            .as_ref()
                            .expect("countdown defeat and victory are emitted together")
                            .reason
                    }
                },
                tick,
            })
            .or(game_over);
        if self.outcome.is_some()
            && let Some(stats) = world
                .analytics
                .as_ref()
                .and_then(|tracker| tracker.seat_totals(viewer))
        {
            self.summary = Some(PostMatchSummary {
                duration_ms: u64::from(world.tick) * u64::from(SIM_TICK_MS),
                units_trained: trained.load(Ordering::Relaxed),
                units_lost: stats.units_lost,
                buildings_built: self.buildings_built,
                buildings_lost: stats.buildings_lost,
                resources_collected: stats.resources_collected.clone(),
            });
        }
    }
}
