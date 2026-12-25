//! Close guard, bind and recovery takes. The tip is a tracked point on
//! the original tool, not the bounding box of the rider or his shield.
//! Sample visible pose centres after crowd separation; no access to orders,
//! hidden entities or the simulated hit. Only the upper chain is redirected.
use super::{
    Palette,
    room::{Saddle, Space},
    smooth,
};
use crate::vat::score::Score;
use bevy::{platform::collections::HashMap, prelude::*};

#[derive(Clone, Copy)]
struct Body {
    centre: Vec3,
    side: u32,
    saddle: Option<Saddle>,
    next: Option<usize>,
}

#[derive(Default)]
pub(super) struct Floor {
    heads: HashMap<IVec2, usize>,
    rows: Vec<Body>,
}

fn cell(p: Vec3) -> IVec2 {
    (p.xz() / 1.7).floor().as_ivec2()
}

impl Floor {
    pub fn begin(&mut self) {
        self.heads.clear();
        self.rows.clear();
    }
    pub fn add(&mut self, centre: Vec3, tag: u32, saddle: Option<Saddle>) {
        let next = self.heads.insert(cell(centre), self.rows.len());
        self.rows.push(Body {
            centre,
            side: (tag >> 3) & 7,
            saddle,
            next,
        });
    }

    pub(super) fn opening(
        &self,
        root: &Transform,
        tag: u32,
        mut space: Option<&mut Space>,
    ) -> Option<Vec3> {
        let at = root.translation;
        let here = cell(at);
        let team = (tag >> 3) & 7;
        let mut best = None;
        let mut cost = f32::MAX;
        let inv = root.rotation.inverse();
        for x in -1..=1 {
            for z in -1..=1 {
                let mut next = self.heads.get(&(here + IVec2::new(x, z))).copied();
                while let Some(i) = next {
                    let b = self.rows[i];
                    next = b.next;
                    // Friendly columns matter too, even behind the elbow.
                    // Exclude self and the opposite side of the terrace.
                    if let (Some(s), Some(room)) = (b.saddle, space.as_deref_mut()) {
                        let d = b.centre - at;
                        if d.y.abs() <= 0.38 && (0.0001..4.84).contains(&d.length_squared()) {
                            room.neighbour(s.map(|p| inv * (p - at)), b.side == team);
                        }
                    }
                    if b.side == team {
                        continue;
                    }
                    let v = inv * (b.centre - at);
                    let radius = if b.saddle.is_some() { 0.205 } else { 0.135 };
                    if v.y.abs() > 0.28 || !(0.23..1.60).contains(&v.z) || v.x.abs() > radius + 0.14
                    {
                        continue;
                    }
                    let d = v.z + v.x.abs() * 1.8;
                    if d < cost {
                        best = Some(Vec3::new(v.x, radius, v.z));
                        cost = d;
                    }
                }
            }
        }
        best
    }
}

// Two original upper-body beats in local axes. A high guard takes the
// weapon above a neighbour on recovery. A compact guard returns around
// the outside elbow. Both retain a closed chain through the contact.
fn line(t: f32, pace: Vec2, mounted: bool) -> Vec3 {
    let set = smooth(0., 0.30, t) - smooth(0.33, 0.55, t);
    let stop = smooth(0.55, 0.63, t) - smooth(0.64, 0.77, t);
    let return_out = smooth(0.64, 0.78, t) - smooth(0.79, 1., t);
    let high = pace.x * 0.5 + 0.5;
    let guard = (1. - smooth(0., 0.24, t)) + smooth(0.84, 1., t);
    let pitch = -0.085 * high * set + 0.026 * stop - (0.068 + 0.098 * high) * return_out;
    let yaw = pace.x * (0.073 * guard + 0.131 * set)
        - 0.025 * stop
        - (0.094 + 0.066 * pace.y) * return_out;
    let cant = 0.053 * pace.y * (set - return_out);
    Vec3::new(pitch - 0.055 * high * guard, yaw, cant) * if mounted { 0.74 } else { 1. }
}

#[derive(Default)]
pub(super) struct Guard {
    draw: f32,
    lane: f32,
}

pub(super) fn transform(row: &mut [f32; 8], q: Quat, shift: Vec3) {
    let old = Quat::from_xyzw(row[0], row[1], row[2], row[3]);
    let p = q * Vec3::from_slice(&row[4..7]) + shift;
    row[..4].copy_from_slice(&(q * old).to_array());
    row[4..7].copy_from_slice(&p.to_array());
}

pub(super) struct Frame {
    pub opening: Option<Vec3>,
    pub tag: u32,
    pub mounted: bool,
    pub score: Score,
    pub dt: f32,
    pub reset: bool,
}

impl Guard {
    pub fn play(&mut self, view: Frame, phase: Option<f32>, out: &mut Palette) {
        let Frame {
            opening,
            tag,
            mounted,
            score,
            dt,
            reset,
        } = view;
        if reset {
            *self = Self::default();
        }
        if !score.steel {
            return;
        }
        let Some(t) = phase else {
            *self = Self::default();
            return;
        };
        let mut bend = line(t, score.pace, mounted);
        let mut draw = 0.;
        let mut lane = 0.;
        let tip = score.point(t);
        let opening = opening.filter(|_| (0.18..0.90).contains(&t));
        if let Some(guard) = opening {
            let edge = guard.x - tip.x;
            let centre = 1. - smooth(guard.y * 0.70, guard.y + 0.09, edge.abs());
            let excess = (tip.z - guard.z + 0.028).max(0.);
            let weight = (smooth(0.20, 0.48, t) - smooth(0.66, 0.88, t)) * centre;
            draw = excess.min(if mounted { 0.043 } else { 0.086 }) * weight;
            // Right against right produces *opposite* world-space lanes.
            // Don't cross back through the face if the tip is already left.
            let side = if tip.x > 0.06 { 1. } else { -1. };
            lane =
                side * weight * smooth(0., 0.135, excess) * (guard.y + 0.029 - edge.abs()).max(0.)
                    / tip.z.max(0.4);
        }
        let alpha = if reset { 1. } else { 1. - (-dt * 38.).exp() };
        self.lane = self.lane.lerp(lane, alpha);
        self.draw = self.draw.lerp(draw, alpha);
        bend.y += self.lane;
        bend.x -= self.draw * 0.82;
        let q = Quat::from_euler(EulerRot::YXZ, bend.y, bend.x, bend.z);
        let pivot = Vec3::Y * if mounted { 0.866 } else { 0.47 };
        // The rider rolls back from the saddle, never slides off it.
        let pull = if mounted {
            Vec3::ZERO
        } else {
            Vec3::new(0., -self.draw * 0.16, -self.draw)
        };
        let shift = pivot - q * pivot + pull;
        for i in [2, 3, 7, 8, 9, 13, 14, 15] {
            transform(&mut out[i], q, shift);
        }
        if bevy::log::tracing::enabled!(target:"empire_client::render::action",bevy::log::Level::TRACE)
        {
            let actual = q * tip + shift;
            let witness = opening.unwrap_or(Vec3::ZERO);
            trace!(target:"empire_client::render::action","take {} {} {} {} {} {} {} {} {} {}",
                score.id,t,tip.x,tip.z,actual.x,actual.z,witness.x,witness.y,witness.z,tag);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mixed_line_respects_direction_team_and_terrace() {
        let mut floor = Floor::default();
        for (x, y, z, tag) in [
            (0., 0., 0.42, 0),
            (0., 0., -0.4, 8),
            (0., 0.4, 0.39, 8),
            (0.32, 0., 0.46, 8),
        ] {
            floor.add(Vec3::new(x, y, z), tag, None);
        }
        assert!(floor.opening(&Transform::IDENTITY, 0, None).is_none());
        floor.add(Vec3::new(0.03, 0., 0.66), 8, None);
        assert_eq!(
            floor.opening(&Transform::IDENTITY, 0, None),
            Some(Vec3::new(0.03, 0.135, 0.66))
        );
    }
    #[test]
    fn guard_is_cyclic_but_gather_and_recovery_are_not_copies() {
        for pace in [Vec2::ONE, Vec2::NEG_ONE] {
            assert_eq!(line(0., pace, false), line(1., pace, false));
            assert!(line(0.31, pace, false).distance(line(0.81, pace, false)) > 0.05);
        }
    }
}
