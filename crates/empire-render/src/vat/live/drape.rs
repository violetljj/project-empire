//! Cloth correction on top of the authored take. The fly follows the pole;
//! mantle folds follow their own moving samples in the mounted palette.
mod barding;
mod panels;
mod train;
use super::Palette;
use crate::vat::score::{self, Guide, Score};
pub(super) use barding::{Pattern, caparison, pressure};
use bevy::prelude::*;
pub(super) use panels::{Cut, Drive};
use std::{collections::HashMap, sync::OnceLock};

#[derive(Clone, Copy, Default)]
pub(super) struct Frame<'a> {
    pub tail: Option<Drive>,
    pub score: Score,
    pub phase: Option<f32>,
    pub dt: f32,
    pub reset: bool,
    pub enabled: bool,
    pub balls: &'a [(Vec3, f32)],
    pub weapons: &'a [(Vec3, Vec3)],
}

#[derive(Default)]
pub(super) struct Drape {
    train: Option<Box<train::Train>>,
    skirt: Option<Box<barding::Skirt>>,
    fly: Vec3,
    hem: Vec3,
}

// One idle point followed by the actual attack keys for the same
// vertex. Match the byte weight used by joints.wesl, including the
// western pelisse whose free edge already follows the saddle.
type Track = (u8, Vec<[i16; 3]>);
type Cloth = (bool, Vec<Track>, Vec<Track>);

pub(super) fn active(score: Score) -> bool {
    cloth(score.marks).is_some()
}

pub(super) fn enabled() -> bool {
    static NEW: OnceLock<bool> = OnceLock::new();
    *NEW.get_or_init(|| {
        ["EMPIRE_LAB_PLAIN_STEEL", "EMPIRE_LAB_PLAIN_MANTLE"]
            .iter()
            .all(|k| std::env::var(k).as_deref() != Ok("1"))
    })
}

pub(super) fn crosswise() -> bool {
    static CROSS: OnceLock<bool> = OnceLock::new();
    *CROSS.get_or_init(|| std::env::var("EMPIRE_LAB_LONGITUDINAL_ONLY").as_deref() != Ok("1"))
}

pub(super) fn flexible(score: Score) -> bool {
    enabled() && cloth(score.marks).is_some_and(|c| !c.2.is_empty())
}

fn cloth(marks: Option<&Guide>) -> Option<&'static Cloth> {
    static TAKES: OnceLock<Vec<(&'static Guide, Cloth)>> = OnceLock::new();
    let marks = marks?;
    TAKES
        .get_or_init(|| {
            let takes: HashMap<String, Cloth> =
                serde_json::from_str(include_str!("drape/contacts.json"))
                    .expect("compiled mounted drape tracks");
            takes
                .into_iter()
                .filter_map(|(k, v)| Some((score::guide(&k)?, v)))
                .collect()
        })
        .iter()
        .find(|(m, _)| std::ptr::eq(*m, marks))
        .map(|(_, c)| c)
}

fn key(keys: &[[i16; 3]], phase: Option<f32>) -> Vec3 {
    let last = keys.len() - 1;
    let f = phase.map_or(0., |t| 1. + t.clamp(0., 1.) * (last - 1) as f32);
    let p = |i: usize| Vec3::from_array(keys[i].map(f32::from)) * 0.001;
    p(f as usize).lerp(p((f as usize + 1).min(last)), f.fract())
}

fn pose(r: &[f32; 8], p: Vec3) -> Vec3 {
    Quat::from_xyzw(r[0], r[1], r[2], r[3]) * p + Vec3::from_slice(&r[4..])
}

#[derive(Clone, Copy, Default)]
struct Contact {
    depth: f32,
    offset: Vec3,
}

impl Contact {
    fn sphere(&mut self, v: Vec3, radius: f32, weight: f32) {
        if radius <= self.depth || v.length_squared() >= (radius - self.depth).powi(2) {
            return;
        }
        let d = v.length();
        self.depth = radius - d;
        self.offset =
            v.try_normalize().unwrap_or(Vec3::Y) * ((self.depth + 0.009) / weight.max(0.28));
    }
}

struct Surface<'a> {
    probes: [(Vec3, f32); 12],
    self_body: [(Vec3, f32); 2],
    frame: &'a Frame<'a>,
}

impl Surface<'_> {
    fn contact(&self, shift: Vec3) -> Contact {
        let mut worst = Contact::default();
        for &(base, weight) in &self.probes {
            if weight <= 0. {
                continue;
            }
            let p = base + shift * weight;
            for &(c, r) in self.self_body.iter().chain(self.frame.balls) {
                worst.sphere(p - c, r + 0.018, weight);
            }
            for &(a, b) in self.frame.weapons {
                let edge = b - a;
                let t = ((p - a).dot(edge) / edge.length_squared().max(1e-8)).clamp(0., 1.);
                worst.sphere(p - (a + t * edge), 0.052, weight);
            }
        }
        worst
    }

    // Release more slowly than lift. Never solve sideways through the
    // rider to fix a second contact or chase a pinned seam indefinitely.
    fn settle(&self, previous: Vec3, flag: bool) -> Vec3 {
        let dt = self.frame.dt;
        let limit = if flag { 0.175 } else { 0.126 };
        let before = self.contact(Vec3::ZERO);
        let mut next = previous * (-dt * 10.).exp();
        if next.length_squared() < 1e-7 {
            next = Vec3::ZERO;
        }
        if before.depth == 0. && next == Vec3::ZERO {
            return next;
        }
        let mut hit = if next == Vec3::ZERO {
            before
        } else {
            self.contact(next)
        };
        for _ in 0..2 {
            if hit.depth <= 0. {
                break;
            }
            let mut goal = next + hit.offset;
            // The skirt can gather towards the shoulders; do not drag
            // it down under the saddle. The fly can spill either way.
            if !flag {
                goal.y = goal.y.max(-0.018);
            }
            goal = goal.clamp_length_max(limit);
            let response = previous.lerp(goal, 1. - (-dt * 46.).exp());
            let test = self.contact(response);
            if test.depth >= hit.depth {
                break;
            }
            next = response;
            hit = test;
        }
        // A fold caught between two surfaces cannot always escape along
        // either normal. Test a few tangent directions without detaching
        // the seam. Do not spend extra work on a light brush.
        if hit.depth > 0.021 && hit.depth > before.depth * 0.45 {
            let mut cost = hit.depth + next.distance(previous) * 0.065;
            for side in [Vec3::Y, Vec3::X, -Vec3::X, -Vec3::Z] {
                let candidate = previous.lerp(side * limit, 1. - (-dt * 37.).exp());
                let touch = self.contact(candidate);
                let price = touch.depth + candidate.distance(previous) * 0.065;
                if price + 0.001 < cost {
                    next = candidate;
                    hit = touch;
                    cost = price;
                }
            }
        }
        // A second rider may enter from the opposite side on release.
        // Retract just enough of the old fold to avoid adding a new clip.
        if hit.depth > before.depth {
            for _ in 0..3 {
                next *= 0.5;
                hit = self.contact(next);
                if hit.depth <= before.depth {
                    break;
                }
            }
            if hit.depth > before.depth {
                next = Vec3::ZERO;
                hit = before;
            }
        }
        trace!(target:"empire_client::render::drape",
            "id={} kind={} before_mm={:.1} after_mm={:.1} lift_mm={:.1}",
            self.frame.score.id, if flag {"flag"} else {"cape"},
            before.depth*1000., hit.depth*1000., next.length()*1000.);
        next
    }
}

impl Drape {
    pub fn play(&mut self, f: Frame<'_>, out: &mut Palette) {
        let profile = cloth(f.score.marks);
        // Always reconstruct the unmodified skinning rows, even during
        // an A/B comparison, on entry or if this unit has no contacts.
        out[0] = out[15];
        out[14] = out[if profile.is_some_and(|c| c.0) { 1 } else { 2 }];
        let panel = if flexible(f.score) {
            panels::lookup(f.score)
        } else {
            None
        };
        let skirt = caparison(f.score);
        if skirt {
            // A saddle without a mantle lends four unused rows to its
            // caparison. In reduced effects and on entry they stay rigid.
            barding::seat(out);
        }
        if let Some(p) = panel {
            p.initialize(out);
            if crosswise() {
                for j in panels::ROWS {
                    out[j][7] = 0.;
                }
                out[14] = [0.; 8];
            }
        }
        if !f.enabled || f.reset {
            *self = default();
            return;
        }
        if skirt {
            if let Some(drive) = f.tail {
                self.skirt
                    .get_or_insert_with(default)
                    .play(drive, f.dt, out);
            } else {
                self.skirt = None;
            }
        }
        let Some((_, fly, hem)) = profile else { return };
        for (flag, tracks, joint, parent, shift) in [
            (true, fly, 0, 15, &mut self.fly),
            (false, hem, 14, 2, &mut self.hem),
        ] {
            if tracks.is_empty() || (!flag && panel.is_some()) {
                continue;
            }
            if f.dt > 0. {
                let mut probes = [(Vec3::ZERO, 0.); 12];
                let influence = out[parent][7];
                for (probe, (mask, keys)) in probes.iter_mut().zip(tracks) {
                    let p = key(keys, f.phase);
                    let t = f32::from(*mask) / 255.;
                    let blend = pose(&out[parent], p).lerp(pose(&out[joint], p), t);
                    *probe = (p.lerp(blend, influence), t * influence);
                }
                let self_body = if flag {
                    [
                        (pose(&out[3], Vec3::new(0., 1.185, 0.04)), 0.132),
                        (pose(&out[8], Vec3::new(0., 0.938, 0.53)), 0.151),
                    ]
                } else {
                    [
                        (pose(&out[1], Vec3::new(0., 0.576, -0.32)), 0.158),
                        (pose(&out[2], Vec3::new(0., 1.01, 0.)), 0.135),
                    ]
                };
                *shift = Surface {
                    probes,
                    self_body,
                    frame: &f,
                }
                .settle(*shift, flag);
            }
            for (c, value) in out[joint][4..7].iter_mut().zip(shift.to_array()) {
                *c += value;
            }
        }
        if let (Some(panel), Some(drive)) = (panel, f.tail) {
            self.train
                .get_or_insert_with(default)
                .play(panel, drive, &f, out);
        }
    }
}

fn tracing_mantle() -> bool {
    bevy::log::tracing::enabled!(target:"empire_client::render::mantle", bevy::log::tracing::Level::TRACE)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cloth_profiles_match_attack_keys() {
        let data: HashMap<String, Cloth> =
            serde_json::from_str(include_str!("drape/contacts.json")).unwrap();
        for (id, (_, fly, hem)) in data {
            let guide = score::guide(&id).unwrap();
            assert!(fly.len() <= 12 && hem.len() <= 12);
            assert!(cloth(Some(guide)).is_some());
            for (w, keys) in fly.iter().chain(&hem) {
                assert!(*w > 0 && keys.len() == guide.0.len() + 1);
            }
        }
    }

    #[test]
    fn hem_gathers_clear_of_a_neighbour_but_not_into_a_second_rider() {
        let frame = Frame {
            dt: 0.033,
            balls: &[(Vec3::NEG_Y * 0.08, 0.13)],
            ..default()
        };
        let mut surface = Surface {
            frame: &frame,
            probes: [(Vec3::ZERO, 1.); 12],
            self_body: [(Vec3::X, 0.1); 2],
        };
        let raised = surface.settle(Vec3::ZERO, false);
        assert!(raised.y > 0. && raised.length() <= 0.126);
        assert!(surface.contact(raised).depth < surface.contact(Vec3::ZERO).depth);
        surface.self_body[0] = (Vec3::Y * 0.085, 0.13);
        let squeezed = surface.settle(raised, false);
        assert!(surface.contact(squeezed).depth <= surface.contact(Vec3::ZERO).depth);
    }

    #[test]
    fn press_lifts_flag_not_fist_freezes_on_pause_and_releases() {
        let mut f = Frame {
            phase: Some(0.57),
            enabled: true,
            dt: 0.016,
            ..default()
        };
        f.score.marks = score::guide("v2_templar_paladin_west_europe");
        let keys = &cloth(f.score.marks).unwrap().1[0].1;
        let edge = key(keys, f.phase) - Vec3::Y * 0.016;
        let mut out = [[0., 0., 0., 1., 0., 0., 0., 1.]; 18];
        let fist = out[15];
        let mut drape = Drape::default();
        let weapons = [(edge - Vec3::X * 0.1, edge + Vec3::X * 0.1)];
        f.weapons = &weapons;
        drape.play(f, &mut out);
        let lifted = out[0];
        assert_ne!(lifted, fist);
        assert_eq!(out[15], fist);
        f.dt = 0.;
        f.weapons = &[];
        drape.play(f, &mut out);
        assert_eq!(out[0], lifted);
        f.dt = 0.033;
        for _ in 0..32 {
            drape.play(f, &mut out);
        }
        assert_eq!(out[0], fist);
        f.score.marks = score::guide("v2_hussar_raider_west_europe");
        f.enabled = false;
        out[1][4] = 0.062;
        out[14] = [271_831.; 8];
        for j in panels::ROWS {
            out[j][7] = 93_321.;
        }
        drape.play(f, &mut out);
        if flexible(f.score) && crosswise() {
            // Both packed rims must clear on reset. The saddle influence
            // now lives on the longitudinal spine, not in the rim row.
            assert_eq!(out[14], [0.; 8]);
            assert!(panels::ROWS.iter().all(|&j| out[j][7] == 0.));
            assert!((out[12][4] - 0.64 * out[1][4]).abs() < 1e-6);
        } else {
            assert_eq!(out[14], out[1]);
        }
    }
}
