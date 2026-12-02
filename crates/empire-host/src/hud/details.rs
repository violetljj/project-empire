use empire_contracts::generated::{
    DesktopHudCarry, DesktopHudIdle, DesktopHudInspect, DesktopHudTask, EngagementForecast,
    EntityActionState, EntityKind,
};
use empire_sim::engine::{PlayerView, VisibleEntityView};

use crate::{
    input::{BattlefieldContext, frame::Frame},
    runner::WorldView,
};

pub(super) fn has_town_center(view: &PlayerView) -> bool {
    view.own_entities.iter().any(|entity| {
        entity.is_complete
            && entity.hp > 0
            && entity.action != EntityActionState::Dead
            && view.resolved_defs.get(&entity.def_id).is_some_and(|def| {
                def.kind == EntityKind::Building && def.tags.iter().any(|tag| tag == "town_center")
            })
    })
}

/// Only a single selected friendly regiment and a currently visible enemy give an unambiguous forecast.
pub(super) fn engagement_forecast(
    frame: &WorldView,
    player: &PlayerView,
    selected: &[&VisibleEntityView],
    hovered_id: Option<u32>,
) -> Option<EngagementForecast> {
    let target = hovered_id?;
    let enemy = player
        .visible_enemies
        .iter()
        .find(|e| e.id == target)?
        .regiment_id?;
    let own = selected
        .first()
        .filter(|e| e.owner_id == player.player_id)?
        .regiment_id?;
    if !selected.iter().all(|e| e.regiment_id == Some(own)) {
        return None;
    }
    let by_id = |id| player.regiments.iter().find(|regiment| regiment.id == id);
    Some(empire_sim::regiments::forecast::forecast(
        frame.regiment_rules.as_deref()?,
        by_id(own)?,
        by_id(enemy)?,
    ))
}

pub(super) fn inspect(
    view: &PlayerView,
    selected: &[&VisibleEntityView],
) -> Option<DesktopHudInspect> {
    let [entity] = selected else {
        return None;
    };
    if entity.owner_id != view.player_id
        || entity.hp <= 0
        || entity.action == EntityActionState::Dead
    {
        return None;
    }
    let def = view.resolved_defs.get(&entity.def_id)?;
    if def.kind != EntityKind::Unit {
        return None;
    }
    let weapon = def
        .combat
        .as_ref()
        .and_then(|combat| combat.weapons.first());
    let attack = weapon.map(|weapon| {
        // Match the browser inspector's physical total from the resolved damage channels.
        ["melee", "pierce", "fire"]
            .into_iter()
            .filter_map(|class| weapon.damage_by_class.get(class).copied())
            .filter(|&damage| damage > 0)
            .fold(0, i32::saturating_add)
    });
    let armor = |class| {
        def.health
            .as_ref()
            .and_then(|health| health.armor_by_class.get(class))
            .copied()
            .unwrap_or_default()
    };
    let carry = entity
        .carry_type
        .zip(def.gatherer.as_ref())
        .and_then(|(resource, gatherer)| {
            (entity.carry_amount > 0).then_some(DesktopHudCarry {
                resource,
                amount: entity.carry_amount,
                capacity: gatherer.carry_capacity,
            })
        });
    Some(DesktopHudInspect {
        attack,
        melee_armor: armor("melee"),
        pierce_armor: armor("pierce"),
        range: weapon.map(|weapon| weapon.max_range_milli),
        speed_milli: def
            .locomotion
            .as_ref()
            .map(|move_def| move_def.speed_milli_per_tick),
        carry,
        task: task(entity),
    })
}

fn task(entity: &VisibleEntityView) -> Option<DesktopHudTask> {
    use DesktopHudTask as Task;
    use EntityActionState as Action;

    if entity.garrisoned_in_id.is_some() {
        return Some(Task::Garrison);
    }
    Some(match entity.action {
        Action::Idle => Task::Idle,
        Action::Gathering | Action::Returning => Task::Gather,
        Action::Building => Task::Build,
        Action::Repairing => Task::Repair,
        Action::Attacking => Task::Attack,
        Action::Moving => Task::Move,
        Action::Trading | Action::Packing | Action::Unpacking | Action::Dead => return None,
    })
}

pub(super) fn idle_counts(frame: &WorldView, view: &PlayerView) -> DesktopHudIdle {
    let context = BattlefieldContext::default();
    let input = Frame::new(frame, &context);
    let mut result = DesktopHudIdle {
        villagers: 0,
        military: 0,
    };
    let idle_units = frame
        .entities
        .iter()
        .filter(|entity| entity.owner_id == view.player_id)
        .map(|entity| input.entity(entity))
        .filter(|actor| actor.live() && actor.kind() == EntityKind::Unit && actor.idle());
    for actor in idle_units {
        result.villagers += i32::from(actor.tags("villager"));
        result.military += i32::from(actor.tags("military"));
    }
    result
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use empire_contracts::generated::ResourceType;

    use super::*;

    #[test]
    fn single_own_unit_inspect_uses_resolved_values_and_current_task() {
        let (host, _) = crate::blackwood::spawn(
            include_bytes!("../../../empire-client/src/host/registry.generated.json"),
            crate::SimSpeed::Normal,
            true,
        )
        .expect("built-in Blackwood host");
        let frame = host.sample_view().current;
        let mut view = frame.player_view.as_deref().expect("local seat").clone();
        let mut worker = view
            .own_entities
            .iter()
            .find(|entity| entity.def_id == "villager")
            .expect("opening villager")
            .clone();
        let def = Arc::make_mut(&mut view.resolved_defs)
            .get_mut(&worker.def_id)
            .expect("resolved villager definition");
        let weapon = &mut def.combat.as_mut().expect("villager combat").weapons[0];
        weapon.damage_by_class = [
            ("melee".into(), 9),
            ("fire".into(), 2),
            ("cavalry".into(), 99),
        ]
        .into_iter()
        .collect();
        weapon.max_range_milli = 1_750;
        let armor = &mut def.health.as_mut().expect("villager health").armor_by_class;
        armor.insert("melee".into(), 4);
        armor.insert("pierce".into(), 5);
        def.locomotion
            .as_mut()
            .expect("villager locomotion")
            .speed_milli_per_tick = 137;
        def.gatherer
            .as_mut()
            .expect("villager gathering")
            .carry_capacity = 21;
        worker.carry_type = Some(ResourceType::Wood);
        worker.carry_amount = 7;
        worker.action = EntityActionState::Gathering;

        assert_eq!(
            inspect(&view, &[&worker]),
            Some(DesktopHudInspect {
                attack: Some(11),
                melee_armor: 4,
                pierce_armor: 5,
                range: Some(1_750),
                speed_milli: Some(137),
                carry: Some(DesktopHudCarry {
                    resource: ResourceType::Wood,
                    amount: 7,
                    capacity: 21,
                }),
                task: Some(DesktopHudTask::Gather),
            }),
        );
        let mut other = worker.clone();
        other.owner_id = view.player_id + 1;
        assert_eq!(inspect(&view, &[&worker, &other]), None);
        assert_eq!(inspect(&view, &[&other]), None);
    }
}
