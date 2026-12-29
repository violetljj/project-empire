//! Short-lived puffs are evaluated at the age of the hit or collapse.
//! Longer-lived smoke remembers the roof height when each curl was born.
use bevy::prelude::*;

use super::super::{Fabric, Footing, Source};
use super::Stamp;

const WIND: Vec3 = Vec3::new(0.8, 0., 0.6);
const ACROSS: Vec3 = Vec3::new(0.6, 0., -0.8);
const SOOT: Vec3 = Vec3::new(0.037, 0.029, 0.026);
const ASH: Vec3 = Vec3::new(0.19, 0.17, 0.15);

pub(super) fn sample(mut word: u32) -> f32 {
    word ^= word >> 16;
    word = word.wrapping_mul(0x7feb_352d);
    word ^= word >> 15;
    word = word.wrapping_mul(0x846c_a68b);
    (word ^ (word >> 16)) as f32 * (1. / 4_294_967_296.)
}

pub(super) fn ramp(start: f32, end: f32, at: f32) -> f32 {
    let t = ((at - start) / (end - start)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

fn vent(site: &Footing, age: f32) -> Vec3 {
    let fall = ramp(0.12, 0.81, age);
    let p = site.hotspot();
    p.with_y(p.y.lerp(site.center.y + 0.14 * site.radius(), fall))
}

pub(super) fn emit(out: &mut Vec<Stamp>, source: &Source) {
    let site = &source.site;
    let age = source.age.unwrap_or(0.);
    if age >= 11. {
        return;
    }
    let r = site.radius().clamp(0.5, 2.6);
    let scale = r.sqrt() * (0.44 + 0.56 * site.progress);
    let seed = sample(site.id.wrapping_mul(747_796_405)) * 37.;
    let dust = match site.fabric {
        Fabric::Stone => Vec3::new(0.45, 0.38, 0.29),
        Fabric::Field => Vec3::new(0.29, 0.18, 0.085),
        _ => Vec3::new(0.43, 0.29, 0.16),
    };
    if source.age.is_some() {
        pressure(out, site, age, scale, dust);
    } else if source.strike.is_none() && source.hit < 0.56 {
        // The first chalky spall reads even before any smoke appears.
        let t = source.hit / 0.56;
        let alpha = 0.55 * ramp(0., 0.08, t) * (1. - ramp(0.15, 1., t));
        out.push(Stamp {
            at: site.hotspot() + (ACROSS * t.sin() + Vec3::Y * t * 1.6) * (0.28 * scale),
            radius: Vec2::new(0.40, 0.27) * (scale * (0.45 + t)),
            tilt: t * 0.65,
            tint: dust.extend(alpha),
            mode: [0., seed + t],
        });
    }
    if site.fabric == Fabric::Field || source.damage <= 0.36 || site.progress < 0.12 {
        return;
    }
    let stone = site.fabric == Fabric::Stone;
    let smoke = ramp(0.36, 0.91, source.damage);
    let air = scale * if stone { 0.81 } else { 0.96 };
    let clock = source.clock + seed;
    let life = 2.16 + 0.57 * air;
    let heat = burning(source);
    for i in 0..15 {
        let key = i as f32 * 2.39996 + seed;
        let t = (clock / life + i as f32 / 15.).fract();
        let birth = age - t * life;
        // Convection starts inside the breach. Smoke expands in curls
        // above the flame, leaving gaps below through which rafters read.
        let strength =
            (0.14 + 0.32 * smoke) * ramp(0., 0.17, t) * (1. - ramp(0.36, 1., t)) * (1. - ramp(0., 5.2, birth));
        if strength < 0.004 {
            continue;
        }
        let lift = (2.36 + 0.82 * smoke + 0.35 * key.sin()) * t;
        let sway = 0.16 * (key + t * 4.3).sin() + 0.19 * t * (clock * 2. - 5. * t).sin();
        let drift = WIND * (0.16 * t) + ACROSS * (sway + t * t * 1.35);
        let at = vent(site, birth) + (Vec3::Y * lift + drift) * air;
        let size = air * (0.21 + 0.13 * smoke + 1.03 * t) * (0.97 + 0.24 * key.cos());
        let soot = if stone { 0.56 } else { 1. };
        let grey = ASH.lerp(SOOT, soot * smoke * (1. - 0.43 * t) * (1. - ramp(0., 3., birth)));
        let tint = grey + Vec3::new(0.28, 0.044, 0.004) * heat * (1. - ramp(0.08, 0.38, t));
        out.push(Stamp {
            at,
            radius: Vec2::new(size, size * 1.12),
            tilt: key + t * 1.35,
            tint: tint.extend(strength * ramp(0.36, 0.57, source.damage)),
            mode: [0., key + t * 0.43],
        });
    }
    if heat > 0.008 {
        flames(out, source, seed, scale, heat);
    }
}

pub(super) fn burning(source: &Source) -> f32 {
    let age = source.age.unwrap_or(0.);
    let fuel = match source.site.fabric {
        Fabric::Stone => 0.48 * ramp(0.72, 0.97, source.damage),
        Fabric::Timber => ramp(0.58, 0.94, source.damage),
        Fabric::Canvas => 0.86 * ramp(0.56, 0.86, source.damage),
        Fabric::Field => 0.,
    };
    fuel * ramp(0.12, 0.7, source.site.progress) * (1. - 0.76 * ramp(0.16, 0.84, age)) * (1. - ramp(0.87, 3.3, age))
}

const FRONT: Vec3 = Vec3::new(std::f32::consts::FRAC_1_SQRT_2, 0., std::f32::consts::FRAC_1_SQRT_2);

fn seat(site: &Footing, age: f32, scale: f32) -> Vec3 {
    let height = if site.fabric == Fabric::Stone { 0.14 } else { -0.075 };
    let root = vent(site, age);
    root + (FRONT * (0.19 * scale) + Vec3::Y * (height * site.height)) * (1. - ramp(0., 0.78, age))
}

fn gust(t: f32) -> f32 {
    0.78 + 0.17 * (5.6 * t).sin() + 0.134 * (11.7 * t).cos() + 0.084 * (19.1 * t).sin()
}

fn flames(out: &mut Vec<Stamp>, source: &Source, seed: f32, scale: f32, blaze: f32) {
    let site = &source.site;
    let age = source.age.unwrap_or(0.);
    let at = seat(site, age, scale);
    let pulse = source.clock + seed;
    // Sample several vertical sections of each burning pocket. Narrow
    // flames on separate courses instead of four full, white cones.
    let pockets = [
        (0.00, 0.04, 0.06, 1.0),
        (-0.34, 0.16, -0.07, 0.66),
        (0.19, -0.26, 0.25, 0.77),
        (0.39, 0.18, -0.13, 0.44),
    ];
    let standing = 1. - ramp(0.04, 0.82, age);
    for (i, (x, z, y, s)) in pockets.into_iter().enumerate() {
        if i > 0 && (site.fabric == Fabric::Stone || blaze < 0.12 * i as f32) {
            continue;
        }
        let phase = pulse + 2.817 * i as f32;
        let flare = gust(phase);
        let size = scale * s * blaze.sqrt();
        let rise = size * (0.93 + 0.39 * flare);
        let base = at + (ACROSS * x + FRONT * z + Vec3::Y * (y * standing)) * scale;
        for slice in -3..=3 {
            let d = (slice as f32) / 3.45;
            out.push(Stamp {
                at: base + FRONT * (d * 0.21 * size) + Vec3::Y * (0.34 * rise),
                radius: Vec2::new(0.43 * size, 0.64 * rise),
                tilt: 0.105 + 0.078 * (phase * 6.4).sin(),
                tint: Vec4::new(d * 0.5 + 0.5, flare, 0., (0.83 * blaze.sqrt()).min(0.9)),
                mode: [1., phase],
            });
        }
    }
    for i in 0..18 {
        let key = seed + i as f32 * 2.39;
        let t = (pulse * (0.84 + 0.25 * key.sin()) + i as f32 * 0.38197).fract();
        let ember = seat(site, age - 1.2 * t, scale)
            + scale
                * (Vec3::Y * (0.12 + (1.46 + 0.52 * key.sin()) * t)
                    + ACROSS * (0.43 * key.cos() + 0.61 * t * t + 0.127 * (key + t * 6.).cos())
                    + WIND * (0.29 + 0.21 * key.sin()));
        let fade = ramp(0., 0.09, t) * (1. - ramp(0.26, 1., t));
        out.push(Stamp {
            at: ember,
            radius: Vec2::new(0.0085, 0.023) * (scale * (0.94 + 0.42 * key.sin())),
            tilt: -0.24 + 0.39 * (key + t * 6.).sin(),
            tint: Vec3::new(1., 0.238, 0.018).extend(blaze.sqrt() * fade),
            mode: [2., 0.],
        });
    }
}

#[derive(Component)]
pub(in crate::ruin) struct Firelight(u32);

pub(in crate::ruin) fn firelight(
    mut commands: Commands,
    effects: Res<super::Effects>,
    reduced: Res<crate::ReducedEffects>,
    mut lights: Query<(Entity, &Firelight, &mut Transform, &mut PointLight)>,
) {
    // Nearby plaster, roofs, ram shields and smoke catch the same pulses.
    // Bound the number of unshadowed local lights in a city-wide fire.
    let mut wanted = effects
        .sources
        .iter()
        .filter_map(|s| {
            let heat = burning(s);
            if heat < 0.01 {
                return None;
            }
            let site = &s.site;
            let phase = s.clock + sample(site.id.wrapping_mul(747_796_405)) * 37.;
            let scale = site.radius().clamp(0.5, 2.6).sqrt();
            let at = seat(site, s.age.unwrap_or(0.), scale) + (FRONT * 0.33 + Vec3::Y * 0.24) * scale;
            let energy = if reduced.0 { 0.34 } else { 0.38 + 0.62 * gust(phase) };
            let flux = 31_000. * heat * energy * scale * scale;
            Some((site.id, at, flux, 2.32 * scale))
        })
        .take(12)
        .collect::<Vec<_>>();
    for (entity, lamp, mut at, mut light) in &mut lights {
        if let Some(idx) = wanted.iter().position(|s| s.0 == lamp.0) {
            let (_, center, lumens, range) = wanted.swap_remove(idx);
            at.set_if_neq(Transform::from_translation(center));
            if light.intensity != lumens || light.range != range {
                light.intensity = lumens;
                light.range = range;
            }
        } else {
            commands.entity(entity).despawn();
        }
    }
    for (id, at, intensity, range) in wanted {
        commands.spawn((
            Firelight(id),
            Transform::from_translation(at),
            PointLight {
                color: Color::srgb(1.0, 0.455, 0.13),
                intensity,
                range,
                radius: 0.26,
                shadow_maps_enabled: false,
                ..default()
            },
        ));
    }
}

fn pressure(out: &mut Vec<Stamp>, site: &Footing, age: f32, scale: f32, dust: Vec3) {
    if age >= 3.5 {
        return;
    }
    let (weight, impact) = match site.fabric {
        Fabric::Stone => (1., 0.56),
        Fabric::Timber => (0.84, 0.48),
        Fabric::Canvas => (0.58, 0.39),
        Fabric::Field => (0.36, 0.26),
    };
    let scar = site.scar.unwrap_or_default().normalize_or_zero();
    for i in 0..19 {
        let key = site.id.wrapping_mul(71).wrapping_add(5 * i);
        let random = |j| sample(key.wrapping_add(j));
        let (a, b, c, d) = (random(0), random(1), random(2), random(3));
        let dir = Vec2::from_angle(i as f32 * 2.39996 + 0.68 * a);
        let world = site.rotation * dir.extend(0.).xzy();
        let near = world.xz().dot(scar);
        // Do not hide the fall behind its own dust. Mortar leaks first,
        // the roof strike vents from the sill, the last course settles.
        // Roll out from the broken bay and leave the near lip readable.
        let (time, life, initial, travel, y, loft, opacity, width) = match i {
            0..=3 => (
                0.16,
                0.74,
                0.67,
                0.5,
                0.47 * site.height * site.progress,
                0.38,
                0.45,
                0.72,
            ),
            4..=14 => (impact, 1.14, 0.69 + 0.21 * d, 1.03, 0.08, 0.52, 0.92, 1.),
            _ => (impact + 0.32, 1.8, 0.37, 0.36, 0.12, 0.8, 0.47, 0.81),
        };
        let t = (age - time - 0.18 * a + 0.092 * near) / (life + 0.48 * d);
        if !(0.0..1.).contains(&t) {
            continue;
        }
        let push = (1. - (1. - t).powi(4)) * travel * (0.53 + 0.68 * c) * scale * (0.95 + 0.29 * near);
        let offset = dir / dir.abs().max_element() * site.half * initial + dir * push;
        let h = y + loft * scale * (0.5 + 0.69 * b) * t.sqrt();
        let at = site.center + site.rotation * Vec3::new(offset.x, h, offset.y) + WIND * (0.32 * t * t);
        let size = scale * (0.29 + 0.65 * t.sqrt()) * (0.69 + 0.61 * b) * width * (1. + 0.09 * near);
        let pressure = opacity * (0.95 + 0.12 * near) * (1. - 0.29 * world.dot(FRONT).max(0.));
        let strength = weight * pressure * ramp(0., 0.08, t) * (1. - ramp(0.14, 1., t));
        out.push(Stamp {
            at,
            radius: Vec2::new(size * 1.13, size * 0.83),
            tilt: (c - 0.5) * 1.4 * (1. + t),
            tint: (dust * (0.52 + 0.62 * d + 0.29 * t)).extend(strength),
            mode: [0., 5. * a + 0.47 * t],
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scene(fabric: Fabric) -> Source {
        Source {
            site: Footing {
                id: 232,
                center: Vec3::splat(8.),
                rotation: Quat::IDENTITY,
                half: Vec2::ONE,
                height: 2.,
                fabric,
                progress: 1.,
                scar: None,
            },
            damage: 0.96,
            age: None,
            hit: f32::INFINITY,
            clock: 42.,
            strike: None,
        }
    }

    #[test]
    fn roof_burst_does_not_teleport_old_smoke_to_the_ground() {
        let mut site = scene(Fabric::Timber);
        let mut before = Vec::new();
        let mut after = Vec::new();
        emit(&mut before, &site);
        assert!(before.iter().any(|s| s.mode[0] == 1.));
        site.age = Some(0.);
        emit(&mut after, &site);
        assert!(before == after);
        after.clear();
        site.age = Some(10.8);
        emit(&mut after, &site);
        assert!(after.is_empty());
    }

    #[test]
    fn fire_is_layered_follows_the_clock_and_cools_with_the_breach() {
        let mut house = scene(Fabric::Timber);
        let fire = |source: &Source| {
            let mut stamps = Vec::new();
            emit(&mut stamps, source);
            stamps.retain(|s| s.mode[0] == 1.);
            stamps
        };
        let before = fire(&house);
        assert!(before == fire(&house));
        assert!(before.iter().any(|s| s.tint.x < 0.1));
        assert!(before.iter().any(|s| s.tint.x > 0.9));
        assert!(fire(&scene(Fabric::Stone)).len() < before.len());
        house.clock += 0.1;
        assert!(before != fire(&house));
        house.age = Some(1.);
        assert!(burning(&house) < 0.25);
        house.age = Some(3.5);
        assert!(fire(&house).is_empty() && burning(&house) == 0.);
    }

    #[test]
    fn fields_and_new_foundations_kick_up_dust_not_fire() {
        let mut field = scene(Fabric::Field);
        let mut site = scene(Fabric::Timber);
        site.site.progress = 0.05;
        for source in [&mut field, &mut site] {
            let mut stamps = Vec::new();
            emit(&mut stamps, source);
            assert!(stamps.is_empty());
            source.age = Some(0.68);
            emit(&mut stamps, source);
            assert!(!stamps.is_empty());
            assert!(stamps.iter().all(|s| s.mode[0] == 0. && s.at.is_finite()));
        }
    }
}
