//! A ridge is the unit of composition, not a stamp on every cliff edge.
//! Follow the centre of the actual blocking ribbon, even on the curved
//! basin rim. Flat ore seams and player-made scenarios keep the old ledges.
use super::{BattlefieldSurface, ELEVATION_STEP, Ground, Rng};
use crate::terrain::{TerrainKit, TerrainMaterial};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

mod cut;
use cut::{Bed, Quarry};

#[derive(Clone, Copy, PartialEq)]
enum Kind {
    Slate,
    Sandstone,
}

struct Ridge<'a> {
    map: &'a MapDocument,
    level: i32,
    kind: Kind,
}

impl Ridge<'_> {
    fn tile(&self, p: Vec2) -> bool {
        let IVec2 { x, y } = p.floor().as_ivec2();
        if !(0..self.map.width).contains(&x) || !(0..self.map.height).contains(&y) {
            return false;
        }
        let i = (y * self.map.width + x) as usize;
        self.map.terrain[i] == TerrainType::Rock && self.map.elevation[i] == self.level
    }

    // Clip the base radii to a rock tile, never span the break in a pass.
    fn limit(&self, p: Vec2, delta: Vec2) -> Vec2 {
        let steps = (delta.length() * 4.).ceil() as usize;
        for j in 1..=steps {
            let u = j as f32 / steps as f32;
            if !self.tile(p + delta * u) {
                let mut inside = (j - 1) as f32 / steps as f32;
                let mut outside = u;
                for _ in 0..4 {
                    let test = (inside + outside) * 0.5;
                    if self.tile(p + delta * test) {
                        inside = test;
                    } else {
                        outside = test;
                    }
                }
                return delta * inside;
            }
        }
        delta
    }
}

// The principal axis gives every cross section a common abscissa. Neighbour
// slices supply a local tangent around the bends, not the tile stair-step.
struct Spine {
    axis: Vec2,
    start: f32,
    span: f32,
    points: Vec<Vec2>,
}

impl Spine {
    fn new(cells: &[usize], width: usize) -> Self {
        let points: Vec<Vec2> = cells
            .iter()
            .map(|&i| Vec2::new((i % width) as f32 + 0.5, (i / width) as f32 + 0.5))
            .collect();
        let centre = points.iter().copied().sum::<Vec2>() / points.len() as f32;
        let moments = points
            .iter()
            .map(|p| {
                let d = *p - centre;
                Vec2::new(d.x * d.x - d.y * d.y, 2. * d.x * d.y)
            })
            .sum::<Vec2>();
        let axis = Vec2::from_angle(0.5 * moments.y.atan2(moments.x));
        let mut range = Vec2::new(f32::INFINITY, f32::NEG_INFINITY);
        for p in &points {
            let x = axis.dot(*p);
            range.x = range.x.min(x);
            range.y = range.y.max(x);
        }
        Self {
            axis,
            start: range.x,
            span: range.y - range.x,
            points,
        }
    }

    fn sample(&self, s: f32) -> Vec2 {
        let mut weight = 0.;
        let mut sum = Vec2::ZERO;
        for p in &self.points {
            let w = (1. - (self.axis.dot(*p) - self.start - s).abs() * 0.49).max(0.);
            weight += w;
            sum += w * *p;
        }
        sum / weight.max(0.001)
    }

    fn carve(&self, ridge: &Ridge, seed: &mut Rng, out: &mut Quarry) {
        let slate = ridge.kind == Kind::Slate;
        let space = if slate { 1.63 } else { 2.25 };
        let count = (self.span / space).ceil().max(2.) as i32;
        let focal = seed.range(0.21, 0.56);
        let flip = if seed.float() < 0.5 { -1. } else { 1. };
        let strike = Vec2::from_angle(self.axis.y.atan2(self.axis.x) + seed.range(-0.59, 0.59)) * flip;
        let prominence = seed.range(0.86, 1.23);
        for step in 0..count {
            let t = (step as f32 + seed.range(0.35, 0.65)) / count as f32;
            let u = self.span * t;
            let p = self.sample(u);
            if !ridge.tile(p) {
                continue;
            }
            let dir = (self.sample((u + 2.).min(self.span)) - self.sample((u - 2.).max(0.)))
                .try_normalize()
                .unwrap_or(self.axis);
            // A dominant group and a shorter echo, divided by a low saddle.
            let crest = if flip > 0. { t } else { 1. - t };
            let swell = |at: f32, spread: f32| (1. - (crest - at).abs() / spread).max(0.);
            let wave = swell(focal, 0.31).max(swell(0.80, 0.21) * 0.59) * prominence;
            let shoulder = if slate {
                0.26 + 1.61 * wave
            } else {
                0.23 + 0.74 * (3. * wave).round()
            };
            let level = ridge.level as f32 * ELEVATION_STEP;
            let width = seed.range(2.36, 3.35);
            let contact = level + shoulder;
            out.sculpt(
                ridge,
                seed,
                Bed {
                    origin: p,
                    dir,
                    size: Vec2::new(width, 3.74),
                    height: contact,
                    lean: strike * if slate { 0.74 } else { 0.12 },
                    form: Kind::Sandstone,
                    bench: true,
                },
            );

            let crown = if slate {
                0.14 + 2.97 * wave.powi(2)
            } else {
                0.15 + 2.14 * wave
            };
            if slate || wave > 0.37 {
                let axis = if slate { strike } else { dir };
                let size = if slate {
                    Vec2::new(1.89, 1.53)
                } else {
                    Vec2::new(2.19, 1.66)
                };
                let height = contact + crown * seed.range(0.81, 1.12);
                let offset = ridge.limit(p, dir.perp() * seed.range(-0.44, 0.47)) * 0.9;
                let lean = strike * if slate { seed.range(0.46, 1.07) } else { 0.12 };
                out.sculpt(
                    ridge,
                    seed,
                    Bed {
                        origin: p + offset,
                        dir: axis,
                        size,
                        height,
                        lean,
                        form: ridge.kind,
                        bench: false,
                    },
                );
            }

            // Narrow, raised flakes on the two down-cut faces. Keep the
            // strike of the whole ridge, not the orientation of each tile.
            for sign in [-1., 1.] {
                let side = dir.perp() * sign;
                let axis = if slate { strike } else { dir };
                let toes = if slate && wave > 0.41 { 3 } else { 2 };
                for n in 0..toes {
                    let along = (n as f32 - 0.5) * 0.62;
                    let origin = p + ridge.limit(p, side * 3.92 + along * dir) * seed.range(0.62, 0.94);
                    if !ridge.tile(origin) {
                        continue;
                    }
                    let width = seed.range(0.56, 1.19);
                    let lean = if slate { strike * 0.49 } else { -0.11 * side };
                    let height =
                        contact * seed.range(0.58, 0.97) + if slate { crown * seed.float() * 0.64 } else { 0. };
                    out.sculpt(
                        ridge,
                        seed,
                        Bed {
                            origin,
                            dir: axis,
                            size: Vec2::new(width, 0.96),
                            height,
                            lean,
                            form: ridge.kind,
                            bench: false,
                        },
                    );
                }
            }
        }
    }
}

pub(super) fn spawn(commands: &mut Commands, ground: &Ground) -> Vec<bool> {
    let map = ground.field.document.as_ref();
    let mut covered = vec![false; map.terrain.len()];
    let kind = match map.template_id.as_str() {
        "blackwood_pass" => Kind::Slate,
        "golden_basin_highlands" => Kind::Sandstone,
        _ => return covered,
    };
    if !map.id.starts_with("skeleton_") {
        return covered;
    }
    let mut visited = covered.clone();
    let w = map.width as usize;
    let mut quarries = Vec::new();
    for edge in &ground.field.cliffs {
        let i = edge.upper;
        let level = map.elevation[i];
        if visited[i] || level < 2 || map.terrain[i] != TerrainType::Rock {
            continue;
        }
        let mut cells = vec![i];
        visited[i] = true;
        let mut at = 0;
        while let Some(&j) = cells.get(at) {
            at += 1;
            let (x, z) = ((j % w) as i32, (j / w) as i32);
            for (a, b) in [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)] {
                if let Some(k) = ground.index(a, b)
                    && !visited[k]
                    && map.terrain[k] == TerrainType::Rock
                    && map.elevation[k] == level
                {
                    visited[k] = true;
                    cells.push(k);
                }
            }
        }
        if cells.len() < 16 {
            continue;
        }
        let spine = Spine::new(&cells, w);
        let mut mesh = Quarry::default();
        let mut rng = Rng::new(ground.seed, i as i32, cells.len() as i32, 540);
        spine.carve(&Ridge { map, level, kind }, &mut rng, &mut mesh);
        if let Some(mesh) = mesh.finish() {
            quarries.push(mesh);
            for j in cells {
                covered[j] = true;
            }
        }
    }
    let mut talus = Quarry::default();
    for edge in &ground.field.cliffs {
        if covered[edge.upper] {
            let ridge = Ridge {
                map,
                level: map.elevation[edge.upper],
                kind,
            };
            let mut rng = Rng::new(ground.seed, edge.upper as i32, edge.lower as i32, 773);
            talus.talus(&ridge, edge.upper, edge.lower, &mut rng);
        }
    }
    if !quarries.is_empty() {
        info!(target: "empire_client::render::battlefield", "battlefield: {} rock massifs", quarries.len());
        quarries.extend(talus.finish());
        // The map system binds its local stone scan after props are placed.
        // Borrow that exact image (BC or fallback) once the commands flush.
        commands.queue(move |world: &mut World| {
            let kit = world.resource::<TerrainKit>();
            let surface = world
                .resource::<Assets<TerrainMaterial>>()
                .get(kit.material.id())
                .map(|m| (m.extension.gravel_c.clone(), m.extension.gravel_n.clone()));
            let stone = world
                .resource_mut::<Assets<StandardMaterial>>()
                .add(StandardMaterial {
                    base_color_texture: surface.as_ref().map(|s| s.0.clone()),
                    normal_map_texture: surface.map(|s| s.1),
                    perceptual_roughness: 0.94,
                    reflectance: 0.18,
                    ..default()
                });
            for mesh in quarries {
                let rock = world.resource_mut::<Assets<Mesh>>().add(mesh);
                world.spawn((BattlefieldSurface, Mesh3d(rock), MeshMaterial3d(stone.clone())));
            }
        });
    }
    covered
}
