use bevy::{camera::ScalingMode, prelude::*};

use super::{picking::plane_hit, view_ray};

// Inspect the shop floor or pull back to see the whole valley.
const MIN_HEIGHT: f32 = 8.0;
const MAX_HEIGHT: f32 = 64.0;
const WHEEL_FACTOR: f32 = 0.88;
const RESPONSE: f32 = 12.0;

/// Orthographic y-scale = 2 / visible height. At street level, scale
/// keyboard and edge travel by the view, not by the speed of a dragged map.
pub(super) fn pan_speed(camera: &Camera) -> f32 {
    let height = 2.0 / camera.clip_from_view().y_axis.y.abs();
    (height * 1.15).min(24.0)
}

#[derive(Default)]
pub(super) struct Zoom {
    steps: f32,
    target: Option<f32>,
    cursor: Option<Vec2>,
}

impl Zoom {
    pub(super) fn request(&mut self, steps: f32, cursor: Option<Vec2>) {
        if steps.is_finite() && steps != 0.0 {
            self.steps += steps;
            self.cursor = cursor;
        }
    }

    pub(super) fn active(&self) -> bool {
        self.steps != 0.0 || self.target.is_some()
    }

    pub(super) fn advance(
        &mut self,
        camera: &Camera,
        pose: &GlobalTransform,
        projection: &mut Projection,
        dt: f32,
    ) -> Vec3 {
        let Projection::Orthographic(ortho) = projection else {
            *self = Self::default();
            return Vec3::ZERO;
        };
        let ScalingMode::FixedVertical { viewport_height } = &mut ortho.scaling_mode else {
            *self = Self::default();
            return Vec3::ZERO;
        };
        let old_height = *viewport_height;
        let steps = std::mem::take(&mut self.steps);
        let target = (self.target.unwrap_or(old_height) * WHEEL_FACTOR.powf(steps))
            .clamp(MIN_HEIGHT, MAX_HEIGHT);
        let next = target + (old_height - target) * (-RESPONSE * dt).exp();
        let next = if (next - target).abs() < 0.001 {
            target
        } else {
            next
        };
        self.target = (next != target).then_some(target);
        if next == old_height {
            return Vec3::ZERO;
        }
        *viewport_height = next;

        let Some((cursor, viewport)) = self.cursor.zip(camera.logical_viewport_rect()) else {
            return Vec3::ZERO;
        };
        let ground = |pixel| {
            let ray = camera.viewport_to_world(pose, pixel).ok()?;
            plane_hit(view_ray(ray), 0.0)
        };
        // An orthographic ray's ground offset from the projection origin scales with height.
        let origin = viewport.min
            + viewport.size() * Vec2::new(ortho.viewport_origin.x, 1.0 - ortho.viewport_origin.y);
        ground(cursor)
            .zip(ground(origin))
            .map_or(Vec3::ZERO, |(anchor, center)| {
                (anchor - center) * (1.0 - next / old_height)
            })
    }
}

#[cfg(test)]
mod tests {
    use bevy::camera::{ComputedCameraValues, RenderTargetInfo};

    use super::*;

    const SIZE: UVec2 = UVec2::new(1200, 800);

    fn projection() -> Projection {
        Projection::Orthographic(OrthographicProjection {
            scaling_mode: ScalingMode::FixedVertical {
                viewport_height: 34.0,
            },
            ..OrthographicProjection::default_3d()
        })
    }

    fn camera(projection: &mut Projection) -> Camera {
        projection.update(SIZE.x as f32, SIZE.y as f32);
        Camera {
            computed: ComputedCameraValues {
                clip_from_view: projection.get_clip_from_view(),
                target_info: Some(RenderTargetInfo {
                    physical_size: SIZE,
                    scale_factor: 1.0,
                }),
                ..default()
            },
            ..default()
        }
    }

    fn height(projection: &Projection) -> f32 {
        match projection {
            Projection::Orthographic(ortho) => match ortho.scaling_mode {
                ScalingMode::FixedVertical { viewport_height } => viewport_height,
                _ => panic!("expected fixed height"),
            },
            _ => panic!("expected orthographic projection"),
        }
    }

    #[test]
    fn fine_panning_at_street_level_does_not_slow_strategic_travel() {
        let mut p = projection();
        assert_eq!(pan_speed(&camera(&mut p)), 24.);
        let Projection::Orthographic(o) = &mut p else {
            unreachable!()
        };
        o.scaling_mode = ScalingMode::FixedVertical {
            viewport_height: MIN_HEIGHT,
        };
        assert!((pan_speed(&camera(&mut p)) - 9.2).abs() < 0.001);
    }

    #[test]
    fn every_zoom_frame_preserves_the_ground_point_under_the_cursor() {
        let mut projection = projection();
        let mut transform = Transform::from_xyz(32.0, 40.0, 28.0).looking_at(Vec3::ZERO, Vec3::Y);
        let cursor = Vec2::new(890.0, 230.0);
        let ground = |camera: &Camera, pose: &GlobalTransform| {
            plane_hit(
                view_ray(camera.viewport_to_world(pose, cursor).unwrap()),
                0.0,
            )
            .unwrap()
        };
        let anchor = ground(&camera(&mut projection), &GlobalTransform::from(transform));
        let mut zoom = Zoom::default();
        zoom.request(1.0, Some(cursor));
        for _ in 0..60 {
            let camera = camera(&mut projection);
            let pose = GlobalTransform::from(transform);
            transform.translation += zoom.advance(&camera, &pose, &mut projection, 1.0 / 60.0);
            let new_camera = self::camera(&mut projection);
            let moved = ground(&new_camera, &GlobalTransform::from(transform));
            assert!(
                anchor.distance(moved) < 0.001,
                "{anchor:?} moved to {moved:?}"
            );
        }
        assert_eq!(height(&projection), 34.0 * WHEEL_FACTOR);
    }

    #[test]
    fn fractional_steps_converge_at_twelve_per_second_and_clamp_to_both_limits() {
        let mut projection = projection();
        let camera = camera(&mut projection);
        let pose = GlobalTransform::IDENTITY;
        let mut zoom = Zoom::default();
        zoom.request(0.25, None);
        zoom.advance(&camera, &pose, &mut projection, 1.0 / 60.0);
        let target = 34.0 * WHEEL_FACTOR.powf(0.25);
        let expected = target + (34.0 - target) * (-RESPONSE / 60.0).exp();
        assert!((height(&projection) - expected).abs() < 0.0001);
        assert!(height(&projection) > target);
        zoom.advance(&camera, &pose, &mut projection, 1.0);
        assert_eq!(height(&projection), target);
        for (steps, limit) in [(100.0, MIN_HEIGHT), (-100.0, MAX_HEIGHT)] {
            zoom.request(steps, None);
            zoom.advance(&camera, &pose, &mut projection, 1.0);
            assert_eq!(height(&projection), limit);
            assert!(!zoom.active());
        }
    }
}
