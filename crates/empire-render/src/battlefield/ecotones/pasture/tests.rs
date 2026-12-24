use super::*;

#[test]
fn painted_streets_exclude_both_layers_and_restore_local_sprays() {
    let mut field = MapDocument {
        format_version: 1,
        id: "lea".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 112,
        width: 8,
        height: 8,
        elevation: vec![0; 64],
        terrain: vec![TerrainType::Meadow; 64],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    let grow = |map: &MapDocument, mask: &[u8], detail| {
        patch(map, IVec2::ZERO, IVec2::splat(8), 6, mask, detail)
    };
    let mut mask = vec![0; 48 * 48];
    let positions = |m: &Mesh| {
        m.attribute(Mesh::ATTRIBUTE_POSITION)
            .unwrap()
            .as_float3()
            .unwrap()
            .to_vec()
    };
    let coarse = grow(&field, &mask, false).unwrap();
    let fine = grow(&field, &mask, true).unwrap();
    assert!(fine.count_vertices() > coarse.count_vertices());
    for (detail, src) in [(true, fine), (false, coarse)] {
        mask[..48 * 24].fill(2);
        let kept = positions(&grow(&field, &mask, detail).unwrap());
        assert!(kept.len() < src.count_vertices());
        assert!(kept.iter().all(|p| p[2] > 3.70));
        mask.fill(2);
        assert!(grow(&field, &mask, detail).is_none());
        mask.fill(0);
        assert_eq!(
            positions(&src),
            positions(&grow(&field, &mask, detail).unwrap())
        );
    }
    field.terrain.fill(TerrainType::ShallowWater);
    assert!(grow(&field, &mask, false).is_none());
    assert!(grow(&field, &mask, true).is_none());
}
