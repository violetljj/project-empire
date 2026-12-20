//! Grass Sea: a wind-cut reef on one side of each spring, with a quiet,
//! uninterrupted reflecting pool opposite it. No actors or resource samples.
//! Positions are in tiles; each basin is a separate static draw and reed draw.
use super::{BattlefieldSurface, Rng};
use crate::battlefield::water_surface;
use crate::terrain::{TerrainKit, TerrainMaterial};
use crate::wind::Sway;
use bevy::asset::RenderAssetUsages;
use bevy::light::NotShadowCaster;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::map::{MapDocument, TerrainType};
use std::f32::consts::FRAC_1_SQRT_2;

mod windstone;

// Local x runs across the grain of the prevailing wind, z toward the near shore.
const ACROSS: Vec2 = Vec2::new(FRAC_1_SQRT_2, -FRAC_1_SQRT_2);
const DOWN: Vec2 = Vec2::splat(FRAC_1_SQRT_2);
fn plane(p: Vec2, y: f32) -> Vec3 {
    Vec3::new(p.x, y, p.y)
}

struct Spring<'a> {
    map: &'a MapDocument,
    centre: Vec2,
    surface: f32,
}

impl Spring<'_> {
    fn wet(&self, p: Vec2) -> bool {
        let q = p.floor().as_ivec2();
        if q.min_element() < 0 || q.x >= self.map.width || q.y >= self.map.height {
            return false;
        }
        self.map.terrain[(q.y * self.map.width + q.x) as usize] == TerrainType::DeepWater
            && water_surface(self.map, p.x, p.y) == Some(self.surface)
    }

    fn point(&self, x: f32, z: f32) -> Vec2 {
        self.centre + ACROSS * x + DOWN * z
    }
}

#[derive(Default)]
struct Fan {
    xyz: Vec<[f32; 3]>,
    rgb: Vec<[f32; 4]>,
    uv: Vec<[f32; 2]>,
    tangents: Vec<[f32; 4]>,
}

impl Fan {
    fn face(&mut self, corners: [Vec3; 3], pigment: Vec3, light: [f32; 3]) {
        let [a, b, c] = corners;
        let normal = (b - a).cross(c - a);
        let n = normal.abs();
        if n.max_element() < 0.000001 {
            return;
        }
        // World-aligned gravel. On scarps compress the scan vertically
        // into fine bedding; the top faces retain its natural grain.
        let (u, v) = if n.y >= n.x.max(n.z) {
            (Vec3::X, Vec3::Z)
        } else if n.x > n.z {
            (Vec3::Z, Vec3::Y * 2.24)
        } else {
            (Vec3::X, Vec3::Y * 2.24)
        };
        let handedness = u.cross(v).dot(normal).signum();
        let tangent = (v.cross(normal).normalize() * handedness).extend(handedness);
        for (p, value) in corners.into_iter().zip(light) {
            self.xyz.push(p.to_array());
            self.rgb.push((pigment * value).extend(1.).to_array());
            self.uv.push([p.dot(u) * 0.68, p.dot(v) * 0.68]);
            self.tangents.push(tangent.to_array());
        }
    }

    fn finish(self, reeds: bool) -> Mesh {
        let mut m = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD);
        if reeds {
            let weights: Vec<_> = self
                .xyz
                .iter()
                .map(|p| [(p[1] * 1.1).clamp(0., 0.86), 0.])
                .collect();
            m.insert_attribute(Mesh::ATTRIBUTE_UV_1, weights);
        } else {
            m.insert_attribute(Mesh::ATTRIBUTE_TANGENT, self.tangents);
        }
        // The shared wind vertex shader reads both streams even for
        // untextured rushes: UV1 carries bend, UV0 remains the projection.
        m.insert_attribute(Mesh::ATTRIBUTE_UV_0, self.uv);
        m.insert_attribute(Mesh::ATTRIBUTE_POSITION, self.xyz);
        m.insert_attribute(Mesh::ATTRIBUTE_COLOR, self.rgb);
        m.compute_flat_normals();
        m
    }
}

// Local mesh coordinates keep the spring itself as the wind origin.
fn rushes(pool: &Spring, rng: &mut Rng, district: usize, stone: &mut Fan) -> Fan {
    let mut reeds = Fan::default();
    // A broad windward reedbed and one thin spit across the pool. Leave
    // at least half the bank entirely open and never trace a closed ring.
    let coves = [
        [(0.42, 17), (2.64, 6)],
        [(2.88, 13), (1.96, 7)],
        [(0.05, 12), (0.91, 6)],
        [(2.73, 18), (0.46, 4)],
    ];
    for (start, count) in coves[district] {
        let run = count as f32 * rng.range(0.042, 0.068);
        for j in 0..count {
            let t = j as f32 / count as f32;
            let fade = (t * std::f32::consts::PI).sin();
            let (s, c) = (start + run * (t - 0.52)).sin_cos();
            let dir = ACROSS * c + DOWN * s;
            let p = pool.centre + dir * rng.range(2.81, 3.75);
            if !pool.wet(p) {
                continue;
            }
            // A handful of pale, broken mineral shelves. Unlike foam they
            // cast shadows and show a dark mossy line where they meet water.
            windstone::ledge(pool, stone, rng, p, fade);
            let tone = Vec3::new(0.021, 0.082, 0.043).lerp(Vec3::new(0.16, 0.21, 0.046), rng.float());
            for _ in 0..3 {
                let centre = p + dir.perp() * rng.range(-0.31, 0.31) + dir * rng.range(-0.36, 0.45);
                if !pool.wet(centre) {
                    continue;
                }
                let scale = fade * rng.range(0.24, 0.64) + 0.17;
                for leaf in 0..9 {
                    let radial = Vec2::from_angle(2.40 * leaf as f32);
                    let foot = plane(centre - pool.centre + radial * 0.041, -0.079);
                    let h = scale * rng.range(0.42, 1.);
                    let reach = radial * scale * rng.range(0.10, 0.49) + DOWN * 0.12;
                    let knee = foot + plane(reach * 0.29, h * 0.74);
                    let tip = foot + plane(reach, h);
                    let across = plane(radial.perp() * rng.range(0.028, 0.073), 0.);
                    reeds.face([foot, knee - across, knee + across], tone, [0.32, 1., 0.8]);
                    reeds.face([tip, knee + across, knee - across], tone, [1.56, 0.8, 1.]);
                    if leaf == 0 {
                        let stem = foot + plane(DOWN * 0.14, scale * 1.25);
                        let flank = plane(ACROSS, 0.);
                        let pad = stem + Vec3::Y * 0.07;
                        let end = pad + plane(DOWN * 0.09, scale * 0.14);
                        let bloom = Vec3::new(0.47, 0.39, 0.17);
                        reeds.face(
                            [foot, stem - flank * 0.017, stem + flank * 0.017],
                            tone,
                            [0.18, 0.94, 1.2],
                        );
                        reeds.face([stem, pad - flank * 0.039, end], bloom, [0.43, 0.89, 1.12]);
                        reeds.face([stem, end, pad + flank * 0.044], bloom, [0.58, 1.12, 0.72]);
                    }
                }
            }
        }
    }
    reeds
}

pub(super) fn spawn(commands: &mut Commands, field: &BattlefieldMap) {
    let map = &field.document;
    if map.template_id != "grass_sea"
        || !map.id.starts_with("skeleton_")
        || map.bridges.as_ref().is_some_and(|v| !v.is_empty())
    {
        return;
    }
    let w = map.width as usize;
    let centre = Vec2::new(map.width as f32, map.height as f32) * 0.5;
    let tile = |i: usize| Vec2::new((i % w) as f32, (i / w) as f32) + 0.5;
    let mut groups = Vec::new();
    for area in &field.water_areas {
        let cells = &area.cells;
        // Never treat the sea or a passage through shallows as a spring.
        if !(43..=62).contains(&cells.len())
            || area.open_edges.contains(&true)
            || cells.iter().any(|&i| map.terrain[i] != TerrainType::DeepWater)
        {
            continue;
        }
        let c = cells.iter().map(|&i| tile(i)).sum::<Vec2>() / cells.len() as f32;
        let Some(surface) = water_surface(map, c.x, c.y) else {
            continue;
        };
        let pool = Spring {
            map,
            centre: c,
            surface,
        };
        let d = c - centre;
        let district = if d.dot(ACROSS).abs() > d.dot(DOWN).abs() {
            if d.dot(ACROSS) > 0. { 1 } else { 2 }
        } else if d.dot(DOWN) < 0. {
            0
        } else {
            3
        };
        let mut rng = Rng::new(map.seed as u64, c.x as i32, c.y as i32, 725);
        let mut stone = windstone::outcrop(&pool, &mut rng, district);
        let leaves = rushes(&pool, &mut rng, district, &mut stone);
        windstone::wash(&pool, &mut stone, &mut rng, district);
        windstone::weather(&mut stone);
        if !stone.xyz.is_empty() {
            let bed = (!leaves.xyz.is_empty()).then(|| leaves.finish(true));
            groups.push((plane(c, surface), stone.finish(false), bed));
        }
    }
    if groups.is_empty() {
        return;
    }
    info!(target: "empire_client::render::battlefield", "battlefield: {} steppe springs", groups.len());
    commands.queue(move |world: &mut World| {
        let kit = world.resource::<TerrainKit>();
        let scan = world
            .resource::<Assets<TerrainMaterial>>()
            .get(kit.material.id())
            .map(|m| (m.extension.gravel_c.clone(), m.extension.gravel_n.clone()));
        let mut materials = world.resource_mut::<Assets<StandardMaterial>>();
        let stone = materials.add(StandardMaterial {
            base_color_texture: scan.as_ref().map(|s| s.0.clone()),
            normal_map_texture: scan.map(|s| s.1),
            perceptual_roughness: 0.93,
            reflectance: 0.21,
            ..default()
        });
        let leaves = materials.add(StandardMaterial {
            cull_mode: None,
            perceptual_roughness: 0.92,
            reflectance: 0.18,
            ..default()
        });
        for (at, reef, bank) in groups {
            let root = Transform::from_translation(at);
            let mesh = world.resource_mut::<Assets<Mesh>>().add(reef);
            world.spawn((
                BattlefieldSurface,
                root,
                Mesh3d(mesh),
                MeshMaterial3d(stone.clone()),
            ));
            if let Some(herbs) = bank {
                let mesh = world.resource_mut::<Assets<Mesh>>().add(herbs);
                world.spawn((
                    BattlefieldSurface,
                    root,
                    Mesh3d(mesh),
                    MeshMaterial3d(leaves.clone()),
                    NotShadowCaster,
                    Sway,
                ));
            }
        }
    });
}

#[test]
fn the_four_silhouettes_keep_their_stone_inside_the_pool_and_the_near_shore_clear() {
    let mut map = MapDocument {
        format_version: 1,
        id: "skeleton_test".into(),
        name: String::new(),
        template_id: "grass_sea".into(),
        seed: 1000,
        width: 13,
        height: 13,
        elevation: vec![0; 169],
        terrain: vec![TerrainType::Grass; 169],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    for (i, t) in map.terrain.iter_mut().enumerate() {
        let x = (i % 13) as i32 - 6;
        let y = (i / 13) as i32 - 6;
        if x * x + y * y <= 16 {
            *t = TerrainType::DeepWater;
        }
    }
    let pool = Spring {
        map: &map,
        centre: Vec2::splat(6.5),
        surface: water_surface(&map, 6.5, 6.5).expect("deep pool centre"),
    };
    for district in 0..4 {
        let mut rng = Rng::new(1000, 6, 6, 725);
        let mut stone = windstone::outcrop(&pool, &mut rng, district);
        let reeds = rushes(&pool, &mut rng, district, &mut stone);
        assert!(!reeds.xyz.is_empty() && reeds.xyz.len() < 7500);
        let blades = reeds.finish(true);
        assert!(blades.contains_attribute(Mesh::ATTRIBUTE_UV_0));
        assert!(blades.contains_attribute(Mesh::ATTRIBUTE_UV_1));
        assert!(stone.xyz.iter().any(|p| p[1] > 1.9));
        for &point in &stone.xyz {
            let p = Vec3::from_array(point);
            assert!(pool.wet(p.xz() + pool.centre));
            if p.y > 1.0 {
                assert!(p.xz().dot(DOWN) < 0.6);
            }
        }

        let first = stone.xyz.len();
        windstone::wash(&pool, &mut stone, &mut rng, district);
        windstone::weather(&mut stone);
        assert!(stone.xyz.len() > first);
        for &point in &stone.xyz[first..] {
            let p = Vec3::from_array(point);
            let q = p.xz() + pool.centre;
            if !pool.wet(q) {
                let ground = crate::battlefield::ground_height(&map, q.x, q.y);
                assert!(p.y + pool.surface <= ground + 0.033);
            }
        }
    }
}
