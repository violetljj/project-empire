//! A ridge is the unit of composition, not a stamp on every cliff edge.
//! Follow the centre of the actual blocking ribbon, even on the curved
//! basin rim. Flat ore seams keep their ground; exposed plateaux get a cut.
use super::polish;
use super::{BattlefieldSurface, ELEVATION_STEP, Ground, Rng};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

mod cirque;
mod crags;
mod fault;
mod cut;
mod highlands;
mod krummholz;
mod mantle;
mod scree;
mod scrub;
mod window;
use cut::{Bed, Quarry};

// A map-wide apron makes even a tight camera submit every chip in every
// pass. Bin whole rocks as they are made; the actual vertices, not the
// nominal tile edges, determine each draw's culling bounds.
#[derive(Default)]
struct Apron(std::collections::BTreeMap<(i32, i32), Quarry>);

impl Apron {
    fn at(&mut self, center: Vec2) -> &mut Quarry {
        let key = (center / 8.).floor().as_ivec2();
        self.0.entry((key.x, key.y)).or_default()
    }

    fn finish(self) -> Vec<Mesh> {
        self.0.into_values().filter_map(Quarry::finish).collect()
    }
}

#[test]
fn apron_keeps_overhanging_chips_in_the_parent_rocks_bounds() {
    use bevy::camera::primitives::MeshAabb;
    let mut stones = Apron::default();
    for x in [7.9, 8.1, 31.0] {
        let [a, b, c] = [Vec3::ZERO, Vec3::Z, Vec3::X].map(|p| cut::Corner { at: p + x * Vec3::X, tint: Vec3::ONE });
        stones.at(Vec2::new(x, 0.)).face(a, b, c, 1.);
    }
    let spans: Vec<_> = stones
        .finish()
        .iter()
        .map(|mesh| {
            let bounds = mesh.get_aabb().expect("triangle bounds");
            (bounds.min().x, bounds.max().x)
        })
        .collect();
    assert_eq!(spans.len(), 3);
    assert!(spans[0].0 < 8. && spans[0].1 > 8.8);
    assert!(spans[1].0 > 8. && spans[1].1 < 10.);
    assert!(spans[2].0 > 30.);
}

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
        // Leave room for the chords between the broad sandstone ribs:
        // their ends alone can lie on rock while the span cuts a corner.
        let clear = |q: Vec2| {
            self.tile(q)
                && (self.kind == Kind::Slate
                    || [Vec2::new(0.43, 0.43), Vec2::new(0.43, -0.43)]
                        .into_iter()
                        .all(|pad| self.tile(q - pad) && self.tile(q + pad)))
        };
        let steps = (delta.length() * 4.).ceil() as usize;
        for j in 1..=steps {
            let u = j as f32 / steps as f32;
            if !clear(p + delta * u) {
                let mut inside = (j - 1) as f32 / steps as f32;
                let mut outside = u;
                for _ in 0..4 {
                    let test = (inside + outside) * 0.5;
                    if clear(p + delta * test) {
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
        let points: Vec<Vec2> =
            cells.iter().map(|&i| Vec2::new((i % width) as f32 + 0.5, (i / width) as f32 + 0.5)).collect();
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
        Self { axis, start: range.x, span: range.y - range.x, points }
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

    fn tangent(&self, s: f32) -> Vec2 {
        (self.sample((s + 1.65).min(self.span)) - self.sample((s - 1.65).max(0.))).normalize_or(self.axis)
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
    let mut quarries = if map.id.starts_with("skeleton_") {
        ridges(commands, ground, kind, &mut covered)
    } else {
        Vec::new()
    };
    quarries.extend(fault::faces(ground, kind, &mut covered));
    if !quarries.is_empty() {
        let size = Vec2::new(map.width as f32, map.height as f32);
        commands.queue(move |world: &mut World| {
            let rock = if kind == Kind::Sandstone { polish::Rock::Sandstone } else { polish::Rock::Slate };
            let stone = polish::bedrock(world, size, rock);
            for mesh in quarries {
                let rock = world.resource_mut::<Assets<Mesh>>().add(mesh);
                world.spawn((BattlefieldSurface, Mesh3d(rock), MeshMaterial3d(stone.clone())));
            }
        });
    }
    covered
}

fn ridges(commands: &mut Commands, ground: &Ground, kind: Kind, covered: &mut [bool]) -> Vec<Mesh> {
    let map = ground.field.document.as_ref();
    let mut visited = covered.to_vec();
    let w = map.width as usize;
    let mut quarries = Vec::new();
    let mut ridges = Vec::new();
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
        let rng = Rng::new(ground.seed, i as i32, cells.len() as i32, 540);
        ridges.push((cells, level, rng));
    }
    if ridges.is_empty() {
        return Vec::new();
    }

    // Each ribbon already owns its seed. Carve its rock and plant its trees
    // together; only the owner thread publishes the meshes, in map order.
    let rock = &ground.field.rock_cells;
    let claims = match kind {
        Kind::Sandstone => crate::wonders::benches(map, rock),
        Kind::Slate => crate::wonders::gate_sites(map, rock).flat_map(|(_, pair)| pair).collect(),
    };
    let benches = &claims;
    let pieces = bevy::tasks::ComputeTaskPool::get().scope(|scope| {
        for (cells, level, mut rng) in ridges {
            scope.spawn(async move {
                let spine = Spine::new(&cells, w);
                let mut mesh = Quarry::default();
                let ridge = Ridge { map, level, kind };
                let mut brush = scrub::Thicket::default();
                spine.carve(&ridge, &mut rng, &mut mesh);
                for site in benches {
                    mesh.recess(site, kind);
                }
                brush.colonise(&ridge, &spine, &mesh, &mut rng, benches);
                (cells, mesh.finish().into_iter().flat_map(crags::fragments).collect::<Vec<_>>(), brush.finish())
            });
        }
        // Scree follows the map, not the exposed spines. Carry its meshes
        // in the final slot, outside the coverage and ridge count.
        scope.spawn(async move {
            let mut brush = scrub::Thicket::default();
            let debris = match kind {
                Kind::Slate => scree::apron(map, &mut brush),
                Kind::Sandstone => mantle::debris(map, kind),
            };
            (Vec::new(), debris.finish(), brush.finish())
        });
    });
    let mut patches = Vec::new();
    let mut count = 0;
    for (cells, mesh, plants) in pieces {
        patches.extend(plants);
        if !mesh.is_empty() {
            quarries.extend(mesh);
            count += usize::from(!cells.is_empty());
            for j in cells {
                covered[j] = true;
            }
        }
    }
    if count > 0 {
        info!(target: "empire_client::render::battlefield", "battlefield: {count} rock massifs");
        scrub::Thicket::place(patches, commands);
    }
    quarries
}
