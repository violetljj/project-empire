//! A shared mesh is not a building's identity. LastSeen already records
//! the full definition; a hidden actor isn't in the live picking frame.
use std::sync::Arc;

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

pub(super) struct Built {
    key: (u32, i32),
    observed: Option<Arc<str>>,
    remembered_court: Option<ActorLook>,
}

impl Built {
    pub(super) fn new(key: (u32, i32)) -> Self {
        Self {
            key,
            observed: None,
            remembered_court: None,
        }
    }

    pub(super) fn remember_court(&mut self, look: ActorLook) {
        if matches!(look, ActorLook::Court { .. }) {
            self.remembered_court = Some(look);
        }
    }

    pub(super) fn refit_on_reveal(&mut self, look: ActorLook) -> bool {
        self.remembered_court.take().is_some_and(|old| old != look)
    }

    pub(super) fn role<'a>(
        &mut self,
        observed: Option<&'a Arc<str>>,
        live: impl FnOnce() -> &'a str,
    ) -> &'a str {
        self.observed = observed.cloned();
        observed.map_or_else(live, Arc::as_ref)
    }

    // Check shared roles exactly once on re-scout. No per-frame definition
    // lookup and no replacement of an unchanged building or its frontage.
    pub(super) fn stale<'a>(&mut self, key: (u32, i32), live: impl FnOnce() -> &'a str) -> bool {
        self.key != key || self.observed.take().is_some_and(|id| id.as_ref() != live())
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
    let mut built = Built::new((7, 1));
    built.remember_court(old);
    assert!(built.refit_on_reveal(turned));
    assert!(!built.refit_on_reveal(turned));
    built.remember_court(turned);
    assert!(!built.refit_on_reveal(turned));
    assert!(Court::from_look(ActorLook::Cold, yaw).is_none());
}

#[test]
fn a_remembered_manor_does_not_borrow_the_house_role_or_rebuild_on_reveal() {
    let mut built = Built::new((7, 1));
    let manor = Arc::<str>::from("estate_manor");
    assert_eq!(built.role(Some(&manor), || "house"), "estate_manor");
    assert!(!built.stale((7, 1), || "estate_manor"));
    assert!(!built.stale((7, 1), || panic!("checked twice")));
    assert!(built.stale((7, 2), || panic!("owner changed")));

    let mut shared = Built::new((8, 1));
    let church = Arc::<str>::from("monastery");
    shared.role(Some(&church), || panic!("not visible yet"));
    assert!(shared.stale((8, 1), || "aegis_hospital"));
}
