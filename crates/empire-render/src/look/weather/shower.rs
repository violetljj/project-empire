//! A single world-space batch. Drops land at a fresh position within
//! their cell on every fall. A water strike opens two fine arcs there.
use super::{BattleReports, BattlefieldMap, Front, clock, ramp};
use crate::battlefield::{ELEVATION_STEP, deck_height, water_surface};
use bevy::{
    asset::RenderAssetUsages,
    camera::{ScalingMode, visibility::NoFrustumCulling},
    light::NotShadowCaster,
    mesh::PrimitiveTopology,
    prelude::*,
};
use empire_client_core::GraphicsQuality;

#[derive(Default)]
pub(super) struct Shower {
    batch: Option<(Entity, Handle<Mesh>)>,
    points: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
}

fn random(mut i: u32) -> f32 {
    i ^= i >> 16;
    i = i.wrapping_mul(0x7feb352d);
    i ^= i >> 15;
    i = i.wrapping_mul(0x846ca68b);
    (i >> 8) as f32 / 16_777_216.
}

impl Shower {
    fn ribbon(&mut self, ends: [Vec3; 2], across: Vec3, alpha: Vec2) {
        let [a, b] = ends;
        self.points
            .extend([a - across, a + across, b - across, b + across].map(|v| v.to_array()));
        self.colours
            .extend([alpha.x, alpha.x, alpha.y, alpha.y].map(|a| [0.63, 0.79, 1.04, a]));
    }
    fn submit(
        &mut self,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        materials: &mut Assets<StandardMaterial>,
    ) {
        if self.points.is_empty() {
            if let Some((entity, _)) = self.batch.take() {
                commands.entity(entity).despawn();
            }
            return;
        }
        let (_, handle) = self.batch.get_or_insert_with(|| {
            let mesh = meshes.add(Mesh::new(
                PrimitiveTopology::TriangleList,
                RenderAssetUsages::default(),
            ));
            let material = materials.add(StandardMaterial {
                unlit: true,
                alpha_mode: AlphaMode::Blend,
                cull_mode: None,
                ..default()
            });
            let id = commands
                .spawn((
                    Mesh3d(mesh.clone()),
                    MeshMaterial3d(material),
                    NoFrustumCulling,
                    NotShadowCaster,
                ))
                .id();
            (id, mesh)
        });
        crate::plumes::stream::upload(meshes, handle, &mut self.points, &mut self.colours, None);
    }
}

impl Shower {
    fn crown(&mut self, at: Vec3, age: f32, amount: f32) {
        let radius = 0.026 + 0.136 * age;
        let fade = amount * (1. - age) * (1. - age);
        // The far lip carries the glint, broken across the wind.
        for sign in [-1., 1.] {
            let mut spoke = Vec3::X * sign;
            for _ in 0..4 {
                let next = Vec3::new(
                    0.866 * spoke.x - 0.5 * spoke.z,
                    0.,
                    0.5 * spoke.x + 0.866 * spoke.z,
                );
                let across = (next + spoke) * 0.0063;
                self.ribbon(
                    [at + spoke * radius, at + next * radius],
                    across,
                    Vec2::splat(fade),
                );
                spoke = next;
            }
        }
    }

    fn rain(
        &mut self,
        field: &BattlefieldMap,
        reports: &BattleReports,
        camera: (&Transform, &Projection),
        amount: f32,
    ) {
        let Some(view) = reports
            .sample
            .as_ref()
            .and_then(|s| s.current.player_view.as_deref())
        else {
            return;
        };
        let (pose, Projection::Orthographic(lens)) = camera else {
            return;
        };
        let ScalingMode::FixedVertical { viewport_height } = lens.scaling_mode else {
            return;
        };
        let height = viewport_height * lens.scale;
        let alpha = amount * (1. - ramp((height - 22.) / 13.));
        if alpha < 0.008 {
            return;
        }
        let radius = lens.area.size().length() * 0.91 + 6.;
        let focus = (pose.translation + pose.forward() * super::super::CAMERA_OFFSET.length()).xz();
        let map = &field.document;
        let lo = (focus - Vec2::splat(radius))
            .floor()
            .as_ivec2()
            .max(IVec2::ZERO);
        let hi = (focus + Vec2::splat(radius))
            .ceil()
            .as_ivec2()
            .min(IVec2::new(map.width, map.height));
        let t = clock(reports);
        let drift = Vec3::new(-0.217, 1., 0.071 + 0.046 * (t * 0.78).sin());
        let width = Vec3::new(1., 0., -1.) * (height * 0.00032).clamp(0.0021, 0.0065);
        for z in lo.y..hi.y {
            for x in lo.x..hi.x {
                if !view.is_visible(x, z) {
                    continue;
                }
                let index = (z * map.width + x) as usize;
                let key = index as u32;
                let speed = 1.05 + 0.32 * random(key ^ 0x184c);
                let phase = t * speed + random(key ^ 0x1457);
                let id = key ^ (phase.floor() as u32).wrapping_mul(0x9e3779b9);
                let density = ramp((alpha - random(id ^ 0x7392)) * 4.);
                if density < 0.01 {
                    continue;
                }
                let p = x as f32 + 0.18 + 0.64 * random(id ^ 0x323a);
                let q = z as f32 + 0.18 + 0.64 * random(id ^ 0x7914);
                let surface = water_surface(map, p, q);
                let ground =
                    surface.unwrap_or_else(|| map.elevation[index] as f32 * ELEVATION_STEP);
                let base = Vec3::new(p, ground + 0.019, q);
                let life = phase.fract();
                if life < 0.72 {
                    let top = base + drift * (6.25 * (1. - life / 0.72));
                    let tail = top + drift * (0.16 + 0.16 * random(id ^ 0x518a));
                    let tile = top.xz().floor().as_ivec2();
                    if view.is_visible(tile.x, tile.y) {
                        let light = density * ramp(life * 8.) * (0.12 + 0.18 * random(id ^ 0x296e));
                        self.ribbon([top, tail], width, Vec2::new(light, 0.));
                    }
                } else if surface.is_some() && deck_height(map, p, q).is_none() {
                    self.crown(base, (life - 0.72) / 0.28, density * 0.72);
                }
            }
        }
    }
}

pub(super) fn draw(
    mut commands: Commands,
    mut batch: Local<Shower>,
    front: Res<Front>,
    world: (
        Res<BattlefieldMap>,
        Res<BattleReports>,
        Res<GraphicsQuality>,
    ),
    camera: Query<(&Transform, &Projection), With<Camera3d>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let (field, reports, quality) = world;
    if front.rain > 0.
        && *quality != GraphicsQuality::Low
        && let Ok(eye) = camera.single()
    {
        batch.rain(&field, &reports, eye, front.rain);
    }
    batch.submit(&mut commands, &mut meshes, &mut materials);
}
