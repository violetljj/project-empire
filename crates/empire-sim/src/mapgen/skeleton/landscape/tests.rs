use super::{DecorationKind, decorations};
use crate::nav::{LAND, NavGrid};
use empire_contracts::generated::{MapDocument, MapEntityPlacement, TerrainType, Vec2i};

pub(in crate::mapgen::skeleton) fn assert_cliff_and_dressing(source: &MapDocument) {
    let mut map = source.clone();
    map.bridges = None;
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(1);
    map.placements.clear();
    let x = map.width / 2;
    let pass = map.height / 2;
    for y in 0..map.height {
        if (y - pass).abs() > 1 {
            let i = (y * map.width + x) as usize;
            map.terrain[i] = TerrainType::Rock;
            map.elevation[i] = 4;
        }
        if (4..map.height - 4).contains(&y) {
            map.placements.push(MapEntityPlacement {
                def_id: "pine_tree".into(),
                owner_id: -1,
                tile_x: 8,
                tile_y: y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
    }
    for xx in 0..map.width {
        map.terrain[(pass * map.width + xx) as usize] = TerrainType::Dirt;
    }
    let point = |x, y| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    };
    let crossing =
        |grid: &NavGrid, y| grid.can_travel(&point(x - 2, y), &point(x + 2, y), LAND, None, None);
    let mut grid = NavGrid::new(&map);
    assert!(!crossing(&grid, pass - 8));
    // Harvesting a tree must not remove the rock underneath it.
    grid.stamp_obstacle(x, pass - 8, 1, 1, 1, None);
    grid.stamp_obstacle(x, pass - 8, 1, 1, -1, None);
    assert!(!crossing(&grid, pass - 8));
    assert!(crossing(&grid, pass));
    let props = decorations(&map);
    assert_eq!(props, decorations(&map));
    for kind in [
        DecorationKind::Waystone,
        DecorationKind::Shrub,
        DecorationKind::Pebbles,
        DecorationKind::FallenLog,
    ] {
        assert!(props.iter().any(|p| p.kind == kind));
    }
    for prop in props {
        let tile = (prop.tile_x, prop.tile_y);
        assert!(
            !map.placements.iter().any(|p| (p.tile_x, p.tile_y) == tile),
            "{prop:?} overlaps a tree"
        );
        assert_ne!(map.terrain[grid.index(tile.0, tile.1)], TerrainType::Dirt);
        assert!(
            grid.is_walkable(tile.0, tile.1, LAND, None, None),
            "{prop:?} overlaps a cliff"
        );
    }
    map.id = "legacy_fixture".into();
    assert!(crossing(&NavGrid::new(&map), pass - 8));
    assert!(decorations(&map).is_empty());
}
