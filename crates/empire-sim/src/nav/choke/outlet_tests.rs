use super::*;
use crate::engine::MatchConfig;

// Replay the geometry of Blackwood #160294 at tick 1000 translated
// 20 tiles north to fit the small pathfinding fixture.
#[test]
fn a_tree_after_lane_one_does_not_send_the_scout_back_into_the_pass() {
    let sample: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let config: MatchConfig = serde_json::from_value(sample["config"].clone()).unwrap();
    let mut grid = NavGrid::new(&config.map);
    grid.stamp_obstacle(11, 7, 1, 3, 1, None);
    grid.stamp_obstacle(15, 7, 1, 7, 1, None);
    grid.stamp_obstacle(12, 10, 1, 1, 1, None);
    grid.stamp_obstacle(13, 14, 1, 1, 1, None);
    let gate = ChokePassage {
        axis: Axis::Y,
        sign: 1,
        entrance: 7000,
        exit: 10000,
        middle: 13500,
        width: 3,
    };
    let route = [
        Vec2i { x: 14500, y: 6500 },
        Vec2i { x: 14500, y: 14500 },
        Vec2i { x: 4500, y: 16500 },
    ];
    let pos = Vec2i { x: 13242, y: 8720 };
    let unit = ChokeEntry {
        id: 7,
        order: 1,
        group: 1,
        shared: false,
        route_epoch: 1,
        position: &pos,
        route: &route,
        goal: route.last().unwrap(),
        profile: TravelProfile {
            mask: 3,
            team: Some(1),
            radius: 360,
            excluded_tiles: None,
        },
    };
    let mut previous = ChokeSchedule::default();
    grid.street_traffic = false;
    guide_lane(&grid, &unit, gate, &mut previous);
    assert!(previous.guides.is_empty());
    grid.street_traffic = true;
    let mut street = ChokeSchedule::default();
    guide_lane(&grid, &unit, gate, &mut street);
    let step = &street.guides[&7];
    assert!(step.y >= gate.exit && clear_sweep(&grid, &pos, step, unit.profile));
    assert!(clear_sweep(&grid, step, &route[1], unit.profile));
    assert!(street.trim.is_empty());
    // Closing the other two lanes must never authorize a shortcut.
    grid.stamp_obstacle(13, 10, 2, 1, 1, None);
    let mut blocked = ChokeSchedule::default();
    guide_lane(&grid, &unit, gate, &mut blocked);
    assert!(blocked.guides.is_empty() && blocked.trim.is_empty());
}
