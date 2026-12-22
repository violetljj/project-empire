//! Limit a specialist to actual bodies and whole regiments. A short list of
//! six nearby individuals can otherwise seize six entire companies, including
//! men still reforming from the previous battle.
use super::{BOARDING_RETRY, Campaign, PlayerView, SimCommand, VisibleEntityView, distance, point};
use empire_contracts::generated::{CombatStance, EntityActionState as Action};
use std::collections::BTreeSet;

pub(super) fn ready(e: &VisibleEntityView) -> bool {
    e.stance != CombatStance::NoAttack && e.hp > 0 && e.garrisoned_in_id.is_none()
}

pub(super) fn pick<'a>(
    view: &'a PlayerView,
    ranked: &[&'a VisibleEntityView],
    limit: usize,
) -> Vec<&'a VisibleEntityView> {
    let mut group = Vec::new();
    let mut formations = 0;
    let mut seen = BTreeSet::new();
    for &e in ranked {
        if group.len() >= limit {
            break;
        }
        if !ready(e) {
            continue;
        }
        if let Some(id) = e.regiment_id {
            if formations >= 2 || !seen.insert(id) {
                continue;
            }
            let mates: Vec<_> = view
                .own_entities
                .iter()
                .filter(|a| a.hp > 0 && a.regiment_id == Some(id))
                .collect();
            if group.len() + mates.len() > limit
                || mates
                    .iter()
                    .any(|u| !ready(u) || !ranked.iter().any(|r| r.id == u.id))
            {
                continue;
            }
            formations += 1;
            group.push(e);
            group.extend(mates.into_iter().filter(|m| m.id != e.id));
        } else if !group.iter().any(|u: &&VisibleEntityView| u.id == e.id) {
            group.push(e);
        }
    }
    group
}

impl Campaign {
    /// A selection is not an order. Between reviews, keep only a real
    /// movement or engagement the detachment started, plus boat reservations.
    pub(super) fn confirmed(
        &mut self,
        view: &PlayerView,
        previous: &BTreeSet<u32>,
        orders: &[SimCommand],
    ) {
        let mut live = BTreeSet::new();
        for order in orders {
            match order {
                SimCommand::AttackMove { entity_ids, .. }
                | SimCommand::AttackTarget { entity_ids, .. }
                | SimCommand::Garrison { entity_ids, .. } => {
                    live.extend(entity_ids.iter().copied())
                }
                _ => {}
            }
        }
        if let Some(ship) = self.transport(view) {
            live.insert(ship.id);
            live.extend(&ship.garrisoned_ids);
            live.extend(&self.boarding);
        }
        for e in &view.own_entities {
            if previous.contains(&e.id)
                && ready(e)
                && matches!(e.action, Action::Moving | Action::Attacking)
            {
                live.insert(e.id);
            }
        }
        self.claimed.retain(|id| live.contains(id));
    }

    pub(super) fn pressed(view: &PlayerView, ship: &VisibleEntityView, crew: &[u32]) -> bool {
        view.visible_enemies.iter().any(|e| {
            e.owner_id >= 0
                && e.hp > 0
                && e.garrisoned_in_id.is_none()
                && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                    d.tags.iter().any(|tag| tag == "military") && d.combat.is_some()
                })
                && (distance(&point(e), &point(ship)) < 8_000_i64.pow(2)
                    || view.own_entities.iter().any(|a| {
                        crew.contains(&a.id) && distance(&point(e), &point(a)) < 8_000_i64.pow(2)
                    }))
        })
    }
    pub(super) fn boarding_gap(&self, view: &PlayerView, ship: &VisibleEntityView) -> Option<u64> {
        view.own_entities
            .iter()
            .filter(|e| self.boarding.contains(&e.id) && ready(e))
            .map(|e| distance(&point(e), &point(ship)) as u64)
            .min()
    }
    pub(super) fn arriving(&self, view: &PlayerView, ship: &VisibleEntityView) -> bool {
        if self.boarding.is_empty() || Self::pressed(view, ship, &self.boarding) {
            return false;
        }
        if view.tick.saturating_sub(self.last_ferry_order) <= BOARDING_RETRY {
            return true;
        }
        // A genuine late approach survives a review. Repeatedly ordering
        // the same stalled land cohort to an empty boat never does.
        self.ferry_gap
            .zip(self.boarding_gap(view, ship))
            .is_some_and(|(old, new)| old.isqrt().saturating_sub(new.isqrt()) >= 1500)
            && (ship.action == Action::Moving
                || view
                    .own_entities
                    .iter()
                    .any(|e| self.boarding.contains(&e.id) && e.action == Action::Moving))
    }
}
