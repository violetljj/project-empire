//! Motion score for the issued figures. Keep authority on the observed
//! strike; choose *how* to get there before interpolating the VAT keys.
use super::VatBake;
use bevy::prelude::*;
use std::{collections::HashMap, sync::OnceLock};

type Point = [i16; 3];
type FourFeet = [i16; 12];
type Arm = [i16; 9];
mod nock;
pub(crate) use nock::Nock;
pub(super) struct Guide(
    pub Vec<Point>,
    pub Vec<Vec<FourFeet>>,
    Vec<Arm>,
    Vec<Point>,
    Option<nock::Rack>,
);

impl VatBake {
    pub(crate) fn release_tip(&self, lane: f32) -> Option<Nock> {
        self.guide?.4.as_ref().map(|rack| rack.take(lane))
    }
}

pub(super) fn guide(asset: &str) -> Option<&'static Guide> {
    static TAKES: OnceLock<HashMap<String, Guide>> = OnceLock::new();
    if !asset.starts_with("v2_") {
        return None;
    }
    TAKES
        .get_or_init(|| {
            type Tracks = HashMap<String, (Vec<Point>, Vec<Vec<FourFeet>>)>;
            let mut arms: HashMap<String, Vec<Arm>> =
                serde_json::from_str(include_str!("score/mounted-arms.json"))
                    .expect("compiled V2 weapon islands");
            let mut edges: HashMap<String, Vec<Point>> =
                serde_json::from_str(include_str!("score/edges.json"))
                    .expect("compiled foot weapons");
            // A powder tube needs the centre of its lip, not a selected
            // point on the rim. Arrows use the *last* solid shaft, not
            // necessarily the key that times the sword stroke.
            let mut releases: HashMap<String, [Point; 2]> =
                serde_json::from_str(include_str!("score/loose.json"))
                    .expect("compiled V2 release sockets");
            let tracks: Tracks = serde_json::from_str(include_str!("score/trajectories.json"))
                .expect("compiled V2 motion tracks");
            tracks
                .into_iter()
                .map(|(id, (tips, feet))| {
                    let arm = arms.remove(&id).unwrap_or_default();
                    let forte = edges.remove(&id).unwrap_or_default();
                    let rack = releases
                        .remove(&id)
                        .and_then(|points| nock::Rack::read(&id, points, !feet.is_empty()));
                    (id, Guide(tips, feet, arm, forte, rack))
                })
                .collect()
        })
        .get(asset)
}

#[derive(Clone, Copy, Default)]
pub(super) struct Score {
    pub id: u32,
    pub marks: Option<&'static Guide>,
    pub steel: bool,
    pub pace: Vec2,
    clip: u32,
    duration: f32,
}

// A short gather followed by a deliberate drive, or a long load and a
// quick snap. Both timelines meet the authored action at .56 with unit
// speed. The return has an independent tempo. There is no jitter clock.
fn beat(t: f32, pace: Vec2) -> f32 {
    let (origin, span, amount) = if t < 0.56 {
        (0., 0.56, pace.x)
    } else {
        (0.56, 0.44, pace.y)
    };
    let u = (t - origin) / span;
    let bow = 4. * u * (1. - u);
    t + 0.238 * span * amount * bow * bow
}

fn accent(mut n: u32) -> f32 {
    n ^= n >> 16;
    n = n.wrapping_mul(0x7feb352d);
    n ^= n >> 15;
    n = n.wrapping_mul(0x846ca68b);
    ((n ^ (n >> 16)) & 65535) as f32 / 32767.5 - 1.
}

impl Score {
    pub fn new(id: u32, bake: &VatBake) -> Self {
        let clip = bake.find("attack").unwrap_or(u32::MAX);
        let (duration, looping) = bake.clip_timing(clip);
        let marks = bake.guide;
        Self {
            id,
            marks,
            duration,
            clip: if looping || marks.is_none() {
                u32::MAX
            } else {
                clip
            },
            pace: Vec2::new(accent(id ^ 0x9405), accent(id ^ 0xa147)),
            steel: matches!(bake.strike, 1 | 14 | 15)
                && marks
                    .and_then(|m| m.0.get(m.0.len() * 56 / 100))
                    .is_some_and(|p| p[2] > 520),
        }
    }

    pub fn sample(&self, tag: u32, now: f32, wrap: f32) -> Option<f32> {
        if tag >= 0xc000_0000 || tag & 7 != self.clip || self.duration <= 0. {
            return None;
        }
        let age = now - ((tag >> 14) as f32) * 0.02;
        let t = if age < -1. { age + wrap } else { age };
        Some(beat((t / self.duration).clamp(0., 1.), self.pace))
    }

    // A cancelled cut can fade to a walk, recoil or death. Carry the
    // retimed outgoing key through the fade, but never touch the five
    // reused delta/seed bits of a continuing clip.
    pub fn outgoing(&self, tag: u32) -> u32 {
        if (tag >> 6) & 7 != self.clip || tag & 7 == self.clip || self.marks.is_none() {
            return tag;
        }
        let t = ((tag >> 9) & 31) as f32 / 31.;
        let key = (beat(t, self.pace) * 31.).round() as u32;
        (tag & !(31 << 9)) | (key << 9)
    }

    pub fn point(self, phase: f32) -> Vec3 {
        let Some(Guide(indices, ..)) = self.marks else {
            return Vec3::ZERO;
        };
        Self::at(indices, phase)
    }

    pub fn forte(self, phase: f32) -> Option<Vec3> {
        let Guide(tips, _, _, keys, _) = self.marks?;
        (!keys.is_empty() && keys.len() == tips.len()).then(|| Self::at(keys, phase))
    }

    fn at(indices: &[Point], phase: f32) -> Vec3 {
        let Some(k) = indices.len().checked_sub(1) else {
            return Vec3::ZERO;
        };
        let t = phase * k as f32;
        let point = |i: usize| Vec3::from_array(indices[i].map(f32::from));
        0.001 * point(t as usize).lerp(point((t as usize + 1).min(k)), t.fract())
    }

    // Elbow, closed fist, ferrule and original tip at the same VAT key.
    pub fn arm(self, phase: f32) -> Option<[Vec3; 4]> {
        let Guide(tips, _, arm, ..) = self.marks?;
        if arm.is_empty() || arm.len() != tips.len() {
            return None;
        }
        let end = arm.len() - 1;
        let t = phase.clamp(0., 1.) * end as f32;
        let at = |i: usize, j: usize| {
            let p = &arm[i];
            Vec3::new(p[j] as f32, p[j + 1] as f32, p[j + 2] as f32)
        };
        let part = |j| 0.001 * at(t as usize, j).lerp(at((t as usize + 1).min(end), j), t.fract());
        Some([part(0), part(3), part(6), self.point(phase)])
    }

    pub fn preview(self, phase: f32) -> f32 {
        (phase + 0.075 / self.duration.max(0.5)).min(1.)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn original_and_alternate_takes_keep_exactly_one_contact() {
        let mut early = 1.0_f32;
        let mut late = 0.0_f32;
        for n in 0..128 {
            let pace = Vec2::new(accent(n ^ 0x9405), accent(n ^ 0xa147));
            let mut prev = 0.;
            for i in 1..=1000 {
                let t = beat(i as f32 / 1000., pace);
                assert!(t > prev && t <= 1.);
                prev = t;
            }
            assert_eq!(beat(0., pace), 0.);
            assert_eq!(beat(0.56, pace), 0.56);
            assert_eq!(beat(1., pace), 1.);
            early = early.min(beat(0.28, pace));
            late = late.max(beat(0.28, pace));
        }
        assert!(late - early > 0.24);
    }

    #[test]
    fn interruption_carries_the_actual_pose_and_preserves_stride_bits() {
        let score = Score {
            marks: guide("v2_spearman_west_europe"),
            clip: 3,
            pace: Vec2::ONE,
            ..default()
        };
        let stop = 0xd132_0001 | (3 << 6) | (9 << 9);
        let key = score.outgoing(stop);
        assert!(((key >> 9) & 31) > 9);
        assert_eq!((key ^ stop) & !(31 << 9), 0);
        assert_eq!(score.outgoing(stop | 2), stop | 2);
    }

    #[test]
    fn two_handed_weapons_and_hooves_keep_their_source_frames() {
        let Guide(spear, ..) = guide("v2_spearman_west_europe").expect("spear");
        assert_eq!(spear.len(), 41);
        assert!(spear[22][2] > 800);
        let Guide(lance, horse, ..) = guide("v2_knight_west_europe").expect("mounted");
        assert_eq!(lance.len(), 46);
        for i in [1, 2, 5] {
            assert_eq!(horse[i].first(), horse[i].last());
        }
        assert_eq!(horse[3].len(), lance.len());
    }
}
