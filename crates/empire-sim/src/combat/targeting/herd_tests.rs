use super::*;
use crate::{
    combat::{
        hit::{Feedback, Hit, deal_damage, settle_regiment_impacts},
        orders,
    },
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    mechanics,
};
use empire_contracts::{
    generated::{RevealMode, RulesetId, SimCommand},
    map::MapEntityPlacement,
};
use serde_json::Value;
use std::sync::Arc;

fn pasture() -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.player_starts.clear();
    config.map.placements.clear();
    config.players[0].civ_id = "steppe_khanate".into();
    let mut rival = config.players[0].clone();
    rival.player_id = 1;
    rival.team = 1;
    rival.civ_id = "frostwolf_jarldom".into();
    config.players.push(rival);
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    for (owner, player) in &mut engine.world_mut().players {
        player.diplomacy.insert(1 - *owner, DiplomaticStance::Enemy);
    }
    engine
}

fn spawn(world: &mut World, def: &str, owner: i32, x: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: owner,
                tile_x: x,
                tile_y: 9,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

fn attack(world: &World, id: u32) -> Attack<'_> {
    let attacker = world.entities.get(id).unwrap();
    let def = world.get_def_for_entity(attacker);
    Attack {
        attacker,
        def,
        owner: &world.players[&attacker.owner_id],
        weapon: &def.combat.as_ref().unwrap().weapons[0],
        can_chase: def.locomotion.is_some(),
    }
}

#[test]
fn a_stolen_horse_is_not_a_screen_against_archers_or_town_fire() {
    let mut engine = pasture();
    let world = engine.world_mut();
    let town = spawn(world, "town_center", 0, 5);
    let archer = spawn(world, "archer", 0, 9);
    let horse = spawn(world, "steppe_herd_horse", 0, 10);
    let raider = spawn(world, "militia", 1, 11);
    world.change_entity_owner(horse, 1);
    world.update_fog();
    let mut frame = CombatFrame::default();
    frame.begin(world);
    for id in [town, archer] {
        let shot = attack(world, id);
        assert_eq!(shot.nearest(world, &frame, None, None), Some(raider));
        assert!(!shot.can_target(world, &frame, world.entities.get(horse).unwrap(), false));
    }
    assert_eq!(
        attack(world, town).nearest_turret_target(world, &frame),
        Some(raider)
    );
    assert!(orders::handle(
        world,
        &SimCommand::AttackTarget {
            player_id: 0,
            entity_ids: vec![archer],
            target_entity_id: horse,
            queued: None,
        }
    ));
    assert_eq!(
        world
            .entities
            .get(archer)
            .unwrap()
            .explicit_attack_target_id,
        Some(horse)
    );
    assert!(attack(world, archer).can_target(
        world,
        &frame,
        world.entities.get(horse).unwrap(),
        true
    ));
    world.change_entity_owner(horse, 0);
    assert!(!attack(world, archer).can_target(
        world,
        &frame,
        world.entities.get(horse).unwrap(),
        true
    ));
}

#[test]
fn killing_stock_is_not_a_saga_deed_or_a_battle_kill_but_soldiers_still_count() {
    let mut engine = pasture();
    let world = engine.world_mut();
    let sheep = spawn(world, "steppe_herd_sheep", 0, 8);
    let soldier = spawn(world, "militia", 0, 9);
    let source = spawn(world, "militia", 1, 10);
    world.update_fog();
    let mut frame = CombatFrame::default();
    frame.begin(world);
    let mut hit = |world: &mut World, id| {
        let mut feedback = Feedback::default();
        deal_damage(
            world,
            &mut frame,
            &mut feedback,
            Hit {
                target_id: id,
                source_id: Some(source),
                owner_id: 1,
                damage: 5000,
                bonus: 0,
                callout: None,
                projectile: None,
            },
        );
        settle_regiment_impacts(world, &mut frame, &mut feedback);
        assert_eq!(world.entities.get(id).unwrap().hp, 0);
    };
    let rewards = |world: &World| {
        let seat = &world.players[&1];
        (
            seat.prestige,
            mechanics::fame::balance(world, 1),
            world.entities.get(source).unwrap().kill_count,
            seat.civ_kill_counter,
        )
    };
    let before = rewards(world);
    hit(world, sheep);
    assert_eq!(rewards(world), before);
    hit(world, soldier);
    let after = rewards(world);
    assert!(after.0 > before.0 && after.1 > before.1 && after.2 > before.2);
}

#[test]
fn map_animals_and_active_wildlife_are_not_pasture_stock() {
    let mut engine = pasture();
    let world = engine.world_mut();
    for name in ["sheep", "wild_boar"] {
        let id = spawn(world, name, -1, 11);
        assert!(!herd_stock(
            world,
            world.get_def_for_entity(world.entities.get(id).unwrap())
        ));
    }
    let id = spawn(world, "steppe_herd_sheep", 0, 8);
    assert!(herd_stock(
        world,
        world.get_def_for_entity(world.entities.get(id).unwrap())
    ));
    world.mechanics = None;
    assert!(!herd_stock(
        world,
        world.get_def_for_entity(world.entities.get(id).unwrap())
    ));
}
