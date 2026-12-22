use empire_contracts::generated::{
    DiplomaticStance, EntityDef, EntityKind, ResourceType, SimCommand, Vec2i,
};

use super::{
    context_target::{Action, Prayer, Target, Work, adjacent_wall_seats, economic, monk},
    frame::{Actor, Frame},
    targeting::{ids, land, move_order, rally},
};

use super::context_target::free_seats;

/// Cursor intent supplied to the renderer and the native window.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum BattlefieldCursor {
    #[default]
    Default,
    Pan,
    Attack,
    Chop,
    Mine,
    Gather,
    Fish,
    Build,
    Repair,
    Garrison,
    Escort,
    CounterAttack,
    Trade,
    Heal,
    Convert,
    Rally,
    Land,
    Move,
    Invalid,
    Flare,
    Deposit,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum TargetOrder {
    #[default]
    Context,
    AttackMove,
    AttackGround,
    Patrol,
    DeployLine,
    Rally,
    LandTransport,
    Flare,
}

pub fn rally_capable(actor: Actor<'_>) -> bool {
    actor.kind() == EntityKind::Building
        && actor.complete()
        && (actor.tags("castle")
            || actor
                .def
                .and_then(|def| def.production.as_ref())
                .is_some_and(|production| !production.trainable_ids.is_empty()))
}

pub fn attack_ground_capable(actor: Actor<'_>) -> bool {
    actor.def.is_some_and(ground_weapon)
}

pub(crate) fn ground_weapon(def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit
        && def.tags.iter().any(|tag| tag == "siege")
        && def.combat.as_ref().is_some_and(|combat| {
            combat.weapons.iter().any(|weapon| {
                weapon.splash_radius_milli > 0 && weapon.projectile_speed_milli_per_tick > 0
            })
        })
}

pub fn loaded_transport(actor: Actor<'_>) -> bool {
    actor.kind() == EntityKind::Unit && actor.tags("transport") && actor.passengers() > 0
}

fn countered(target: Actor<'_>, units: &[Actor<'_>]) -> bool {
    if target.kind() != EntityKind::Unit || !target.tags("military") {
        return false;
    }
    let Some(weapon) = target
        .def
        .and_then(|def| def.combat.as_ref())
        .and_then(|combat| combat.weapons.first())
    else {
        return false;
    };
    let (mut exposed, mut soldiers) = (0, 0);
    for unit in units {
        let Some(def) = unit.def.filter(|_| unit.tags("military")) else {
            continue;
        };
        let Some(health) = def
            .health
            .as_ref()
            .filter(|_| def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty()))
        else {
            continue;
        };
        soldiers += 1;
        if unit.mounted() && weapon.projectile_speed_milli_per_tick == 0 {
            continue;
        }
        let (mut base, mut bonus) = (0, 0);
        for (class, attack) in &weapon.damage_by_class {
            let armor = health.armor_by_class.get(class);
            let channel = (*attack - armor.copied().unwrap_or(0)).max(0);
            if matches!(class.as_str(), "melee" | "pierce" | "fire") {
                base += channel;
            } else if armor.is_some() {
                bonus += channel;
            }
        }
        if (base + bonus).max(1) * 2 >= base.max(1) * 3 {
            exposed += 1;
        }
    }
    exposed * 2 > soldiers
}

pub fn cursor(
    frame: &Frame<'_>,
    selected: &[Actor<'_>],
    hit: Option<Actor<'_>>,
    ground: Option<Vec2i>,
    mode: TargetOrder,
    shift: bool,
) -> BattlefieldCursor {
    use BattlefieldCursor as C;
    if !frame.can_submit() {
        return C::Default;
    }
    match mode {
        TargetOrder::AttackMove | TargetOrder::AttackGround | TargetOrder::Patrol => {
            return C::Attack;
        }
        TargetOrder::Rally => return C::Rally,
        TargetOrder::DeployLine => return C::Move,
        TargetOrder::Flare => return C::Flare,
        _ => {}
    }
    let units: Vec<_> = selected
        .iter()
        .copied()
        .filter(|actor| actor.kind() == EntityKind::Unit)
        .collect();
    let loaded = units.iter().copied().any(loaded_transport);
    let hit = hit.filter(|actor| actor.live());
    let land = landing(frame, hit, ground, mode == TargetOrder::LandTransport);
    if mode == TargetOrder::LandTransport {
        return if loaded && land.is_some() {
            C::Land
        } else {
            C::Invalid
        };
    }
    if units.is_empty() {
        return if selected.iter().copied().any(rally_capable) {
            C::Rally
        } else {
            C::Default
        };
    }
    if loaded && land.is_some() {
        return C::Land;
    }
    let Some(hit) = hit else {
        return C::Move;
    };
    let target = Target::new(hit, frame);
    match target.choose(&units, shift, true) {
        Action::Trade => C::Trade,
        Action::Escort => C::Escort,
        Action::Repair => C::Repair,
        Action::Garrison => {
            if free_seats(hit) > 0 || (hit.tags("wall") && adjacent_wall_seats(frame, hit)) {
                C::Garrison
            } else {
                C::Invalid
            }
        }
        Action::Work(Work::Build) => C::Build,
        // A complete target rejects direct resident gathering / delivery.
        // Other selected actors can still work (e.g. a fishing boat). Keep
        // submission intact so an attempted click gets the simulation reason.
        Action::Work(Work::Gather | Work::Deposit)
            if !units
                .iter()
                .any(|unit| !unit.managed_resident() && economic(*unit, hit).is_some()) =>
        {
            C::Invalid
        }
        Action::Work(Work::Deposit) => C::Deposit,
        Action::Work(Work::Gather) => {
            if hit.tags("fish") {
                C::Fish
            } else {
                resource_cursor(hit)
            }
        }
        Action::Prayer(Prayer::Heal) => C::Heal,
        Action::Prayer(_) => C::Convert,
        Action::Attack if target.outward == DiplomaticStance::Enemy && countered(hit, &units) => {
            C::CounterAttack
        }
        Action::Attack
            if target.threatening()
                || matches!(hit.kind(), EntityKind::Unit | EntityKind::Building) =>
        {
            C::Attack
        }
        Action::Attack | Action::Move => C::Move,
    }
}

fn resource_cursor(hit: Actor<'_>) -> BattlefieldCursor {
    match hit
        .def
        .and_then(|def| def.resource_node.as_ref())
        .map(|node| node.resource_type)
    {
        Some(ResourceType::Wood) => BattlefieldCursor::Chop,
        Some(ResourceType::Gold | ResourceType::Stone) => BattlefieldCursor::Mine,
        _ => BattlefieldCursor::Gather,
    }
}

pub(super) fn landing(
    frame: &Frame<'_>,
    hit: Option<Actor<'_>>,
    ground: Option<Vec2i>,
    explicit: bool,
) -> Option<Vec2i> {
    let target = if explicit {
        ground
    } else if let Some(hit) = hit {
        if hit.tags("ship") {
            return None;
        }
        Some(Vec2i {
            x: hit.view.x,
            y: hit.view.y,
        })
    } else {
        ground
    }?;
    frame
        .is_landing_ground(target.x, target.y, explicit)
        .then_some(target)
}

pub fn context_orders(
    frame: &Frame<'_>,
    selected: &[Actor<'_>],
    hit: Option<Actor<'_>>,
    ground: Option<Vec2i>,
    shift: bool,
) -> Vec<SimCommand> {
    let player_id = frame.local_id();
    let hit = hit.filter(|actor| actor.live());
    if selected
        .iter()
        .all(|actor| actor.kind() == EntityKind::Building)
    {
        return rally(frame, selected, hit, ground).into_iter().collect();
    }
    let Some(ground) = ground else {
        return Vec::new();
    };
    let mut units: Vec<_> = selected
        .iter()
        .copied()
        .filter(|actor| actor.kind() == EntityKind::Unit)
        .collect();
    let mut commands = Vec::new();
    if let Some(point) = landing(frame, hit, Some(ground.clone()), false) {
        commands = land(player_id, &units, point);
        units.retain(|actor| !loaded_transport(*actor));
    }
    if units.is_empty() {
        return commands;
    }
    let queued = Some(shift);
    let Some(hit) = hit else {
        commands.push(move_order(
            player_id,
            ids(&units),
            ground,
            false,
            shift,
            None,
            None,
        ));
        return commands;
    };
    let target = Target::new(hit, frame);
    let target_entity_id = hit.view.id;
    let action = target.choose(&units, shift, false);
    let eligible = units
        .iter()
        .filter(|actor| {
            if matches!(action, Action::Work(_)) {
                economic(**actor, hit).is_some()
            } else if matches!(action, Action::Prayer(_)) {
                monk(**actor, &target).is_some_and(|prayer| prayer != Prayer::Convert)
            } else {
                target.allows(action, **actor)
            }
        })
        .map(|actor| actor.view.id);
    let entity_ids = if action == Action::Garrison && !hit.tags("wall") {
        eligible.take(free_seats(hit) as usize).collect::<Vec<_>>()
    } else {
        eligible.collect()
    };
    if entity_ids.is_empty() {
        return commands;
    }
    commands.push(match action {
        Action::Trade => SimCommand::Trade {
            player_id,
            entity_ids,
            target_market_id: target_entity_id as i32,
            queued: None,
        },
        Action::Escort => SimCommand::Guard {
            player_id,
            entity_ids,
            target_entity_id,
            queued: None,
        },
        Action::Repair => SimCommand::Repair {
            player_id,
            entity_ids,
            target_entity_id,
            queued,
        },
        Action::Garrison => SimCommand::Garrison {
            player_id,
            entity_ids,
            building_id: target_entity_id,
            queued: None,
        },
        Action::Work(_) | Action::Prayer(_) => SimCommand::Gather {
            player_id,
            entity_ids,
            resource_entity_id: target_entity_id,
            queued,
        },
        Action::Attack => SimCommand::AttackTarget {
            player_id,
            entity_ids,
            target_entity_id,
            queued,
        },
        Action::Move => move_order(player_id, entity_ids, ground, false, shift, None, None),
    });
    commands
}
