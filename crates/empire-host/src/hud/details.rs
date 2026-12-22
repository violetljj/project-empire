use empire_contracts::generated::{
    DesktopHudCarry, DesktopHudGround, DesktopHudIdle, DesktopHudInspect, DesktopHudStock,
    DesktopHudTask, EngagementForecast, EntityActionState, EntityDef, EntityKind, ResourceType,
};
use empire_sim::engine::{PlayerView, VisibleEntityView};

use crate::{
    input::{BattlefieldContext, frame::Frame},
    runner::WorldView,
};

/// A remembered marker is not current intelligence. Residents work at posts:
/// the raw gathering slots on a wild boar or an oak are not their job slots.
pub(super) fn survey_node(
    view: &PlayerView,
    entity: &VisibleEntityView,
    def: &EntityDef,
    managed: bool,
) -> (Option<DesktopHudStock>, Option<DesktopHudGround>) {
    let (x, y) = (entity.x.div_euclid(1000), entity.y.div_euclid(1000));
    if def.kind != EntityKind::Resource || !view.is_visible(x, y) {
        return (None, None);
    }
    let ground = managed.then(|| {
        let district = view
            .known_region_id_at(x, y)
            .and_then(|id| view.regions.as_ref()?.iter().find(|r| r.id == id));
        DesktopHudGround {
            blocks_movement: def.footprint.blocks_movement,
            region_id: district.map(|r| r.id.clone()),
            flag_distance_milli: district.and_then(|r| {
                let tile = &r.capture_tile;
                i32::try_from(empire_sim::math::dist_milli(
                    entity.x,
                    entity.y,
                    tile.x * 1000 + 500,
                    tile.y * 1000 + 500,
                ))
                .ok()
            }),
        }
    });
    let stock = def.resource_node.as_ref().and_then(|node| {
        let direct = !managed || def.tags.iter().any(|t| t == "fish");
        if !direct && !matches!(node.resource_type, ResourceType::Gold | ResourceType::Stone) {
            return None;
        }
        let remaining = entity.resource_remaining?.max(0);
        Some(DesktopHudStock {
            resource: node.resource_type,
            remaining,
            max_gatherers: if direct { node.max_gatherers } else { 0 },
            deposit_rate_pct: def
                .gather_rate_multiplier_pct
                .filter(|&n| !direct && remaining > 0 && n > 100),
        })
    });
    (stock, ground)
}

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
    frame: &WorldView,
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
        task: task(frame, entity),
    })
}

fn task(frame: &WorldView, entity: &VisibleEntityView) -> Option<DesktopHudTask> {
    use DesktopHudTask as Task;
    use EntityActionState as Action;

    if entity.garrisoned_in_id.is_some() {
        return Some(Task::Garrison);
    }
    // The city dossier already shows the resident's assignment. Standing
    // at a workplace must not add a contradictory “waiting” order beside it.
    if entity.action == Action::Idle
        && frame
            .city_entities
            .get(&entity.id)
            .is_some_and(|c| c.resident_state.is_some())
    {
        return None;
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
    fn idle_count_cycle_and_group_skip_a_resident_working_in_place() {
        use crate::input::Selection;
        use empire_contracts::generated::ResidentState;

        let (host, _) = crate::blackwood::spawn(
            crate::blackwood::TEST_REGISTRY,
            crate::SimSpeed::Normal,
            true,
        )
        .unwrap();
        let mut frame = (*host.sample_view().current).clone();
        let seat = Arc::make_mut(frame.player_view.as_mut().unwrap());
        let mut workers = Vec::new();
        for unit in &mut seat.own_entities {
            unit.queued_waypoints = true;
            if unit.def_id == "villager" && workers.len() < 2 {
                unit.action = EntityActionState::Idle;
                unit.queued_waypoints = false;
                workers.push(unit.id);
            }
        }
        let [busy, free] = workers[..] else {
            panic!("two starting villagers")
        };
        for (id, state) in [(busy, ResidentState::Working), (free, ResidentState::Idle)] {
            frame.city_entities.entry(id).or_default().resident_state = Some(state);
        }
        let seat = frame.player_view.as_ref().unwrap();
        let worker = seat.own_entities.iter().find(|e| e.id == busy).unwrap();
        assert_eq!(idle_counts(&frame, seat).villagers, 1);
        assert_eq!(inspect(&frame, seat, &[worker]).unwrap().task, None);
        let context = BattlefieldContext::default();
        let input = Frame::new(&frame, &context);
        let mut selection = Selection::default();
        assert!(selection.select_next_idle(&input, |a| a.tags("villager")));
        assert_eq!(selection.ids.first(), Some(&free));
        selection.clear();
        selection.select_all(&input, |a| a.idle() && a.tags("villager"));
        assert_eq!(selection.ids, std::collections::BTreeSet::from([free]));

        // No ledger: legacy workers are still judged by their current order.
        frame.city_entities.clear();
        assert_eq!(idle_counts(&frame, seat).villagers, 2);
        assert_eq!(task(&frame, worker), Some(DesktopHudTask::Idle));
    }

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
            inspect(&frame, &view, &[&worker]),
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
        assert_eq!(inspect(&frame, &view, &[&worker, &other]), None);
        assert_eq!(inspect(&frame, &view, &[&other]), None);
    }
}
