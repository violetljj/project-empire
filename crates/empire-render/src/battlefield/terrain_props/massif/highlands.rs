//! Compose the whole pass in camera space before cutting a single crag.
//! A broken horn and a forced saddle read quite differently from a low
//! foreground spur. Both must end at the actual edges of the blocked land.
use super::{Bed, ELEVATION_STEP, Kind, Quarry, Ridge, Rng, Spine, cut::Corner, window};
use bevy::prelude::*;
use std::f32::consts::TAU;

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
            // Offsets taper rapidly on the leeward side. This is one
            // peak with buttresses, not a chain of identical cones.
            let k = if profile.echo > profile.focus { 1. } else { -1. };
            for (t, h, r) in [
                (profile.focus, 1., 1.0),
                (profile.focus - k * 0.145, 0.49, 0.65),
                (profile.echo, if profile.narrow { 0.76 } else { 0.48 }, 0.68),
                (profile.focus + k * 0.096, 0.67, 0.62),
            ] {
                let u = t * self.span;
                let p = self.sample(u);
                if !ridge.tile(p) {
                    continue;
                }
                let tangent = self.tangent(u);
                let run = if profile.narrow { 3.23 } else { 4.78 };
                horn(
                    out,
                    ridge,
                    rng,
                    Horn {
                        p,
                        dir: tangent * k,
                        height: h * profile.height,
                        radius: r * run,
                    },
                );
            }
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

struct Horn {
    p: Vec2,
    dir: Vec2,
    height: f32,
    radius: f32,
}

fn horn(out: &mut Quarry, ridge: &Ridge, rng: &mut Rng, spire: Horn) {
    let Horn {
        p,
        dir,
        height,
        radius,
    } = spire;
    let foot = ridge.level as f32 * ELEVATION_STEP;
    let peak = p + ridge.limit(p, dir * -radius * 0.27 + dir.perp() * rng.range(-0.26, 0.53)) * 0.95;
    let mut rays = Vec::new();
    const N: usize = 41;
    let phi = rng.range(0., TAU);
    for i in 0..N {
        let angle = phi + (i as f32 + rng.range(-0.25, 0.25)) * TAU / N as f32;
        let (s, c) = angle.sin_cos();
        let mut reach = dir * radius * (c + c.abs() * 0.29) + dir.perp() * (s * radius * 0.91);
        // A rib pointed away from the camera is foreshortened. Let it
        // fall behind the summit instead of growing an inverted tooth.
        let away = (-reach.element_sum() / radius).clamp(0., 1.);
        reach *= 1. - away * 0.56;
        let spur = rng.range(0.62, 1.22) * if i % 4 == 0 { 1.39 } else { 0.84 };
        let col = rng.range(0.74, 1.09);
        let ore =
            Vec3::new(0.115, 0.225, 0.35).lerp(Vec3::new(0.52, 0.69, 0.81), ((spur - 0.29) * 0.77).min(1.));
        rays.push((reach, spur, ore * col, rng.range(-0.28, 0.16)));
    }
    let mut last = [Corner {
        at: Vec3::ZERO,
        tint: Vec3::ZERO,
    }; N];
    // Alternate exposed plates with thin undercuts. Snow accumulates
    // irregularly in gullies, leaving visible dark ribs up to the crest.
    for (j, (v, width)) in [
        (0., 1.14),
        (0.19, 1.00),
        (0.37, 0.72),
        (0.51, 0.63),
        (0.56, 0.61),
        (0.61, 0.47),
        (0.77, 0.36),
        (0.83, 0.31),
        (0.88, 0.17),
        (0.96, 0.10),
        (1., 0.),
    ]
    .into_iter()
    .enumerate()
    {
        let mut row = last;
        for (i, (reach, spur, ore, wind)) in rays.iter().copied().enumerate() {
            let chisel = rng.range(0.91, 1.09);
            let axis = p.lerp(peak, v);
            // Shorten a rib as it runs out of room instead of sawing
            // every course off at the exact same vertical plane.
            let ray = axis - p + reach * (width * spur * chisel);
            let room = ridge.limit(p, ray);
            let rake = (ray.length() - room.length()).clamp(0., 1.);
            let at = p + room * (1. - rake * (0.09 + 0.55 * v));
            let relief = if j == 0 {
                -0.71
            } else {
                (v * std::f32::consts::PI).sin() * rng.range(-0.194, 0.28)
            };
            let rift = (3. * v + i as f32 * 0.68).sin() * 0.18 + wind;
            let lee = (-reach.element_sum() / radius).clamp(0., 1.);
            let h = height * v + relief + (1. - v) * v * height * (rift - lee * 0.74);
            let snow = ((h - 3.39 + wind * 4.2 + 0.39 * (i as f32 * 3.71).sin()) / 1.75).clamp(0., 1.);
            let ice = Vec3::new(1.68, 2.16, 2.67);
            let ink = if j == 4 || j == 7 { 0.69 } else { 1. };
            let tint = ore.lerp(ice, snow * 0.39) * (0.46 + 0.61 * v) * ink;
            row[i] = Corner {
                at: Vec3::new(at.x, foot + h, at.y),
                tint,
            };
        }
        if j > 0 {
            for i in 0..N {
                let k = (i + 1) % N;
                let mut plane = |a: Corner, b: Corner, c: Corner| {
                    let n = (b.at - a.at).cross(c.at - a.at).normalize_or_zero();
                    let high = (a.at.y + b.at.y + c.at.y) / 3. - foot;
                    let frost = ((high - 3.88) / 2.46 + n.y * 1.42 + rays[i].3 * 2.84 - 0.78).clamp(0., 1.);
                    let dress = |mut point: Corner| {
                        point.tint = point.tint.lerp(Vec3::new(1.64, 1.94, 2.23), frost);
                        point
                    };
                    out.face(dress(a), dress(b), dress(c), 1.);
                };
                plane(last[i], row[i], row[k]);
                plane(last[i], row[k], last[k]);
            }
        }
        last = row;
    }
}
