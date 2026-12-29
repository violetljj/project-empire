//! When one file falls under a volley the men should not all land parallel.
//! Turn the complete baked take round the last support, not individual VAT
//! vertices. Never move the unit, its visibility sample or its selection.
use super::{ActorMark, Corpse};
use crate::vat::{PoseClock, VatMaterial};
use bevy::{
    ecs::{entity::EntityHashMap, system::SystemParam},
    prelude::*,
};

type Part = (
    &'static PoseClock,
    &'static MeshMaterial3d<VatMaterial>,
    &'static mut Transform,
);

type Fallen = (&'static ActorMark, &'static Children, &'static Transform);
type Falling = (Changed<ActorMark>, Without<Corpse>);

#[derive(SystemParam)]
pub(crate) struct Landings<'w, 's> {
    changed: Query<'w, 's, Fallen, Falling>,
    parts: Query<'w, 's, Part, (Without<ActorMark>, Without<Corpse>)>,
    materials: Res<'w, Assets<VatMaterial>>,
    active: Local<'s, EntityHashMap<Landing>>,
}

struct Landing {
    base: Transform,
    since: f32,
    duration: f32,
    support: Vec3,
    yaw: f32,
    catch: f32,
    impact: f32,
}

fn ramp(t: f32, from: f32, to: f32) -> f32 {
    let u = ((t - from) / (to - from)).clamp(0., 1.);
    u * u * (3. - 2. * u)
}

impl Landing {
    fn new(base: Transform, id: u32, now: f32, duration: f32, mounted: bool, slope: f32) -> Self {
        // One stable throw for every part including shield, standard and reins.
        // Tighten the arc on banks: the foot probe samples the original axes.
        let seed = id.wrapping_mul(0x9e37_79b9);
        let side = if seed >> 31 == 0 { 1. } else { -1. };
        let reach = ((seed >> 12) & 255) as f32 / 255.;
        let yield_at = (seed & 255) as f32 / 255.;
        let strength = (1. - ramp(slope, 0.035, 0.17)) * (0.26 + 0.74 * reach);
        let support = if mounted {
            Vec3::new(side * 0.097, 0., -0.21)
        } else {
            Vec3::new(side * 0.064, 0., 0.025)
        };
        Self {
            base,
            since: now,
            duration,
            support,
            yaw: side * strength * if mounted { 0.265 } else { 0.59 },
            catch: 0.05 + yield_at * 0.13,
            impact: if mounted { 0.57 } else { 0.67 },
        }
    }

    fn pose(&self, t: f32) -> Transform {
        let turn = ramp(t, self.catch, self.impact);
        // The trailing heel first resists the turn, then the shoulder
        // touches down. Bleed the last part of the twist into the ground.
        let twist = turn - 0.078 * ramp(t, self.impact, self.impact + 0.16);
        let fold = ramp(t, self.catch, 0.36) - ramp(t, 0.36, self.impact);
        let rotation =
            Quat::from_rotation_y(self.yaw * twist) * Quat::from_rotation_z(self.yaw * 0.24 * fold);
        let offset = self.support - rotation * self.support;
        self.base
            .mul_transform(Transform::from_translation(offset).with_rotation(rotation))
    }
}

impl Landings<'_, '_> {
    pub(super) fn apply(&mut self, now: f32, field: Option<&empire_client_core::BattlefieldMap>) {
        for (mark, children, root) in &self.changed {
            if mark.hp > 0 || !mark.unit {
                continue;
            }
            for &child in children {
                let Ok((clock, slot, base)) = self.parts.get(child) else {
                    continue;
                };
                let Some(mat) = self.materials.get(slot.id()) else {
                    continue;
                };
                let params = &mat.extension.params;
                let clip = clock.tag.value & 7;
                if params.waist <= 0. || (params.actions >> (4 * clip)) & 15 != 9 {
                    continue;
                }
                let grade = clock.response.grade.abs().max_element();
                self.active.entry(child).or_insert_with(|| {
                    let mounted = params.waist > 0.5;
                    let mut land = Landing::new(
                        *base,
                        mark.id,
                        now,
                        params.clips[clip as usize].z.max(0.001),
                        mounted,
                        grade,
                    );
                    let p = root.translation;
                    if field.is_some_and(|f| {
                        crate::battlefield::deck_height(&f.document, p.x, p.z).is_some()
                    }) {
                        // The actor root already carries all pieces inboard.
                        land.yaw *= 0.24;
                    }
                    land
                });
            }
        }
        let parts = &mut self.parts;
        self.active.retain(|&child, land| {
            let Ok((_, _, mut leaf)) = parts.get_mut(child) else {
                return false;
            };
            let t = (now - land.since) / land.duration;
            leaf.set_if_neq(land.pose(t));
            t < land.impact + 0.16
        });
    }
}

#[test]
fn a_fall_pivots_on_one_support_and_never_restarts_after_landing() {
    for mounted in [true, false] {
        let fall = |id, grade| Landing::new(Transform::IDENTITY, id, 0., 1.5, mounted, grade);
        let a = fall(37, 0.);
        assert_eq!(a.pose(0.), Transform::IDENTITY);
        assert_eq!(a.pose(1.), a.pose(2.));
        assert_ne!(a.pose(1.), fall(38, 0.).pose(1.));
        assert_eq!(fall(38, 0.20).pose(1.), Transform::IDENTITY);
        for i in 0..100 {
            let pose = a.pose(i as f32 / 100.);
            assert!(pose.transform_point(a.support).distance(a.support) < 1e-5);
            assert!(pose.translation.length() < 0.075);
        }
    }
}
