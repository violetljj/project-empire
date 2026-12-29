use empire_contracts::generated::{SIM_TICK_MS, SimEvent, SimEventPlayerDefeatedReason as Defeat};
use empire_sim::engine::World;
use std::sync::atomic::{AtomicU32, Ordering};

use crate::runner::{MatchOutcome, MatchResult, OutcomeReason as Reason, PostMatchSummary};

#[derive(Default)]
pub(super) struct SeatEndgame {
    pub outcome: Option<MatchOutcome>,
    pub summary: Option<PostMatchSummary>,
    last_opponent_defeat: Option<(u32, Defeat)>,
    pub buildings_built: u32,
    pub journal: super::journal::Journal,
}

impl SeatEndgame {
    pub fn observe(
        &mut self,
        world: &World,
        viewer: i32,
        events: &[SimEvent],
        trained: &AtomicU32,
    ) {
        if self.outcome.is_some() || !world.players.contains_key(&viewer) {
            return;
        }
        self.journal.observe(world, viewer, events);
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
                let won = world.is_winning_seat(viewer, *winner_team);
                let reason = match reason.as_str() {
                    // A capitulation can occur after the victory phase, at the next tick boundary.
                    // A surviving subject did not surrender merely because a third seat did.
                    "conquest"
                        if won && self.last_opponent_defeat == Some((*tick, Defeat::Surrender)) =>
                    {
                        Reason::Surrender
                    }
                    "conquest" if world.united_with_subjects(*winner_team) => Reason::Vassalage,
                    "conquest" => Reason::Conquest,
                    "battlefield_conquest" => Reason::BattlefieldConquest,
                    "economic_hegemony" => Reason::EconomicHegemony,
                    "diplomatic_hegemony" => Reason::DiplomaticHegemony,
                    "challenge" => Reason::Challenge,
                    "challenge_timeout" => Reason::ChallengeTimeout,
                    "regicide" => Reason::Regicide,
                    "wonder" => Reason::Wonder,
                    "relics" => Reason::Relic,
                    "sacred_sites" => Reason::SacredSites,
                    _ => return,
                };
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

#[cfg(test)]
mod tests {
    use crate::{blackwood, engine_runner::EngineRunner, runner::SimRunner};
    use empire_contracts::generated::{RulesetId, SimCommand};
    use empire_sim::engine::Engine;
    use std::sync::Arc;

    #[test]
    fn signing_the_last_fealty_gives_one_winner_and_both_sides_see_the_consequences() {
        use crate::runner::{MatchResult, OutcomeReason};
        use empire_contracts::generated::{
            DiplomaticStance, SimCommandProposeTermsKind, TermsKind,
        };
        for subject in [0, 1] {
            let lord = 1 - subject;
            let mut hashes = Vec::new();
            for viewer in [lord, subject] {
                let (registry, mut config) = crate::skeleton_match::opening_with_ruleset(
                    blackwood::TEST_REGISTRY,
                    crate::skeleton_match::PACKAGED_CATALOG,
                    &Default::default(),
                    Some(RulesetId::DesktopV1),
                )
                .unwrap();
                config.ruleset = Some(RulesetId::DesktopV1);
                config.diplomacy_locked = Some(false);
                for p in &mut config.players {
                    p.is_ai = false;
                    p.ai_difficulty = None;
                }
                let engine = Engine::new_live(Arc::new(registry), config).unwrap();
                let mut runner = EngineRunner::new(engine, viewer);
                runner.tick(&[0, 1].map(|id| SimCommand::SetDiplomacy {
                    player_id: id,
                    target_player_id: 1 - id,
                    stance: DiplomaticStance::Enemy,
                    queued: None,
                }));
                runner.tick(&[SimCommand::ProposeTerms {
                    player_id: 0,
                    target_player_id: 1,
                    kind: SimCommandProposeTermsKind::Vassalage,
                    subject_id: subject,
                    queued: None,
                }]);
                let w = runner.engine().world();
                let offer = w.terms_offers.values().next().unwrap();
                assert_eq!(offer.kind, TermsKind::Vassalage);
                let offer_id = offer.id;
                let brief = serde_json::to_value(w.treaty_brief(viewer)).unwrap();
                let key = if viewer == lord {
                    "uniteIfAccepted"
                } else {
                    "concedeIfAccepted"
                };
                assert_eq!(brief[key], serde_json::json!([1 - viewer]));
                runner.tick(&[SimCommand::RespondTerms {
                    player_id: 1,
                    offer_id,
                    accept: true,
                    queued: None,
                }]);
                let w = runner.engine().world();
                assert!(w.mutually_allied(lord, subject));
                assert_eq!(w.players[&subject].overlord_id, Some(lord));
                assert!(!w.players[&subject].defeated);
                let result = runner.endgame.outcome.as_ref().unwrap();
                assert_eq!(result.reason, OutcomeReason::Vassalage);
                assert_eq!(
                    result.result,
                    if viewer == lord {
                        MatchResult::Victory
                    } else {
                        MatchResult::Defeat
                    }
                );
                hashes.push(runner.engine().state_hash());
            }
            assert_eq!(hashes[0], hashes[1]);
        }
    }

    #[test]
    fn conceding_does_not_invent_sacked_towns_or_casualties() {
        for actual_loss in [false, true] {
            let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
            config.ruleset = Some(RulesetId::DesktopV1);
            config.retain_history = Some(true);
            let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
            if actual_loss {
                let id = engine
                    .world()
                    .entities
                    .iter()
                    .find(|e| e.owner_id == 0 && e.def_id == "villager")
                    .unwrap()
                    .id;
                engine.world_mut().kill_entity(id);
            }
            let mut runner = EngineRunner::new(engine, 0);
            runner.tick(&[SimCommand::Resign {
                player_id: 0,
                queued: None,
            }]);
            let result = runner.endgame.summary.as_ref().unwrap();
            assert_eq!(result.units_lost, i32::from(actual_loss));
            assert_eq!(result.buildings_lost, 0);
            assert!(runner.endgame.journal.entries.is_empty());
        }
    }
}
