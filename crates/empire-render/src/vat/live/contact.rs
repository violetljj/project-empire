//! Late foot placement. The melee solver moves the rendered leaves, not
//! the selection roots. Keep those last few centimetres in world space.
//! A boot can yield while the other supports a thrust; a mount changes
//! diagonals without advancing the attack, the saddle or the rein hand.
mod balance;
mod close;
use super::{Palette, PoseClock, smooth};
use crate::vat::VatUnitKind;
use bevy::prelude::*;

#[derive(Clone, Copy, Default)]
pub(super) struct Gait {
    stride: [f32; 8],
    walk: u32,
    attack: u32,
    pub(super) strike: Option<f32>,
    mounted: bool,
    canter_lag: f32,
    ik: bool,
}

impl Gait {
    pub(super) fn pacing(self) -> bool {
        self.canter_lag < 0.15
    }

    pub(super) fn new(kind: &VatUnitKind) -> Self {
        let bake = &kind.bake;
        let walk = bake.find("walk").unwrap_or(u32::MAX);
        let mut stride = [0.; 8];
        if let Some(speed) = kind.saddle_speed {
            for clip in [Some(walk), bake.find("run"), bake.find("charge")]
                .into_iter()
                .flatten()
            {
                if let Some(entry) = stride.get_mut(clip as usize) {
                    let rate = if Some(clip) == bake.find("charge") {
                        speed.charge
                    } else {
                        speed.stride
                    };
                    *entry = rate * bake.clip_timing(clip).0;
                }
            }
        } else if let Some(entry) = stride.get_mut(walk as usize) {
            *entry = kind.style.travel;
        }
        Self {
            stride,
            walk,
            attack: bake.find("attack").unwrap_or(u32::MAX),
            strike: None,
            mounted: kind.saddle_speed.is_some(),
            canter_lag: bake.params.canter_lag,
            ik: kind.fit.is_some_and(|f| !f.fitted()),
        }
    }

    // Sole centres in bind space. Positive X is the left leg. Indices
    // 0,1 are the fore pair, 2,3 the hind pair, as in skin.rs.
    fn pivot(self, i: usize) -> Vec2 {
        let side = if i.is_multiple_of(2) { 1. } else { -1. };
        if self.mounted {
            Vec2::new(0.097 * side, [0.35, 0.25, -0.30, -0.37][i])
        } else {
            Vec2::new(0.064 * side, 0.03)
        }
    }

    fn contact(self, i: usize, clip: u32, phase: f32) -> f32 {
        // Midpoints of the baked 12-key walk and 16-key canter.
        let pacing = self.pacing();
        let (centre, window) = if !self.mounted {
            (0.16 + 0.5 * i as f32, 0.16)
        } else if clip == self.walk {
            let centre = if pacing {
                [0.84, 0.34, 0.75, 0.25]
            } else {
                [0., 0.5, 0.75, 0.25]
            };
            (centre[i], 0.27)
        } else {
            let centre = if pacing {
                [0.71, 0.21, 0.64, 0.14]
            } else {
                [0.56, 0.375, 0.31, 0.125]
            };
            (centre[i] + self.canter_lag, 0.19)
        };
        let age = ((phase - centre + 1.5).fract() - 0.5).abs();
        1. - smooth(window - 0.025, window + 0.065, age)
    }
}

#[derive(Default)]
pub(super) struct Stance {
    balance: balance::Balance,
    // World XZ displacements, not deltas in the old facing.
    offsets: [Vec2; 4],
    lift: [f32; 4],
    last: Vec2,
    right: Vec2,
    phase: Option<f32>,
    step: Option<Step>,
    next: usize,
    school: close::School,
    last_hooves: Option<(u32, [Vec3; 4])>,
}

struct Step {
    age: f32,
    duration: f32,
    pair: usize,
    from: [Vec2; 4],
    reach: [Vec2; 4],
}

fn axes(right: Vec2, p: Vec2) -> Vec2 {
    right * p.x + right.perp() * p.y
}

impl Stance {
    pub(super) fn update(
        &mut self,
        root: &Transform,
        gait: Gait,
        clock: &PoseClock,
        dt: f32,
        reset: bool,
        rows: &mut Palette,
    ) {
        if dt <= 0. && !reset {
            return;
        }
        let tag = clock.tag.value;
        let clip = tag & 7;
        let phase = (tag >= 0xc000_0000).then_some(((tag >> 14) & 1023) as f32 / 1024.);
        let right = (root.rotation * Vec3::X).xz();
        let at = root.translation.xz() + axes(right, clock.response.offset);
        let count = if gait.mounted { 4 } else { 2 };
        let hooves = if gait.mounted {
            let mut key = phase.or(gait.strike).unwrap_or(0.);
            if phase.is_some() && clip != gait.walk {
                key = (1. + key - gait.canter_lag).fract();
            }
            super::hooves::read(clock, clip, key)
        } else {
            None
        };
        let pivot = |i: usize| hooves.map_or_else(|| gait.pivot(i), |p| p[i].xz());
        let pivots = std::array::from_fn(pivot);
        if reset {
            *self = Self::default();
        } else if dt > 0. {
            self.balance.follow(
                clock.strain,
                gait.mounted,
                phase.and(hooves),
                clock.score.pace,
                dt,
                rows,
            );
            let delta = at - self.last;
            let turn = right - self.right;
            if phase.is_none()
                && let Some(feet) = hooves
                && let Some(home) = super::hooves::read(clock, 0, 0.)
            {
                self.collect(
                    close::Contact {
                        id: clock.score.id,
                        phase: gait.strike,
                        melee: clock.score.steel,
                        right,
                        delta,
                        dt,
                        home,
                        feet,
                    },
                    rows,
                );
                self.last_hooves = Some((clip, feet));
                self.phase = None;
                self.last = at;
                self.right = right;
                return;
            }
            if self.school.active {
                self.school = close::School::default();
                self.offsets = self.offsets.map(|d| d.clamp_length_max(0.064));
            }
            if let Some(t) = phase {
                self.step = None;
                self.lift = [0.; 4];
                // A steady forward gait already carries its own rearward
                // sole travel. Cancel only the residual, not the stride.
                let advance = self.phase.map_or(0., |p| (t - p).rem_euclid(1.));
                let brace = if gait.mounted {
                    1.
                } else {
                    1. - 0.40 * clock.response.brace
                };
                let forward = right.perp() * (advance * gait.stride[clip as usize] * brace);
                for (i, offset) in self.offsets[..count].iter_mut().enumerate() {
                    let mut residual = delta - forward + axes(turn, pivots[i]);
                    let mut weight = gait.contact(i, clip, t);
                    let mut lead = Vec2::ZERO;
                    if let (Some(feet), Some((prev, last))) = (hooves, self.last_hooves)
                        && prev == clip
                    {
                        // Exact lateral AND forward travel of this hoof,
                        // including the larger outside arc in a bend.
                        let foot = feet[i];
                        if foot.y < last[i].y && foot.y > 0.012 {
                            // Reach out during the descending swing. At
                            // touchdown the planted leg has room to trail.
                            lead = (residual * (0.046 / dt)).clamp_length_max(0.080);
                        }
                        residual = delta + axes(right, foot.xz()) - axes(self.right, last[i].xz());
                        weight = smooth(0.024, 0.012, foot.y.max(last[i].y));
                    }
                    let released = (-dt * 32. * (1. - weight)).exp();
                    *offset = if gait.ik {
                        // The live two-link solver already owns these feet.
                        *offset * (-dt * 30.).exp()
                    } else {
                        (lead.lerp(*offset, released) - residual * weight)
                            .clamp_length_max(if gait.mounted { 0.128 } else { 0.078 })
                    };
                }
            } else if clip == gait.attack
                && self.phase.is_none()
                && bevy::log::tracing::enabled!(target: "empire_client::render::foot", bevy::log::Level::TRACE)
            {
                // Same frame, same support. Measure only the part due to
                // translation and yaw, not motion inside the authored take.
                let (old, height) = (self.offsets, self.lift);
                self.adjust(gait, delta, turn, dt, pivots);
                for i in 0..count {
                    if height[i] == 0. && self.lift[i] == 0. {
                        let raw = delta + axes(turn, pivots[i]);
                        let kept = raw + (self.offsets[i] - old[i]);
                        trace!(target: "empire_client::render::foot",
                            "plant {} {} {}", gait.mounted, raw.length(), kept.length());
                    }
                }
            } else {
                self.adjust(gait, delta, turn, dt, pivots);
            }
        }
        self.last_hooves = hooves.map(|v| (clip, v));
        self.phase = phase;
        self.last = at;
        self.right = right;
        // Two extra 32-byte rows; xyz and a pad per sole. Apply detail
        // in the shader so a paused zoom needs no new contact sample.
        rows[16..].fill([0.; 8]);
        for (i, &d) in self.offsets[..count].iter().enumerate() {
            let row = &mut rows[16 + i / 2];
            let k = 4 * (i % 2);
            row[k] = d.dot(right);
            row[k + 1] = self.lift[i];
            row[k + 2] = d.dot(right.perp());
        }
    }

    fn adjust(&mut self, gait: Gait, delta: Vec2, turn: Vec2, dt: f32, pivots: [Vec2; 4]) {
        let count = if gait.mounted { 4 } else { 2 };
        let limit = if gait.mounted { 0.148 } else { 0.102 };
        let travel = pivots.map(|p| delta + axes(turn, p));
        let mut release = 0.;
        let mut pair = self.next;
        for (i, offset) in self.offsets[..count].iter_mut().enumerate() {
            *offset = (*offset - travel[i]).clamp_length_max(limit);
            let stretch = offset.length_squared();
            // LF/RH then RF/LH. Prefer the last supporting pair on ties.
            let candidate = usize::from(i == 1 || i == 2);
            if stretch > release || (stretch == release && candidate == self.next) {
                release = stretch;
                pair = candidate;
            }
        }
        let turn_rate = if gait.mounted { turn.length() / dt } else { 0. };
        let cross = smooth(0.45, 4.6, turn_rate);
        if self.step.is_none() && release > (limit * (0.47 - 0.30 * cross)).powi(2) {
            let speed = (delta.length() + 0.15 * turn.length()) / dt;
            let duration = (0.164 - 0.056 * speed - 0.052 * cross).clamp(0.076, 0.16);
            self.step = Some(Step {
                age: 0.,
                duration,
                pair,
                from: self.offsets,
                // The forehand and haunches cross in opposite directions.
                // Lead the next support instead of landing under the old hip.
                reach: travel.map(|v| {
                    (v * (0.50 * duration / dt)).clamp_length_max(limit * (0.44 + 0.32 * cross))
                }),
            });
            self.next = 1 - pair;
        }
        let Some(step) = self.step.as_mut() else {
            return;
        };
        step.age += dt;
        let u = (step.age / step.duration).min(1.);
        let transfer = smooth(0., 1., u);
        let arc = 4. * transfer * (1. - transfer);
        for i in [step.pair, 3 - step.pair].into_iter().take(count / 2) {
            self.lift[i] = arc * if gait.mounted { 0.058 } else { 0.042 };
            self.offsets[i] = step.from[i].lerp(step.reach[i], transfer);
        }
        if u == 1. {
            self.step = None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::MeshTag;

    fn displacement(rows: &Palette, foot: usize) -> Vec3 {
        let k = 4 * (foot % 2);
        let row = rows[16 + foot / 2];
        Vec3::from_slice(&row[k..k + 3])
    }

    #[test]
    fn clearance_and_turn_hold_the_support_then_transfer_in_pairs() {
        for mounted in [false, true] {
            for fps in [30, 60, 144] {
                let gait = Gait {
                    mounted,
                    ..default()
                };
                let mut state = Stance::default();
                let clock = PoseClock::new(MeshTag::new(3));
                let mut rows = Palette::default();
                let mut lifted = [false; 2];
                let mut before = [Vec2::ZERO; 4];
                let mut height = [0.; 4];
                let mut slip = 0.;
                let mut raw = 0.;
                let mut previous = Transform::IDENTITY;
                let dt = 1. / fps as f32;
                let count = if mounted { 4 } else { 2 };
                for frame in 0..=fps * 2 {
                    let t = frame as f32 * dt;
                    let at = Transform::from_xyz(0.22 * (4. * t).sin(), 0., 0.01 * t)
                        .with_rotation(Quat::from_rotation_y(0.23 * t));
                    state.update(&at, gait, &clock, dt, frame == 0, &mut rows);
                    let mut supporting = 0;
                    for i in 0..count {
                        let d = displacement(&rows, i);
                        let p = gait.pivot(i);
                        let now = at.transform_point(Vec3::new(p.x, 0., p.y) + d).xz();
                        assert!(d.xz().length() <= if mounted { 0.1481 } else { 0.1021 });
                        if d.y == 0. {
                            supporting += 1;
                            if frame > 0 && height[i] == 0. {
                                let bind = Vec3::new(p.x, 0., p.y);
                                raw += previous
                                    .transform_point(bind)
                                    .distance(at.transform_point(bind));
                                slip += now.distance(before[i]);
                                if t < 0.045 {
                                    assert!(now.distance(before[i]) < 1e-5);
                                }
                            }
                        } else if i < 2 {
                            lifted[i] = true;
                        }
                        before[i] = now;
                        height[i] = d.y;
                    }
                    previous = at;
                    assert!(supporting >= count / 2);
                    if mounted {
                        assert_eq!(height[0], height[3]);
                        assert_eq!(height[1], height[2]);
                    }
                }
                // Include the worst reversals, where we deliberately
                // release the sole instead of overextending the knee.
                assert!(
                    raw > 1. && slip < raw * 0.50,
                    "{mounted} {fps}: {slip}/{raw}"
                );
                assert_eq!(lifted, [true, true]);
                let saved = rows;
                let at = Transform::from_xyz(state.last.x, 0., state.last.y)
                    .with_rotation(Quat::from_rotation_y(0.23 * ((2 * fps) as f32 * dt)));
                state.update(&at, gait, &clock, 0., false, &mut rows);
                assert_eq!(rows, saved);
                state.update(&Transform::IDENTITY, gait, &clock, dt, true, &mut rows);
                assert_eq!(rows, Palette::default());
            }
        }
    }

    #[test]
    fn an_advancing_foot_can_absorb_a_sideways_crowd_push() {
        let mut state = Stance::default();
        let gait = Gait {
            stride: [1.; 8],
            ..default()
        };
        let mut rows = Palette::default();
        for i in 0..10 {
            let at = Transform::from_xyz(i as f32 * 0.004, 0., i as f32 / 64.);
            let clock = PoseClock::new(MeshTag::new(0xc0000000 | (i << 18)));
            state.update(&at, gait, &clock, 1. / 60., i == 0, &mut rows);
            if i > 2 {
                let planted = displacement(&rows, 0);
                assert!(planted.z.abs() < 1e-6);
                assert!((at.translation.x + planted.x).abs() < 0.003);
                assert_eq!(displacement(&rows, 1), Vec3::ZERO);
            }
        }
    }

    #[test]
    fn no_second_stride_on_a_forward_walk_even_at_phase_wrap() {
        let mut state = Stance::default();
        let gait = Gait {
            stride: [1.; 8],
            ..default()
        };
        let mut rows = Palette::default();
        for i in 0..96 {
            let at = Transform::from_xyz(0., 0., i as f32 / 32.);
            let clock = PoseClock::new(MeshTag::new(0xc0000000 | ((i % 32) << 19)));
            state.update(&at, gait, &clock, 1. / 60., i == 0, &mut rows);
            assert_eq!(rows, Palette::default());
        }
    }

    #[test]
    fn a_chest_grip_cannot_separate_on_a_cut_and_the_seat_stays_put() {
        for fit in [
            super::super::Fit::Warden,
            super::super::Fit::Knight,
            super::super::Fit::Bow,
            super::super::Fit::Spear,
            super::super::Fit::Levy,
        ] {
            let mut state = super::super::State::default();
            let at = Transform::from_rotation(Quat::from_rotation_y(0.13));
            let rows = state.solve(fit, &at, 3, Default::default(), 1., 0.02, false, 1.);
            for joint in [7, 8, 9, 13, 14, 15] {
                assert_eq!(rows[joint], rows[2]);
            }
            if fit == super::super::Fit::Knight {
                let chest = rows[2];
                let q = Quat::from_xyzw(chest[0], chest[1], chest[2], chest[3]);
                let seat = Vec3::Y * 0.866;
                assert!(seat.distance(q * seat + Vec3::from_slice(&chest[4..7])) < 1e-6);
            }
        }
    }
}
