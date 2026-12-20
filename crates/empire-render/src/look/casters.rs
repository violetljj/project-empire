//! Directional-shadow submission for the orthographic battlefield. Bevy fits
//! a rotation-stable square map around each slice. Its corners can include
//! thousands of remembered trees that cannot shadow a single view ray.
//! Only change the visibility planes; never move a shadow texel.
use bevy::camera::{CameraProjection, primitives::CascadesFrusta};
use bevy::light::{CascadeShadowConfig, Cascades, SimulationLightSystems};
use bevy::prelude::*;
use bevy::shape::{HalfSpace, ViewFrustum};

pub(super) fn install(app: &mut App) {
    app.add_systems(
        PostUpdate,
        fit_casters
            .after(SimulationLightSystems::UpdateLightFrusta)
            .before(SimulationLightSystems::CheckLightVisibility),
    );
}

fn fit_casters(
    mut ray_bounds: Local<Option<bool>>,
    cameras: Query<(&Projection, &GlobalTransform), With<Camera3d>>,
    mut suns: Query<(&Cascades, &CascadeShadowConfig, &mut CascadesFrusta), With<DirectionalLight>>,
) {
    let directed = *ray_bounds.get_or_insert_with(|| {
        std::env::var("EMPIRE_PREV_CASTERS").as_deref() != Ok("1")
    });
    for (cascades, config, mut frusta) in &mut suns {
        for (camera, slices) in &mut frusta.frusta {
            let Ok((Projection::Orthographic(projection), pose)) = cameras.get(*camera) else { continue };
            let Some(maps) = cascades.cascades.get(camera) else { continue };
            let mut near = 0.0;
            for (index, ((frustum, map), &far)) in slices.iter_mut().zip(maps).zip(&config.bounds).enumerate() {
                // Include the entire blend with the previous slice and the low
                // mist along each ray, not just the patch touching the ground.
                let corners = projection.get_frustum_corners(-near, -far)
                    .map(|v| Vec3::from(pose.affine().transform_point3a(v)));
                near = far * (1.0 - config.overlap_proportion);
                let sun = map.world_from_cascade.z_axis.truncate();
                // Extra room for wind and vertex animations, plus normal bias,
                // shadow filtering and sub-texel rounding in the light view.
                let margin = 2.0 + 16.0 * map.texel_size;
                if let Some(sides) = envelope(corners, sun, pose.back().as_vec3(), margin) {
                    frustum.half_spaces[..4].copy_from_slice(&sides);
                    // Keep the tight sky floor and both depth bounds of the
                    // short near slice. The long slice benefits more from
                    // bounding the one-way shadow ray in screen space.
                    if directed && (index > 0 || config.bounds.len() == 1) {
                        let [side, base] = sunward_planes(
                            &corners, sun, pose.right().as_vec3(), pose.up().as_vec3(), margin,
                        );
                        // Leave the cross-ray strip and the projected far edge
                        // (plane 2) intact. Bevy skips its near plane for casters.
                        frustum.half_spaces[3] = side;
                        frustum.half_spaces[ViewFrustum::FAR_PLANE_IDX] = base;
                    }
                }
                if let Some(floor) = caster_floor(index, &corners, sun, margin) {
                    frustum.half_spaces[ViewFrustum::FAR_PLANE_IDX] = floor;
                }
            }
        }
    }
}

// A shadow caster is on a ray, not just on the infinite line through a
// receiver. For either screen axis choose n so n.sun >= 0. For any receiver
// r inside the slice and any t >= 0, n.(r + t*sun) >= min(n.corners).
// This clips the side that projects *away* from the view without assuming
// a ground height, a tree size, or which entities are in sight.
fn sunward_planes(corners: &[Vec3; 8], sun: Vec3, right: Vec3, up: Vec3, margin: f32) -> [HalfSpace; 2] {
    [right, up].map(|axis| {
        let normal = if axis.dot(sun) < 0. { -axis } else { axis };
        let low = corners.iter().map(|p| normal.dot(*p)).fold(f32::INFINITY, f32::min);
        HalfSpace::new(normal.extend(margin - low))
    })
}

// Near the camera the first slice can be entirely above the trees. An
// upward ray from any receiver in that slice (including mist) stays above
// its lowest corner. Use this bound rather than the light's far plane for
// submission only. Keep a margin for PCF, normal bias and vertex motion.
fn caster_floor(index: usize, corners: &[Vec3; 8], sun: Vec3, margin: f32) -> Option<HalfSpace> {
    if index != 0 || sun.y <= 0.0 {
        return None;
    }
    let lowest = corners.iter().map(|p| p.y).fold(f32::INFINITY, f32::min);
    (lowest > margin).then(|| HalfSpace::new(Vec3::Y.extend(margin - lowest)))
}

// The long axis of a slice runs along camera depth. Project onto the plane
// perpendicular to the sun and align one side to that projected axis. All
// four normals are perpendicular to sunlight: an off-screen caster anywhere
// on the line from a receiver to the sun has the same signed distances.
fn envelope(corners: [Vec3; 8], sun: Vec3, back: Vec3, margin: f32) -> Option<[HalfSpace; 4]> {
    let across = back.cross(sun).try_normalize()?;
    let along = sun.cross(across);
    Some([across, -across, along, -along].map(|normal| {
        let low = corners.iter().map(|p| normal.dot(*p)).fold(f32::INFINITY, f32::min);
        HalfSpace::new(normal.extend(margin - low))
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn directed_bounds_keep_mist_and_offscreen_casters_in_all_quadrants() {
        let pose = Transform::from_translation(Vec3::splat(40.)).looking_at(Vec3::ZERO, Vec3::Y);
        let (x, y, z) = (pose.right().as_vec3(), pose.up().as_vec3(), pose.back().as_vec3());
        let corners = std::array::from_fn(|i| {
            pose.translation + x * if i & 1 == 0 { -18. } else { 18. }
                + y * if i & 2 == 0 { -10. } else { 10. }
                - z * if i & 4 == 0 { 36. } else { 160. }
        });
        for dx in [-1., 0., 1.] {
            for dy in [-1., 0., 1.] {
                let sun = (dx * x + dy * y + z).normalize();
                let planes = sunward_planes(&corners, sun, x, y, 3.);
                let inside = |p: Vec3| planes.iter().all(|h| h.normal_d().dot(p.extend(1.)) >= 0.);
                for corner in corners {
                    for offset in [Vec3::X, Vec3::Y, Vec3::Z] {
                        assert!(inside(corner + 2.99 * offset));
                        assert!(inside(corner + 120. * sun - 2.99 * offset));
                    }
                }
                if dx != 0. || dy != 0. {
                    assert!(!inside(-120. * sun));
                }
            }
        }
    }

    #[test]
    fn sky_slice_keeps_sunward_casters_and_its_filter_margin() {
        let mut corners = [Vec3::new(0., 45., 0.); 8];
        corners[4] = Vec3::new(1., 8., 4.);
        let sun = Vec3::new(56., 39., -25.).normalize();
        let floor = caster_floor(0, &corners, sun, 3.).unwrap();
        let inside = |p: Vec3| floor.normal_d().dot(p.extend(1.)) > 0.;
        for corner in corners {
            assert!(inside(corner - 2.99 * Vec3::Y));
            assert!(inside(corner + 100. * sun));
        }
        assert!(!inside(Vec3::Y * 4.99));
        assert!(caster_floor(1, &corners, sun, 3.).is_none());
        assert!(caster_floor(0, &corners, -sun, 3.).is_none());
        corners[0].y = 2.8;
        assert!(caster_floor(0, &corners, sun, 3.).is_none());
    }

    #[test]
    fn keeps_offscreen_shadows_and_rejects_unused_corners() {
        let corners = std::array::from_fn(|i| Vec3::new(
            if i & 1 == 0 { -18. } else { 18. },
            if i & 2 == 0 { -10. } else { 10. },
            if i & 4 == 0 { -32. } else { -160. },
        ));
        let sun = Vec3::new(3., 0., 4.).normalize();
        let sides = envelope(corners, sun, Vec3::Z, 3.).unwrap();
        let inside = |p: Vec3| sides.iter().all(|s| s.normal_d().dot(p.extend(1.)) >= 0.);
        for corner in corners {
            for axis in [Vec3::X, Vec3::Y, Vec3::Z] {
                assert!(inside(corner + 120. * sun + 2.99 * axis));
                assert!(inside(corner + 120. * sun - 2.99 * axis));
            }
        }
        assert!(!inside(Vec3::new(0., 15., -75.)));
        assert!(envelope(corners, Vec3::Z, Vec3::Z, 3.).is_none());
    }
}
