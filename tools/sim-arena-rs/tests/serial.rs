use empire_contracts::generated::{CombatStance, EntityActionState, Vec2i};
use empire_contracts::map::MapEntityPlacement;
use empire_sim::{
    batch::single_threaded,
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use serde_json::json;
use std::sync::Arc;

const MARCHERS: usize = 320;
const ARCHERS: usize = 768;

fn large_battle() -> MatchConfig {
    let mut placements = Vec::with_capacity(MARCHERS + ARCHERS);
    // Give the marching band its own clear lanes. Archers of opposing owners
    // stand in alternating columns, in firing range from their very first tick.
    for (id, count, first_row) in [("spearman", MARCHERS, 2), ("archer", ARCHERS, 27)] {
        for i in 0..count as i32 {
            placements.push(MapEntityPlacement {
                def_id: id.into(),
                owner_id: if id == "archer" { i % 2 } else { 0 },
                tile_x: 2 + 2 * (i % 32),
                tile_y: first_row + i / 32,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
    }
    serde_json::from_value(json!({
        "seed": 241, "revealMode": "visible", "retainHistory": false,
        "map": {
            "formatVersion": 1, "id": "large-battle", "name": "Large battle", "templateId": "open_plains",
            "seed": 241, "width": 80, "height": 80, "terrain": vec!["grass"; 80*80], "elevation": vec![0; 80*80],
            "placements": placements, "playerStarts": [
                {"playerIndex":0,"tileX":10,"tileY":64}, {"playerIndex":1,"tileX":65,"tileY":64}]
        },
        "players":[
            {"playerId":0,"name":"A","team":0,"colorIndex":0,"isAI":false,"civId":"aegis_kingdom"},
            {"playerId":1,"name":"B","team":1,"colorIndex":1,"isAI":false,"civId":"steppe_khanate"}]
    }))
    .expect("valid two-seat fixture")
}

fn run(registry: Arc<ContentRegistry>, config: MatchConfig) -> Vec<u32> {
    let mut engine = Engine::new_live(registry, config).expect("start the large battle");
    let mut marchers = Vec::new();
    for e in engine.world_mut().entities.iter_mut() {
        match e.def_id.as_str() {
            "spearman" => {
                e.action = EntityActionState::Moving;
                e.stance = CombatStance::NoAttack;
                marchers.push((e.id, e.x, e.y));
                e.replace_waypoints(vec![Vec2i {
                    x: e.x + 6000,
                    y: e.y,
                }]);
            }
            "archer" => e.stance = CombatStance::StandGround,
            _ => {}
        }
    }
    assert_eq!(marchers.len(), MARCHERS);
    let mut hashes = vec![engine.state_hash()];
    engine.step(&[]);
    hashes.push(engine.state_hash());
    let moved = marchers
        .iter()
        .filter(|(id, x, y)| {
            engine
                .world()
                .entities
                .get(*id)
                .is_some_and(|e| e.x != *x || e.y != *y)
        })
        .count();
    assert!(
        moved >= 256,
        "did not exercise mass marching in a single tick: {moved}"
    );
    for _ in 1..3 {
        engine.step(&[]);
        hashes.push(engine.state_hash());
        assert!(engine.world().game_over.is_none());
    }
    let world = engine.world();
    let firing = world
        .entities
        .iter()
        .filter(|e| e.def_id == "archer" && e.target_entity_id.is_some())
        .count();
    assert!(
        firing > 0 && !world.projectiles.is_empty(),
        "the battle did not engage"
    );
    println!(
        "actors={} firstTickMovers={moved} targetedArchers={firing} projectiles={} tickHashes={hashes:?}",
        MARCHERS + ARCHERS,
        world.projectiles.len()
    );
    hashes
}

#[test]
fn large_battle_has_identical_tick_hashes_with_and_without_inner_workers() {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../crates/empire-client/src/host/registry.generated.json"
        ))
        .expect("desktop content pack"),
    );
    let config = large_battle();
    let parallel = run(Arc::clone(&registry), config.clone());
    let serial = single_threaded(|| run(registry, config));
    assert_eq!(serial, parallel);
}
