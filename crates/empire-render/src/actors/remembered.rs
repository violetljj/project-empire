//! Observed sites remember their world rectangle, not the camera yaw.
use bevy::prelude::{Quat, Vec2, Vec3};
use empire_host::runner::ActorLook;

pub(super) struct Court {
    pub half: Vec2,
    pub scale: Vec3,
}

impl Court {
    /// The observed site is in world axes. The model, kerb and construction
    /// scaffold all use local axes; undo the chosen quarter turn exactly once.
    pub fn from_look(look: ActorLook, yaw: Quat) -> Option<Self> {
        let ActorLook::Court { site, model, .. } = look else {
            return None;
        };
        let [x, z] = site.map(f32::from);
        let local = if (yaw * Vec3::Z).x.abs() > 0.5 {
            Vec2::new(z, x)
        } else {
            Vec2::new(x, z)
        };
        // A legacy square site stays square even with the new, longer model.
        let ratio = local / Vec2::from_array(model.map(f32::from));
        Some(Self {
            half: local * 0.5,
            scale: Vec3::new(ratio.x, 1., ratio.y),
        })
    }
}

#[test]
fn an_old_square_court_fits_its_recorded_land_until_seen_again() {
    let yaw = Quat::from_rotation_y(std::f32::consts::FRAC_PI_2);
    let old = ActorLook::Court {
        site: [3, 3],
        model: [3, 4],
        passage: false,
    };
    let turned = ActorLook::Court {
        site: [4, 3],
        model: [3, 4],
        passage: false,
    };
    let square = Court::from_look(old, yaw).unwrap();
    assert_eq!(square.half, Vec2::splat(1.5));
    assert_eq!(square.scale, Vec3::new(1., 1., 0.75));
    let live = Court::from_look(turned, yaw).unwrap();
    assert_eq!(live.half, Vec2::new(1.5, 2.));
    assert_eq!(live.scale, Vec3::ONE);
    assert!(Court::from_look(ActorLook::Cold, yaw).is_none());
}
