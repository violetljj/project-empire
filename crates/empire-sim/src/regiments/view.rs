use super::{Regiment, Regiments, center};
use crate::engine::{Entity, World};
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, RegimentArchetype, RegimentState, RegimentView,
};
use std::collections::BTreeSet;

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
    pub fn views_for(&self, w: &World, visible: &BTreeSet<u32>) -> Vec<RegimentView> {
        self.groups
            .values()
            .filter_map(|group| {
                let seen: Vec<_> = group
                    .living(w)
                    .filter(|e| visible.contains(&e.id))
                    .collect();
                let first = seen.first()?;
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
            .collect()
    }
}
