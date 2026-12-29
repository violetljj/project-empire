//! Per-instance animation clock. The GPU and CPU use the same phase so that a
//! transition can begin from the pose actually on screen, even after a wrap.
use bevy::mesh::MeshTag;

use super::{MAX_TEAMS, VatBake};

const START_STEP: f32 = 0.02;

/// The hour clock uses at most 180,003 ticks, so the range starting at
/// 0x30000 is free. While walking, replace just the start clock with an
/// explicit 10-bit cycle and a 6-bit blend. Once blended, the outgoing
/// phase bits are free for the previous frame's travel (motion vectors).
const STEP_TAG: u32 = 3 << 30;
const FADE: f32 = 0.115;

#[derive(Default)]
pub(crate) struct Footfalls {
    pub(crate) phase: f32,
    advanced: f32,
}

impl Footfalls {
    pub(crate) fn start(id: u32) -> Self {
        Self {
            // Push off with either foot. Starting around mid-stance keeps
            // both starts and a short reposition close to a standing pose.
            phase: (id & 1) as f32 * 0.5 + (id.wrapping_mul(0x9e37_79b9) >> 24) as f32 / 2048.,
            advanced: 0.,
        }
    }

    pub(crate) fn advance(&mut self, distance: f32, stride: f32, dt: f32) {
        // One short publication interval can contain a long step. Clipping to
        // three cycles/s discarded distance permanently at every such boundary.
        // Root placement already filters teleports. Still bound a single sample.
        self.advanced = if dt > 0. { (distance / stride).min(0.45) } else { 0. };
        self.phase = (self.phase + self.advanced).fract();
    }

    /// A rim can go backwards. Both the shader's clock and its previous-frame
    /// lookup wrap in turns, so encode reverse travel as a positive residue.
    pub(crate) fn rolling(start: f64, end: f64, circumference: f32) -> Self {
        let span = f64::from(circumference);
        Self {
            phase: (end / span).rem_euclid(1.) as f32,
            advanced: ((end - start) / span).rem_euclid(1.) as f32,
        }
    }

    pub(crate) fn tag(&self, tag: &MeshTag, elapsed: f32) -> MeshTag {
        let phase = (self.phase * 1024.).round() as u32 & 1023;
        let mut bits = tag.value & 0x3fff;
        let mut fade = (elapsed.clamp(0., FADE) / FADE * 63.).round() as u32;
        if fade == 63 || bits & 7 == (bits >> 6) & 7 {
            // A fresh spawn, or the end of the fade. Record the delta
            // to 1/1024 of a stride in the old phase + six clock bits.
            let delta = (self.advanced * 1024.).round() as u32;
            bits = (bits & 63) | ((bits & 7) << 6) | ((delta & 31) << 9);
            fade = delta >> 5;
        }
        MeshTag::new(STEP_TAG | (fade << 24) | (phase << 14) | bits)
    }
}

/// Clip 0..2, team 3..5, outgoing clip 6..8, outgoing phase 9..13,
/// then 18 bits of 20 ms ticks (enough for Bevy's hour-long clock).
pub fn vat_tag(clip: u32, team: usize, start_seconds: f32) -> MeshTag {
    pack(clip, team as u32, clip, 0, start_seconds)
}

fn pack(clip: u32, team: u32, previous: u32, phase: u32, start_seconds: f32) -> MeshTag {
    let steps = (start_seconds.max(0.0) / START_STEP) as u32;
    MeshTag::new((clip & 7) | ((team % MAX_TEAMS as u32) << 3) | ((previous & 7) << 6) | ((phase & 31) << 9) | (steps << 14))
}

/// A fresh loop has no outgoing pose. Reuse those five bits for an evenly
/// distributed starting phase instead of delaying the actor by up to a stride.
pub(super) fn spawn_tag(bake: &VatBake, clip: u32, team: usize, start: f32, id: u32) -> MeshTag {
    if !bake.clip_timing(clip).1 {
        return vat_tag(clip, team, start);
    }
    let seed = id.wrapping_mul(0x9e37_79b9) >> 27;
    pack(clip, team as u32, clip, seed, start)
}

/// The outgoing clock runs through the short stagger before the new clip.
pub fn retag(tag: &MeshTag, bake: &VatBake, clip: u32, start_seconds: f32, now: f32, wrap: f32) -> MeshTag {
    let old = tag.value & 7;
    let start = (start_seconds / START_STEP).floor() * START_STEP;
    let at = if bake.clip_timing(clip).1 { start } else { now };
    let phase = (bake.phase(tag, at, wrap) * 31.0).round() as u32;
    pack(clip, (tag.value >> 3) & 7, old, phase, start_seconds)
}

/// Match loop_clock in pose.wesl for skeletons. Direct workers use CPU keys
/// for colour, depth and shadows; their fitted socket calls this same clock.
pub(super) fn loop_clock(tag: u32, spread: f32) -> (f32, f32) {
    let seed = (tag >> 14) ^ ((tag >> 9) & 31).wrapping_mul(0x85eb_ca6b);
    let hash = seed.wrapping_mul(0x9e37_79b9);
    let offset = ((hash ^ (hash >> 16)) & 0xffff) as f32 / 65536.0;
    let variation = (hash >> 16) as f32 / 32768.0 - 1.0;
    let rate = if spread < 0. {
        // Negative range: favour the brisk end of a working stroke.
        // Only direct bakes opt in. Never truncate the last recovery
        // frames by shortening clip.z, which also indexes the atlas.
        1. - spread * (0.76 + variation * 0.24)
    } else {
        1. + variation * spread
    };
    (offset, rate)
}

// Work periods, not whole loops: the two field hands have alternating
// strokes (build keys 15/39, mine 26/63, forage 17/51 at 30 Hz). The
// civic rigs have one longer, deeper bend. Keep heft in the heavy pick
// and give the hand picking grain a quicker return than either axe.
fn work_range(name: &str, paired: bool) -> f32 {
    match name {
        "build" => -0.14,
        "mine" if paired => -0.14,
        "mine" => -0.23,
        "gather" => -0.21,
        "forage" if paired => -0.24,
        "forage" => -0.30,
        _ => 0.,
    }
}

// Each clip has a four-bit motion code, shared with vat/body.wesl.
// Match the visual asset family, not a simulation definition or player civ.
// The same baked duration can describe a gun, an arbalest or an unarmed monk.
pub(super) fn strike_style(asset: &str) -> u32 {
    let key = asset.strip_prefix("v2_").unwrap_or(asset);
    let family = |names: &[&str]| names.iter().any(|name| key.starts_with(name));
    if family(&["archer_", "royal_longbowman_", "standard_bearer_archer_", "ward_bow_",
                "cavalry_archer_", "nomad_horse_archer_", "steppe_mangudai_"]) {
        10
    } else if family(&["heavy_crossbowman_", "repeater_crossbowman_"]) {
        11
    } else if family(&["hand_cannoneer_", "carbine_dragoon_"]) {
        12
    } else if family(&["skirmisher_", "eagle_scout_", "herd_outrider_", "fjord_axe_"]) {
        13
    } else if family(&["frost_berserker_", "field_pioneer_", "villager_", "solar_captive_laborer_", "rail_maul_"]) {
        14
    } else if family(&["spearman_", "halberdier_", "knight_", "cataphract_",
                       "templar_paladin_", "standard_bearer_heavy_cavalry_", "manor_bill_", "cistern_guard_",
                       "standard_bearer_spearman_", "camel_rider_", "imperial_camel_"]) {
        15
    } else {
        1
    }
}

impl VatBake {
    /// The FieldWorker cast uses paired hand strokes; the Civic cast
    /// lands one per cycle. The clip order varies between these rigs.
    pub(crate) fn paired_strokes(&self) -> bool {
        self.back.is_some() && self.find("forage").is_some_and(|i| self.clip_timing(i).0 > 2.)
    }

    pub(super) fn configure_motion(&mut self, waist: f32) {
        self.params.waist = waist;
        self.params.idle_clip = self.find("idle").unwrap_or(u32::MAX);
        self.params.actions = 0;
        let fitted = waist == 0. && self.back.is_some();
        let paired = self.paired_strokes();
        for (slot, (clip, name)) in self.params.clips.iter_mut().zip(&self.clip_names).enumerate() {
            // The clip table varies (e.g. gather precedes attack on workers).
            // Never add breathing or wind to a death or stopped charge.
            let action = match name.as_str() {
                "attack" if clip.w < 0.5 => self.strike,
                "gather" | "mine" | "forage" => 2,
                "walk" => 3,
                "charge" => 4,
                "run" => 5,
                "build" => 6,
                "brace" => 7,
                "recoil" => 8,
                "death" => 9,
                _ => 0,
            };
            self.params.actions |= action << (4 * slot);
            if clip.w > 0.5 {
                // Walking varies less than breathing: keep planted feet close
                // to the authored gait. One-shots always keep their real timing.
                clip.w = 1.0 + match name.as_str() {
                    "idle" => 0.13,
                    name if fitted && matches!(action, 2 | 6) => work_range(name, paired),
                    "gather" | "mine" | "forage" | "build" => 0.065,
                    "walk" | "run" => 0.025,
                    _ => 0.0,
                };
            }
        }
    }

    /// (duration in seconds, loops) of a clip index.
    pub fn clip_timing(&self, clip: u32) -> (f32, bool) {
        let c = self.params.clips[(clip as usize).min(self.params.clips.len() - 1)];
        (c.z, c.w > 0.5)
    }

    /// Normalized clip time for props that follow the same stride as their carrier.
    pub(crate) fn phase(&self, tag: &MeshTag, now: f32, wrap: f32) -> f32 {
        if tag.value >= STEP_TAG {
            return ((tag.value >> 14) & 1023) as f32 / 1024.;
        }
        let clip = self.params.clips[(tag.value & 7) as usize];
        let duration = clip.z.max(0.0001);
        let mut elapsed = now - (tag.value >> 14) as f32 * START_STEP;
        if elapsed < -1.0 {
            elapsed += wrap;
        }
        if clip.w > 0.5 {
            let (offset, rate) = loop_clock(tag.value, clip.w - 1.0);
            // A working loop begins in recovery, never mid impact. Keep
            // the wrist, tool and freight socket on the same clock.
            let action = (self.params.actions >> (4 * (tag.value & 7))) & 15;
            let entering = (tag.value >> 6) & 7 != tag.value & 7;
            let start = if entering && matches!(action, 2 | 6) {
                0.045 * offset
            } else {
                offset
            };
            (elapsed * rate / duration + start).rem_euclid(1.0)
        } else {
            (elapsed / duration).clamp(0.0, 1.0)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::VatParams;
    use bevy::prelude::{Vec3, Vec4};

    fn figure() -> VatBake {
        let mut params = VatParams::default();
        params.clips[0] = Vec4::new(0.0, 91.0, 3.0, 1.0);
        params.clips[1] = Vec4::new(91.0, 21.0, 2.0 / 3.0, 1.0);
        params.clips[2] = Vec4::new(112.0, 31.0, 1.0, 0.0);
        let mut bake = VatBake {
            params,
            strike: 1,
            guide: None,
            battery: None,
            hull: None,
            civil_step: false,
            back: None,
            clip_names: vec!["idle".into(), "walk".into(), "death".into()],
            primitives: Vec::new(),
            bounds: (Vec3::ZERO, Vec3::ONE),
        };
        bake.configure_motion(0.34);
        bake
    }

    #[test]
    fn direct_work_starts_in_recovery_not_mid_strike() {
        let mut bake = figure();
        bake.clip_names[1] = "mine".into();
        bake.configure_motion(0.);
        let tag = retag(&vat_tag(0, 0, 0.), &bake, 1, 2., 2., 3600.);
        assert!(bake.phase(&tag, 2., 3600.) < 0.05);
    }

    #[test]
    fn two_plucks_and_the_heavier_pick_keep_their_own_cadence() {
        use crate::vat::{PoseClock, sockets::Back};
        use serde_json::json;
        // Put the absolute VAT row in the socket. A shifted or truncated
        // loop then disagrees with the row actually sent to the renderer.
        for (intervals, hits) in [(74, &[17., 51.][..]), (52, &[25.][..])] {
            let mut bake = figure();
            bake.clip_names[2] = "forage".into();
            bake.params.clip_count = 3;
            bake.params.fps = 30.;
            let duration = intervals as f32 / 30.;
            bake.params.clips[2] = Vec4::new(112., intervals as f32 + 1., duration, 1.);
            let frames = 113 + intervals;
            let rows: Vec<_> = (0..frames).map(|i| [i, 0, 0, 0, 0, 0, 1]).collect();
            let meta = json!({"frames": frames, "backSocket":{"scale":1,"travel":1,"poses":rows}});
            bake.back = Back::read(&meta, &bake.clip_names, &bake.params.clips).expect("valid rows");
            bake.configure_motion(0.);
            let paired = bake.paired_strokes();
            assert_eq!(paired, intervals == 74);
            for id in 1..16 {
                let old = spawn_tag(&bake, 0, 0, 0., id);
                let tag = retag(&old, &bake, 2, 2., 2., 3600.);
                let (seed, pluck) = loop_clock(tag.value, bake.params.clips[2].w - 1.);
                let rate = |tool| loop_clock(tag.value, work_range(tool, paired)).1;
                assert!(pluck > rate("gather") && pluck > rate("mine") && rate("mine") > 1.);
                assert!(pluck <= 1.30 && rate("walk") == 1.);
                let pose = PoseClock::new(tag);
                for &hit in hits {
                    let now = 2. + (hit / 30. - 0.045 * seed * duration) / pluck;
                    let phase = bake.phase(&pose.tag, now, 3600.);
                    let keys = pose.cloth_keys(&bake.params, None, now);
                    let row = keys[0] as f32 + f32::from_bits(keys[1]);
                    let back = bake.back.as_ref().expect("worker socket");
                    let socket = back.follow(&bake, &pose, phase, now, 3600.);
                    assert!((row - 112. - hit).abs() < 0.0001);
                    assert!((row - socket.translation.x).abs() < 0.0001);
                }
            }
        }
    }

    #[test]
    fn action_slots_follow_the_bake_not_a_fixed_unit_order() {
        let mut bake = figure();
        let codes = |bits: u32| std::array::from_fn::<_, 8, _>(|i| (bits >> (4 * i)) & 15);
        assert_eq!(codes(bake.params.actions), [0, 3, 9, 0, 0, 0, 0, 0]);
        bake.clip_names = ["idle", "walk", "run", "build", "gather", "attack", "death", "recoil"]
            .map(str::to_string).into();
        bake.configure_motion(0.34);
        assert_eq!(codes(bake.params.actions), [0, 3, 5, 6, 2, 1, 9, 8]);
        bake.clip_names = ["idle", "walk", "run", "attack", "death", "charge", "recoil"]
            .map(str::to_string).into();
        bake.configure_motion(0.62);
        assert_eq!(codes(bake.params.actions), [0, 3, 5, 1, 9, 4, 8, 0]);
    }

    #[test]
    fn different_weapons_sharing_a_clock_keep_their_own_release() {
        let mut bake = figure();
        bake.clip_names[2] = "attack".into();
        for (id, action) in [
            ("v2_militia_west_europe", 1),
            ("v2_steppe_mangudai_steppe_nomad", 10),
            ("v2_heavy_crossbowman_byzantine_med", 11),
            ("v2_hand_cannoneer_guard_ironforge_guild", 12),
            ("v2_eagle_scout_meso_sun", 13),
            ("v2_field_pioneer_east_asia", 14),
            ("v2_imperial_camel_desert_oasis", 15),
            ("v2_standard_bearer_spearman_steppe_nomad", 15),
        ] {
            bake.strike = strike_style(id);
            bake.configure_motion(0.34);
            assert_eq!(bake.params.actions >> 8, action);
            assert_eq!(bake.clip_timing(2), (1., false));
        }
    }

    #[test]
    fn a_group_retains_individual_phases_and_team_when_it_starts_walking() {
        let bake = figure();
        let mut idle = 0u32;
        let mut walking = 0u32;
        for id in 1..=64 {
            let tag = spawn_tag(&bake, 0, 6, 4.0, id);
            let next = retag(&tag, &bake, 1, 8.0, 8.0, 3600.0);
            idle |= 1 << (bake.phase(&tag, 8.0, 3600.0) * 32.0) as u32;
            walking |= 1 << (bake.phase(&next, 8.0, 3600.0) * 32.0) as u32;
            assert_eq!((next.value >> 3) & 7, 6);
            let outgoing = ((next.value >> 9) & 31) as f32 / 31.0;
            assert!((outgoing - bake.phase(&tag, 8.0, 3600.0)).abs() <= 0.5 / 31.0 + 1e-5);
        }
        assert!(idle.count_ones() >= 12 && walking.count_ones() >= 10);
    }

    #[test]
    fn uneven_publications_preserve_the_full_stride() {
        let mut feet = Footfalls::default();
        for _ in 0..10 {
            feet.advance(0.064, 1., 0.010);
            feet.advance(0.036, 1., 0.040);
        }
        let phase = feet.phase;
        assert!(phase.min(1. - phase) < 0.00001);
        feet.advance(0.1, 1., 0.);
        assert_eq!(phase, feet.phase);
    }

    #[test]
    fn feet_track_ground_distance_across_fps_wrap_stops_and_clip_changes() {
        let bake = figure();
        let scale = 1.22;
        let stride = scale * super::super::stride::Style::default().travel;
        let idle = spawn_tag(&bake, 0, 5, 3599.99, 12);
        assert!(idle.value < STEP_TAG);
        let start = retag(&idle, &bake, 1, 3599.99, 3599.99, 3600.);
        for fps in [30, 60, 144, 240] {
            let dt = 1. / fps as f32;
            let mut feet = Footfalls::start(12);
            let phase = feet.phase;
            let mut tag = start.clone();
            for n in 1..=fps {
                feet.advance(stride * 1.75 * dt, stride, dt);
                let elapsed = n as f32 * dt;
                tag = feet.tag(&tag, elapsed);
                assert_eq!(tag.value & 63, 1 | (5 << 3));
                assert_eq!((tag.value >> 6) & 7, u32::from(elapsed >= FADE));
                let delta = bake.phase(&tag, elapsed, 3600.) - (phase + 1.75 * elapsed);
                assert!((delta - delta.round()).abs() < 0.00051);
            }
            feet.advance(0., stride, dt);
            let stopped = feet.tag(&tag, 1.1);
            let held = bake.phase(&stopped, 2., 3600.);
            assert_eq!(held, bake.phase(&tag, 1., 3600.));
            let death = retag(&stopped, &bake, 2, 2., 2., 3600.);
            assert!(((death.value >> 9 & 31) as f32 / 31. - held).abs() <= 0.5 / 31.);
            assert_eq!(bake.phase(&death, 2., 3600.), 0.);
        }
    }

    #[test]
    fn one_shots_ignore_cadence_and_hold_the_last_frame_past_clock_wrap() {
        let bake = figure();
        let tag = spawn_tag(&bake, 2, 1, 3599.5, 97);
        assert!((bake.phase(&tag, 0.0, 3600.0) - 0.5).abs() < 0.001);
        assert_eq!(bake.phase(&tag, 0.7, 3600.0), 1.0);
        assert_eq!(tag.value, spawn_tag(&bake, 2, 1, 3599.5, 2).value);
    }
}
