//! Rigid articulated machinery. The atlas holds the moving geometry on one
//! named child at its actual bearing; neither the apron nor its flag rotates.
use super::Kit;
use crate::actors::ActorMark;
use bevy::prelude::*;
use empire_client_core::HostRuntime;
use empire_contracts::generated::SIM_TPS;
use empire_host::runner::ActorLook;
use std::f32::consts::{FRAC_PI_2, TAU};

#[derive(Component)]
pub(super) struct Drive {
    owner: Option<Entity>,
    axis: Vec3,
    needs_sails: bool,
    speed: f32,
    previous: Option<f32>,
    angle: f32,
}

impl Drive {
    pub(super) fn from_node(name: &str, owner: Option<Entity>) -> Option<Self> {
        let (axis, rpm) = match name {
            "WindmillRotor" | "MillFan" => (Vec3::Z, -6.3),
            "MillWaterwheel" => (Vec3::X, 5.2),
            "MillWindcatcher" => (Vec3::Y, 9.5),
            _ => return None,
        };
        Some(Self {
            owner,
            axis,
            needs_sails: name == "WindmillRotor",
            speed: rpm * TAU / 60.,
            previous: None,
            angle: 0.,
        })
    }

    // MillFan already carries the complete fan at the intended depth.
    pub(super) fn needs_sails(&self) -> bool {
        self.needs_sails
    }

    fn step(&mut self, clock: f32, running: bool, transform: &mut Transform) {
        // Leave clearance between the bottom sail and the hanging shop sign.
        if self.needs_sails && self.previous.is_none() {
            transform.translation.z += 0.095;
        }
        let Some(last) = self.previous.replace(clock) else { return };
        let dt = clock - last;
        if running && dt > 0. {
            self.angle = (self.angle + self.speed * dt).rem_euclid(TAU);
            transform.rotation = Quat::from_axis_angle(self.axis, self.angle);
        }
    }
}

pub(super) fn turn(
    mut mills: Query<(&mut Drive, &mut Transform)>,
    marks: Query<&ActorMark>,
    runtime: Option<Res<HostRuntime>>,
    time: Res<Time>,
) {
    if mills.is_empty() {
        return;
    }
    // The review scene can still have a background simulation, but its
    // turntable exhibits have no actors in that simulation.
    let sample = runtime.as_ref().map(|host| host.sample_view());
    for (mut drive, mut transform) in &mut mills {
        let (clock, running) = if let Some(root) = drive.owner {
            let Some(sample) = &sample else { continue };
            let current = &sample.current;
            let tick = (sample.previous.tick as f32).lerp(current.tick as f32, sample.alpha);
            let running = marks.get(root).is_ok_and(|mark| {
                // Last-seen buildings are deliberately absent from this list.
                let Ok(i) = current.entities.binary_search_by_key(&mark.id, |e| e.id) else { return false };
                let mill = &current.entities[i];
                mill.death_tick.is_none()
                    && mill.hp_permille > 0
                    && mill.build_permille.is_none_or(|p| p >= 1000)
                    && mill.look != ActorLook::Cold
                    && current.city_entities.get(&mark.id).is_none_or(|c| {
                        c.stop_reason.is_none() && c.workers.as_ref().is_none_or(|w| w.assigned > 0)
                    })
            });
            (tick / SIM_TPS as f32, running)
        } else {
            (time.elapsed_secs(), true)
        };
        drive.step(clock, running, &mut transform);
    }
}

/// Mortised stocks, sailcloth and battens on the existing western mill hub.
pub(super) fn lattice() -> Mesh {
    let mut kit = Kit::default();
    let oak = [0.204, 0.087, 0.037];
    let linen = [0.68, 0.545, 0.356];
    kit.beam([0., 0., -0.52], [0., 0., 0.083], 0.121, 0.121, oak);
    kit.boxed([0., 0., 0.058], [0.166, 0.166, 0.058], [0.098, 0.081, 0.064]);
    for i in 0..4 {
        let (s, c) = ((i as f32 + 0.27) * FRAC_PI_2).sin_cos();
        let at = |r: f32, w: f32, z| [s * r + c * w, c * r - s * w, z];
        kit.beam(at(0.28, 0.185, 0.017), at(0.855, 0.185, 0.017), 0.019, 0.019, oak);
        for j in 0..5 {
            let r = 0.298 + j as f32 * 0.133;
            kit.beam(at(r, -0.028, 0.016), at(r, 0.197, 0.016), 0.018, 0.028, oak);
            if j < 4 {
                let panel = [at(r, 0.015, 0.), at(r, 0.182, 0.), at(r + 0.133, 0.182, 0.), at(r + 0.133, 0.015, 0.)];
                kit.face(&panel, linen);
                kit.face(&[panel[3], panel[2], panel[1], panel[0]], linen);
            }
        }
    }
    kit.finish()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bearings_stay_fixed_and_never_catch_up_stopped_time() {
        for name in ["WindmillRotor", "MillFan", "MillWaterwheel", "MillWindcatcher"] {
            let mut drive = Drive::from_node(name, None).unwrap();
            let mut at = Transform::from_xyz(0., 1.79, 0.81);
            drive.step(0., true, &mut at);
            assert_eq!(drive.needs_sails(), name == "WindmillRotor");
            if name != "WindmillRotor" {
                assert_eq!(at.translation, Vec3::new(0., 1.79, 0.81));
            }
            let pivot = at.translation;
            drive.step(1., true, &mut at);
            let first = at.rotation;
            assert_ne!(first, Quat::IDENTITY);
            drive.step(21., false, &mut at);
            assert_eq!(at.rotation, first);
            drive.step(22., true, &mut at);
            assert!((at.rotation * Vec3::ONE - first * first * Vec3::ONE).length() < 1e-5);
            assert_eq!(at.translation, pivot);
        }
    }
}
