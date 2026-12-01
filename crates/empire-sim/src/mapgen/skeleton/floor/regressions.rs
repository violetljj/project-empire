use super::*;
use empire_contracts::generated::TerrainType;

pub(in crate::mapgen::skeleton) fn assert_floor_regressions(
    registry: &ContentRegistry,
    map: &MapDocument,
) {
    // The open-country fixture has only the standard allocation at each town.
    let start = &map.player_starts[0];
    let distance = |p: &MapEntityPlacement| {
        (p.tile_x - start.tile_x).pow(2) + (p.tile_y - start.tile_y).pow(2)
    };
    let mut nodes: Vec<_> = map
        .placements
        .iter()
        .filter(|p| {
            distance(p) <= 22 * 22
                && registry
                    .find_entity(&p.def_id)
                    .is_some_and(|d| d.resource_node.is_some())
        })
        .cloned()
        .collect();
    let walk = WalkMap::new(map, registry);
    assert!(resources::standard(&walk, start, &nodes, registry));
    let spare = (-13..=13)
        .flat_map(|dx| (-13..=13).map(move |dy| (dx, dy)))
        .find(|&(dx, dy)| {
            (64..=169).contains(&(dx * dx + dy * dy))
                && !nodes
                    .iter()
                    .any(|p| (p.tile_x, p.tile_y) == (start.tile_x + dx, start.tile_y + dy))
        })
        .unwrap();
    let secondary = nodes
        .iter_mut()
        .find(|p| p.def_id == "gold_mine" && distance(p) >= 15 * 15)
        .unwrap();
    secondary.tile_x = start.tile_x + spare.0;
    secondary.tile_y = start.tile_y + spare.1;
    assert!(!resources::standard(&walk, start, &nodes, registry));
    assert!(!resources::site(
        &[("gold_mine".into(), 1)],
        &[],
        registry,
        |_| true
    ));

    let mut field = map.clone();
    field.player_starts.clear();
    field.placements.clear();
    field.terrain.fill(TerrainType::Grass);
    let home = Region {
        id: "rectangular_home".into(),
        kind: SkeletonRegionKind::Home,
        cell: 0,
        seat: Some(0),
        exits: 2,
        centre: (44, 44),
        circle_centre2: (88, 88),
        radius: 16,
        outline: vec![(30, 38), (58, 38), (58, 50), (30, 50)],
        elevation: None,
    };
    let count =
        |field: &MapDocument| WalkMap::new(field, registry).exits(&home, home.centre, &[(44, 31)]);
    assert_eq!(count(&field), 4);
    // Leave the entire north side open but close the other three edges.
    for y in 37..=51 {
        for x in 29..=59 {
            if x == 29 || x == 59 || y == 51 {
                field.terrain[(y * field.width + x) as usize] = TerrainType::DeepWater;
            }
        }
    }
    assert_eq!(count(&field), 1);
}
