use super::{Campaign, distance, local_incursion, point, tagged_any};
use crate::engine::PlayerView;
use empire_contracts::generated::{CaptureMechanic, DiplomaticStance, EntityKind, SimCommand};
use std::collections::BTreeSet;

impl Campaign {
    /// The field deputy only sees opponents marked Enemy in visible_enemies. A repelled raid
    /// or a profitable neutral frontier can justify a new campaign, but never break a treaty,
    /// alliance or vassal relationship. Diplomacy still decides when there is nothing to capture.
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
        self.commit_raid(view, rival, commands);
    }
}
