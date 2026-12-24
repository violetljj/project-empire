//! The tiny tree line gives a sense of scale to a horn. Roots land on
//! the carved ledge itself, never on the simulation's buried rock plane.
use super::{BattlefieldSurface, Kind, Quarry, Ridge, Rng, Spine, cut::Corner};
use bevy::prelude::*;
use std::f32::consts::TAU;

#[derive(Default)]
pub(super) struct Thicket(pub(super) Quarry);

pub(super) fn ledge(out: &Quarry, p: Vec2) -> Option<f32> {
    let mut y = None;
    for &[a, b, c] in out.xyz.as_chunks::<3>().0 {
        let a = Vec3::from_array(a);
        let u = Vec3::from_array(b) - a;
        let v = Vec3::from_array(c) - a;
        let d = p - a.xz();
        let w = u.xz().perp_dot(v.xz());
        if w >= -0.0001 {
            continue;
        }
        let s = d.perp_dot(v.xz()) / w;
        let t = u.xz().perp_dot(d) / w;
        if s >= 0. && t >= 0. && s + t <= 1. {
            let top = a.y + s * u.y + t * v.y;
            y = Some(y.map_or(top, |h: f32| h.max(top)));
        }
    }
    y
}

impl Thicket {
    pub(super) fn colonise(&mut self, r: &Ridge, spine: &Spine, rock: &Quarry, rng: &mut Rng) {
        let pine = r.kind == Kind::Slate;
        let base = r.level as f32 * super::ELEVATION_STEP;
        let phase = rng.range(-1., 1.);
        // Congregate in two distinct coves rather than following the grid.
        for &point in &spine.points {
            let s = point.dot(spine.axis) - spine.start;
            let run = s / spine.span;
            let centre = spine.sample(s);
            let edge = point - centre;
            let aspect = edge.dot(Vec2::ONE);
            let cluster = 0.54 * (run * 16. + phase).cos() + 0.46 * (run * 6.7 - phase * 2.8).sin();
            if !pine && (cluster < 0.24 || rng.float() < 0.47) {
                continue;
            }
            if aspect < -0.3 && cluster < 0.33 {
                continue;
            }
            if rng.float()
                > (if pine {
                    0.87 + 0.57 * cluster
                } else {
                    0.61 + 0.84 * cluster
                })
            {
                continue;
            }
            let mut group = point;
            if let Some(dir) = edge.try_normalize() {
                group += r.limit(point, dir * 0.62) * 0.93;
            }
            let mut size = if pine {
                rng.range(1.08, 2.04)
            } else {
                rng.range(0.40, 0.71)
            };
            let steps = if pine { 11 } else { 2 };
            for _ in 0..steps {
                let p = group + Vec2::new(rng.range(-0.46, 0.46), rng.range(-0.46, 0.46));
                if !r.tile(p) {
                    continue;
                }
                let Some(y) = ledge(rock, p) else {
                    continue;
                };
                if y > base + if pine { 2.57 } else { 1.04 } {
                    continue;
                }
                let root = Vec3::new(p.x, y - 0.08, p.y);
                if pine {
                    let gold = (run * 23. + phase).sin() + 0.61 * (point.x * 0.63).sin();
                    let larch = gold > 0.74 && rng.float() < 0.61;
                    super::krummholz::fir(&mut self.0, rng, root, size, larch);
                } else {
                    self.shrub(rng, root, size);
                }
                size *= 0.86;
            }
        }
    }

    fn shrub(&mut self, rng: &mut Rng, root: Vec3, height: f32) {
        let axis = Vec3::new(rng.range(0.03, 0.11), 1., rng.range(-0.1, 0.08)) * height;
        let colour = Vec3::new(0.119, 0.137, 0.052);
        let top = |at: Vec3, tint: Vec3| Corner { at, tint };
        let tiers = 3;
        let wood = Vec3::new(0.098, 0.059, 0.039);
        for i in 0..5 {
            let angle = |i: i32| {
                Vec3::new((i as f32 * TAU / 5.).sin(), 0., (i as f32 * TAU / 5.).cos())
                    * height
                    * 0.029
            };
            self.0.face(
                top(root + angle(i), wood),
                top(root + angle(i + 1), wood),
                top(root + axis * 0.88, wood),
                1.,
            );
        }
        for k in 0..tiers {
            let t = k as f32 / tiers as f32;
            let mid = root + axis * (0.21 + 0.67 * t);
            let span = height * (1. - 0.75 * t) * 0.59;
            let tip = mid + axis * 0.19;
            let lit = colour * (0.31 + 0.78 * t);
            let mut rim = [top(mid, lit); 14];
            let yaw = rng.range(0., TAU);
            for (i, pt) in rim.iter_mut().enumerate() {
                let a = yaw + i as f32 * TAU / 14.;
                let radius = span * rng.range(0.60, 1.23) * if i % 2 == 0 { 1. } else { 0.52 };
                let h = rng.range(-0.03, 0.19);
                *pt = top(
                    mid + Vec3::new(a.cos() * radius, h * height, a.sin() * radius),
                    lit * rng.range(0.39, 1.12),
                );
            }
            for i in 0..14 {
                let j = (i + 1) % 14;
                self.0.face(top(tip, lit * 1.19), rim[j], rim[i], 1.);
                self.0
                    .face(top(mid - axis * 0.062, lit * 0.32), rim[i], rim[j], 0.53);
            }
        }
    }

    pub(super) fn place(self, commands: &mut Commands) {
        if let Some(mesh) = self.0.finish() {
            commands.queue(move |world: &mut World| {
                let h = world.resource_mut::<Assets<Mesh>>().add(mesh);
                let m = world
                    .resource_mut::<Assets<StandardMaterial>>()
                    .add(StandardMaterial {
                        perceptual_roughness: 0.93,
                        reflectance: 0.18,
                        ..default()
                    });
                world.spawn((BattlefieldSurface, Mesh3d(h), MeshMaterial3d(m)));
            });
        }
    }
}

#[test]
fn the_highest_shelf_supports_the_root() {
    let mut quarry = Quarry::default();
    for h in [3.25, 1.75] {
        let point = |p: Vec3| Corner {
            at: p + Vec3::Y * h,
            tint: Vec3::ONE,
        };
        quarry.face(point(Vec3::ZERO), point(Vec3::Z), point(Vec3::X), 1.);
    }
    assert_eq!(ledge(&quarry, Vec2::splat(0.16)), Some(3.25));
    assert_eq!(ledge(&quarry, Vec2::ONE), None);
}
