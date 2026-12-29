use super::*;

#[test]
fn bent_blade_shares_a_knee_and_folds_back_to_the_root() {
    use bevy::mesh::VertexAttributeValues;
    let mut blades = Blades {
        detail: true,
        ..default()
    };
    let root = Vec3::new(135.92, 2.1, 16.4);
    let points = [
        Vec3::new(-0.01, 0., 0.),
        Vec3::new(0.01, 0., 0.),
        Vec3::new(0.023, 0.13, 0.017),
        Vec3::new(0.035, 0.13, 0.022),
        Vec3::new(0.092, 0.16, 0.044),
    ];
    blades.strip(root, points, Vec3::ONE, [0.31, 0.42, 0.74, 0.99, 1.51]);
    assert_eq!(blades.indices, [0, 1, 2, 1, 3, 2, 2, 3, 4]);
    assert!(blades.normals.iter().all(|n| n[1] > 0.8));
    let mesh = blades.finish().unwrap();
    assert_eq!(mesh.count_vertices(), 5);
    assert!(matches!(mesh.indices(), Some(Indices::U16(_))));
    let Some(VertexAttributeValues::Float16x4(colour)) = mesh.attribute(Mesh::ATTRIBUTE_COLOR)
    else {
        panic!()
    };
    assert!(colour[4][0].to_f32() > 1.5);
    let uv = |attr| {
        let Some(VertexAttributeValues::Float16x2(coords)) = mesh.attribute(attr) else {
            panic!()
        };
        coords
    };
    let positions = mesh
        .attribute(Mesh::ATTRIBUTE_POSITION)
        .unwrap()
        .as_float3()
        .unwrap();
    for ((p, offset), sway) in positions
        .iter()
        .zip(uv(Mesh::ATTRIBUTE_UV_0))
        .zip(uv(Mesh::ATTRIBUTE_UV_1))
    {
        assert_eq!(sway[0].to_f32(), 6.5);
        let local = Vec3::new(offset[0].to_f32(), sway[1].to_f32(), offset[1].to_f32());
        assert!((Vec3::from(*p) - local).distance(root) < 0.0001);
    }
}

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
