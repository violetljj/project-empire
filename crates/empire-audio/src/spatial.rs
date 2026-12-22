use bevy::prelude::*;
use empire_host::{
    input::{BattlefieldContext, frame::Frame, picking::ViewRay},
    runner::WorldView,
};

/// The desktop uses an orthographic camera. Three ground intersections describe the entire
/// viewport, including rotation, aspect ratio and zoom. No camera dependency on the render crate.
#[derive(Clone, Copy)]
pub(crate) struct Listener {
    ray: ViewRay,
    focus: Vec2,
    axes: Mat2,
    inverse: Mat2,
    detail: f32,
}

impl Listener {
    pub fn capture(camera: &Camera, pose: &GlobalTransform) -> Option<Self> {
        let rect = camera.logical_viewport_rect()?;
        let center = rect.center();
        let ray = |pixel| camera.viewport_to_world(pose, pixel).ok();
        let ground = |ray: Ray3d| {
            (ray.direction.y < -0.001)
                .then(|| (ray.origin - *ray.direction * (ray.origin.y / ray.direction.y)).xz())
        };
        let center_ray = ray(center)?;
        let focus = ground(center_ray)?;
        let right = ground(ray(Vec2::new(rect.max.x, center.y))?)? - focus;
        let up = ground(ray(Vec2::new(center.x, rect.min.y))?)? - focus;
        let axes = Mat2::from_cols(right, up);
        if axes.determinant().abs() < 0.001 {
            return None;
        }
        // Input zooms the orthographic span (16..48) while the camera stays at y=40.
        // Use both the projected vertical span and actual boom height for individual sounds.
        let span = 2.0 * up.length() * pose.forward().y.abs();
        let zoom = ((48.0 - span) / 30.0).clamp(0.0, 1.0);
        let detail = 0.24 + 0.76 * zoom * (40.0 / pose.translation().y.max(1.0)).min(1.0);
        Some(Self {
            ray: ViewRay::new(center_ray.origin, *center_ray.direction),
            focus,
            axes,
            inverse: axes.inverse(),
            detail,
        })
    }

    pub fn on_terrain(mut self, view: &WorldView) -> Self {
        let context = BattlefieldContext::default();
        if let Some(hit) = Frame::new(view, &context).terrain_hit(self.ray) {
            self.focus = hit.xz();
        }
        self
    }

    pub fn screen(self, at: Vec2) -> Option<Vec2> {
        let ndc = self.inverse * (at - self.focus);
        (ndc.abs().max_element() <= 1.0).then_some(ndc)
    }

    pub fn ground(self, ndc: Vec2) -> Option<Vec2> {
        Some(self.focus + self.axes * ndc)
    }

    pub fn distance(self, at: Vec2) -> f32 {
        self.focus.distance_squared(at)
    }

    /// The player's own formation is known even beyond the edge of the
    /// viewport. Point toward that banner, never a source of hostile fire.
    pub fn own_bearing(self, at: Vec2) -> f32 {
        let x = (self.inverse * (at - self.focus)).x;
        (x * 0.78).clamp(-0.80, 0.80)
    }

    pub fn point(self, at: Vec2) -> Option<(f32, f32)> {
        self.radial(at, 65.)
    }

    /// A collapsing building radiates across its footprint, not just from
    /// a nail at the centre. Do not expand the screen or fog boundary.
    pub fn collapse(self, at: Vec2) -> Option<(f32, f32)> {
        self.radial(at, 128.)
    }

    fn radial(self, at: Vec2, range_squared: f32) -> Option<(f32, f32)> {
        let ndc = self.screen(at)?;
        // Diffuse the edge before the strict viewport cut. At the strategic zoom
        // even a collapse used to become silent directly beneath the camera.
        let edge = ((1.0 - ndc.abs().max_element()) / 0.20).clamp(0.0, 1.0);
        let gain = self.detail * edge * edge * (3.0 - 2.0 * edge)
            / (1.0 + self.distance(at) / range_squared);
        (gain > 0.035).then_some((gain, ndc.x))
    }
}

#[test]
fn centre_survives_strategic_zoom_and_both_edges_fade_before_cutoff() {
    let listener = Listener {
        ray: ViewRay::new(Vec3::Y, Vec3::NEG_Y),
        focus: Vec2::ZERO,
        axes: Mat2::IDENTITY,
        inverse: Mat2::IDENTITY,
        detail: 0.24,
    };
    let (near, _) = listener.point(Vec2::ZERO).unwrap();
    let (left, pan) = listener.point(Vec2::new(-0.9, 0.0)).unwrap();
    assert!(near > left && pan < -0.8);
    assert_eq!(listener.point(Vec2::new(0.9, 0.0)), Some((left, -pan)));
    assert_eq!(listener.point(Vec2::X), None);
    assert_eq!(listener.point(Vec2::X * 1.5), None);
    assert_eq!(listener.collapse(Vec2::X * 1.5), None);
    let wide = Listener {
        inverse: Mat2::IDENTITY * 0.0625,
        ..listener
    };
    let at = Vec2::X * 8.;
    assert!(wide.collapse(at).unwrap().0 > wide.point(at).unwrap().0);
}
