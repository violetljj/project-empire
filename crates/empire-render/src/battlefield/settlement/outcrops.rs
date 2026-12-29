//! Press a stone bed into the street mask only while its visible or
//! remembered model exists. No lookup in the map's resource list.
use super::Paint;
use crate::meridian::Sanctuary;
use bevy::ecs::system::SystemParam;
use bevy::prelude::*;

#[derive(Component)]
pub(crate) struct Outcrop {
    half: Vec2,
    debris: Vec3,
    rich: bool,
}

impl Outcrop {
    pub(crate) fn model(key: &str, scale: f32) -> Option<Self> {
        // Half extents of the v2 rock (not the selection radius). Rich
        // variants and their fallback both use the instance's actual scale.
        let (half, debris) = match key {
            // The waste is host rock, never a second bright lick of gold.
            "gold_mine" | "rich_gold_mine" => (Vec2::new(0.95, 0.75), Vec3::new(0.469, 0.427, 0.396)),
            "stone_mine" => (Vec2::new(0.67, 0.59), Vec3::new(0.516, 0.521, 0.549)),
            "rich_stone_mine" => (Vec2::new(0.67, 0.59), Vec3::new(0.562, 0.546, 0.521)),
            _ => return None,
        };
        Some(Self { half: half * scale, debris, rich: key.starts_with("rich_") })
    }

    /// The same bed can break the surface in several adjacent tiles.
    /// Share a slowly turning strike, then vary the exposure along it.
    /// Never search for neighbours: mining one tile or losing sight of it
    /// must not rotate the outcrop beside it. Keep the full XZ footprint.
    pub(crate) fn bedding(&self, centre: Vec2) -> (Quat, f32) {
        let fold = centre.dot(Vec2::new(0.117, -0.086)).sin();
        // Staggered rows also expose shoulders three tiles apart. A
        // third-turn stride (or its double for the height) repeats the
        // same whole cluster there. Space the nearby lattice directions
        // around the circle; give height an independent, slower X stride.
        let phase = std::f32::consts::TAU * centre.dot(Vec2::new(0.2944, 0.1845));
        let rake = centre.dot(Vec2::new(-1.483, 2.79)).cos();
        let strike = -0.29 + 0.78 * fold;
        let azimuth = strike + phase - 0.051 * (2. * phase).sin() + 0.058 * rake;
        let drift = std::f32::consts::TAU * centre.dot(Vec2::new(0.193, 0.587));
        let spur = (drift + 0.35 * fold + 0.36 * rake).sin();
        // Mostly buried lips and standing spurs share the same ground line.
        let relief = if self.rich { 1. + 0.08 * spur } else { 0.84 + 0.253 * spur };
        (Quat::from_rotation_y(azimuth), relief)
    }

    fn press(&self, pose: &Transform, paint: &mut Paint) {
        let centre = pose.translation.xz();
        let axis = (pose.rotation * Vec3::X).xz();
        let reach = self.half.max_element() + 0.65;
        paint.brush(centre, centre, reach, |p| {
            let delta = p - centre;
            let q = Vec2::new(axis.dot(delta), axis.perp_dot(delta));
            let ridge = (p.x * 7.3 + p.y * 3.7).sin() * (p.y * 9.1 - p.x).cos();
            let d = (q / self.half).length() - 0.95 + ridge * 0.17;
            let dirt = (0.71 - d * 1.13).clamp(0., 1.);
            let contact = (0.83 - d * 1.85).clamp(0., 1.);
            Vec4::new(dirt, 0., contact * contact, 0.)
        });
    }
}

// The terrace already supplies its own paving. Only tamp the earth and
// clear stalks here, not a second pattern of rectangular street stones.
// Its last course is broken into four lobes. Let grass creep back between
// them, but not through the inner dial or the joint under each column.
fn terrace(centre: Vec2, paint: &mut Paint) {
    paint.brush(centre, centre, 2.86, |p| {
        let d = p - centre;
        let r = d.length();
        // The finished shrine faces 45 degrees regardless of GLB yaw.
        let radial = (d.x.abs() - d.y.abs()).abs();
        let flare = (1. - (radial - 0.63) * 1.72).clamp(0., 1.);
        let nick = (3.95 * d.x - 6.16 * d.y).sin() * (7.1 * d.x + 4.76 * d.y).cos();
        let edge = 2.30 + 0.29 * flare + 0.082 * nick;
        let packed = (0.47 + 1.53 * (edge - r)).clamp(0., 0.88);
        let shadow = (0.52 + 1.72 * (edge - r)).clamp(0., 1.);
        Vec4::new(packed, 0., shadow * (0.44 + 0.23 * (1. - r).max(0.)), 0.)
    });
}

#[derive(SystemParam)]
pub(in crate::battlefield) struct Outcrops<'w, 's> {
    standing: Query<'w, 's, (&'static Outcrop, &'static Transform)>,
    added: Query<'w, 's, (), Added<Outcrop>>,
    removed: RemovedComponents<'w, 's, Outcrop>,
    shrines: Query<'w, 's, &'static Sanctuary>,
    arrived: Query<'w, 's, (), Changed<Sanctuary>>,
    departed: RemovedComponents<'w, 's, Sanctuary>,
}

impl Outcrops<'_, '_> {
    pub(super) fn exposures(&self) -> impl Iterator<Item = (&Transform, Vec2, Vec3)> {
        self.standing.iter().map(|(bed, at)| (at, bed.half, bed.debris))
    }

    pub(super) fn changed(&mut self) -> bool {
        let gone = self.removed.read().count() + self.departed.read().count();
        gone > 0 || !self.added.is_empty() || !self.arrived.is_empty()
    }

    pub(super) fn draw(&self, paint: &mut Paint) {
        for site in &self.shrines {
            terrace(site.at.xz(), paint);
        }
        for (deposit, pose) in &self.standing {
            deposit.press(pose, paint);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{blank, tests::valley};

    #[derive(Resource, Default)]
    struct Samples(Vec<[u8; 4]>);

    #[test]
    fn removing_the_last_known_mine_releases_its_ground_even_far_from_town() {
        fn sample(mut beds: Outcrops, mut frames: ResMut<Samples>) {
            if !beds.changed() {
                return;
            }
            let map = valley();
            let mut image = blank(&map);
            let mut paint = Paint { cache: None, pixels: image.data.as_mut().unwrap(), map: &map };
            beds.draw(&mut paint);
            frames.0.push(paint.texel(Vec2::new(4.5, 4.5)).try_into().unwrap());
        }
        let mut app = App::new();
        app.init_resource::<Samples>().add_systems(Update, sample);
        let mine =
            app.world_mut().spawn((Outcrop::model("stone_mine", 1.).unwrap(), Transform::from_xyz(4.5, 0., 4.5))).id();
        app.update();
        app.update();
        app.world_mut().despawn(mine);
        app.update();
        assert_eq!(app.world().resource::<Samples>().0, [[255, 0, 255, 0], [0; 4]]);
    }
}
