//! Fit directional shadow depth to the playable diagonal. The camera
//! moves parallel to the ground: only zoom, not a pan, changes the fit.
use super::CAMERA_OFFSET;
use bevy::{
    camera::ScalingMode,
    light::{CascadeShadowConfig, SimulationLightSystems},
    prelude::*,
};

pub(super) fn install(app: &mut App) {
    app.add_systems(
        PostUpdate,
        fit.after(TransformSystems::Propagate)
            .before(SimulationLightSystems::UpdateDirectionalLightCascades),
    );
}

// An orthographic screen ordinate projects to ground at a depth offset
// of y * cot(pitch). Allow tall roofs, low mist, relief and off-screen
// casters in front of that slab; keep a skirt below the valley floor.
fn interval(height: f32) -> (f32, f32) {
    let focus = CAMERA_OFFSET.length();
    let half = height * 0.5 * CAMERA_OFFSET.xz().length() / CAMERA_OFFSET.y;
    ((focus - half - 17.).max(1.), focus + half + 10.)
}

fn fit(
    cameras: Query<(&Projection, &GlobalTransform), With<Camera3d>>,
    mut suns: Query<&mut CascadeShadowConfig, With<DirectionalLight>>,
) {
    let Ok((Projection::Orthographic(lens), pose)) = cameras.single() else {
        return;
    };
    let ScalingMode::FixedVertical { viewport_height } = lens.scaling_mode else {
        return;
    };
    // The side-on animation review does not use this pitch.
    if (pose.back().y - CAMERA_OFFSET.normalize().y).abs() > 0.001 {
        return;
    }
    let (near, far) = interval(viewport_height * lens.scale);
    for mut config in &mut suns {
        // Keep the first slice for foreground peaks. Its overlap also
        // protects the start of the more detailed receiver slice.
        match *config.bounds.as_slice() {
            [a, b] if (a, b) != (near, far) => config.bounds.copy_from_slice(&[near, far]),
            [b] if b != far || config.minimum_distance != near => {
                config.minimum_distance = near;
                config.bounds[0] = far;
            }
            _ => {}
        }
    }
}

#[test]
fn shadow_interval_follows_the_slab_at_both_zoom_limits() {
    let back = CAMERA_OFFSET.normalize();
    for height in [8., 34., 64.] {
        let (near, far) = interval(height);
        assert!(near > 0. && far - near < 124.);
        for edge in [-0.5, 0.5] {
            for elevation in [-4., 0., 8.] {
                let y = CAMERA_OFFSET.y + back.xz().length() * edge * height;
                let depth = (y - elevation) / back.y;
                assert!((near..far).contains(&depth));
            }
        }
    }
}
