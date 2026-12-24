//! Compose the whole pass in camera space before cutting a single crag.
//! A broken horn and a forced saddle read quite differently from a low
//! foreground spur. Both must end at the actual edges of the blocked land.
use super::{Bed, ELEVATION_STEP, Kind, Quarry, Ridge, Rng, Spine, window};
use bevy::prelude::*;

#[derive(Clone, Copy)]
struct Profile {
    focus: f32,
    echo: f32,
    height: f32,
    narrow: bool,
    arch: bool,
}

impl Spine {
    fn profile(&self, ridge: &Ridge, rng: &mut Rng) -> Profile {
        let mid = self.sample(self.span * 0.5);
        let delta = mid - Vec2::new(ridge.map.width as f32, ridge.map.height as f32) * 0.5;
        // The eye looks from (+x,+z). The rear-left crest is allowed to
        // break the skyline; foreground spurs fall away from the road.
        let far = delta.x + delta.y < 0.;
        let left = delta.x < delta.y;
        let (f, e, h) = match (far, left) {
            (true, true) => (0.41, 0.71, 7.95),
            (true, false) => (0.7, 0.24, 5.38),
            (false, true) => (0.25, 0.48, 2.98),
            (false, false) => (0.48, 0.77, 4.43),
        };
        let flip = self.axis.x < self.axis.y;
        let place = |t: f32| if flip { 1. - t } else { t };
        Profile {
            focus: place(f + rng.range(-0.07, 0.07)),
            echo: place(e + rng.range(-0.05, 0.05)),
            height: h * rng.range(0.96, 1.07),
            narrow: far != left,
            arch: far && left && ridge.kind == Kind::Sandstone && self.span > 13.,
        }
    }

    pub(super) fn carve(&self, ridge: &Ridge, rng: &mut Rng, out: &mut Quarry) {
        let profile = self.profile(ridge, rng);
        let cold = ridge.kind == Kind::Slate;
        let arch = profile.arch.then(|| window::choose(self, ridge)).flatten();
        self.mantle(ridge, out, profile.focus, arch);
        if let Some(a) = arch {
            window::open(self, ridge, rng, out, a);
            return;
        }
        if cold {
            self.cirque(ridge, out, profile.focus, profile.echo, profile.height);
        } else {
            self.mesas(ridge, rng, out, profile);
        }
    }

    fn mesas(&self, ridge: &Ridge, rng: &mut Rng, out: &mut Quarry, profile: Profile) {
        let base = ridge.level as f32 * ELEVATION_STEP;
        let mesa = profile.narrow;
        for (i, t) in [
            profile.focus,
            profile.focus - 0.088,
            profile.focus + 0.115,
            profile.echo,
            profile.echo + 0.11,
        ]
        .into_iter()
        .enumerate()
        {
            let u = t * self.span;
            let p = self.sample(u);
            if !ridge.tile(p) {
                continue;
            }
            let dir = self.tangent(u);
            let h = base + profile.height * [1.17, 0.73, 0.56, 0.78, 0.38][i];
            let breadth = if i == 0 && mesa {
                3.87
            } else if i == 3 {
                1.29
            } else {
                rng.range(1., 2.29)
            };
            let breadth = Vec2::new(breadth, (breadth * 1.31).min(3.1));
            out.sculpt(
                ridge,
                rng,
                Bed {
                    origin: p,
                    dir,
                    size: breadth,
                    height: h,
                    lean: dir * 0.09,
                },
            );
            if i == 0 || i == 3 {
                // A resistant, much wider cap rocks above the softer neck.
                window::cap(out, ridge, rng, p, dir, breadth * 0.76, h);
            }
        }
    }
}
