use super::*;

#[test]
fn cells_share_fixed_geometry_and_copy_only_competitive_draws() {
    let def: MapSkeletonDef = serde_json::from_value(serde_json::json!({
        "id":"test", "displayName":"Test", "question":"Where is the gold?", "biome":"forest",
        "lightPreset":"golden", "minSpawnPathTiles":0, "forestCover":0,
        "sizes":[{"seats":2,"sizeTiles":88},{"seats":4,"sizeTiles":112}],
        "symmetry":{"kind":"rotate","order":2},
        "regions":[{"id":"common","kind":"midfield","centre":{"x":0.5,"y":0.5},
                    "radiusTiles":6,"jitterTiles":2}],
        "lines":[{"id":"barrier","kind":"ridge","widthTiles":2,
                  "points":[{"x":0.25,"y":0.5},{"x":0.75,"y":0.5}],
                  "gaps":[{"at":0.5,"kind":"pass","widthTiles":2}]}],
        "sites":[
            {"id":"spawn_a","kind":"start","seatSlot":0,"candidates":[{"x":0.12,"y":0.25}]},
            {"id":"spawn_b","kind":"start","seatSlot":1,"seatCounts":[4],"candidates":[{"x":0.25,"y":0.12}]},
            {"id":"unused_slot","kind":"start","seatSlot":3,"candidates":[{"x":0.18,"y":0.28}]},
            {"id":"centre","kind":"sacred_site","seatCounts":[8],"candidates":[{"x":0.25,"y":0.25}]},
            {"id":"centre","kind":"sacred_site","candidates":[{"x":0.5,"y":0.5}]},
            {"id":"vein","kind":"extra_gold","pick":{"min":1,"max":2},
              "candidates":[{"x":0.22,"y":0.25},{"x":0.1,"y":0.3},{"x":0.32,"y":0.13}],
              "contents":[{"defId":"gold_mine","count":{"min":1,"max":5}}]}
        ]
    })).expect("valid skeleton fixture");
    let duel = resolve(&def, 2, 88, true, &mut SeededRng::new(7)).expect("duel layout");
    assert_eq!(duel.regions.len(), 1);
    assert_eq!(duel.regions[0].centre, (44, 44));
    for y in 31..=56 {
        for x in 31..=56 {
            assert_eq!(
                duel.regions[0].contains((x, y)),
                duel.regions[0].contains((87 - x, 87 - y))
            );
        }
    }
    assert_eq!(duel.lines.len(), 1);
    assert_eq!(duel.lines[0].gaps.len(), 1);
    assert_eq!(duel.sites.iter().filter(|s| s.id == "centre").count(), 1);
    assert_eq!(duel.starts.len(), 2);
    assert!(duel.sites.iter().all(|s| s.id != "spawn_b"));
    assert!(duel.sites.iter().all(|s| s.id != "unused_slot"));
    let (dx, dy) = geometry::shift((1, 1), 1);
    assert!(
        dx * dx + dy * dy <= 1,
        "diagonal sway exceeded its one-tile budget"
    );
    let centre = duel
        .draws
        .iter()
        .find(|d| d.site_id == "centre" && d.cell == 1)
        .expect("shared draw");
    assert!(centre.picks[0].shared);
    assert_eq!((centre.picks[0].tile_x, centre.picks[0].tile_y), (44, 44));

    let pair: Vec<_> = duel
        .draws
        .iter()
        .filter(|draw| draw.site_id == "vein")
        .collect();
    assert_eq!(pair[0].picks.len(), pair[1].picks.len());
    for (a, b) in pair[0].picks.iter().zip(&pair[1].picks) {
        assert_eq!((a.candidate, &a.contents), (b.candidate, &b.contents));
        assert_eq!((87 - a.tile_x, 87 - a.tile_y), (b.tile_x, b.tile_y));
    }
    check_realized_symmetry(&def, &duel);

    let teams = resolve(&def, 4, 112, false, &mut SeededRng::new(7)).expect("team layout");
    assert_eq!(
        teams
            .starts
            .iter()
            .map(|s| s.player_index)
            .collect::<Vec<_>>(),
        [0, 1, 2, 3]
    );
    let pair: Vec<_> = teams
        .draws
        .iter()
        .filter(|draw| draw.site_id == "vein")
        .collect();
    let choices = |draw: &CellDraw| {
        draw.picks
            .iter()
            .map(|p| (p.candidate, p.contents.clone()))
            .collect::<Vec<_>>()
    };
    assert_ne!(choices(pair[0]), choices(pair[1]));
    check_cell_counts(&def);
}

fn check_cell_counts(def: &MapSkeletonDef) {
    use MapSkeletonDefSymmetryKind::*;
    for (kind, cells, seats) in [
        (Free, 1, 2),
        (MirrorX, 2, 2),
        (MirrorY, 2, 2),
        (MirrorDiagonal, 2, 2),
        (Rotate, 3, 3),
        (Rotate, 4, 4),
        (Rotate, 6, 6),
    ] {
        let mut map = def.clone();
        map.symmetry.kind = kind;
        map.symmetry.order = cells;
        map.sizes = vec![MapSkeletonDefSizes {
            seats,
            size_tiles: 88,
            free_for_all: None,
        }];
        map.sites[1].seat_counts = None;
        let layout =
            resolve(&map, seats, 88, true, &mut SeededRng::new(7)).expect("valid cell layout");
        assert_eq!(layout.cells, cells);
        assert_eq!(layout.starts.len(), seats as usize);
        assert_eq!(layout.sites.iter().filter(|s| s.id == "centre").count(), 1);
        let origin = &layout.starts[0];
        for cell in 1..cells {
            let p = &layout.starts[cell as usize];
            assert_eq!(
                (p.tile_x, p.tile_y),
                transform_tile(kind, cells, cell, 88, (origin.tile_x, origin.tile_y))
            );
        }
    }
}

fn check_realized_symmetry(def: &MapSkeletonDef, layout: &Layout) {
    use super::super::symmetry::mismatch;
    use crate::content::ContentRegistry;
    let registry = ContentRegistry::from_json(br#"{"packIds":[],"mapTemplates":[],"entities":[
        {"id":"gold_mine","footprint":{"blocksMovement":true,"passabilityMask":1}},
        {"id":"store","footprint":{"tilesX":2,"tilesY":2,"blocksMovement":true,"passabilityMask":1}},
        {"id":"pine_tree","footprint":{"blocksMovement":true,"passabilityMask":1},
         "resourceNode":{"resourceType":"wood","initialAmount":220}}
    ]}"#).expect("test registry");
    let place = |id: &str, x, y| MapEntityPlacement {
        def_id: id.into(),
        owner_id: -1,
        tile_x: x,
        tile_y: y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    };
    // A 2x2 placed at (10,9) rotates to (76,77), not to the rotated origin (77,78).
    let homes = [vec![place("store", 10, 9)], vec![place("store", 76, 77)]];
    let offsets = [(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)];
    let sites: Vec<Vec<_>> = layout
        .sites
        .iter()
        .map(|site| {
            let sign = if site.cell == 0 { 1 } else { -1 };
            site.contents
                .iter()
                .flat_map(|(id, count)| {
                    offsets[..*count as usize].iter().map(move |&(dx, dy)| {
                        place(id, site.point.0 + sign * dx, site.point.1 + sign * dy)
                    })
                })
                .collect()
        })
        .collect();
    let mut map = MapDocument {
        format_version: 1,
        id: "fixture".into(),
        name: "fixture".into(),
        template_id: def.id.clone(),
        seed: 7,
        width: 88,
        height: 88,
        terrain: vec![TerrainType::Grass; 88 * 88],
        elevation: vec![1; 88 * 88],
        player_starts: layout.starts.clone(),
        placements: homes.iter().chain(&sites).flatten().cloned().collect(),
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    map.placements
        .extend([place("pine_tree", 3, 4), place("pine_tree", 84, 83)]);
    assert_eq!(mismatch(&registry, def, &map, layout, &homes, &sites), None);
    map.placements.pop();
    let reason = mismatch(&registry, def, &map, layout, &homes, &sites)
        .expect("one forest counterpart is missing");
    assert!(reason.contains("pine_tree"), "{reason}");
}
