mod landing;

use std::{cmp::Reverse, collections::BTreeMap};

use empire_contracts::generated::{RegimentState, RegimentView, ResourceBundle, SimCommand};
use serde::{Deserialize, Serialize};

use super::intel::{Battle, distance, point};
use crate::{
    engine::{PlayerView, VisibleEntityView},
    regiments::config::RegimentRules,
};

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Attempt {
    strength: usize,
    retry_at: u32,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Reinforcements {
    pub(super) home_only: bool,
    attempts: BTreeMap<i32, Attempt>,
}

// Supply follows the camp, not the regiment's center or its nearest flag.
fn supplied(view: &PlayerView, camp: &VisibleEntityView) -> bool {
    let Some(id) = view.known_region_id_at(camp.x.div_euclid(1000), camp.y.div_euclid(1000)) else {
        return false;
    };
    view.regions.iter().flatten().any(|region| {
        region.id == id
            && region.owner_player_id == Some(view.player_id)
            && region.controller_player_id == Some(view.player_id)
    })
}

impl super::Controller {
    /// Called after the other deputies have settled the final batch. A
    /// deferred purchase did not test a camp exit: do not start a cooldown.
    pub(in crate::desktop_ai) fn fund_refill(
        &mut self,
        view: &PlayerView,
        rules: &RegimentRules,
        regiment_id: i32,
        stock: &ResourceBundle,
    ) -> bool {
        let funded = view
            .regiments
            .iter()
            .find(|g| g.id == regiment_id)
            .is_some_and(|g| {
                view.resolved_defs.get(&g.def_id).is_some_and(|def| {
                    // The camp can accept a partial refill. Only one place
                    // has to fit, at this seat's resolved price.
                    let due = crate::regiments::reinforce_price(def, rules.profile(g.archetype));
                    crate::economy::contains(stock, &due)
                })
            });
        if !funded {
            self.reinforcements.attempts.remove(&regiment_id);
        }
        funded
    }
}

impl Reinforcements {
    pub(super) fn reset_orders(&mut self) {
        self.attempts.clear();
    }

    pub(super) fn order(
        &mut self,
        battle: &Battle,
        rules: &RegimentRules,
        retry_ticks: u32,
    ) -> Option<SimCommand> {
        let view = battle.view;
        // Reinforcement is immediate. No growth can mean blocked exits or
        // missing supplies. Never retry such an order on a recruitment beat:
        // on Standard the retry interval and muster period are identical.
        self.attempts.retain(|id, attempt| {
            battle
                .own_regiments
                .iter()
                .any(|group| group.id == *id && group.members.len() <= attempt.strength)
        });
        let radius_sq = i64::from(rules.reinforce_radius_milli).pow(2);
        let host = |group: &RegimentView| {
            let unit = &view.resolved_defs[&group.def_id];
            view.own_entities.iter().any(|actor| {
                actor.is_complete
                    && actor.hp > 0
                    && distance(&group.center, &point(actor)) <= radius_sq
                    && view
                        .resolved_defs
                        .get(&actor.def_id)
                        .is_some_and(|def| crate::regiments::refill_site(rules, def, &group.def_id))
                    && (!self.home_only || supplied(view, actor))
                    && group.members.iter().all(|&id| {
                        view.own_entities
                            .binary_search_by_key(&(id as u32), |member| member.id)
                            .ok()
                            .map(|index| &view.own_entities[index])
                            .is_some_and(|member| {
                                member.garrisoned_in_id.is_none()
                                    && distance(&point(member), &point(actor)) <= radius_sq
                            })
                    })
                    && landing::available(view, actor, unit, rules.spawn_search_radius_tiles)
            })
        };
        let target = battle.enemies.first().map(|enemy| enemy.archetype);
        let mut candidates: Vec<_> = battle
            .own_regiments
            .iter()
            .filter(|group| {
                let missing = group.size - group.members.len() as i32;
                let Some(def) = view.resolved_defs.get(&group.def_id) else {
                    return false;
                };
                if group.id < 0
                    || missing <= 0
                    || view.refill_holds.contains(&group.id)
                    || group.state != RegimentState::Idle
                    || self.attempts.get(&group.id).is_some_and(|attempt| {
                        view.tick < attempt.retry_at || !view.desktop_recruits.is_empty()
                    })
                {
                    return false;
                }
                // The camp can refill one place, and resolved discounts
                // apply to that recruit. The engine caps the actual count.
                let price = crate::regiments::reinforce_price(def, rules.profile(group.archetype));
                view.population + def.population_cost <= view.population_cap
                    && crate::economy::contains(&view.resources, &price)
            })
            .collect();
        // Probe the best affordable order first. A visible blockage is not
        // a failed purchase: a door can reopen on the next military beat.
        candidates.sort_unstable_by_key(|group| {
            let counter = target.map_or(1000, |arch| rules.counter_permille(group.archetype, arch));
            (Reverse(counter), group.id)
        });
        let regiment = candidates.into_iter().find(|group| host(group))?;
        self.attempts.insert(
            regiment.id,
            Attempt {
                strength: regiment.members.len(),
                retry_at: view.tick.saturating_add(retry_ticks),
            },
        );
        Some(SimCommand::Reinforce {
            player_id: view.player_id,
            queued: None,
            regiment_id: regiment.id,
        })
    }
}
