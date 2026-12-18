//! Reconcile the expedition's observed opportunity with the independent diplomacy deputy.
use super::{Campaign, combatants, distance, point, tagged_any};
use crate::engine::{PlayerView, PublicSeat};
use empire_contracts::generated::{
    AgeProgressSource, DiplomaticOffer, DiplomaticStance, EntityKind, FameMechanic,
    LandingBuffMechanic, SimCommand, SimCommandProposeTermsKind, TermsKind,
};

impl Campaign {
    pub(super) fn raid_diplomacy(
        &mut self,
        view: &PlayerView,
        landing: &LandingBuffMechanic,
        fame: &FameMechanic,
        commands: &mut Vec<SimCommand>,
    ) {
        let stalled = view
            .desktop_city
            .as_ref()
            .and_then(|city| city.mechanics.as_ref())
            .and_then(|hud| hud.age_progress.as_ref())
            .is_some_and(|p| {
                p.current < p.threshold
                    && p.sources.iter().any(|s| s.kind == AgeProgressSource::Fame)
            });
        if !stalled
            || view.diplomacy_locked
            || view.treaty_remaining_ticks > 0
            || view.overlord_id.is_some()
        {
            return;
        }
        let army = combatants(view, &landing.unit_tags);
        let rival = view
            .visible_enemies
            .iter()
            .chain(&view.neutral_entities)
            .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none() && e.owner_id >= 0)
            .filter_map(|e| {
                let seat = view.other_players.iter().find(|p| {
                    p.player_id == e.owner_id
                        && !p.defeated
                        && !p.has_truce
                        && p.team != view.team
                        && p.overlord_id.is_none()
                        && p.our_stance != DiplomaticStance::Ally
                        && p.their_stance != DiplomaticStance::Ally
                })?;
                let def = &view.resolved_defs[&e.def_id];
                let frontier_site =
                    def.kind == EntityKind::Building && tagged_any(def, &fame.raid_target_tags);
                let responding = (seat.their_stance == DiplomaticStance::Enemy
                    || view.visible_attackers.contains(&seat.player_id))
                    && def.kind == EntityKind::Unit
                    && def.combat.is_some()
                    && def.gatherer.is_none();
                if !frontier_site && !responding {
                    return None;
                }
                let near = army
                    .iter()
                    .filter(|a| distance(&point(a), &point(e)) <= 18_000_i64.pow(2))
                    .count();
                (near >= 2 || responding && near > 0).then_some((
                    (!responding, !frontier_site, std::cmp::Reverse(near), e.id),
                    seat,
                ))
            })
            .min_by_key(|(rank, _)| *rank)
            .map(|(_, seat)| seat);
        if let Some(rival) = rival {
            self.commit_raid(view, rival, commands);
        }
    }

    pub(super) fn commit_raid(
        &mut self,
        view: &PlayerView,
        rival: &PublicSeat,
        commands: &mut Vec<SimCommand>,
    ) {
        if !defer_conflicting_peace(
            rival.player_id,
            rival.has_truce,
            &view.incoming_offers,
            commands,
        ) {
            return;
        }
        if rival.our_stance != DiplomaticStance::Enemy
            && !commands.iter().any(|order| {
                matches!(order,
                SimCommand::SetDiplomacy { target_player_id, stance: DiplomaticStance::Enemy, .. }
                    if *target_player_id == rival.player_id)
            })
            && self
                .last_raid_declaration
                .is_none_or(|last| view.tick - last >= 480)
        {
            self.last_raid_declaration = Some(view.tick);
            commands.push(SimCommand::SetDiplomacy {
                player_id: view.player_id,
                queued: None,
                target_player_id: rival.player_id,
                stance: DiplomaticStance::Enemy,
            });
        }
    }
}

/// Peace is the only bargain that competes with a raid. Never suppress terminal terms or
/// supersede an alliance chosen by the diplomatic deputy on the same beat.
fn defer_conflicting_peace(
    rival: i32,
    has_truce: bool,
    offers: &[DiplomaticOffer],
    commands: &mut Vec<SimCommand>,
) -> bool {
    if has_truce || offers.iter().any(|o|o.from_player_id==rival && o.kind!=TermsKind::Peace)
        || commands.iter().any(|c|matches!(c,
            SimCommand::ProposeTerms{target_player_id,kind:SimCommandProposeTermsKind::Surrender|SimCommandProposeTermsKind::Vassalage,..}
            |SimCommand::SetDiplomacy{target_player_id,stance:DiplomaticStance::Ally,..} if *target_player_id==rival)){
        return false;
    }
    commands.retain(|c| match c {
        SimCommand::SetDiplomacy {
            target_player_id,
            stance: DiplomaticStance::Neutral,
            ..
        }
        | SimCommand::ProposeTerms {
            target_player_id,
            kind: SimCommandProposeTermsKind::Peace,
            ..
        } => *target_player_id != rival,
        SimCommand::RespondTerms {
            offer_id,
            accept: true,
            ..
        } => !offers
            .iter()
            .any(|o| o.id == *offer_id && o.from_player_id == rival && o.kind == TermsKind::Peace),
        _ => true,
    });
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    fn proposal(kind: SimCommandProposeTermsKind, subject: i32) -> SimCommand {
        SimCommand::ProposeTerms {
            player_id: 0,
            queued: None,
            target_player_id: 1,
            subject_id: subject,
            kind,
        }
    }
    #[test]
    fn raids_never_override_either_side_surrendering_or_becoming_a_vassal() {
        for kind in [
            SimCommandProposeTermsKind::Surrender,
            SimCommandProposeTermsKind::Vassalage,
        ] {
            for subject in [0, 1] {
                let mut commands = vec![
                    proposal(kind, subject),
                    proposal(SimCommandProposeTermsKind::Peace, 0),
                ];
                let original = commands.clone();
                assert!(!defer_conflicting_peace(1, false, &[], &mut commands));
                assert_eq!(commands, original);
                let offer = DiplomaticOffer {
                    id: 17,
                    from_player_id: 1,
                    to_player_id: 0,
                    kind: if kind == SimCommandProposeTermsKind::Surrender {
                        TermsKind::Surrender
                    } else {
                        TermsKind::Vassalage
                    },
                    subject_id: subject,
                    tribute: None,
                    tribute_rate_pct: None,
                    regional_terms: None,
                    expires_tick: 2000,
                };
                let mut replies = vec![SimCommand::RespondTerms {
                    player_id: 0,
                    queued: None,
                    offer_id: 17,
                    accept: true,
                }];
                let original = replies.clone();
                assert!(!defer_conflicting_peace(1, false, &[offer], &mut replies));
                assert_eq!(replies, original);
            }
        }
    }
    #[test]
    fn only_the_targeted_peace_offer_is_deferred() {
        let mut commands = vec![
            proposal(SimCommandProposeTermsKind::Peace, 0),
            SimCommand::SetDiplomacy {
                player_id: 0,
                queued: None,
                target_player_id: 2,
                stance: DiplomaticStance::Neutral,
            },
        ];
        let original = commands.clone();
        assert!(!defer_conflicting_peace(1, true, &[], &mut commands));
        assert_eq!(
            commands, original,
            "a truce precludes a new raid or overriding diplomacy"
        );
        assert!(defer_conflicting_peace(1, false, &[], &mut commands));
        assert!(matches!(
            commands.as_slice(),
            [SimCommand::SetDiplomacy {
                target_player_id: 2,
                ..
            }]
        ));
    }
}
