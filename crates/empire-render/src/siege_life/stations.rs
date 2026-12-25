use super::{
    Engine, Layout, Part, Slot,
    crew::{Job, KEYS},
    drill::Beat,
};
use crate::battlefield::{deck_height, ground_height};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::f32::consts::{FRAC_PI_2, TAU};

fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}
fn key(phase: f32) -> u8 {
    ((phase.clamp(0., 1.) * f32::from(KEYS)).round() as u8).min(KEYS - 1)
}

fn leg(side: f32, open: f32) -> Transform {
    // Two crossed-axis shoes on the forward bed. Unpin them, swing out,
    // then plant the lower rim, instead of stretching a beam to the ground.
    let yaw = side * (FRAC_PI_2 - 0.50 * ease(open * 1.4));
    let pitch = -1.50 + 2.047 * ease((open - 0.05) / 0.95);
    Transform::from_xyz(side * 0.241, 0.263, 0.239)
        .with_rotation(Quat::from_rotation_y(yaw) * Quat::from_rotation_x(pitch))
}

struct Station<'a> {
    root: &'a Transform,
    field: &'a BattlefieldMap,
}
impl Station<'_> {
    fn place(&self, x: f32, z: f32, yaw: f32) -> Transform {
        let p = self.root.transform_point(Vec3::new(x, 0., z));
        let map = &self.field.document;
        let level = deck_height(map, p.x, p.z).unwrap_or_else(|| ground_height(map, p.x, p.z));
        let rise = (level - p.y).clamp(-0.12, 0.12);
        Transform::from_xyz(x, rise, z).with_rotation(Quat::from_rotation_y(yaw))
    }
}

impl Layout {
    fn crew(&mut self, mate: bool, job: Job, phase: f32, pose: Transform) {
        self.put(
            if mate { Slot::Mate } else { Slot::Master },
            Part::Man(job, key(phase), mate),
            pose,
        );
    }

    pub(super) fn fit(
        &mut self,
        engine: Engine,
        id: u32,
        b: &Beat,
        at: &Transform,
        field: &BattlefieldMap,
        (pixels, reduced, eye): (f32, bool, Quat),
    ) {
        if engine == Engine::Trebuchet {
            self.put(Slot::Left, Part::Leg, leg(-1., b.open));
            self.put(Slot::Right, Part::Leg, leg(1., b.open));
        }
        if engine.powder() && !reduced && b.age < 1.36 {
            self.powder(b, engine == Engine::Organ, at, eye);
        }
        if pixels < 16. {
            return;
        }
        let station = Station { root: at, field };
        let rest = (b.clock * 0.39 + (id % 29) as f32 / 29.).fract();
        let wind = ((b.work * 3.).fract() * f32::from(KEYS)).round() / f32::from(KEYS);
        let sweep = matches!(engine, Engine::Trebuchet | Engine::Thrower | Engine::Bolt);
        if pixels >= 26. {
            if sweep {
                let turn = Quat::from_rotation_y(-FRAC_PI_2) * Quat::from_rotation_z(TAU * wind);
                self.put(
                    Slot::Gear,
                    Part::Windlass,
                    Transform::from_xyz(0.235, 0.406, -0.035).with_rotation(turn),
                );
            }
            if engine == Engine::Bolt {
                self.put(
                    Slot::Ammo,
                    Part::Quiver,
                    Transform::from_xyz(-0.215, 0.32, -0.11),
                );
            } else if engine != Engine::Ram {
                self.put(
                    Slot::Ammo,
                    Part::Tray(engine.powder()),
                    Transform::from_xyz(0., 0.176, -0.46),
                );
            }
        }
        // Keep the loader on the right; the flagstaff sits on the left.
        // Walk alongside the carriage, not through the outer wheel.
        if b.walking && engine != Engine::Ram {
            self.crew(false, Job::Walk, b.march, station.place(-0.431, -0.124, 0.));
            if pixels >= 24. {
                self.crew(
                    true,
                    Job::Walk,
                    (b.march + 0.42).fract(),
                    station.place(0.439, 0.017, 0.),
                );
            }
            return;
        }
        if engine == Engine::Ram {
            let drive = 0.11 + 0.89 * b.recoil;
            for mate in [false, true] {
                let s = if mate { 1. } else { -1. };
                let (job, phase) = if b.walking {
                    (Job::Haul, (b.march + 0.18 * s).rem_euclid(1.))
                } else {
                    (Job::Heave, drive)
                };
                self.crew(mate, job, phase, station.place(s * 0.171, -0.577, 0.));
            }
            return;
        }
        let light = ease((b.work - 0.80) * 5.) * (1. - b.recoil);
        let (job, phase) = if b.recoil > 0.08 {
            (Job::Flinch, b.recoil)
        } else if engine.powder() {
            (Job::Light, light)
        } else if b.open > 0.01 && b.open < 0.99 {
            (Job::Heave, 1. - b.open)
        } else {
            (Job::Stand, rest)
        };
        self.crew(false, job, phase, station.place(-0.423, -0.141, FRAC_PI_2));
        if pixels < 24. {
            return;
        }
        if b.recoil > 0.08 {
            self.crew(
                true,
                Job::Flinch,
                b.recoil,
                station.place(0.434, -0.035, -FRAC_PI_2),
            );
        } else if sweep && pixels >= 26. {
            self.crew(
                true,
                Job::Wind,
                wind,
                station.place(0.444, -0.035, -FRAC_PI_2),
            );
        } else if engine.powder() && b.work > 0. && b.work < 1. {
            // The rammer comes out only at the muzzle. Two short steps out,
            // two sweeps, two steps back; use travelled distance for the gait.
            let approach = ease(b.work * 4.) - ease((b.work - 0.75) * 4.);
            let z = -0.035 + 0.815 * approach;
            // Round the front wheel before crossing onto the bore line.
            let x = 0.434 - 0.355 * ease((approach - 0.59) / 0.41);
            if (0.25..=0.75).contains(&b.work) {
                self.crew(
                    true,
                    Job::Swab,
                    ((b.work - 0.25) * 4.).fract(),
                    station.place(x, z, -2. * FRAC_PI_2),
                );
            } else {
                let yaw = if b.work < 0.25 {
                    -FRAC_PI_2 * (2. * ease((b.work - 0.14) / 0.11) + 1. - ease(b.work / 0.07))
                } else {
                    -FRAC_PI_2
                        * (2.
                            + 0.74 * (ease((b.work - 0.75) / 0.05) - ease((b.work - 0.83) / 0.06))
                            - ease((b.work - 0.91) / 0.09))
                };
                self.crew(
                    true,
                    Job::Walk,
                    (approach * 1.65).fract(),
                    station.place(x, z, yaw),
                );
            }
        } else {
            self.crew(
                true,
                Job::Stand,
                (rest + 0.53).fract(),
                station.place(0.434, -0.035, -FRAC_PI_2),
            );
        }
    }

    fn powder(&mut self, b: &Beat, organ: bool, at: &Transform, eye: Quat) {
        let muzzle = if organ {
            Vec3::new(0., 0.414, 0.438)
        } else {
            Vec3::new(0., 0.457, 0.505)
        };
        if b.flash > 0. {
            let stretch = if organ {
                Vec3::new(1.45, 0.66, 0.77)
            } else {
                Vec3::ONE
            };
            let t = Transform::from_translation(muzzle + Vec3::Z * 0.132)
                .with_scale(stretch * b.flash.sqrt())
                .with_rotation(at.rotation.inverse() * eye);
            self.put(Slot::Fire, Part::Flare, t);
        }
        // The crew may turn or retreat after firing. Smoke stays over
        // the firing point; visibility and lifetime still follow the gun.
        if b.bore.translation.distance_squared(at.translation) < 4. {
            let t = (b.age / 1.36).clamp(0., 1.);
            let size = (0.75 + 1.82 * ease(t * 2.1)) * (1. - ease((t - 0.51) * 2.)).max(0.01);
            let rise = Vec3::new(t * t * 0.41, t * 0.49, (1. - (-5. * t).exp()) * 0.52);
            let world = b.bore.transform_point(muzzle + rise);
            let inverse = at.rotation.inverse();
            let cloud = Transform::from_translation(inverse * (world - at.translation))
                .with_rotation(inverse * eye * Quat::from_rotation_z(t * 0.91))
                .with_scale(Vec3::splat(size));
            self.put(Slot::Vapour, Part::Smoke, cloud);
        }
    }
}

#[test]
fn open_hinges_hold_their_length_and_find_the_ground() {
    for side in [-1., 1.] {
        let tip = Vec3::new(0., -0.048, 0.425);
        let folded = leg(side, 0.).transform_point(tip);
        let open = leg(side, 1.).transform_point(tip);
        assert!(folded.y > 0.66 && folded.x.abs() < 0.34);
        assert!(open.y.abs() < 0.006 && open.x.abs() > 0.51);
    }
}
