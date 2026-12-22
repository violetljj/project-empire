use super::*;
use VertexAttributeValues::*;
use bevy::asset::RenderAssetUsages;

const A: [f32; 3] = [0., 0., 0.];
const B: [f32; 3] = [0.01, 0., 0.];

fn mesh() -> Mesh {
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::default(),
    )
    .with_inserted_attribute(
        Mesh::ATTRIBUTE_POSITION,
        Float32x3(vec![A, B, [1., 0., 0.], [0., 1., 0.], A, B]),
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, Float32x3(vec![[0., 0., 1.]; 6]))
    .with_inserted_attribute(
        Mesh::ATTRIBUTE_UV_0,
        Float32x2(vec![
            [0., 0.],
            [0.002, 0.],
            [1., 0.],
            [0., 1.],
            [0.6, 0.5],
            [0.6, 0.51],
        ]),
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, Float32x2(vec![[0., 0.]; 6]))
    .with_inserted_attribute(Mesh::ATTRIBUTE_JOINT_INDEX, Uint16x4(vec![[0; 4]; 6]))
    .with_inserted_attribute(
        Mesh::ATTRIBUTE_JOINT_WEIGHT,
        Float32x4(vec![[1., 0., 0., 0.]; 6]),
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, Float32x4(vec![[0.; 4]; 6]))
    .with_inserted_indices(Indices::U16(vec![0, 1, 3, 1, 2, 3, 4, 3, 5, 4, 2, 3]))
}

#[test]
fn both_atlas_banks_move_together_without_creating_any_new_vertex() {
    let model = mesh();
    assert_eq!(
        reduce(&model, &[[0; 4]; 6]),
        Some(Indices::U16(vec![1, 2, 3, 5, 2, 3]))
    );
    assert_eq!(model.indices().unwrap().len(), 12);
}

#[test]
fn reject_distinct_bones_teams_seams_and_head_markers() {
    let mut gait = [[0; 4]; 6];
    gait[4][3] = 254;
    gait[5][3] = 255;
    assert_eq!(reduce(&mesh(), &gait), None);
    let mut model = mesh();
    let mut colors = [[0.; 4]; 6];
    colors[4][0] = 1.;
    model.insert_attribute(Mesh::ATTRIBUTE_COLOR, Float32x4(colors.to_vec()));
    assert_eq!(reduce(&model, &[[0; 4]; 6]), None);
    let mut model = mesh();
    let mut joints = [[0; 4]; 6];
    joints[5][0] = 1;
    model.insert_attribute(Mesh::ATTRIBUTE_JOINT_INDEX, Uint16x4(joints.to_vec()));
    assert_eq!(reduce(&model, &[[0; 4]; 6]), None);
    let mut model = mesh();
    let mut uv = [[0.; 2]; 6];
    uv[4][1] = 0.8;
    model.insert_attribute(Mesh::ATTRIBUTE_UV_0, Float32x2(uv.to_vec()));
    assert_eq!(reduce(&model, &[[0; 4]; 6]), None);
}

#[test]
fn a_short_edge_cannot_fold_three_atlas_banks_onto_two_in_either_direction() {
    let mut model = mesh();
    model.insert_attribute(Mesh::ATTRIBUTE_POSITION, Float32x3(vec![A, B, A, B, A, B]));
    // The A banks 0 and 2 each match B bank 1 and no other.
    // In reverse B banks 3 and 5 compete for A bank 4.
    model.insert_attribute(
        Mesh::ATTRIBUTE_UV_0,
        Float32x2(vec![
            [0., 0.],
            [0.005, 0.],
            [0.010, 0.],
            [0.8, 0.],
            [0.805, 0.],
            [0.810, 0.],
        ]),
    );
    let gait = [[0; 4]; 6];
    let skin = Skin::from_mesh(&model, &gait).unwrap();
    for (i, j) in [(0, 1), (1, 0), (4, 5), (5, 4)] {
        let mut pass = Collapse::new(skin.position);
        pass.try_edge(&skin, i, j);
        assert_eq!(pass.to, [0, 1, 2, 3, 4, 5]);
        assert!(pass.points.iter().all(|p| !p.anchored));
    }
}

#[test]
fn keep_original_when_collapsing_one_edge_would_destroy_most_faces() {
    let mut model = mesh();
    // The second face straddles an atlas split: after 0 -> 1, the indices
    // 1 and 5 would differ but their positions are identical. Only the last
    // face would be left with any area; reject this variant as a whole.
    model.insert_indices(Indices::U32(vec![0, 1, 3, 0, 5, 3, 4, 3, 5, 4, 2, 3]));
    let before = model.indices().cloned();
    assert_eq!(reduce(&model, &[[0; 4]; 6]), None);
    assert_eq!(model.indices(), before.as_ref());
}

#[test]
fn collapse_error_cannot_accumulate_along_an_edge_chain() {
    let mut model = mesh();
    model.insert_attribute(
        Mesh::ATTRIBUTE_POSITION,
        Float32x3(vec![
            A,
            B,
            [0.02, 0., 0.],
            [0.03, 0., 0.],
            [0.04, 0., 0.],
            [0.05, 0., 0.],
        ]),
    );
    model.insert_attribute(Mesh::ATTRIBUTE_UV_0, Float32x2(vec![[0., 0.]; 6]));
    let gait = [[0; 4]; 6];
    let skin = Skin::from_mesh(&model, &gait).unwrap();
    let mut run = Collapse::new(skin.position);
    for i in 1..6 {
        run.try_edge(&skin, i - 1, i);
    }
    for (i, &j) in run.to.iter().enumerate() {
        assert!(i.abs_diff(j) <= 1);
        assert_eq!(run.to[j], j);
    }
}

#[test]
fn incompatible_geometry_keeps_its_original_indices() {
    assert_eq!(reduce(&mesh(), &[]), None);
    let mut model = mesh();
    model.insert_indices(Indices::U32(vec![0, 1, 9]));
    assert_eq!(reduce(&model, &[[0; 4]; 6]), None);
}
