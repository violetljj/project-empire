use super::*;
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};

fn order(crew: &mut Crew, v: &PlayerView) -> Option<SimCommand> {
    crew.order(&Sites::observe(v, v.desktop_city.as_ref().unwrap()))
}

#[test]
fn a_stationary_lumberjack_can_reopen_a_house_and_keep_the_original_post() {
    let mut game = opening_with_rival("district", true);
    place_for(&mut game, "town_center", 1, 18, 18);
    let home = place_for(&mut game, "house", 0, 5, 5);
    let post = place_for(&mut game, "lumber_camp", 0, 2, 5);
    let a = place_for(&mut game, "villager", 0, 4, 5);
    let b = place_for(&mut game, "villager", 0, 4, 6);
    game.install_gameplay_systems();
    game.world_mut().players.get_mut(&0).unwrap().resources.wood = 400;
    game.step(&[]);
    let house = game.world_mut().entities.get_mut(home).unwrap();
    house.hp = house.max_hp / 2;
    let damage = house.max_hp - house.hp;
    let mut crew = Crew::default();
    let human = game.world().desktop_player_view(0).unwrap();
    assert!(
        order(&mut crew, &human).is_none(),
        "do not borrow a player's staff"
    );
    game.world_mut().players.get_mut(&0).unwrap().is_ai = true;
    let ai = game.world().desktop_player_view(0).unwrap();
    game.world_mut().players.get_mut(&0).unwrap().is_ai = false;
    let cmd = order(&mut crew, &ai).expect("two staffed lumber slots, safe walk");
    assert!(
        matches!(&cmd, SimCommand::Repair { entity_ids, target_entity_id, .. }
        if entity_ids == &[a] && *target_entity_id == home)
    );
    game.step(&[cmd]);
    assert_eq!(
        game.world().entities.get(a).unwrap().action,
        Action::Repairing
    );
    assert!(order(&mut crew, &game.world().desktop_player_view(0).unwrap()).is_none());
    for _ in 0..80 {
        game.step(&[]);
    }
    let w = game.world();
    let house = w.entities.get(home).unwrap();
    assert_eq!(house.hp, house.max_hp);
    assert_eq!(w.players[&0].resources.wood, 400 - (damage + 24) / 25);
    let city = w.residents.as_ref().unwrap();
    for worker in [a, b] {
        assert_eq!(city.reserved_workplace(worker), Some(post));
    }
    assert_eq!(city.entity_view(post).output, Some(WorkplaceOutput::Normal));
}

#[test]
fn a_market_needs_a_safe_approach_an_uncommitted_worker_and_timber() {
    let mut game = opening_with_rival("district", true);
    place_for(&mut game, "town_center", 1, 18, 18);
    let shop = place_for(&mut game, "market", 0, 5, 5);
    let worker = place_for(&mut game, "villager", 0, 2, 5);
    game.install_gameplay_systems();
    game.step(&[]);
    let market = game.world_mut().entities.get_mut(shop).unwrap();
    market.hp = market.max_hp / 2;
    let mut v = game.world().desktop_player_view(0).unwrap();
    v.resources.wood = 5;
    let mut crew = Crew::default();
    assert!(order(&mut crew, &v).is_none());
    v.resources.wood = 500;
    let i = v.own_entities.iter().position(|e| e.id == worker).unwrap();
    v.own_entities[i].queued_waypoints = true;
    assert!(order(&mut crew, &v).is_none());
    v.own_entities[i].queued_waypoints = false;
    let mut enemy = v.own_entities[i].clone();
    enemy.owner_id = 1;
    enemy.def_id = "militia".into();
    v.visible_enemies.push(enemy);
    assert!(order(&mut crew, &v).is_none());
    v.visible_enemies.pop();
    assert!(
        matches!(order(&mut crew, &v), Some(SimCommand::Repair { target_entity_id, .. }) if target_entity_id == shop)
    );
    // Same distance, but now the direct path ends in a river.
    let map = std::sync::Arc::make_mut(&mut game.world_mut().map);
    for y in 0..map.height {
        map.terrain[(3 + y * map.width) as usize] = empire_contracts::map::TerrainType::DeepWater;
    }
    let mut cut = game.world().desktop_player_view(0).unwrap();
    cut.resources.wood = 500;
    assert!(order(&mut Crew::default(), &cut).is_none());
}
