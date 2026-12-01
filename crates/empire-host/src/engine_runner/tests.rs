use empire_sim::rules::{SightSeat, SightSource};

use crate::{blackwood, runner::RememberedView};

use super::*;

fn observe(runner: &mut EngineRunner, tiles: &[[i32; 2]]) -> WorldView {
    let seats = [
        SightSeat {
            id: 0,
            team: 1,
            defeated: false,
            mutual_allies: Vec::new(),
        },
        SightSeat {
            id: 1,
            team: 2,
            defeated: false,
            mutual_allies: Vec::new(),
        },
    ];
    let sources: Vec<_> = tiles
        .iter()
        .enumerate()
        .map(|(index, &[x, z])| SightSource {
            id: u32::MAX - index as u32,
            owner_id: 0,
            tile_x: x,
            tile_y: z,
            radius: 0,
        })
        .collect();
    runner.engine.world_mut().fog.update(&seats, &sources);
    runner.observe_world();
    let mut frame = WorldView::default();
    runner.write_view(&mut frame);
    frame
}

fn remembered(frame: &WorldView, id: u32) -> Option<&RememberedView> {
    frame.remembered.iter().find(|entity| entity.id == id)
}

#[test]
fn last_seen_freezes_hidden_buildings_and_resources_until_the_tile_is_seen_again() {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let mut runner = EngineRunner::new(engine, 0);
    let find = |definition: &str, owner| {
        let actor = runner
            .engine
            .world()
            .entities
            .iter()
            .find(|actor| actor.owner_id == owner && actor.def_id == definition)
            .unwrap();
        (
            actor.id,
            [actor.x.div_euclid(1_000), actor.y.div_euclid(1_000)],
        )
    };
    let (building, building_tile) = find("town_center", 1);
    let (unit, unit_tile) = find("villager", 1);
    let (resource, resource_tile) = find("gold_mine", -1);

    let entity = runner
        .engine
        .world_mut()
        .entities
        .get_mut(building)
        .unwrap();
    entity.is_complete = false;
    entity.construction_work_total = 100;
    entity.construction_work_done = 25;
    let visible = observe(&mut runner, &[building_tile, unit_tile, resource_tile]);
    assert!(visible.entities.iter().any(|actor| actor.id == building));
    assert!(visible.entities.iter().any(|actor| actor.id == unit));
    assert!(
        visible
            .player_view
            .as_ref()
            .unwrap()
            .discovered_resources
            .iter()
            .any(|actor| actor.id == resource)
    );
    assert!(remembered(&visible, building).is_none());

    let hidden = observe(&mut runner, &[]);
    let building_memory = remembered(&hidden, building).unwrap().clone();
    let resource_memory = remembered(&hidden, resource).unwrap().clone();
    assert_eq!(building_memory.build_permille, Some(250));
    assert!(
        !hidden
            .entities
            .iter()
            .any(|actor| [building, resource].contains(&actor.id))
    );
    assert!(
        !hidden
            .player_view
            .as_ref()
            .unwrap()
            .discovered_resources
            .iter()
            .any(|actor| actor.id == resource)
    );
    assert!(remembered(&hidden, unit).is_none());

    let world = runner.engine.world_mut();
    world
        .entities
        .get_mut(building)
        .unwrap()
        .construction_work_done = 75;
    world.events.push(SimEvent::BuildingCompleted {
        tick: world.tick,
        entity_id: building,
        def_id: "town_center".into(),
        owner_id: 1,
    });
    let still_hidden = observe(&mut runner, &[]);
    assert_eq!(remembered(&still_hidden, building), Some(&building_memory));
    let mut visible_events = Vec::new();
    runner.take_events(&mut visible_events);
    assert!(!visible_events.iter().any(|event| matches!(event,
        SimEvent::BuildingCompleted { entity_id, .. } if *entity_id == building)));

    let seen_again = observe(&mut runner, &[building_tile]);
    let live = seen_again
        .entities
        .iter()
        .find(|actor| actor.id == building)
        .unwrap();
    assert_eq!(live.build_permille, Some(750));
    assert!(remembered(&seen_again, building).is_none());

    let hidden_again = observe(&mut runner, &[]);
    let latest = remembered(&hidden_again, building).unwrap();
    let world = runner.engine.world_mut();
    assert!(world.entities.remove(building).is_some());
    assert!(world.entities.remove(resource).is_some());
    let destroyed = observe(&mut runner, &[]);
    assert_eq!(remembered(&destroyed, building), Some(latest));
    assert_eq!(remembered(&destroyed, resource), Some(&resource_memory));

    let empty_tiles = observe(&mut runner, &[building_tile, resource_tile]);
    for id in [building, resource] {
        assert!(remembered(&empty_tiles, id).is_none());
        assert!(!empty_tiles.entities.iter().any(|actor| actor.id == id));
    }
}
