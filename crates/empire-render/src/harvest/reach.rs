//! Follow the actual reaching gesture, including entering the loop from
//! a walk. The eight older civilian bakes lean once; the newer pair lean
//! right and left at different times. The socket follows both already.
use crate::{
    actors::UnitPoses,
    vat::{Playback, PoseClock, VatBake},
};
use bevy::{ecs::system::SystemParam, prelude::*};
use empire_host::runner::EntityView;

#[derive(SystemParam)]
pub(super) struct Reach<'w, 's> {
    actors: UnitPoses<'w>,
    bodies: Query<'w, 's, (&'static Children, &'static Transform)>,
    poses: Query<'w, 's, &'static PoseClock>,
    playback: Res<'w, Playback>,
    time: Res<'w, Time>,
}

pub(super) struct Stroke {
    pub frame: f32,
    pub paired: bool,
    pub scale: f32,
}

impl Reach<'_, '_> {
    fn read(&self, worker: &EntityView, clip: &str) -> Option<(&Transform, &VatBake, &PoseClock)> {
        let (root, bake) = self.actors.unit(worker)?;
        let (parts, body) = self.bodies.get(root).ok()?;
        let pose = parts
            .into_iter()
            .find_map(|&child| self.poses.get(child).ok())?;
        (bake.find(clip) == Some(pose.tag.value & 7)).then_some((body, bake, pose))
    }

    fn time(&self) -> (f32, f32) {
        let wrap = self.time.wrap_period();
        let now = self
            .playback
            .elapsed(self.time.elapsed())
            .as_secs_f64()
            .rem_euclid(wrap.as_secs_f64()) as f32;
        (now, wrap.as_secs_f32())
    }

    pub(super) fn stroke(&self, worker: &EntityView, clip: &str, aim: Quat) -> Option<Stroke> {
        let (body, bake, pose) = self.read(worker, clip)?;
        // Don't dislodge a chip on the way into the berth.
        if body.rotation.dot(aim).abs() < 0.995 {
            return None;
        }
        let (now, wrap) = self.time();
        let phase = bake.phase(&pose.tag, now, wrap);
        let socket = bake.back.as_ref()?;
        Some(Stroke {
            frame: phase * bake.clip_timing(pose.tag.value & 7).0 * 30.,
            paired: bake.paired_strokes(),
            scale: socket.follow(bake, pose, phase, now, wrap).scale.x,
        })
    }

    pub(super) fn contact(&self, worker: &EntityView, at: Vec2) -> Option<(Vec2, u32)> {
        let (body, bake, pose) = self.read(worker, "forage")?;
        let socket = bake.back.as_ref()?;
        let (now, wrap) = self.time();
        let follow = |p| socket.follow(bake, pose, p, now, wrap).translation;
        let phase = bake.phase(&pose.tag, now, wrap);
        // Compare with the recovery key of this exact body, so terrain,
        // crossfades and a wound moving the shoulder aren't phantom work.
        contact(at, body.rotation, follow(phase) - follow(0.))
    }
}

fn contact(at: Vec2, facing: Quat, lean: Vec3) -> Option<(Vec2, u32)> {
    let forward = (facing * Vec3::Z).xz();
    // At the centre the hand can reach across either side of the row.
    let towards = if at.length_squared() < 0.41 * 0.41 {
        1.
    } else {
        -forward.dot(at.normalize_or_zero())
    };
    let amplitude = ((lean.z - 0.15 * lean.y) * 8.6 * towards.max(0.)).clamp(0., 1.);
    // In the direct bakes the plucking wrists travel from ~0.30 to
    // 0.39–0.45 tiles in front of the planted feet. Not the field rim.
    let hand = at + forward * (0.30 + 1.1 * lean.z) + (facing * Vec3::X).xz() * (1.15 * lean.x);
    let pressure = (31. * amplitude).round() as u32;
    (pressure > 0).then_some((hand, pressure))
}

#[test]
fn the_actual_two_plucks_land_on_opposite_sides_and_recovery_is_still() {
    let at = Vec2::NEG_Y;
    let reach = |x| Vec3::new(x, -0.046, 0.11);
    let (right, r) = contact(at, Quat::IDENTITY, reach(-0.052)).expect("right hand");
    let (left, l) = contact(at, Quat::IDENTITY, reach(0.045)).expect("left hand");
    assert!(left.x - right.x > 0.10 && r == 31 && l == 31);
    assert!((right.y + 0.58).abs() < 0.01);
    let (middle, _) = contact(Vec2::ZERO, Quat::IDENTITY, reach(-0.052)).expect("central row");
    assert!((middle.y - 0.42).abs() < 0.01);
    assert!(contact(at, Quat::IDENTITY, Vec3::ZERO).is_none());
    assert!(contact(-at, Quat::IDENTITY, reach(-0.052)).is_none());
    // Shorter civic bake: its single, deeper bend reaches just as far.
    assert!(
        contact(at, Quat::IDENTITY, Vec3::new(0.013, -0.164, 0.088)).is_some_and(|(_, p)| p >= 29)
    );
}
