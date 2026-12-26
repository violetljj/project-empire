use std::collections::BTreeSet;

use empire_contracts::{
    generated::{
        AbilityDef, AbilityDefEffects, AgeBranchDefFocus, AgeDef, AgeId, EntityActionState,
        EntityKind, ResourceBundle, RoyalEdictDef, RoyalEdictDefEffects, SimCommand, SimEvent,
        Vec2i,
    },
    map::MapEntityPlacement,
};
use serde::Deserialize;

use crate::{
    engine::{Entity, Player, World},
    math::milli_to_tile,
    nav::{TravelProfile, clear_sweep},
};

const AGES: [AgeId; 4] = [AgeId::Dark, AgeId::Feudal, AgeId::Castle, AgeId::Imperial];

pub(super) fn age_id(age: AgeId) -> &'static str {
    match age {
        AgeId::Dark => "dark",
        AgeId::Feudal => "feudal",
        AgeId::Castle => "castle",
        AgeId::Imperial => "imperial",
    }
}

pub fn add_prestige(player: &mut Player, prestige: i32) {
    player.prestige = (player.prestige + prestige).clamp(0, 100);
}

pub fn ability_effects(world: &World, entity: &Entity) -> Option<AbilityDefEffects> {
    if entity.active_ability_ticks == 0 {
        return None;
    }
    let ability = world.table_row("abilities", entity.active_ability_id.as_deref()?)?;
    AbilityDefEffects::deserialize(&ability["effects"]).ok()
}

pub fn edict_effects(world: &World, owner: i32) -> Option<RoyalEdictDefEffects> {
    let player = world.players.get(&owner)?;
    if player.active_edict_ticks == 0 {
        return None;
    }
    let edict = world.table_row("edicts", player.active_edict_id.as_deref()?)?;
    RoyalEdictDefEffects::deserialize(&edict["effects"]).ok()
}

pub fn edict_gold_income(world: &World, owner: i32, base_gold: i32) -> i32 {
    let bonus = edict_effects(world, owner).map_or(0, |effect| effect.gold_income_multiplier_pct);
    (i64::from(base_gold) * (100 + i64::from(bonus)) / 100) as i32
}

fn grant_resources(player: &mut Player, gift: Option<ResourceBundle>) {
    if let Some(gift) = gift {
        player.resources.food += gift.food;
        player.resources.wood += gift.wood;
        player.resources.gold += gift.gold;
        player.resources.stone += gift.stone;
    }
}

fn town_center(world: &World, owner: i32) -> Option<u32> {
    world
        .entities
        .iter()
        .find(|e| {
            e.owner_id == owner
                && e.is_complete
                && e.action != EntityActionState::Dead
                && world
                    .get_def_for_entity(e)
                    .tags
                    .iter()
                    .any(|tag| tag == "town_center")
        })
        .map(|e| e.id)
}

fn grant_units<'a>(
    world: &mut World,
    owner: i32,
    home: Option<u32>,
    stacks: impl Iterator<Item = (&'a str, i32)>,
    fallback: Option<&str>,
) {
    let Some(home) = home.and_then(|id| world.entities.get(id)) else {
        return;
    };
    let (cx, cy) = (milli_to_tile(home.x), milli_to_tile(home.y));
    let player = &world.players[&owner];
    let team = player.team;
    let disabled: BTreeSet<_> = world
        .table_row("civilizations", &player.civ_id)
        .and_then(|civ| civ["disabledEntityIds"].as_array())
        .into_iter()
        .flatten()
        .filter_map(|id| id.as_str().map(str::to_owned))
        .collect();
    let mut occupied: BTreeSet<_> = world
        .entities
        .iter()
        .filter(|e| e.action != EntityActionState::Dead && e.garrisoned_in_id.is_none())
        .map(|e| world.nav.index(milli_to_tile(e.x), milli_to_tile(e.y)))
        .collect();
    for (id, count) in stacks {
        let def_id = if disabled.contains(id) {
            fallback
        } else {
            Some(id)
        };
        let Some(def_id) = def_id.filter(|id| !disabled.contains(*id)) else {
            continue;
        };
        let Some(def) = world
            .definition(owner, def_id)
            .filter(|def| def.kind == EntityKind::Unit)
        else {
            continue;
        };
        let profile = TravelProfile {
            mask: def.footprint.passability_mask,
            team: Some(team),
            radius: def.footprint.radius_milli.unwrap_or_default(),
            excluded_tiles: None,
        };
        let mut remaining = count;
        let (width, height) = (world.map.width, world.map.height);
        'rings: for ring in 1..width.max(height) {
            for y in (cy - ring).max(0)..=(cy + ring).min(height - 1) {
                for x in (cx - ring).max(0)..=(cx + ring).min(width - 1) {
                    if remaining == 0 {
                        break 'rings;
                    }
                    if (x - cx).abs().max((y - cy).abs()) != ring {
                        continue;
                    }
                    let tile = world.nav.index(x, y);
                    let point = Vec2i {
                        x: x * 1_000 + 500,
                        y: y * 1_000 + 500,
                    };
                    if occupied.contains(&tile) || !clear_sweep(&world.nav, &point, &point, profile)
                    {
                        continue;
                    }
                    let placement = MapEntityPlacement {
                        def_id: def_id.into(),
                        owner_id: owner,
                        tile_x: x,
                        tile_y: y,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    };
                    if world.spawn_entity_at_tile(&placement, true).is_ok() {
                        occupied.insert(tile);
                        remaining -= 1;
                    }
                }
            }
        }
    }
    world.recompute_populations();
}

pub fn apply_age_branch(
    world: &mut World,
    owner: i32,
    age: AgeId,
    branch: Option<&str>,
    reward_site: Option<u32>,
) {
    let Some(player) = world.players.get(&owner) else {
        return;
    };
    if !AGES.windows(2).any(|pair| pair == [player.age, age]) {
        return;
    }
    let Some(age_def) = world
        .table_row("ages", age_id(age))
        .and_then(|row| AgeDef::deserialize(row).ok())
    else {
        return;
    };
    let focus = if world
        .table_row("civilizations", &player.civ_id)
        .and_then(|civ| civ["aiPreferredStrategy"].as_str())
        == Some("boom_eco")
    {
        AgeBranchDefFocus::Economy
    } else {
        AgeBranchDefFocus::Military
    };
    let selected = age_def
        .branches
        .iter()
        .find(|item| Some(item.id.as_str()) == branch)
        .or_else(|| age_def.branches.iter().find(|item| item.focus == focus))
        .or_else(|| age_def.branches.first());
    let player = world.players.get_mut(&owner).expect("seat exists");
    if let Some(selected) = selected {
        player
            .chosen_age_branches
            .insert(age_id(age).into(), selected.id.clone());
    }
    player.score += 500;
    world
        .set_age(owner, age)
        .expect("age comes from the validated registry");
    let player = world.players.get_mut(&owner).expect("seat exists");
    add_prestige(player, 15);
    let Some(selected) = selected else { return };
    grant_resources(player, selected.grant_resources.clone());
    let origin = reward_site.or_else(|| town_center(world, owner));
    let point = origin
        .and_then(|id| world.entities.get(id))
        .map(|e| (e.x, e.y));
    grant_units(
        world,
        owner,
        origin,
        selected
            .grant_units
            .iter()
            .map(|stack| (stack.def_id.as_str(), stack.count)),
        selected.fallback_unit_def_id.as_deref(),
    );
    world.events.push(SimEvent::CivBonusTriggered {
        tick: world.tick,
        player_id: owner,
        title: selected.display_name.clone(),
        detail: selected.description.clone(),
        x: point.map(|p| p.0),
        y: point.map(|p| p.1),
    });
}

fn enact_edict(world: &mut World, owner: i32, edict_id: &str) {
    let Some(edict) = world
        .table_row("edicts", edict_id)
        .and_then(|row| RoyalEdictDef::deserialize(row).ok())
    else {
        return;
    };
    let player = world.players.get_mut(&owner).expect("seat exists");
    if player.active_edict_id.is_some()
        || player.edict_cooldown_ticks != 0
        || player.prestige < edict.prestige_cost
    {
        return;
    }
    add_prestige(player, -edict.prestige_cost);
    player.active_edict_id = Some(edict.id.clone());
    player.active_edict_ticks = edict.duration_ticks;
    player.edict_cooldown_ticks = edict.cooldown_ticks;
    grant_resources(player, edict.grant_resources);
    let center = town_center(world, owner);
    let point = center
        .and_then(|id| world.entities.get(id))
        .map(|e| (e.x, e.y));
    grant_units(
        world,
        owner,
        center,
        edict
            .spawn_units_at_tc
            .iter()
            .map(|stack| (stack.def_id.as_str(), stack.count)),
        None,
    );
    world.events.push(SimEvent::EdictEnacted {
        tick: world.tick,
        player_id: owner,
        edict_id: edict.id,
        label: edict.display_name,
        x: point.map(|p| p.0),
        y: point.map(|p| p.1),
    });
}

fn activate(world: &mut World, owner: i32, entity_ids: &[u32], ability_id: &str) {
    let Some(ability) = world
        .table_row("abilities", ability_id)
        .and_then(|row| AbilityDef::deserialize(row).ok())
    else {
        return;
    };
    let mut first = None;
    for &id in entity_ids {
        let Some(unit) = world.entities.get(id).filter(|u| {
            u.owner_id == owner
                && u.action != EntityActionState::Dead
                && u.hp > 0
                && u.ability_cooldown_ticks == 0
        }) else {
            continue;
        };
        let def = world.get_def_for_entity(unit);
        if def.kind != EntityKind::Unit
            || !(ability.applies_to_def_ids.contains(&def.id)
                || ability
                    .applies_to_tags
                    .iter()
                    .any(|tag| def.tags.contains(tag)))
        {
            continue;
        }
        let charge = ability.effects.charge_instant && !def.tags.iter().any(|t| t == "no_charge");
        let unit = world.entities.get_mut(id).expect("unit is still present");
        unit.active_ability_id = Some(ability.id.clone());
        unit.active_ability_ticks = ability.duration_ticks;
        unit.ability_cooldown_ticks = ability.cooldown_ticks;
        if charge {
            unit.charge_ready = true;
            unit.charge_dist_milli = 0;
        }
        first.get_or_insert((id, unit.x, unit.y));
    }
    if let Some((entity_id, x, y)) = first {
        world.events.push(SimEvent::AbilityActivated {
            tick: world.tick,
            player_id: owner,
            entity_id,
            ability_id: ability.id,
            label: ability.display_name,
            x,
            y,
        });
    }
}

pub(super) fn command(world: &mut World, command: &SimCommand) -> bool {
    let player = command.player_id();
    match command {
        SimCommand::UseAbility {
            entity_ids,
            ability_id,
            ..
        } => activate(world, player, entity_ids, ability_id),
        SimCommand::EnactEdict { edict_id, .. } => enact_edict(world, player, edict_id),
        _ => return false,
    }
    true
}

pub(super) fn step(world: &mut World) {
    for p in world.players.values_mut() {
        if !p.defeated && (world.tick + 1).is_multiple_of(60) {
            add_prestige(p, 1)
        }
        if p.active_edict_ticks != 0 {
            p.active_edict_ticks -= 1;
            if p.active_edict_ticks == 0 {
                p.active_edict_id = None
            }
        }
        p.edict_cooldown_ticks = (p.edict_cooldown_ticks - 1).max(0);
    }
    // Only units can activate abilities, including ones converted since activation.
    world.entities.for_each_unit_or_building(|e| {
        if e.active_ability_ticks != 0 {
            e.active_ability_ticks -= 1;
            if e.active_ability_ticks == 0 {
                e.active_ability_id = None
            }
        }
        e.ability_cooldown_ticks = (e.ability_cooldown_ticks - 1).max(0);
    });
}
