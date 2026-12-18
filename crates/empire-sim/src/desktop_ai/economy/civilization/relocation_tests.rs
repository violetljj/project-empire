use super::*;
use crate::{
    desktop_ai::economy::{
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::Engine,
};

fn issue(engine: &Engine, relocation: &mut Relocation, tick: u32) -> Option<SimCommand> {
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Feudal;
    view.tick = tick;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    relocation.order(&sites, town(&view).unwrap())
}

#[test]
fn livestock_before_packing_and_during_transit_cannot_trap_the_wagon() {
    let mut engine = opening_with_rival("packable", false);
    engine.install_gameplay_systems();
    let id = place_for(&mut engine, "house", 0, 6, 10);
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let def = &view.resolved_defs["house"];
    let first = sites
        .find(def, tile(town(&view).unwrap()), 7, 10, false)
        .unwrap();
    place_for(&mut engine, "steppe_herd_horse", 0, first.x, first.y);

    let mut relocation = Relocation::Ready;
    let pack = issue(&engine, &mut relocation, 3000).unwrap();
    let Relocation::Moving { tile: [x, y], .. } = relocation else {
        panic!("no destination")
    };
    assert_ne!([x, y], [first.x, first.y]);
    engine.step(&[pack]);
    engine.world_mut().tick += 100;
    engine.step(&[]);
    let wagon = engine.world_mut().entities.get_mut(id).unwrap();
    assert_eq!(wagon.def_id, "steppe_camp_wagon");
    // A second horse enters the selected plot while the wagon is en route.
    wagon.x = x * 1000 + first.width * 500;
    wagon.y = y * 1000 + first.height * 500;
    place_for(&mut engine, "steppe_herd_horse", 0, x, y);
    let order = issue(&engine, &mut relocation, 3240).unwrap();
    let SimCommand::UnpackBuilding { tile_x, tile_y, .. } = order else {
        panic!("there is room to unpack without marching again")
    };
    assert_ne!([tile_x, tile_y], [x, y]);
    engine.step(&[order]);
    engine.world_mut().tick += 100;
    engine.step(&[]);
    assert_eq!(engine.world().entities.get(id).unwrap().def_id, "house");
    assert!(issue(&engine, &mut relocation, 3360).is_none());
    assert!(matches!(relocation, Relocation::Finished));
}

#[test]
fn silent_unpack_failures_back_off_change_site_and_do_not_ping_pong_after_restore() {
    let mut engine = opening_with_rival("packable", false);
    let id = place_for(&mut engine, "steppe_camp_wagon", 0, 5, 5);
    engine.world_mut().update_fog();
    let mut relocation = Relocation::Moving {
        id,
        building: "house".into(),
        tile: [4, 4],
        packed: true,
        order_tick: 0,
        attempts: 0,
        rejected: vec![],
    };
    // Don't apply the commands: simulate a site blocked at completion but
    // clear again by the time our next observation reaches the planner.
    let target = |relocation: &mut Relocation, tick| {
        let Some(SimCommand::UnpackBuilding { tile_x, tile_y, .. }) =
            issue(&engine, relocation, tick)
        else {
            panic!("expected a nearby plot")
        };
        [tile_x, tile_y]
    };
    assert_eq!(target(&mut relocation, 3000), [4, 4]);
    assert!(issue(&engine, &mut relocation, 3096).is_none());
    assert_eq!(target(&mut relocation, 3120), [4, 4]);
    let second = target(&mut relocation, 3240);
    assert_ne!(second, [4, 4]);
    relocation = serde_json::from_value(serde_json::to_value(&relocation).unwrap()).unwrap();
    assert_eq!(target(&mut relocation, 3360), second);
    let third = target(&mut relocation, 3480);
    assert_ne!(third, [4, 4]);
    assert_ne!(third, second);
}
