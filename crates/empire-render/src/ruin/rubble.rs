//! Broken joinery, flying masonry and an earth stain. No actor, physics
//! body or plot is attached: a breach is traversable on its first tick.
use super::{Effects, Fabric, Footing, Source};
use crate::battlefield::ground_height;
use crate::fog::FogImage;
use crate::fog_material::{FogExtension, FogParams, FoggedMaterial};
use bevy::camera::primitives::Aabb;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::map::MapDocument;
use std::collections::BTreeMap;

mod bed;
mod cut;
mod finish;
mod flight;
use cut::Cut;

const ASHLAR: Vec3 = Vec3::new(0.142, 0.123, 0.106);
const CHAR: Vec3 = Vec3::new(0.033, 0.024, 0.019);
const TILE: Vec3 = Vec3::new(0.259, 0.081, 0.032);

struct Grain(u32);

impl Grain {
    fn next(&mut self) -> f32 {
        self.0 = self.0.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (self.0 >> 8) as f32 / 16_777_216.
    }

    fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.next()
    }
}

fn ground(map: &MapDocument, p: Vec3) -> Vec3 {
    p.with_y(ground_height(map, p.x, p.z))
}

fn ease(a: f32, b: f32, t: f32) -> f32 {
    let x = ((t - a) / (b - a)).clamp(0., 1.);
    x * x * (3. - 2. * x)
}

pub(super) fn install(app: &mut App) {
    app.init_resource::<Debris>().add_systems(Update, remains.after(super::gather));
}

#[derive(Default)]
struct Trace {
    seen: bool,
    collapsed: bool,
    elapsed: f32,
    strike: Option<super::Strike>,
    heap: Option<(Entity, Entity)>,
    stain: u8,
    storm: Vec<flight::Shard>,
    settled: bool,
    flying: Option<(Entity, Handle<Mesh>)>,
}

impl Trace {
    fn clear(&mut self, commands: &mut Commands) {
        if let Some((stone, scar)) = self.heap.take() {
            commands.entity(stone).try_despawn();
            commands.entity(scar).try_despawn();
        }
        if let Some((batch, _)) = self.flying.take() {
            commands.entity(batch).try_despawn();
        }
    }
}

#[derive(Resource, Default)]
pub(super) struct Debris {
    sites: BTreeMap<u32, Trace>,
    plate: Option<Handle<Image>>,
    // Key 0 is opaque, the others a small shared ramp of ground opacities.
    surfaces: BTreeMap<u8, Handle<FoggedMaterial>>,
}

impl Debris {
    /// Tap the actual bounce, not a second independently timed explosion.
    pub(super) fn landings(&self, mut puff: impl FnMut(Vec3, f32, f32, u32)) {
        for (&id, trace) in &self.sites {
            if trace.elapsed >= 2.2 {
                continue;
            }
            for (i, piece) in trace.storm.iter().enumerate().step_by(3).take(7) {
                if let Some((at, age, width)) = piece.landing(trace.elapsed) {
                    puff(at, age, width, id.wrapping_add(i as u32));
                }
            }
        }
    }
}

pub(super) fn remains(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    fog: Option<Res<FogImage>>,
    effects: Res<Effects>,
    mut meshes: ResMut<Assets<Mesh>>,
    assets: Res<AssetServer>,
    mut debris: ResMut<Debris>,
) {
    let Debris { sites, surfaces, plate } = &mut *debris;
    if field.as_ref().is_none_or(|f| f.is_changed()) || fog.as_ref().is_none_or(|f| f.is_changed()) {
        for trace in sites.values_mut() {
            trace.clear(&mut commands);
        }
        sites.clear();
        surfaces.clear();
    }
    let (Some(field), Some(fog)) = (field, fog) else { return };
    let map = &field.document;
    let plate = plate.get_or_insert_with(|| assets.add(finish::atlas()));
    let mut surface = |key: u8| {
        surfaces
            .entry(key)
            .or_insert_with(|| {
                assets.add(FoggedMaterial {
                    base: StandardMaterial {
                        perceptual_roughness: 0.96,
                        reflectance: 0.08,
                        base_color_texture: Some(plate.clone()),
                        alpha_mode: if key == 0 { AlphaMode::Opaque } else { AlphaMode::Blend },
                        base_color: Color::linear_rgba(1., 1., 1., if key == 0 { 1. } else { key as f32 / 48. }),
                        ..default()
                    },
                    extension: FogExtension {
                        params: FogParams {
                            map: Vec4::new(map.width as f32, map.height as f32, -1., 0.),
                            cut: Vec4::ZERO,
                        },
                        fog: fog.0.clone(),
                    },
                })
            })
            .clone()
    };
    for &Source { site, damage, hit, clock, age, strike } in &effects.sources {
        let collapsed = age.is_some();
        if !collapsed && (site.fabric == Fabric::Field || hit >= 1.5) {
            continue;
        }
        let t = age.unwrap_or(hit);
        let trace = sites.entry(site.id).or_default();
        trace.seen = true;
        let start =
            trace.storm.is_empty() || trace.collapsed != collapsed || t < trace.elapsed || trace.strike != strike;
        if start {
            trace.clear(&mut commands);
            let seed = if collapsed { site.id } else { site.id ^ ((clock - t) * 60.) as u32 };
            trace.storm = flight::eject(site, map, seed, collapsed, damage, strike);
            trace.settled = false;
            trace.collapsed = collapsed;
            trace.strike = strike;
        } else if trace.elapsed == t || (2.2..10.).contains(&trace.elapsed) && t < 10. {
            continue;
        }
        let previous = trace.elapsed;
        trace.elapsed = t;
        let sink = if collapsed { ease(10., super::CLEAR, t) } else { ease(1.17, 1.5, t) };
        if collapsed && t >= 0.24 {
            let rise = ease(0.24, 0.83, t);
            let shade = (rise * (1. - sink) * 48.).round().max(1.) as u8;
            let (stone, scar) = *trace.heap.get_or_insert_with(|| {
                let (heap, ash) = bed::build(site, map);
                let solid = commands.spawn((Mesh3d(meshes.add(heap)), MeshMaterial3d(surface(0)))).id();
                let stain =
                    commands.spawn((Mesh3d(meshes.add(ash)), MeshMaterial3d(surface(shade)), NotShadowCaster)).id();
                trace.stain = shade;
                (solid, stain)
            });
            if shade != trace.stain {
                commands.entity(scar).insert(MeshMaterial3d(surface(shade)));
                trace.stain = shade;
            }
            if start || previous < 0.52 || sink > 0. {
                // Reveal behind the falling walls, not after the dust clears.
                let retreat = (1. - ease(0.24, 0.52, t) + sink) * (site.radius().min(1.52) + 0.23);
                commands.entity(stone).insert(Transform::from_translation(Vec3::NEG_Y * retreat));
            }
        }
        // One world-space batch per burst. Only the moving chips are
        // retessellated; the charred frame keeps its mesh and shadow.
        if !trace.settled && (start || previous < 2.2) {
            let mut bits = Cut::default();
            let mut any = false;
            trace.settled = true;
            for chip in &trace.storm {
                // A delayed shard keeps this batch awake. Do not short-circuit
                // the loop: every launched chip belongs to the same draw.
                let state = chip.draw(&mut bits, t);
                any |= state.is_some();
                trace.settled &= state == Some(true);
            }
            if any {
                let mesh = bits.mesh(default());
                if let Some((_, handle)) = &trace.flying {
                    *meshes.get_mut(handle).expect("live spall batch") = mesh;
                } else {
                    let span = Vec3::splat(site.half.length() + site.height + 2.);
                    let bounds = Aabb::from_min_max(site.center - span, site.center + span);
                    let handle = meshes.add(mesh);
                    let id = commands.spawn((Mesh3d(handle.clone()), MeshMaterial3d(surface(0)), bounds)).id();
                    trace.flying = Some((id, handle));
                }
            }
        }
        if sink > 0.
            && let Some((id, _)) = trace.flying
        {
            commands.entity(id).insert(Transform::from_translation(Vec3::NEG_Y * (sink * 0.34)));
        }
    }
    sites.retain(|_, trace| {
        let seen = std::mem::take(&mut trace.seen);
        if !seen {
            trace.clear(&mut commands)
        }
        seen
    });
}
