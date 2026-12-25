//! Resolve visible weapon pairs once, in world space, after gait,
//! bridle and room. No simulation contact, damage or targeting changes.
mod beat;
mod blade;
mod cover;
#[cfg(test)]
mod tests;
use super::{Palette, buckler, drape, room};
use crate::vat::score::Score;
use bevy::prelude::*;
use blade::Blade;
use std::{collections::HashMap, sync::OnceLock};

#[derive(Clone, Copy)]
pub(super) struct Frame {
    pub root: Transform,
    pub tail: Option<drape::Drive>,
    pub score: Score,
    pub side: u32,
    pub phase: Option<f32>,
    pub pacing: bool,
    pub mounted: bool,
    pub alive: bool,
    pub reset: bool,
}

impl Frame {
    fn world(self, p: Vec3) -> Vec3 {
        self.root.translation + self.root.rotation * p
    }
    fn local(self, p: Vec3) -> Vec3 {
        self.root.rotation.inverse() * (p - self.root.translation)
    }
    fn cell(self) -> IVec2 {
        (self.root.translation.xz() / 3.).floor().as_ivec2()
    }
}

#[derive(Default)]
pub(super) struct Fencer {
    previous: Option<Blade>,
    motion: beat::Motion,
    shield: buckler::Guard,
    drape: drape::Drape,
    outside: f32,
    slide: Vec2,
}

struct Entry {
    f: Frame,
    next: Option<usize>,
    blade: Option<Blade>,
    face: Option<buckler::Face>,
    pivot: Vec3,
    saddle: Option<room::Saddle>,
    state: Fencer,
    turn: Option<Vec3>,
    block: Option<Vec3>,
    pressure: f32,
    guard: Option<usize>,
}

#[derive(Clone, Copy)]
struct Pair {
    a: usize,
    b: usize,
    shield: bool,
    point: Vec3,
    normal: Vec3,
    distance: f32,
    priority: f32,
}

impl Entry {
    fn shield_pair(&self, b: &Self, i: usize, j: usize) -> Option<Pair> {
        let (a, z) = self.blade?.local(b.f);
        let face = b.face?;
        let p = face.barrier(a, z)?;
        let depth = face.depth(a, z);
        Some(Pair {
            a: i,
            b: j,
            shield: true,
            point: p,
            normal: face.normal,
            distance: depth,
            priority: 0.049 + depth,
        })
    }

    fn bind(&self, b: &Self, i: usize, j: usize) -> Option<Pair> {
        let (a, z) = (self.blade?, b.blade?);
        let hit = blade::cross(a, z, self.state.previous.zip(b.state.previous))?;
        Some(Pair {
            a: i,
            b: j,
            shield: false,
            point: hit.point,
            normal: hit.normal,
            distance: a.gap(z),
            priority: 0.046 - hit.gap,
        })
    }

    fn move_arms(&mut self, out: &mut Palette, dt: f32) {
        let old = self.face.map(|_| *out);
        self.state.previous = self.blade;
        self.state
            .motion
            .respond(self.f, self.face.is_some(), out, self.turn, dt);
        self.state.shield.play(
            self.f.score.id,
            self.face,
            self.block,
            dt,
            self.f.reset,
            out,
        );
        if let (Some(face), Some(before)) = (self.face, old) {
            self.face = Some(face.after(&before, out));
        }
        if self.blade.is_some() {
            self.blade = Blade::new(self.f, out);
        }
        if self.f.mounted {
            self.saddle =
                Some(room::Saddle::local(self.f.pacing, Some(out)).map(|p| self.f.world(p)));
        }
    }
}

#[derive(Default)]
pub(super) struct Ring {
    cells: HashMap<IVec2, usize>,
    actors: Vec<Entry>,
    pairs: Vec<Pair>,
    balls: Vec<(Vec3, f32)>,
    weapons: Vec<(Vec3, Vec3)>,
    enabled: bool,
    dt: f32,
}

impl Ring {
    pub fn begin(&mut self, dt: f32) {
        static PLAIN: OnceLock<bool> = OnceLock::new();
        self.enabled = dt > 0.
            && !*PLAIN
                .get_or_init(|| std::env::var("EMPIRE_LAB_PLAIN_STEEL").as_deref() == Ok("1"));
        self.dt = dt;
        self.cells.clear();
        self.actors.clear();
        self.pairs.clear();
    }

    pub fn active(&self) -> bool {
        self.enabled
    }

    pub fn add(&mut self, f: Frame, pose: &mut Palette, state: &mut Fencer) {
        if !self.enabled {
            if f.reset {
                *state = default();
            }
            // Keep paused palettes frozen. For baseline runs restore
            // the two original bindings but skip the entire pair pass.
            if f.mounted && (self.dt > 0. || f.reset) {
                state.drape.play(
                    drape::Frame {
                        score: f.score,
                        tail: f.tail,
                        ..default()
                    },
                    pose,
                );
            }
            return;
        }
        let mut entry = Entry {
            f,
            next: None,
            blade: None,
            face: None,
            saddle: None,
            pivot: Vec3::Y * 0.585,
            state: if f.reset || !f.alive {
                default()
            } else {
                std::mem::take(state)
            },
            turn: None,
            block: None,
            pressure: 0.,
            guard: None,
        };
        if f.alive {
            entry.next = self.cells.insert(f.cell(), self.actors.len());
            entry.blade = Blade::new(f, pose);
            if f.mounted {
                if let Some(arm) = f.phase.and_then(|t| f.score.arm(t)) {
                    entry.pivot = room::posed(&pose[15], arm[0]);
                }
            } else {
                entry.face = buckler::face(f.score, f.phase, pose);
            }
        }
        self.actors.push(entry);
    }

    fn neighbours(&self, i: usize, mut visit: impl FnMut(usize, &Entry)) {
        let f = self.actors[i].f;
        let cell = f.cell();
        for x in -1..=1 {
            for y in -1..=1 {
                let mut next = self.cells.get(&(cell + IVec2::new(x, y))).copied();
                while let Some(j) = next {
                    let other = &self.actors[j];
                    if i != j
                        && other
                            .f
                            .root
                            .translation
                            .distance_squared(f.root.translation)
                            < 9.
                    {
                        visit(j, other);
                    }
                    next = other.next;
                }
            }
        }
    }

    fn gather(&mut self) {
        let mut pairs = std::mem::take(&mut self.pairs);
        for (i, a) in self.actors.iter().enumerate() {
            if a.blade.is_none() {
                continue;
            }
            self.neighbours(i, |j, b| {
                if a.f.side == b.f.side {
                    return;
                }
                if let Some(hit) = a.shield_pair(b, i, j) {
                    pairs.push(hit);
                }
                if a.f.score.id < b.f.score.id
                    && let Some(hit) = a.bind(b, i, j)
                {
                    pairs.push(hit);
                }
            });
        }
        // A real shield takes precedence over a grazing bind. A shield
        // and the opposite sword may respond independently in one frame.
        pairs.sort_unstable_by(|a, b| {
            b.priority
                .total_cmp(&a.priority)
                .then_with(|| {
                    self.actors[a.a]
                        .f
                        .score
                        .id
                        .cmp(&self.actors[b.a].f.score.id)
                })
                .then_with(|| {
                    self.actors[a.b]
                        .f
                        .score
                        .id
                        .cmp(&self.actors[b.b].f.score.id)
                })
        });
        pairs.retain(|p| {
            let a = &self.actors[p.a];
            let b = &self.actors[p.b];
            if a.turn.is_some() {
                return false;
            }
            if p.shield {
                let (Some(face), Some(edge)) = (b.face, a.blade) else {
                    return false;
                };
                let goal = a.glance(b, face, p.point, edge);
                self.actors[p.a].turn = Some(goal);
                self.actors[p.a].guard = Some(p.b);
                self.actors[p.b].block.get_or_insert(p.point);
            } else {
                if b.turn.is_some() {
                    return false;
                }
                let left = a.deflect(p.point, p.normal);
                let right = b.deflect(p.point, -p.normal);
                self.actors[p.a].turn = Some(left);
                self.actors[p.b].turn = Some(right);
            }
            true
        });
        self.pairs = pairs;
    }

    pub fn solve(&mut self, rows: &mut [[Palette; 2]]) {
        self.gather();
        for (entry, row) in self.actors.iter_mut().zip(rows.iter_mut()) {
            if entry.f.alive {
                entry.move_arms(&mut row[0], self.dt);
            }
        }
        self.cover(rows);
        if bevy::log::tracing::enabled!(target:"empire_client::render::bind",bevy::log::Level::TRACE)
        {
            for p in &self.pairs {
                let a = &self.actors[p.a];
                let b = &self.actors[p.b];
                let Some(blade) = a.blade else {
                    continue;
                };
                let (label, after, point) = if p.shield {
                    let Some(face) = b.face else {
                        continue;
                    };
                    let (u, v) = blade.local(b.f);
                    ("guard", face.depth(u, v), b.f.world(p.point))
                } else {
                    let Some(other) = b.blade else {
                        continue;
                    };
                    ("bind", blade.gap(other), p.point)
                };
                trace!(target:"empire_client::render::bind","{} {} {} {:.2} {:.2} {:.3} {:.3} {:.3}",
                    label,a.f.score.id,b.f.score.id,1000.*p.distance,1000.*after,point.x,point.y,point.z);
            }
        }
    }

    pub fn finish(&mut self, i: usize, state: &mut Fencer, row: &mut [Palette; 2]) {
        let f = self.actors[i].f;
        *state = std::mem::take(&mut self.actors[i].state);
        if f.mounted {
            let mut balls = std::mem::take(&mut self.balls);
            let mut weapons = std::mem::take(&mut self.weapons);
            balls.clear();
            weapons.clear();
            let enabled = f.alive;
            if enabled && drape::active(f.score) {
                self.neighbours(i, |_, b| {
                    if let Some(s) = b.saddle {
                        let chest = f.local(s.chest);
                        balls.extend([
                            (f.local(s.poll), 0.123),
                            (f.local(s.muzzle), 0.104),
                            (chest, 0.18),
                            (chest + Vec3::Y * 0.174, 0.115),
                            (chest - Vec3::Y * 0.216, 0.186),
                        ]);
                    } else {
                        let at = f.local(b.f.root.translation);
                        balls
                            .extend([(at + Vec3::Y * 0.675, 0.152), (at + Vec3::Y * 0.855, 0.098)]);
                        if let Some(face) = b.face {
                            balls.push((f.local(b.f.world(face.centre)), face.radius));
                        }
                    }
                    if let Some(edge) = b.blade {
                        weapons.push(edge.local(f));
                    }
                });
            }
            state.drape.play(
                drape::Frame {
                    score: f.score,
                    phase: f.phase,
                    tail: f.tail,
                    dt: self.dt,
                    reset: f.reset,
                    enabled,
                    balls: &balls,
                    weapons: &weapons,
                },
                &mut row[0],
            );
            self.balls = balls;
            self.weapons = weapons;
        }
        if f.reset {
            row[1] = row[0];
        }
    }
}
