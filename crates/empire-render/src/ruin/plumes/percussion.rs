//! Short impulses distinct from the long-lived plume: powder off the
//! struck face, the first bounce of a heavy fragment, a few hot brands
//! expelled by a falling roof. Same depth-sorted batch, no additive flash.
use super::super::{Fabric, Source, Strike};
use super::Stamp;
use super::embers::{burning, ramp, sample};
use bevy::prelude::*;

pub(super) fn emit(out: &mut Vec<Stamp>, source: &Source, reduced: bool) {
    let age = source.age.unwrap_or(source.hit);
    if let Some(blow) = source.strike
        && age < 0.91
    {
        mortar(out, source, blow, age, reduced);
    }
    if !reduced
        && source.age.is_some()
        && (0.32..1.78).contains(&age)
        && matches!(source.site.fabric, Fabric::Timber | Fabric::Canvas)
    {
        let heat = burning(&Source { age: None, ..*source });
        if heat > 0.13 {
            brands(out, source, heat, age);
        }
    }
}

fn mortar(out: &mut Vec<Stamp>, source: &Source, blow: Strike, age: f32, reduced: bool) {
    let wall = source.site.fabric == Fabric::Stone;
    let dust = if wall {
        Vec3::new(0.55, 0.48, 0.36)
    } else {
        Vec3::new(0.49, 0.32, 0.16)
    };
    let normal = blow.outward.extend(0.).xzy();
    let tangent = blow.outward.perp().extend(0.).xzy();
    let gain = blow.gain * if reduced { 0.69 } else { 1. };
    let salt = source.site.id.wrapping_mul(571);
    // Two jets escape along the split; a slower plume climbs the face.
    // A chip on the far side can thus still read over the parapet.
    for (i, (across, front, rise, delay, life, spread)) in [
        (0., 0.34, 0.08, 0., 0.32, 1.13),
        (0.74, 0.43, 0.28, 0.018, 0.63, 0.89),
        (-0.84, 0.58, 0.12, 0.033, 0.59, 0.78),
        (0.10, 0.21, 1.23, 0.053, 0.83, 1.16),
        (-0.38, 0.24, 0.87, 0.104, 0.71, 0.81),
    ]
    .into_iter()
    .enumerate()
    {
        let t = (age - delay) / life;
        if !(0.0..1.).contains(&t) || reduced && i > 2 {
            continue;
        }
        let key = sample(salt.wrapping_add(i as u32));
        let side = 1. - (1. - t).powi(3);
        let vent = normal * (front * side) + tangent * (across * side) + Vec3::Y * (rise * t.sqrt());
        let at = blow.at + normal * 0.076 + vent * gain * (0.82 + key * 0.38);
        let size = gain * spread * (0.191 + 0.52 * t.sqrt());
        let opacity = gain * ramp(0., 0.084, t) * (1. - ramp(0.12, 1., t));
        out.push(Stamp {
            at,
            radius: Vec2::new(size, size * if i > 2 { 1.18 } else { 0.81 }),
            tilt: (key - 0.5) * (1.5 + t),
            tint: (dust * (1.04 - 0.35 * t + 0.17 * key)).extend(opacity),
            mode: [0., key * 10. + 0.41 * t],
        });
    }
}

pub(super) fn landing(out: &mut Vec<Stamp>, at: Vec3, age: f32, width: f32, key: u32) {
    let t = age / 0.37;
    let r = sample(key);
    let size = (0.13 + width * 0.85) * (0.46 + 0.71 * t.sqrt());
    out.push(Stamp {
        at: at + Vec3::new((r - 0.5) * t, 0.55 * t, 0.) * size,
        radius: Vec2::new(size, size * 0.73),
        tilt: r - 0.5,
        tint: Vec3::new(0.47, 0.36, 0.23).extend(0.74 * ramp(0., 0.08, t) * (1. - t)),
        mode: [0., 11. * r + 0.29 * t],
    });
}

/// Ejected from the vent, not a second explosion at the centre. Orange
/// streaks shorten at the apex, then cool as they drop into the ash.
fn brands(out: &mut Vec<Stamp>, source: &Source, heat: f32, age: f32) {
    let site = source.site;
    let seat = site.hotspot();
    let scale = site.radius().clamp(0.6, 1.85).sqrt();
    let base = (seat - site.center).xz().to_angle();
    for i in 0..11 {
        let seed = site.id.wrapping_mul(79).wrapping_add(i * 3);
        let r = sample(seed);
        let v = sample(seed.wrapping_add(1));
        let u = sample(seed.wrapping_add(2));
        let born = 0.35 + v * 0.27;
        let t = (age - born) / (0.59 + 0.56 * r);
        if !(0.0..1.).contains(&t) {
            continue;
        }
        let ray = Vec2::from_angle(base + (u - 0.5) * 3.43).extend(0.).xzy();
        let lift = (seat.y - site.center.y) * (1. - ramp(0.12, 0.81, born));
        let h = lift * (1. - t) + 4. * t * (1. - t) * (0.26 + r * 0.81) * scale;
        let at = seat.with_y(site.center.y + h) + ray * ((0.64 + 1.23 * v) * t * scale);
        let opacity = heat * ramp(0., 0.12, t) * (1. - ramp(0.46, 1., t));
        out.push(Stamp {
            at,
            radius: Vec2::new(0.016, 0.022 + 0.047 * (1. - 2. * t).abs()) * scale,
            tilt: (u - 0.5) * 3. + t * 4.2,
            tint: Vec3::new(0.98, 0.38 - 0.33 * t, 0.012).extend(opacity),
            mode: [2., 0.],
        });
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::tests::cottage;
    use super::*;

    #[test]
    fn pressure_is_on_the_struck_face_and_brands_require_an_existing_fire() {
        let site = cottage();
        let at = site.center + Vec3::X + 0.48 * Vec3::Y;
        let mut s = Source {
            site,
            damage: 0.98,
            age: None,
            hit: 0.17,
            clock: 1.,
            strike: Some(Strike {
                at,
                outward: Vec2::X,
                gain: 1.,
            }),
        };
        let burst = |s: &Source, reduced| {
            let mut stamps = Vec::new();
            emit(&mut stamps, s, reduced);
            stamps
        };
        let jet = burst(&s, false);
        assert!(jet.iter().all(|p| p.at.x > at.x && p.mode[0] == 0.));
        assert!(jet.iter().any(|p| p.at.z < at.z - 0.3));
        assert!(jet.iter().any(|p| p.at.z > at.z + 0.3));
        assert!(jet == burst(&s, false));
        assert!(burst(&s, true).len() < jet.len());
        s.age = Some(0.92);
        assert!(burst(&s, false).iter().any(|p| p.mode[0] == 2.));
        assert!(burst(&s, true).is_empty());
        s.damage = 0.1;
        assert!(burst(&s, false).is_empty());
    }
}
