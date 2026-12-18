use super::{Regiment, Regiments, center};
use crate::engine::{Entity, World};
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, RegimentArchetype, RegimentState, RegimentView,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn state<'a>(
    r: &Regiment,
    w: &World,
    members: impl Iterator<Item = &'a Entity>,
) -> RegimentState {
    let mut moving = false;
    let mut engaging = false;
    let mut charging = false;
    let mut braced = false;
    for e in members {
        engaging |= e.action == Action::Attacking
            || e.target_entity_id.is_some() && e.explicit_attack_target_id.is_some();
        moving |= e.action == Action::Moving;
        charging |= e.action == Action::Moving
            && (e.charge_ready || e.charge_dist_milli > 0)
            && (e.attack_move_target.is_some() || e.target_entity_id.is_some());
        braced |= e.bracing;
    }
    if w.tick < r.blocked_until {
        RegimentState::ChargeBlocked
    } else if let Some(state) = r.cohesion.state(r.size) {
        state
    } else if charging
        && matches!(
            r.archetype,
            RegimentArchetype::LightCavalry | RegimentArchetype::HeavyCavalry
        )
    {
        RegimentState::Charging
    } else if r.archetype == RegimentArchetype::Spear
        && !moving
        && (braced
            || matches!(
                r.stance,
                CombatStance::Defensive | CombatStance::StandGround
            ))
    {
        RegimentState::Braced
    } else if engaging {
        RegimentState::Engaged
    } else if moving {
        RegimentState::Moving
    } else {
        RegimentState::Idle
    }
}

impl Regiments {
    /// One pass over living members. A rider in a transport is absent from
    /// the map view but does not create a recruitable vacancy. Neither this
    /// nor the stock check probes hidden units or the actual spawn tiles.
    pub(crate) fn views_for(
        &self,
        w: &World,
        owner: i32,
        visible: &BTreeSet<u32>,
    ) -> (Vec<RegimentView>, BTreeSet<i32>) {
        use crate::mechanics::{chain, herd};
        let mut holds = BTreeSet::new();
        let mut herds = BTreeMap::new();
        let mut supplied = |g: &Regiment| {
            if chain::unit_cost(w, owner, &g.def_id) > chain::balance(w, owner) {
                return false;
            }
            // A seat may need mounts even when the base definition does not.
            if let Some(def) = w.definition(owner, &g.def_id)
                && let Some(cost) = herd::livestock_cost(w, owner, def)
                && cost.count > 0
            {
                let kind = cost.livestock_def_id.as_str();
                return *herds
                    .entry((kind, cost.count))
                    .or_insert_with(|| herd::can_reserve(w, owner, kind, cost.count as usize));
            }
            true
        };
        let troops = self
            .groups
            .values()
            .filter_map(|group| {
                let mut detached = false;
                let seen: Vec<_> = group
                    .living(w)
                    .filter(|e| {
                        detached |= e.garrisoned_in_id.is_some();
                        visible.contains(&e.id)
                    })
                    .collect();
                let first = seen.first()?;
                if group.owner == owner
                    && (detached
                        || group.refit_pending(w.tick)
                        || seen.len() < group.size as usize && !supplied(group))
                {
                    holds.insert(group.id as i32);
                }
                Some(RegimentView {
                    id: group.id as i32,
                    def_id: group.def_id.clone(),
                    archetype: group.archetype,
                    size: group.size,
                    formation: first.formation,
                    stance: first.stance,
                    state: state(group, w, seen.iter().copied()),
                    center: center(seen.iter().copied())?,
                    facing: first.facing_milli_deg,
                    members: seen.iter().map(|e| e.id as i32).collect(),
                })
            })
            .collect();
        (troops, holds)
    }
}
