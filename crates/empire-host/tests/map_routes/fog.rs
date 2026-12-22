//! Leave an identified flag, let the other seat claim it out of sight,
//! reload under fog, then scout it again. Only initial units are placed.
use super::{crossings::deploy, gates::rush, *};
use empire_contracts::generated::{RegionView, SimEvent};

fn flag(w: &World, seat: i32, id: &str) -> Option<RegionView> {
    w.region_views(seat)?.into_iter().find(|r| r.id == id)
}

fn check_hidden(w: &World, old: &RegionView, enemy: u32) {
    assert!(!w.is_visible(0, old.capture_tile.x, old.capture_tile.y));
    let player = w.host_player_view(0).unwrap();
    assert!(player.visible_enemies.iter().all(|e| e.id != enemy));
    let memory = player
        .regions
        .as_ref()
        .unwrap()
        .iter()
        .find(|r| r.id == old.id)
        .expect("remembered flag");
    assert_eq!(memory.owner_player_id, old.owner_player_id);
    assert_eq!(memory.controller_player_id, old.controller_player_id);
    assert_eq!(memory.occupied_value_permille, old.occupied_value_permille);
    assert!(memory.capture.is_none());
}

fn advance(game: &mut Engine, seat: i32, scout: u32, to: Vec2i) {
    game.step(&[rush(seat, scout, to)]);
    assert!(
        !game
            .world()
            .events
            .iter()
            .any(|e| matches!(e, SimEvent::CommandRejected { .. }))
    );
}

#[test]
fn unseen_capture_stays_old_even_across_a_reload_until_the_scout_returns() {
    single_threaded(|| {
        let pack = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "blackwood_pass").unwrap();
        let mut game = opening(&pack, map, 2, 3775, false, BASE);
        let w = game.world();
        let landmark = w
            .map
            .territory
            .as_ref()
            .unwrap()
            .regions
            .iter()
            .min_by_key(|r| (r.capture_tile.x - 43).pow(2) + (r.capture_tile.y - 43).pow(2))
            .unwrap();
        let tile = landmark.capture_tile.clone();
        let id = landmark.id.clone();
        let home = Survey::paths(w, 0, Passage::Any).origin;
        assert!(flag(w, 0, &id).is_none());
        let scout = deploy(&mut game, 0, "scout_cavalry", tile.clone());
        game.world_mut().update_fog();
        game.step(&[]);
        let first = flag(game.world(), 0, &id).expect("the scout revealed the pass");
        assert!(first.capture.is_some());
        assert!(first.controller_player_id.is_none());
        let met = game.world().tick;
        advance(&mut game, 0, scout, center(home.x, home.y));
        for _ in 0..160 {
            game.step(&[]);
        }
        let old = flag(game.world(), 0, &id).unwrap();
        assert!(old.capture.is_none() && old.controller_player_id.is_none());
        let left = game.world().tick;
        let enemy = deploy(&mut game, 1, "spearman", tile.clone());
        game.world_mut().update_fog();
        let mut captured = None;
        for _ in 0..160 {
            game.step(&[]);
            let w = game.world();
            let actual = flag(w, -1, &id).unwrap();
            if actual.controller_player_id == Some(1) {
                captured.get_or_insert(w.tick);
            }
            let report = flag(w, 0, &id).unwrap();
            assert!(report.capture.is_none());
            assert_eq!(report.controller_player_id, old.controller_player_id);
        }
        let taken = captured.expect("the other seat actually captured the pass");
        check_hidden(game.world(), &old, enemy);
        let hash = game.state_hash();
        let mut after = Engine::from_save(pack, game.capture_save().unwrap()).unwrap();
        assert_eq!(hash, after.state_hash());
        check_hidden(after.world(), &old, enemy);
        advance(&mut after, 0, scout, center(tile.x, tile.y));
        for _ in 0..650 {
            after.step(&[]);
            let w = after.world();
            if !w.is_visible(0, tile.x, tile.y) {
                assert_eq!(
                    flag(w, 0, &id).unwrap().controller_player_id,
                    old.controller_player_id
                );
                continue;
            }
            let seen = flag(w, 0, &id).unwrap();
            assert_eq!(seen.controller_player_id, Some(1));
            if seen.capture.is_some()
                && w.host_player_view(0)
                    .unwrap()
                    .visible_enemies
                    .iter()
                    .any(|e| e.id == enemy)
            {
                let facts = json!({"seed":3775,"id":id,"met":met,"absentBy":left,
                    "captured":taken,"reloadedHash":hash,"rediscovered":w.tick,
                    "former":old.controller_player_id,"now":seen.controller_player_id});
                println!("SCOUT {facts}");
                return;
            }
        }
        panic!("scout never saw the new holder");
    });
}
