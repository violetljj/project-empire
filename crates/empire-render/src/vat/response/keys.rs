//! Frame selection for direct VAT. Resolve both sides of a transition once
//! per displayed actor, not once per vertex in each depth, shadow and colour
//! pass. Only the spatial blend mask and actual vertex fetches stay on GPU.
use super::super::{VatParams, clock};
use bevy::math::Vec4;

// Two (first frame, fractional weight, curved arc) taps, fade and mode.
// Mode zero selects only the current tap. A plain tag had no secondary rig.
pub(super) type Keys = [u32; 8];
const PLAIN: u32 = 8;
const HORSE: u32 = 2;
const STEP: u32 = 3;
const PLANT: u32 = 4;

fn smooth(a: f32, b: f32, t: f32) -> f32 {
    let x = ((t - a) / (b - a)).clamp(0., 1.);
    x * x * (3. - 2. * x)
}

fn field_pike(p: &VatParams, action: u32) -> bool {
    action == 7
        && p.guard_atlas == 1
        && p.thrust < p.clip_count
        && (p.actions >> (4 * p.thrust)) & 15 == 15
}

// The authored brace holds a banner upright in one hand. Field spears
// instead catch the staff in BOTH palms at attack keys 17–19 of 40.
// Resolve the same key for all vertices and on both sides of a fade.
// This is still the brace clock, never a release or an attack tag.
fn guard(t: f32) -> f32 {
    let cycle = t * std::f32::consts::TAU;
    0.454 + 0.013 * cycle.sin() + 0.005 * (2. * cycle - 0.7).sin()
}

fn tap(p: &VatParams, index: u32, mut t: f32) -> [u32; 3] {
    let action = (p.actions >> (4 * index)) & 15;
    if p.guard_atlas == 5 && matches!(action, 4 | 5) {
        t = (t + 1. - p.canter_lag).rem_euclid(1.);
    }
    if action == 9 && p.waist > 0. {
        let (release, land) = if p.waist > 0.5 {
            (0.27, 0.60)
        } else {
            (0.35, 0.69)
        };
        let pulse = |a, b, c| smooth(a, b, t) - smooth(b, c, t);
        t = t - 0.052 * pulse(0., release, land) + 0.030 * pulse(release, land, 1.);
    }
    let clip = p.clips[index as usize];
    let ticks = t * clip.z * p.fps;
    let left = (ticks as u32).min((clip.y as u32).saturating_sub(2));
    let width = (clip.z * p.fps - left as f32).clamp(0.0001, 1.);
    let weight = ((ticks - left as f32) / width).clamp(0., 1.);
    let arc = p.waist > 0. && index != p.idle_clip && left > 0 && left + 2 < clip.y as u32;
    [clip.x as u32 + left, weight.to_bits(), u32::from(arc)]
}

fn fade_time(clip: Vec4, action: u32, stepping: bool) -> f32 {
    if stepping {
        0.115
    } else if action == 9 {
        0.175
    } else if action == 1 || action >= 10 {
        (clip.z.max(0.0001) * 0.19).min(0.155)
    } else if clip.w > 0.5 {
        (clip.z.max(0.0001) * 0.24).min(0.23)
    } else {
        0.105
    }
}

pub(super) fn sample(p: &VatParams, tag: u32, take: f32, time: f32, plain: bool) -> Keys {
    let last = p.clip_count.saturating_sub(1);
    let index = (tag & 7).min(last);
    let prev = ((tag >> 6) & 7).min(last);
    let clip = p.clips[index as usize];
    let action = (p.actions >> (index * 4)) & 15;
    let stepping = tag >= 0xc000_0000;
    let mut age = time - (tag >> 14) as f32 * 0.02;
    if age < -1. {
        age += 3600.;
    }
    if stepping {
        age = ((tag >> 24) & 63) as f32 * (0.115 / 63.);
    }
    let duration = clip.z.max(0.0001);
    let phase = if take >= 1. {
        take - 1.
    } else if stepping {
        ((tag >> 14) & 1023) as f32 / 1024.
    } else if clip.w > 0.5 {
        let (seed, rate) = clock::loop_clock(tag, clip.w - 1.);
        let start = if prev != index && matches!(action, 2 | 6) {
            0.045 * seed
        } else {
            seed
        };
        (age * rate / duration + start).rem_euclid(1.)
    } else {
        (age / duration).clamp(0., 1.)
    };
    let prior_action = (p.actions >> (prev * 4)) & 15;
    let mut keys = [0; 8];
    let current = if field_pike(p, action) {
        // Follow the authored lowering arc when coming from the road.
        // After a thrust both hands are already on the haft.
        let lowered = if prev == index || prev == p.thrust {
            1.
        } else {
            smooth(0., 0.46, age)
        };
        tap(p, p.thrust, guard(phase) * lowered)
    } else if index == p.thrust && field_pike(p, prior_action) {
        // A planted point starts and ends in both palms. The individual
        // attack score must not lift it back through the road carry.
        tap(p, index, phase.clamp(0.43, 0.68))
    } else {
        tap(p, index, phase)
    };
    keys[..3].copy_from_slice(&current);
    if plain {
        keys[7] = PLAIN;
    }
    let old_phase = ((tag >> 9) & 31) as f32 / 31.;
    let restart = clip.w < 0.5 && old_phase == 1.;
    let fade = fade_time(clip, action, stepping);
    if age >= fade || (index == prev && !restart) {
        return keys;
    }

    let old = p.clips[prev as usize];
    let travelling = matches!(prior_action, 3..=5);
    let stopped = prev == p.gait
        || (p.waist == 0. && prior_action == 3)
        || (p.guard_atlas == 5 && travelling);
    let advance = if stopped {
        0.
    } else {
        age - 0.5 * age.max(0.) * age.max(0.) / fade
    };
    let outgoing = old_phase + advance / old.z.max(0.0001);
    let old_t = if stepping && travelling && p.waist > 0.5 {
        phase
    } else if old.w > 0.5 {
        outgoing.rem_euclid(1.)
    } else {
        outgoing.clamp(0., 1.)
    };
    let previous = if field_pike(p, prior_action) {
        tap(p, p.thrust, guard(old_t))
    } else {
        tap(p, prev, old_t)
    };
    keys[3..6].copy_from_slice(&previous);
    keys[6] = (age / fade).clamp(0., 1.).to_bits();
    keys[7] |= if p.waist > 0.5 {
        HORSE
    } else if p.guard_atlas != 0 && (stepping || stopped) {
        STEP
    } else if p.waist > 0.
        && (prev == p.gait
            || index == p.gait
            || matches!(action, 1 | 10..)
            || matches!(prior_action, 1 | 10..))
    {
        PLANT
    } else {
        1
    };
    keys
}

#[cfg(test)]
mod tests {
    use super::*;

    fn atlas() -> VatParams {
        let mut p = VatParams {
            fps: 16.,
            clip_count: 4,
            gait: u32::MAX,
            actions: 0x9431, // attack, walk, charge, death
            guard_atlas: 1,
            ..Default::default()
        };
        p.clips[0] = Vec4::new(0., 17., 1., 0.);
        p.clips[1] = Vec4::new(17., 17., 1., 1.);
        p.clips[2] = Vec4::new(34., 17., 1., 1.);
        p.clips[3] = Vec4::new(51., 17., 1., 0.);
        p
    }

    #[test]
    fn the_rank_catches_the_shaft_while_the_bearer_keeps_the_colours_high() {
        let mut p = atlas();
        p.actions = 0x973f; // thrust, walk, brace, death
        p.thrust = 0;
        p.fps = 40.;
        p.clips[0] = Vec4::new(100., 41., 1., 0.);
        p.clips[2] = Vec4::new(201., 41., 1., 1.);
        let rank = 2 | (2 << 6);
        let held = sample(&p, rank, 0., 0.75, false);
        assert!((117..=118).contains(&held[0]));
        assert_ne!(held[1], sample(&p, rank, 0., 0.25, false)[1]);
        assert!(sample(&p, 2 | (1 << 6), 0., 0.20, false)[0] < 110);
        let leave = sample(&p, 2 << 6, 1.56, 0.09, false);
        assert_eq!(leave[0], 122);
        assert!((117..=118).contains(&leave[3]));
        assert_eq!(sample(&p, 2 << 6, 1.34, 0.4, false)[0], 117);
        assert_eq!(sample(&p, 2 << 6, 1.76, 0.8, false)[0], 127);
        assert_eq!(sample(&p, 0, 1.76, 0.8, false)[0], 130);
        p.thrust = u32::MAX;
        assert!(sample(&p, rank, 0., 0.75, false)[0] >= 201);
    }

    #[test]
    fn retimed_strike_and_held_final_key_never_cross_clips() {
        let mut p = atlas();
        let scored = sample(&p, 0, 1.53125, 0.2, false);
        assert_eq!(&scored[..3], &[8, 0.5_f32.to_bits(), 0]);
        assert_eq!(&sample(&p, 0, 0., 5., true)[..3], &[15, 1_f32.to_bits(), 0]);
        p.clips[0].z = 15.25 / 16.;
        assert_eq!(tap(&p, 0, 1.), [15, 1_f32.to_bits(), 0]);
        let restart = sample(&p, 31 << 9, 0., 0., false);
        assert_eq!(&restart[3..6], &[15, 1_f32.to_bits(), 0]);
        assert_eq!(restart[7], 1);
    }

    #[test]
    fn wrap_and_stride_delta_bits_do_not_restart_a_settled_step() {
        let p = atlas();
        let wrapped = sample(&p, 179_975 << 14, 0., 0.25, false);
        assert_eq!(wrapped[0], 12);
        let tag = 0xc000_0000 | (512 << 14) | (31 << 9) | (1 << 6) | 1;
        let steady = sample(&p, tag, 0., 55., true);
        assert_eq!(steady[0], 25);
        assert_eq!(steady[7], PLAIN);
        let windup = sample(&p, tag & !(7 << 6), 0., 55., false);
        assert_eq!(windup[7], STEP);
        assert_eq!(windup[6], 0);
    }

    #[test]
    fn linked_gaits_share_support_but_keep_their_distinct_canter_lag() {
        let mut p = atlas();
        p.waist = 0.62;
        p.guard_atlas = 5;
        p.canter_lag = 0.125;
        let tag = 0xc000_0000 | (21 << 24) | (512 << 14) | (1 << 6) | 2;
        let k = sample(&p, tag, 0., 12., false);
        assert_eq!(&k[..6], &[40, 0, 1, 25, 0, 1]);
        assert_eq!(k[7], HORSE);
        assert!((f32::from_bits(k[6]) - 1. / 3.).abs() < 1e-6);
        assert_eq!(tap(&p, 3, 0.), [51, 0, 0]);
        assert_eq!(tap(&p, 3, 1.), [66, 1_f32.to_bits(), 0]);
    }
}
