use super::Roof;
use bevy::prelude::{Mat3, Vec3};

/// Trees come from this viewer's rendered scenery, not the simulation map.
/// Search a narrow projected strip. Thin gaps in the cards and trees
/// *behind* the figure are left to the existing per-pixel depth test.
#[derive(Default)]
pub(super) struct Crowns {
    rows: Vec<Vec3>,
    half: Vec3,
}

impl Crowns {
    pub(super) fn index(&mut self, plane: Mat3, roots: impl Iterator<Item = Vec3>) {
        self.rows.clear();
        self.half = plane.y_axis.abs() * 1.45 + Vec3::splat(1.2);
        self.rows.extend(roots.map(|p| plane * (p + Vec3::Y * 2.1)));
        self.rows.sort_unstable_by(|a, b| a.x.total_cmp(&b.x));
    }

    pub(super) fn covers(&self, at: Vec3, margin: f32) -> bool {
        let radius = margin + self.half.x;
        let first = self.rows.partition_point(|r| r.x < at.x - radius);
        self.rows[first..]
            .iter()
            .take_while(|r| r.x <= at.x + radius)
            .any(|&p| {
                Roof {
                    at: p,
                    half: self.half,
                }
                .covers(at, margin)
            })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_row_of_trees_only_covers_the_rear_and_felling_clears_the_index() {
        let mut crowns = Crowns::default();
        for turn in 0..4 {
            let yaw = std::f32::consts::FRAC_PI_2 * turn as f32;
            let plane = Mat3::from_rotation_x(0.5) * Mat3::from_rotation_y(yaw);
            let local = |x: f32| plane.transpose() * Vec3::X * x;
            crowns.index(
                plane,
                [local(12.), local(-9.), local(1.), local(7.)].into_iter(),
            );
            let p = plane * (local(1.) + Vec3::Y);
            assert!(crowns.covers(p - Vec3::Z * 2., 0.6));
            assert!(!crowns.covers(p + Vec3::Z * 6., 0.6));
            assert!(!crowns.covers(p - Vec3::X * 5., 0.6));
            crowns.index(plane, std::iter::empty());
            assert!(!crowns.covers(p - Vec3::Z * 2., 0.6));
        }
    }
}
