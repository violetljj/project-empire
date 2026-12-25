//! Keep full detail on a small formation, close inspection and the focus
//! of a busy fight. Outside the frame the mesh can still cast a shadow.
//! Switching only the index set preserves the VAT clock and live skeleton.
use crate::{actors::ActorMark, feedback::Corpse};
use bevy::prelude::*;

// Death removes the selection mark before the final fall has settled. Keep
// that body in the lens until it leaves the scene. Otherwise a casualty
// off camera can jump from the shadow tier to 50,000 triangles for seconds.
pub(super) type Body = (
    &'static Transform,
    Option<&'static ActorMark>,
    &'static InheritedVisibility,
);
pub(super) type Drawn = Or<(With<ActorMark>, With<Corpse>)>;

pub(super) fn busy(previous: bool, seen: usize, density: f32) -> bool {
    if previous {
        seen >= 56 && density < 225.
    } else {
        seen >= 85 && density < 205.
    }
}

pub(super) struct Lens {
    clip: Mat4,
    pad: Vec2,
}

impl Lens {
    pub(super) fn new(camera: &Camera, view: &GlobalTransform, density: f32) -> Self {
        let size = camera
            .physical_viewport_size()
            .unwrap_or(UVec2::ONE)
            .as_vec2()
            .max(Vec2::ONE);
        Self {
            clip: camera.clip_from_view() * Mat4::from(view.affine().inverse()),
            pad: Vec2::splat(2. * density) / size,
        }
    }

    fn screen(&self, feet: Vec3) -> Vec2 {
        self.clip
            .transform_point3(feet + Vec3::Y * 0.5)
            .truncate()
            .abs()
    }

    pub(super) fn inside(&self, feet: Vec3) -> bool {
        self.screen(feet).max_element() < 1.
    }

    pub(super) fn frame(&self, feet: Vec3, selected: bool) -> Framing {
        let p = self.screen(feet);
        Framing {
            crowd: true,
            selected,
            centre: p.length_squared(),
            // Distance to the closest frame edge in orthographic tiles.
            outside: ((p - Vec2::ONE) / self.pad).max_element(),
        }
    }
}

#[derive(Clone, Copy)]
pub(super) struct Framing {
    selected: bool,
    crowd: bool,
    centre: f32,
    outside: f32,
}

impl Framing {
    pub(super) fn crowd(mut self, crowd: bool) -> Self {
        self.crowd = crowd;
        self
    }

    pub(super) fn level(self, previous: usize) -> usize {
        if self.selected || self.centre < if previous == 0 { 0.14 } else { 0.085 } {
            0
        } else if self.outside > if previous == 3 { 1.8 } else { 2.2 } {
            3
        } else if !self.crowd {
            0
        } else if self.centre > if previous == 2 { 0.94 } else { 1.14 } {
            // Corners of a packed battle only; preserve the central
            // fighting line and all inspected units at their old tiers.
            2
        } else {
            1
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn count_only_triggers_dense_fights_not_inspection() {
        assert!(!busy(false, 78, 138.));
        assert!(busy(false, 104, 138.));
        assert!(busy(true, 78, 138.));
        assert!(!busy(true, 40, 138.));
        assert!(!busy(true, 120, 300.));
    }

    #[test]
    fn an_unmarked_casualty_keeps_its_framing_until_it_sinks() {
        let mut world = World::new();
        let at = Transform::from_xyz(6., 0., 0.);
        let body = world
            .spawn((at, InheritedVisibility::VISIBLE, Corpse::new(7, 0., 0.)))
            .id();
        let plain = world.spawn((at, InheritedVisibility::VISIBLE)).id();
        let mut roots = world.query_filtered::<Body, Drawn>();
        let (pose, mark, visible) = roots.get(&world, body).expect("still drawn");
        assert!(mark.is_none() && visible.get());
        let lens = Lens {
            clip: Mat4::IDENTITY,
            pad: Vec2::ONE,
        };
        assert_eq!(lens.frame(pose.translation, false).level(3), 3);
        assert!(roots.get(&world, plain).is_err());
        world.despawn(body);
        assert!(roots.get(&world, body).is_err());
    }

    #[test]
    fn preserve_focus_and_keep_weapons_beyond_the_frame() {
        let frame = Framing {
            crowd: true,
            selected: false,
            centre: 0.1,
            outside: -1.,
        };
        assert_eq!(frame.level(0), 0);
        assert_eq!(frame.level(1), 1);
        let edge = Framing {
            centre: 2.,
            outside: 1.6,
            ..frame
        };
        assert_eq!(edge.level(3), 2);
        assert_eq!(edge.crowd(false).level(1), 0);
        assert_eq!(
            Framing {
                outside: 2.4,
                ..edge
            }
            .crowd(false)
            .level(0),
            3
        );
        assert_eq!(
            Framing {
                selected: true,
                ..edge
            }
            .level(2),
            0
        );
        assert_eq!(
            Framing {
                selected: true,
                ..edge
            }
            .level(1),
            0
        );
        assert_eq!(
            Framing {
                outside: 2.4,
                ..edge
            }
            .level(1),
            3
        );
    }
}
