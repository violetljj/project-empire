//! Check an advancing shoulder against the *other* visible bodies around
//! a fight. A lone duel keeps its authored reach. There are no target IDs,
//! host queries, time changes or changes to the foot / selection transforms.
use super::{duel::Pose, rise};
use bevy::prelude::*;
use bevy::platform::collections::HashMap;

const CELL: f32 = 1.24;

#[derive(Clone, Copy)]
struct Body {
    at: Vec3,
    front: Vec2,
    radius: f32,
    mounted: bool,
    previous: Option<usize>,
}

impl Body {
    fn cell(&self) -> IVec2 {
        (self.at.xz() / CELL).floor().as_ivec2()
    }

    fn local(&self, relative: Vec2) -> Vec2 {
        Vec2::new(-self.front.perp_dot(relative), self.front.dot(relative))
    }
}

#[derive(Default)]
pub(super) struct Crowd {
    heads: HashMap<IVec2, usize>,
    bodies: Vec<Body>,
    strikes: Vec<(usize, Pose)>,
}

impl Crowd {
    pub fn clear(&mut self) {
        self.heads.clear();
        self.bodies.clear();
        self.strikes.clear();
    }

    /// The formation has no preferred rendering order. Assemble all the
    /// silhouettes before projecting any one attack into their free space.
    pub fn add(&mut self, root: &GlobalTransform, mounted: bool, moving: Option<Pose>) {
        let index = self.bodies.len();
        let mut body = Body {
            at: root.translation(),
            front: root.affine().matrix3.z_axis.xz().normalize_or_zero(),
            radius: if mounted { 0.36 } else { 0.247 },
            mounted,
            previous: None,
        };
        body.previous = self.heads.insert(body.cell(), index);
        self.bodies.push(body);
        if let Some(pose) = moving {
            self.strikes.push((index, pose));
        }
    }

    fn check(&self, index: usize, drive: Vec3, commitment: f32) -> Vec3 {
        if commitment <= 0. || self.bodies.len() < 3 {
            return drive;
        }
        let me = self.bodies[index];
        let center = me.cell();
        let height = if me.mounted { 0.84 } else { 0.56 };
        let step = if me.mounted { 0.15 } else { 0.088 };
        let chest = height * drive.xz() + Vec2::Y * (commitment * step);
        let mut nearest = 0.0_f32;
        let mut second = 0.0_f32;
        let mut pressure = Vec2::ZERO;
        for x in -1..=1 {
            for y in -1..=1 {
                let mut next = self.heads.get(&(center + IVec2::new(x, y))).copied();
                while let Some(i) = next {
                    let other = self.bodies[i];
                    next = other.previous;
                    let offset = other.at - me.at;
                    if i == index
                        || offset.y.abs() >= 0.35
                        || offset.xz().length_squared() >= CELL * CELL
                    {
                        continue;
                    }
                    let level = 1. - rise(offset.y.abs(), 0.10, 0.35);
                    let near = level * (1. - rise(offset.xz().length(), 0.84, CELL));
                    second = second.max(nearest.min(near));
                    nearest = nearest.max(near);
                    // The neck of a mount extends ahead of its rider.
                    let lead = if other.mounted { 0.17 } else { 0.054 };
                    let obstacle = me.local(offset.xz() + other.front * lead);
                    let delta = obstacle - chest;
                    let radius = me.radius + other.radius;
                    let gap = delta.length();
                    let fold = (radius + 0.060 - gap).clamp(0., 0.22);
                    // A second body next to the swinging elbow needs a
                    // little lateral clearance even when both chests clear.
                    let elbow = (1. - rise((delta.y - 0.10).abs(), 0.13, 0.45))
                        * rise(delta.x.abs(), 0.18, 0.34)
                        * (1. - rise(delta.x.abs(), radius, radius + 0.22));
                    let away = delta / gap.max(0.07);
                    pressure -= (away * fold + Vec2::X * (delta.x.signum() * elbow * 0.052)) * near;
                }
            }
        }
        // Concurrent contacts do not add unlimited sway. Never lean farther
        // into a strike to make space behind the back. Balance filters the
        // target together with the original drive, before hit recoil.
        let give = (pressure / height).clamp(Vec2::new(-0.16, -0.235), Vec2::new(0.16, 0.));
        let weight = commitment * second;
        let delta = give * weight;
        Vec3::new(
            drive.x + delta.x,
            drive.y,
            drive.z + delta.y.max((-0.17 - drive.z).min(0.)),
        )
    }

    pub fn resolve(&self) -> impl Iterator<Item = Pose> + '_ {
        self.strikes.iter().map(|(index, pose)| Pose {
            root: pose.root,
            drive: self.check(*index, pose.drive, pose.committed),
            committed: pose.committed,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pose() -> Pose {
        Pose {
            root: Entity::PLACEHOLDER,
            drive: Vec3::new(0., 0., 0.32),
            committed: 1.,
        }
    }

    #[test]
    fn a_duel_or_a_different_terrace_does_not_shorten_a_strike() {
        let mut c = Crowd::default();
        c.add(&GlobalTransform::IDENTITY, false, Some(pose()));
        c.add(&GlobalTransform::from_xyz(0., 0., 0.60), false, None);
        assert_eq!(c.check(0, pose().drive, 1.), pose().drive);
        c.add(&GlobalTransform::from_xyz(0.31, 0.7, 0.22), false, None);
        assert_eq!(c.check(0, pose().drive, 1.), pose().drive);
    }

    #[test]
    fn the_near_shoulder_yields_across_cell_boundaries_not_in_a_wind_up() {
        for mounted in [false, true] {
            for side in [-1., 1.] {
                let mut c = Crowd::default();
                c.add(&GlobalTransform::IDENTITY, mounted, Some(pose()));
                c.add(&GlobalTransform::from_xyz(0., 0., 0.60), false, None);
                c.add(
                    &GlobalTransform::from_xyz(side * 0.46, 0., 0.35),
                    mounted,
                    None,
                );
                assert_eq!(c.check(0, pose().drive, 0.), pose().drive);
                let d = c.resolve().next().expect("one visible strike").drive;
                assert!(d.x * side < -0.03 && d.x.abs() <= 0.16);
                assert!(d.z < pose().drive.z && d.z > 0.);
                assert_eq!(d.y, 0.);
                c.clear();
                assert!(c.resolve().next().is_none());
            }
        }
    }
}
