//! Press a stone bed into the street mask only while its visible or
//! remembered model exists. No lookup in the map's resource list.
use super::Paint;
use bevy::ecs::system::SystemParam;
use bevy::prelude::*;

#[derive(Component)]
pub(crate) struct Outcrop(Vec2);

impl Outcrop {
    pub(crate) fn model(key: &str, scale: f32) -> Option<Self> {
        // Half extents of the v2 rock (not the selection radius). Rich
        // variants and their fallback both use the instance's actual scale.
        let half = match key {
            "gold_mine" | "rich_gold_mine" => Vec2::new(0.95, 0.75),
            "stone_mine" | "rich_stone_mine" => Vec2::new(0.67, 0.59),
            _ => return None,
        };
        Some(Self(half * scale))
    }

    fn press(&self, pose: &Transform, paint: &mut Paint) {
        let centre = pose.translation.xz();
        let axis = (pose.rotation * Vec3::X).xz();
        let reach = self.0.max_element() + 0.65;
        paint.brush(centre, centre, reach, |p| {
            let delta = p - centre;
            let q = Vec2::new(axis.dot(delta), axis.perp_dot(delta));
            let ridge = (p.x * 7.3 + p.y * 3.7).sin() * (p.y * 9.1 - p.x).cos();
            let d = (q / self.0).length() - 0.95 + ridge * 0.17;
            let dirt = (0.71 - d * 1.13).clamp(0., 1.);
            let contact = (0.83 - d * 1.85).clamp(0., 1.);
            Vec4::new(dirt, 0., contact * contact, 0.)
        });
    }
}

#[derive(SystemParam)]
pub(in crate::battlefield) struct Outcrops<'w, 's> {
    standing: Query<'w, 's, (&'static Outcrop, &'static Transform)>,
    added: Query<'w, 's, (), Added<Outcrop>>,
    removed: RemovedComponents<'w, 's, Outcrop>,
}

impl Outcrops<'_, '_> {
    pub(super) fn exposures(&self) -> impl Iterator<Item = (&Transform, Vec2)> {
        self.standing.iter().map(|(bed, at)| (at, bed.0))
    }

    pub(super) fn changed(&mut self) -> bool {
        self.removed.read().count() > 0 || !self.added.is_empty()
    }

    pub(super) fn draw(&self, paint: &mut Paint) {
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
        let mine = app.world_mut().spawn((
            Outcrop::model("stone_mine", 1.).unwrap(),
            Transform::from_xyz(4.5, 0., 4.5),
        )).id();
        app.update();
        app.update();
        app.world_mut().despawn(mine);
        app.update();
        assert_eq!(app.world().resource::<Samples>().0, [[255, 0, 255, 0], [0; 4]]);
    }
}
