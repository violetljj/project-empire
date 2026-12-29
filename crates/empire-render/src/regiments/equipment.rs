//! A prop outside the VAT draw still belongs to a moving person. Read the
//! same part as the issued weapon, once per visible bearer or new shot.
use crate::vat::{Playback, PoseClock, Response};
use bevy::{ecs::system::SystemParam, prelude::*};
use empire_contracts::generated::RegimentArchetype as Kind;

#[derive(SystemParam)]
pub(super) struct Fittings<'w, 's> {
    time: Res<'w, Time>,
    playback: Res<'w, Playback>,
    bodies: Query<'w, 's, &'static Children>,
    galleries: Query<'w, 's, &'static crate::building_atlas::Gallery>,
    parts: Query<'w, 's, (&'static PoseClock, &'static Transform)>,
}

#[derive(Default, Clone, Copy)]
pub(super) struct Grip {
    motion: Response,
    draw: f32,
    stride: Option<f32>,
}

impl Fittings<'_, '_> {
    pub(super) fn gallery(&self, root: Entity) -> Option<crate::building_atlas::Gallery> {
        self.galleries.get(root).ok().cloned()
    }

    // The actor rides the water surface. Its VAT children, not the actor,
    // also carry the heave and heel applied by float_hulls.
    pub(super) fn deck(&self, root: Entity, at: Transform) -> (Transform, f32) {
        self.bodies
            .get(root)
            .ok()
            .and_then(|parts| parts.iter().find_map(|part| self.parts.get(part).ok()))
            .map_or((at, 0.), |(pose, swell)| {
                let stroke = pose.release.filter(|(clip, _)| *clip == pose.tag.value & 7);
                (
                    at.mul_transform(*swell),
                    stroke.map_or(0., |(_, phase)| phase),
                )
            })
    }

    pub(super) fn read(&self, root: Entity) -> Grip {
        let Some((pose, _)) = self
            .bodies
            .get(root)
            .ok()
            .and_then(|parts| parts.iter().find_map(|part| self.parts.get(part).ok()))
        else {
            return Grip::default();
        };
        let tag = pose.tag.value;
        let (now, wrap) = self.playback.clock(&self.time);
        let phase = pose.strike(now, wrap).unwrap_or_default();
        // The quiver twists with the draw; it is already back in guard
        // by the time the next nock is brought to the string.
        let smooth = |t: f32| {
            let t = t.clamp(0., 1.);
            t * t * (3. - 2. * t)
        };
        let draw = smooth((phase - 0.16) / 0.31) * (1. - smooth((phase - 0.65) / 0.28));
        Grip {
            motion: pose.response,
            draw,
            stride: (tag >= 0xc000_0000).then_some(((tag >> 14) & 1023) as f32 / 1024.),
        }
    }
}

impl Grip {
    /// Same hip, scapular turn and settlement as carried_pose/yield_seat.
    /// Do not tilt a shelter, siege piece or ship about a human hip.
    pub(super) fn carry(self, p: Vec3, mounted: bool) -> Vec3 {
        let m = self.motion;
        let (pivot, turn, shift) = if mounted {
            (
                Vec3::Y * 0.866,
                Vec3::new(m.pitch, 0.43 * m.shoulder, 0.85 * m.shoulder),
                Vec3::ZERO,
            )
        } else {
            (
                Vec3::new(0., 0.31, -0.015),
                Vec3::new(m.pitch, m.shoulder, 0.34 * m.shoulder),
                Vec3::new(m.offset.x, -m.sink, m.offset.y),
            )
        };
        pivot + Quat::from_scaled_axis(turn) * (p - pivot) + shift
    }

    /// The loaded shaft follows both hands around the shoulder; the
    /// flag ferrule below stays with the sash. Same pivots as aim_pose.
    pub(super) fn weapon(self, p: Vec3, mounted: bool) -> Vec3 {
        let mut ready = p;
        if self.motion.elevation > 0. {
            let collar = Vec3::new(0., if mounted { 1.051 } else { 0.607 }, 0.055);
            let turn = Quat::from_rotation_x(-self.motion.elevation);
            ready = collar + turn * (p - collar);
        }
        self.carry(ready, mounted)
    }

    pub(super) fn socket(self, kind: Kind, at: Transform) -> Vec3 {
        // The boot stays on the sash at every zoom. A draw sweeps the
        // bottom of the diagonal quiver across the back by ~8 cm in VAT.
        let mounted = matches!(kind, Kind::LightCavalry | Kind::HeavyCavalry);
        let p = if mounted {
            Vec3::new(-0.052, 0.864, -0.085)
        } else if kind == Kind::Archer {
            let mut p =
                Vec3::new(-0.015, 0.465, -0.094).lerp(Vec3::new(0.058, 0.447, -0.048), self.draw);
            if let Some(step) = self.stride {
                p.x += 0.012 * (step * std::f32::consts::TAU).sin();
                p.y -= 0.032;
                p.z += 0.019;
            }
            p
        } else {
            Vec3::new(-0.031, 0.454, -0.073)
        };
        at.transform_point(self.carry(p, mounted))
    }
}

#[test]
fn collar_adds_to_the_draw_without_bending_the_shaft_or_lifting_the_sash() {
    for mounted in [true, false] {
        let mut body = Grip::default();
        body.motion.pitch = -0.102;
        let mut pitched = body;
        pitched.motion.elevation = 0.198;
        let grip = Vec3::new(0.13, if mounted { 1.06 } else { 0.62 }, 0.21);
        let shaft = pitched.weapon(grip + Vec3::Z * 0.48, mounted) - pitched.weapon(grip, mounted);
        assert!((shaft.length() - 0.48).abs() < 1e-5);
        assert!((shaft.y.atan2(shaft.z) - 0.3).abs() < 1e-5);
        assert_eq!(body.carry(grip, mounted), pitched.carry(grip, mounted));
    }
}

#[test]
fn quiver_and_boot_turn_together_but_zoom_does_not_move_the_sash() {
    let at = Transform::from_xyz(13., 0.3, 26.).with_rotation(Quat::from_rotation_y(1.2));
    for (draw, quiver) in [
        (0., Vec3::new(-0.003, 0.464, -0.079)),
        (1., Vec3::new(0.075, 0.445, -0.016)),
    ] {
        let rig = Grip { draw, ..default() };
        let heel = rig.socket(Kind::Archer, at);
        assert!(heel.distance(at.transform_point(quiver)) < 0.038);
    }
    let mut rig = Grip::default();
    rig.motion.sink = 0.04;
    assert!((rig.carry(Vec3::Y, false).y - 0.96).abs() < 1e-5);
}
