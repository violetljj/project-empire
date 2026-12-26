//! Shield against shield: let the outside rims pass, not the elbows.
//! Then solve the attacking hand against the *raised* shield, not the
//! idle plane. Otherwise a parry can drive a sword through the boss.
use super::*;
use crate::vat::live::{exchange::transform, smooth};

pub(super) fn crowd(a: &Entry, b: &Entry) -> f32 {
    let (Some(left), Some(right)) = (a.face, b.face) else {
        return 0.;
    };
    let n = a.f.root.rotation * left.normal;
    let m = b.f.root.rotation * right.normal;
    let line = b.f.root.translation - a.f.root.translation;
    if n.dot(m) > -0.38 || line.dot(n) < 0.18 || line.dot(m) > -0.18 {
        return 0.;
    }
    let delta = b.f.world(right.centre) - a.f.world(left.centre);
    let span = left.radius + right.radius;
    let side = n.cross(Vec3::Y).normalize_or_zero();
    let near = smooth(0.122, -0.022, n.dot(delta));
    let width = smooth(span + 0.043, span - 0.088, delta.dot(side).abs());
    let height = smooth(0.415, 0.23, delta.y.abs());
    near * width * height
}

fn open(a: &mut Entry, out: &mut Palette, dt: f32) {
    let Some(face) = a.face else {
        return;
    };
    let previous = a.state.outside;
    let rate = if a.pressure > previous { 39. } else { 12. };
    let layer = previous + (a.pressure - previous) * (1. - (-dt * rate).exp());
    a.state.outside = layer;
    if layer < 0.001 {
        return;
    }
    let old = *out;
    let shoulder = room::posed(&out[2], vec3(0.121, 0.697, 0.));
    let q = Quat::from_rotation_y(0.272 * layer);
    let shift = shoulder - q * shoulder - Vec3::Z * 0.054 * layer;
    for row in &mut out[7..=9] {
        transform(row, q, shift);
    }
    a.face = Some(face.after(&old, out));
}

fn turn(v: Vec2) -> Quat {
    Quat::from_rotation_y(v.x) * Quat::from_rotation_x(-v.y)
}

impl Entry {
    fn shoulder(&self, out: &Palette) -> Vec3 {
        if self.f.mounted {
            self.f
                .phase
                .and_then(|p| self.f.score.arm(p))
                .map_or(self.pivot, |arm| room::posed(&out[15], arm[0]))
        } else {
            room::posed(&out[2], vec3(-0.127, 0.698, 0.018))
        }
    }

    fn clearance(&self, b: &Entry, out: &Palette) -> Vec2 {
        let (Some(edge), Some(face)) = (self.blade, b.face) else {
            return Vec2::ZERO;
        };
        let (a, z) = edge.local(self.f);
        let arm = self.shoulder(out);
        let old = self.state.slide;
        let price = |v: Vec2| {
            let q = turn(v);
            let at = |p: Vec3| b.f.local(self.f.world(arm + q * (p - arm)));
            face.obstruction(at(a), at(z))
                + 0.146 * v.length_squared()
                + 0.205 * old.distance_squared(v)
        };
        let mut goal = old * 0.84;
        let mut least = price(goal);
        if least < 0.0001 {
            return goal;
        }
        // Glide toward a free edge, preferring a continuation of the
        // previous beat even as the nearest corner changes.
        for unit in [
            Vec2::X,
            -Vec2::X,
            Vec2::Y,
            -Vec2::Y,
            vec2(-0.8, 0.6),
            vec2(0.8, 0.6),
            vec2(-0.8, -0.6),
            vec2(0.8, -0.6),
        ] {
            for length in [0.08, 0.16, 0.26, 0.34] {
                let v = unit * length;
                let cost = price(v);
                if cost < least {
                    least = cost;
                    goal = v;
                }
            }
        }
        goal
    }

    fn slide(&mut self, out: &mut Palette, goal: Vec2, dt: f32) {
        let previous = self.state.slide;
        let rate = if goal == Vec2::ZERO { 15. } else { 52. };
        let angle =
            previous + ((goal - previous) * (1. - (-dt * rate).exp())).clamp_length_max(dt * 8.8);
        self.state.slide = angle;
        if angle.length_squared() < 1e-7 {
            return;
        }
        let q = turn(angle);
        let arm = self.shoulder(out);
        let shift = arm - q * arm;
        transform(&mut out[15], q, shift);
        if !self.f.mounted {
            for i in [13, 14] {
                transform(&mut out[i], q, shift);
            }
            if self.face.is_none() {
                for i in [7, 8, 9] {
                    transform(&mut out[i], q, shift);
                }
            }
        }
        self.blade = Blade::new(self.f, out);
    }
}

impl Ring {
    // A friendly shield or the fighter's own rim may be in the path
    // after the turn. Clear it without inventing another parry or hit.
    fn obstacle(&self, i: usize) -> Option<usize> {
        let a = &self.actors[i];
        let edge = a.blade?;
        let mut worst = 0.004;
        let mut selected = None;
        let mut consider = |j: usize, b: &Entry| {
            if let Some(face) = b.face {
                let (u, v) = edge.local(b.f);
                let depth = face.depth(u, v);
                if depth > worst {
                    worst = depth;
                    selected = Some(j);
                }
            }
        };
        consider(i, a);
        self.neighbours(i, consider);
        selected
    }

    pub(super) fn cover(&mut self, rows: &mut [[Palette; 2]]) {
        // A shield can leave the frame while a previous avoidance is
        // still easing out. Keep that release, but skip empty searches.
        if !super::super::serial_riders()
            && self.actors.iter().all(|a| {
                a.face.is_none() && a.guard.is_none() && a.state.slide.length_squared() < 1e-7
            })
        {
            return;
        }
        for i in 0..self.actors.len() {
            let a = &self.actors[i];
            if a.face.is_none() {
                continue;
            }
            let mut pressure = 0_f32;
            self.neighbours(i, |_, b| pressure = pressure.max(crowd(a, b)));
            self.actors[i].pressure = pressure;
        }
        for (a, row) in self.actors.iter_mut().zip(rows.iter_mut()) {
            if a.face.is_some() {
                open(a, &mut row[0], self.dt);
            }
        }
        if bevy::log::tracing::enabled!(target:"empire_client::render::bind",bevy::log::Level::TRACE)
        {
            for (i, a) in self.actors.iter().enumerate() {
                if a.pressure <= 0. {
                    continue;
                }
                let mut after = 0_f32;
                self.neighbours(i, |_, b| after = after.max(crowd(a, b)));
                trace!(target:"empire_client::render::bind","rim {} 0 {:.4} {:.4} 0 0 0",a.f.score.id,a.pressure,after);
            }
        }
        for (i, row) in rows.iter_mut().enumerate() {
            let a = &self.actors[i];
            let guard = a.guard.or_else(|| self.obstacle(i));
            if guard.is_none() && a.state.slide.length_squared() < 1e-7 {
                continue;
            }
            let goal = guard.map_or(Vec2::ZERO, |j| a.clearance(&self.actors[j], &row[0]));
            self.actors[i].slide(&mut row[0], goal, self.dt);
        }
    }
}
