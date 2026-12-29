//! A line across bind Z tears the last row of the pennant. The hoist,
//! piping, separate embroidery and the reverse skin all cross that line.
//! Follow the sewn triangles to the staff, not through it to the ferrules.
use bevy::mesh::Indices;

pub(super) fn cut(
    points: &[[f32; 3]],
    links: &[[f32; 2]],
    triangles: &Indices,
) -> Option<Vec<bool>> {
    let cloth = |i: usize| points[i][1] > 1.17 && links[i][0].round() == 255.;
    // Exclude small lance streamers and the hanging straps on the bridle.
    if !(0..points.len()).any(|i| points[i][2] < -0.32 && cloth(i)) {
        return None;
    }
    let mut fly: Vec<_> = (0..points.len())
        .map(|i| points[i][2] < 0. && cloth(i))
        .collect();
    let mut faces = triangles.iter();
    let mut seam = Vec::new();
    while let (Some(a), Some(b), Some(c)) = (faces.next(), faces.next(), faces.next()) {
        let corners = [a, b, c];
        if !corners.iter().all(|&i| fly[i]) && corners.into_iter().all(cloth) {
            seam.push(corners);
        }
    }
    // Only the short positive-Z allowance can still be unclassified.
    loop {
        let before = seam.len();
        seam.retain(|corners| {
            if !corners.iter().any(|&i| fly[i]) {
                return true;
            }
            for &i in corners {
                fly[i] = true;
            }
            false
        });
        if before == seam.len() {
            break;
        }
    }
    Some(fly)
}

#[test]
fn the_fold_includes_the_hem_but_not_the_identically_weighted_staff() {
    let mut points = [-0.62, -0.04, 0.01, 0.03, 0.05, 0.08, 0.09, 0.12].map(|z| [-0.24, 1.57, z]);
    let links = [[255., 0.]; 8];
    let triangles = Indices::U16(vec![2, 3, 4, 1, 2, 3, 0, 1, 2, 5, 6, 7]);
    assert_eq!(
        cut(&points, &links, &triangles),
        Some(vec![true, true, true, true, true, false, false, false])
    );
    points[0][2] = -0.14;
    assert!(cut(&points, &links, &triangles).is_none());
}
