use super::Regiments;
use crate::{
    engine::{Entity, World},
    math::dist_sq_big_int,
};
use empire_contracts::generated::{
    CombatStance, DiplomaticStance, EntityActionState as Action, SimCommand,
};

impl Regiments {
    /// Sample real targets after the combat phase and before pruning that tick's casualties.
    /// A hit that kills the last enemy in reach still identifies the company it belonged to.
    pub(super) fn observe_contacts(&mut self, world: &World) {
        for group in self.groups.values_mut() {
            let contact = group.living(world).find_map(|soldier| {
                let target = world.entities.get(soldier.target_entity_id?)?;
                if world.players.get(&group.owner)?.stance(target.owner_id)
                    != DiplomaticStance::Enemy
                {
                    return None;
                }
                self.membership.get(&target.id).copied()
            });
            group.contact = contact;
        }
    }
}

/// The ordinary combat system calls this only if the individual found no target of its own.
/// A company can relay a confirmed local engagement along the length of its marching file.
/// The caller still checks sight, treaties, weapon constraints and garrisons for each candidate.
pub(crate) fn shared_target(
    world: &World,
    soldier: &Entity,
    eligible: impl Fn(&Entity) -> bool,
) -> Option<u32> {
    if soldier.stance != CombatStance::Aggressive
        || soldier.guard_target_id.is_some()
        || soldier.disengaging_until.is_some()
        || soldier.garrison_order.is_some()
        || soldier.transport_landing.is_some()
        || !soldier.command_queue.is_empty()
    {
        return None;
    }
    let army = world.regiments.as_ref()?;
    let group = army.groups.get(&army.id_for(soldier.id)?)?;
    let enemy = army.groups.get(&group.contact?)?;
    let def = world.get_def_for_entity(soldier);
    let combat = def.combat.as_ref()?;
    let personal_range = combat
        .aggro_range_milli
        .max(combat.weapons.first()?.max_range_milli);
    let file_span =
        i128::from(group.size - 1) * i128::from(army.rules.profile(group.archetype).spacing_milli);
    let reach_sq = (i128::from(personal_range) + file_span).pow(2);
    enemy
        .living(world)
        .filter_map(|target| {
            let distance = dist_sq_big_int(soldier.x, soldier.y, target.x, target.y);
            (distance <= reach_sq && eligible(target)).then_some((distance, target.id))
        })
        .min()
        .map(|(_, id)| id)
}

/// Forget a company contact when an order actually starts, including orders released from queues.
pub(crate) fn clear_order_contact(world: &mut World, cmd: &SimCommand) {
    let Some(army) = world.regiments.as_mut() else {
        return;
    };
    let ids = match cmd {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::AttackGround { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. }
        | SimCommand::Guard { entity_ids, .. }
        | SimCommand::Garrison { entity_ids, .. } => entity_ids,
        _ => return,
    };
    let cease_fire = matches!(
        cmd,
        SimCommand::SetStance {
            stance: CombatStance::NoAttack,
            ..
        }
    );
    let mut handled = std::collections::BTreeSet::new();
    for &id in ids {
        if let Some(group) = army
            .membership
            .get(&id)
            .and_then(|key| army.groups.get_mut(key))
            && group.owner == cmd.player_id()
        {
            if !group.cohesion.clear()
                && handled.insert(group.id)
                && let Some(at) = super::center(group.members.iter().filter_map(|&member| {
                    world
                        .entities
                        .get(member)
                        .filter(|e| super::living(e) && e.owner_id == group.owner)
                }))
            {
                group.cohesion.order(cmd, (at.x, at.y));
            }
            group.contact = None;
            if cease_fire
                && world
                    .entities
                    .get(id)
                    .and_then(|e| world.entities.get(e.target_entity_id?))
                    .is_some_and(|target| target.owner_id != group.owner)
                && let Some(e) = world.entities.get_mut(id)
                && e.owner_id == group.owner
                && matches!(e.action, Action::Idle | Action::Attacking | Action::Moving)
            {
                e.target_entity_id = None;
                e.explicit_attack_target_id = None;
                e.replace_waypoints(Vec::new());
                e.action = if e.attack_move_target.is_some() {
                    Action::Moving
                } else {
                    Action::Idle
                };
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::regiments::tests::barracks_fixture_for;
    use empire_contracts::generated::{MapEntityPlacement, RevealMode, Vec2i};

    #[test]
    fn reserve_joins_visible_contact_and_obeys_ceasefire_and_retreat() {
        let (mut engine, _) = barracks_fixture_for(|config| {
            let mut enemy = config.players[0].clone();
            enemy.player_id = 1;
            enemy.team = 1;
            config.players.push(enemy);
            config.reveal_mode = Some(RevealMode::Visible);
            // Six tiles of individual aggro. The reserve starts ten tiles from the enemy.
            for (owner, x) in [(0, 6), (0, 15), (1, 16)] {
                config.map.placements.push(MapEntityPlacement {
                    def_id: "spearman".into(),
                    owner_id: owner,
                    tile_x: x,
                    tile_y: 15,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                });
            }
        });
        let units: Vec<_> = engine
            .world()
            .entities
            .iter()
            .filter(|e| e.def_id == "spearman")
            .map(|e| e.id)
            .collect();
        let [reserve, front, enemy]: [u32; 3] = units.try_into().unwrap();
        let target =
            |e: &crate::engine::Engine, id| e.world().entities.get(id).unwrap().target_entity_id;
        engine.step(&[]);
        assert_eq!(target(&engine, reserve), None);
        assert_eq!(target(&engine, front), Some(enemy));
        engine.step(&[]);
        assert_eq!(target(&engine, reserve), Some(enemy));

        let stance = |stance| SimCommand::SetStance {
            player_id: 0,
            queued: None,
            entity_ids: vec![reserve],
            stance,
        };
        engine.step(&[stance(CombatStance::NoAttack)]);
        assert_eq!(target(&engine, front), None);
        assert_eq!(target(&engine, reserve), None);
        engine.step(&[stance(CombatStance::Aggressive)]);
        engine.step(&[]);
        assert_eq!(target(&engine, reserve), Some(enemy));
        engine.step(&[SimCommand::Move {
            player_id: 0,
            queued: None,
            entity_ids: vec![front],
            target: Vec2i { x: 3500, y: 14500 },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        }]);
        for _ in 0..3 {
            assert_eq!(target(&engine, reserve), None);
            assert_eq!(target(&engine, front), None);
            engine.step(&[]);
        }
    }
}
