use super::{Campaign, distance, local_incursion, point, tagged_any};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{
    AgeId, CaptureMechanic, CombatStance, DiplomaticStance, EntityKind, SimCommand,
    SimCommandProposeTermsKind, TermsKind,
};
use std::collections::BTreeSet;

impl Campaign {
    /// The field deputy only sees opponents marked Enemy in visible_enemies. A repelled raid
    /// or a profitable neutral frontier can justify a new campaign, but never break a treaty,
    /// alliance or vassal relationship. Only the first hunt can reserve an otherwise quiet front.
    pub(in super::super) fn hunt_diplomacy(
        &mut self,
        view: &PlayerView,
        rule: &CaptureMechanic,
        field: &BTreeSet<u32>,
        commands: &mut Vec<SimCommand>,
    ) {
        use empire_contracts::generated::DesktopHudCaptiveStatus;
        if view.diplomacy_locked || view.treaty_remaining_ticks > 0 || view.overlord_id.is_some() {
            return;
        }
        let Some(city) = view.desktop_city.as_ref() else {
            return;
        };
        let Some(stages) = city.rules.as_ref().and_then(|r| r.staged_building.as_ref()) else {
            return;
        };
        let Some(hud) = city.mechanics.as_ref() else {
            return;
        };
        let Some(temple) = hud.temples.iter().flatten().max_by_key(|t| t.level) else {
            return;
        };
        let remaining: i32 = stages
            .stages
            .iter()
            .skip(temple.level as usize + usize::from(temple.target_age.is_some()))
            .map(|stage| stage.captives)
            .sum();
        let held = hud
            .captives
            .iter()
            .flatten()
            .filter(|p| {
                p.building_id == Some(temple.entity_id) && p.status == DesktopHudCaptiveStatus::Held
            })
            .count();
        if held >= remaining as usize {
            return;
        }
        let hunters: Vec<_> = view
            .own_entities
            .iter()
            .filter(|h| {
                h.hp > 0
                    && h.garrisoned_in_id.is_none()
                    && rule.captor_def_ids.contains(&h.def_id)
                    && !field.contains(&h.id)
                    && !hud
                        .captives
                        .iter()
                        .flatten()
                        .any(|p| p.target_entity_id == Some(h.id))
            })
            .collect();
        // Eight minutes without an opponent can also mean eight minutes
        // without a legal way to advance. With a viable hunting party, keep
        // that last front open. An alarm, a respite to secure a lead,
        // exhaustion or securing a first prisoner can justify an armistice.
        let first = view.age == AgeId::Dark && !commands.is_empty();
        let respite = first
            && (view.war_weariness >= 90
                || hud.captives.iter().flatten().next().is_some()
                || under_attack(view, temple.entity_id));
        if first
            && !respite
            && temple.target_age.is_none()
            && stages
                .stages
                .get(temple.level as usize)
                .is_some_and(|s| s.captives > 0)
        {
            let rebuilding = view.own_entities.iter().any(|e| {
                e.hp > 0
                    && e.production_queue
                        .iter()
                        .any(|q| rule.captor_def_ids.contains(&q.id))
            });
            if !hunters.is_empty() || rebuilding {
                let abroad = hunters.len() >= 2 && hunting_window(view, &hunters, temple.entity_id);
                keep_first_hunt_open(view, hunters.len() >= 2, abroad, commands);
            }
        }
        if hunters.is_empty() {
            return;
        }
        let shrine = view.own_entities.iter().find(|e| e.id == temple.entity_id);
        let rival = view
            .visible_enemies
            .iter()
            .chain(&view.neutral_entities)
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && e.garrison_count == 0
                    && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                        d.kind == EntityKind::Unit && !tagged_any(d, &rule.immune_tags)
                    })
            })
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
                let near = hunters
                    .iter()
                    .map(|h| distance(&point(h), &point(e)))
                    .min()?;
                let threatened = view.visible_attackers.contains(&seat.player_id)
                    || seat.their_stance == DiplomaticStance::Enemy;
                let at_home = shrine.is_some_and(|shrine| local_incursion(view, shrine, e));
                ((near <= 18_000_i64.pow(2) || at_home) && (hunters.len() >= 2 || threatened))
                    .then_some(((!at_home, !threatened, near, e.id), seat))
            })
            .min_by_key(|(rank, _)| *rank)
            .map(|(_, seat)| seat);
        let Some(rival) = rival else {
            return;
        };
        // A visible assailant can also be the other signatory. Do not let
        // the raid planner erase that same hard-won respite on this beat.
        if respite
            && commands.iter().any(|c| {
                matches!(c, SimCommand::RespondTerms{offer_id, accept:true,..}
                if view.incoming_offers.iter().any(|o| o.id == *offer_id
                    && o.from_player_id == rival.player_id && o.kind == TermsKind::Peace))
            })
        {
            return;
        }
        self.commit_raid(view, rival, commands);
    }
}

fn under_attack(view: &PlayerView, altar: u32) -> bool {
    view.own_entities.iter().any(|site| {
        site.town_bell_active
            || (site.id == altar
                || view
                    .resolved_defs
                    .get(&site.def_id)
                    .is_some_and(|d| d.tags.iter().any(|t| t == "town_center")))
                && view
                    .visible_enemies
                    .iter()
                    .chain(&view.neutral_entities)
                    .any(|e| local_incursion(view, site, e))
    })
}

/// A paper title to a single occupied district is worth less if eight
/// minutes off the field also shuts down the only route out of this age.
/// Count real, fit people already abroad, not a recruit on the waiting list.
fn hunting_window(view: &PlayerView, hunters: &[&VisibleEntityView], altar: u32) -> bool {
    if view.war_weariness >= 60
        || !view.hegemony_progress.as_ref().is_some_and(|p| {
            !p.diplomacy.threshold_met
                && !p.economy.threshold_met
                && p.diplomacy.controlled_regions <= 2
                && p.diplomacy.controlled_regions * 2 < p.diplomacy.total_regions
        })
    {
        return false;
    }
    let intact =
        |e: &&VisibleEntityView| e.is_complete && e.hp > 0 && e.hp.saturating_mul(2) >= e.max_hp;
    let Some(home) = view.own_entities.iter().filter(intact).find(|e| {
        view.resolved_defs
            .get(&e.def_id)
            .is_some_and(|d| d.tags.iter().any(|t| t == "town_center"))
    }) else {
        return false;
    };
    if !view
        .own_entities
        .iter()
        .filter(intact)
        .any(|e| e.id == altar)
    {
        return false;
    }
    hunters
        .iter()
        .copied()
        .filter(intact)
        .filter(|h| {
            h.stance != CombatStance::NoAttack
                && distance(&point(h), &point(home)) > 12_000_i64.pow(2)
        })
        .nth(1)
        .is_some()
}

fn keep_first_hunt_open(
    view: &PlayerView,
    ready: bool,
    abroad: bool,
    commands: &mut Vec<SimCommand>,
) {
    let last_front = |opponent: i32| {
        !view.other_players.iter().any(|p| {
            p.player_id != opponent
                && p.team != view.team
                && !p.defeated
                && !p.has_truce
                && p.overlord_id.is_none()
                && p.our_stance == DiplomaticStance::Enemy
        })
    };
    commands.retain_mut(|order| match order {
        SimCommand::ProposeTerms {
            kind: SimCommandProposeTermsKind::Peace,
            target_player_id,
            ..
        } => !last_front(*target_player_id),
        // Explicitly decline, rather than leaving a reply unresolved or
        // postponing it until the existing offer expires.
        SimCommand::RespondTerms {
            offer_id, accept, ..
        } if ready && *accept => {
            if view.incoming_offers.iter().any(|offer| {
                offer.id == *offer_id
                    && offer.kind == TermsKind::Peace
                    && last_front(offer.from_player_id)
                    && crate::desktop_ai::diplomacy::land_balance(view, offer) <= i32::from(abroad)
            }) {
                *accept = false;
            }
            true
        }
        _ => true,
    });
}
