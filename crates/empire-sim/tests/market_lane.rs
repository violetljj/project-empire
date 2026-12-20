//! A client can span a street with a gallery. Its ground is still an ordinary
//! gap between footprints: test the actual villager trajectory, not render data.
use empire_contracts::generated::SimCommand;
use empire_sim::{content::ContentRegistry, engine::Engine};
use serde_json::{Value, json};
use std::sync::Arc;

#[test]
fn a_villager_can_cross_the_storehouse_lane_in_either_direction() {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let mut fixture: Value =
        serde_json::from_str(include_str!("../src/economy/fixtures/settlement.json")).unwrap();
    let config = &mut fixture["config"];
    config["ruleset"] = json!("desktop_v1");
    for gap in 1..=3 {
        let x = 10 + gap / 2;
        config["map"]["placements"] = json!([
            {"defId":"town_center","ownerId":0,"tileX":2,"tileY":2},
            {"defId":"granary","ownerId":0,"tileX":8,"tileY":11},
            {"defId":"granary","ownerId":0,"tileX":10+gap,"tileY":11},
            {"defId":"villager","ownerId":0,"tileX":x,"tileY":8}
        ]);
        let mut game = Engine::new(
            registry.clone(),
            serde_json::from_value(config.clone()).unwrap(),
        )
        .unwrap();
        game.install_gameplay_systems();
        let id = game
            .world()
            .entities
            .iter()
            .find(|e| e.def_id == "villager")
            .unwrap()
            .id;
        for y in [15500, 8500] {
            let target = x * 1000 + 500;
            let order: SimCommand = serde_json::from_value(json!({
                "type":"move","playerId":0,"entityIds":[id],"target":{"x":target,"y":y}
            }))
            .unwrap();
            game.step(&[order]);
            let mut crossed = false;
            let mut arrived = false;
            for tick in 1..=240 {
                let unit = game.world().entities.get(id).unwrap();
                if (11000..13000).contains(&unit.y) {
                    assert!(
                        (10000..10000 + gap * 1000).contains(&unit.x),
                        "detour at gap {gap}: {}",
                        unit.x
                    );
                    crossed = true;
                }
                if (unit.y - y).abs() < 350 && (unit.x - target).abs() < 350 {
                    println!("gap={gap}, y={y}, reached in {tick} ticks");
                    arrived = true;
                    break;
                }
                game.step(&[]);
            }
            let unit = game.world().entities.get(id).unwrap();
            assert!(
                arrived && crossed,
                "gap {gap}: stopped at {},{} {:?}",
                unit.x,
                unit.y,
                unit.action
            );
        }
    }
}
