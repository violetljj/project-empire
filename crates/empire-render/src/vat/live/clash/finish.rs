//! All sword, shield and saddle corrections have settled. Neighbours are
//! now read-only; each task owns disjoint palette rows and spring histories.
use super::*;
use bevy::tasks::{ComputeTaskPool, TaskPool};

#[derive(Default)]
pub(super) struct Batch {
    pub(super) tails: Vec<drape::Drape>,
    scratch: Vec<Scratch>,
}

#[derive(Default)]
struct Scratch {
    balls: Vec<(Vec3, f32)>,
    weapons: Vec<(Vec3, Vec3)>,
}

impl Ring {
    pub(super) fn dress(&mut self, rows: &mut [[Palette; 2]]) {
        let riders = self.actors.iter().filter(|a| a.f.mounted).count();
        if riders == 0 {
            return;
        }
        let pool = ComputeTaskPool::try_get()
            .filter(|p| riders >= 32 && p.thread_num() > 1 && !super::super::serial_riders());
        let mut batch = std::mem::take(&mut self.cloth);
        self.run_cloth(rows, &mut batch, pool.map(|p| &**p));
        self.cloth = batch;
    }

    fn run_cloth(&self, rows: &mut [[Palette; 2]], batch: &mut Batch, pool: Option<&TaskPool>) {
        debug_assert_eq!(rows.len(), batch.tails.len());
        let chunk = pool.map_or(rows.len(), |p| {
            rows.len().div_ceil(3 * p.thread_num()).max(8)
        });
        let bins = rows.len().div_ceil(chunk);
        if bins > batch.scratch.len() {
            batch.scratch.resize_with(bins, Scratch::default);
        }
        let Some(pool) = pool else {
            self.section(0, rows, &mut batch.tails, &mut batch.scratch[0]);
            return;
        };
        pool.scope(|scope| {
            for (n, ((rs, ds), scratch)) in rows
                .chunks_mut(chunk)
                .zip(batch.tails.chunks_mut(chunk))
                .zip(&mut batch.scratch)
                .enumerate()
            {
                scope.spawn(async move {
                    self.section(n * chunk, rs, ds, scratch);
                });
            }
        });
    }

    fn section(
        &self,
        start: usize,
        rows: &mut [[Palette; 2]],
        tails: &mut [drape::Drape],
        scratch: &mut Scratch,
    ) {
        let Scratch { balls, weapons } = scratch;
        for (k, (row, drape)) in rows.iter_mut().zip(tails).enumerate() {
            let i = start + k;
            let f = self.actors[i].f;
            if !f.mounted {
                continue;
            }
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
            drape.play(
                drape::Frame {
                    score: f.score,
                    phase: f.phase,
                    tail: f.tail,
                    dt: self.dt,
                    reset: f.reset,
                    enabled,
                    balls,
                    weapons,
                },
                &mut row[0],
            );
        }
    }
}

#[test]
fn parallel_and_serial_preserve_every_row_across_turn_reset_and_death() {
    let pool = bevy::tasks::TaskPoolBuilder::new().num_threads(3).build();
    let mut ring = Ring::default();
    ring.begin(1. / 60.);
    ring.enabled = true;
    let mut pose = [[0., 0., 0., 1., 0., 0., 0., 1.]; 18];
    for id in 0..67 {
        let mut score = Score::default();
        score.id = id;
        score.marks = crate::vat::score::guide("v2_templar_paladin_west_europe");
        let frame = Frame {
            root: Transform::from_xyz((id % 9) as f32 * 0.44, 0., (id / 9) as f32 * 0.69),
            tail: Some(default()),
            side: id % 2,
            score,
            mounted: id % 7 != 0,
            pacing: true,
            phase: Some(0.4),
            alive: true,
            reset: false,
        };
        ring.add(frame, &mut pose, &mut default());
    }
    let batch = || Batch {
        tails: (0..67).map(|_| default()).collect(),
        ..default()
    };
    let (mut serial, mut parallel) = (batch(), batch());
    for tick in 0..12 {
        for a in &mut ring.actors {
            a.f.tail.as_mut().unwrap().turn = if tick < 6 { 2.1 } else { -1.8 };
            a.f.reset = tick == 7 && a.f.score.id % 3 == 1;
            a.f.alive = tick < 9 || a.f.score.id % 5 != 1;
            let mut local = pose;
            a.move_arms(&mut local, ring.dt);
        }
        let mut a = vec![[pose; 2]; 67];
        let mut b = a.clone();
        ring.run_cloth(&mut a, &mut serial, None);
        ring.run_cloth(&mut b, &mut parallel, Some(&pool));
        assert_eq!(a, b);
        assert_ne!(a[1][0], pose);
        assert_eq!(a[0][0], pose);
    }
}
