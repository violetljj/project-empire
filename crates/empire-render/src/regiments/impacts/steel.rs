//! A sliver of moving metal is much brighter than the terrain, but much smaller
//! than a shield. Sweep out its path in world space, taper it at both ends and
//! let the normal scene depth and tone mapper deal with the flash. No screen FX.
use super::{Frame, Hit, Weight};
use bevy::{
    asset::RenderAssetUsages,
    camera::visibility::NoFrustumCulling,
    light::NotShadowCaster,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};

#[derive(Default)]
pub(super) struct Filings {
    positions: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    triangles: Vec<u32>,
}

#[derive(Default)]
pub(in crate::regiments) struct Batch(Option<(Entity, Handle<Mesh>)>);

impl Batch {
    pub(super) fn upload(
        &mut self,
        geometry: &mut Filings,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        materials: &mut Assets<StandardMaterial>,
    ) {
        if geometry.positions.is_empty() {
            if let Some((entity, _)) = self.0.take() {
                commands.entity(entity).despawn();
            }
            return;
        }
        let (_, handle) = self.0.get_or_insert_with(|| {
            let mesh = meshes.add(Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default()));
            let metal = materials.add(StandardMaterial {
                unlit: true,
                alpha_mode: AlphaMode::Blend,
                cull_mode: None,
                ..default()
            });
            let id = commands
                .spawn((Mesh3d(mesh.clone()), MeshMaterial3d(metal), NoFrustumCulling, NotShadowCaster))
                .id();
            (id, mesh)
        });
        if let Some(mut mesh) = meshes.get_mut(&*handle) {
            mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, std::mem::take(&mut geometry.positions));
            mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, std::mem::take(&mut geometry.colours));
            mesh.insert_indices(Indices::U32(std::mem::take(&mut geometry.triangles)));
        }
    }
}

const IVORY: Vec3 = Vec3::new(3.35, 1.89, 0.73);
const AMBER: Vec3 = Vec3::new(1.72, 0.46, 0.075);

fn phase(hit: &Hit) -> f32 {
    let n = (hit.at.x * 19.13 + hit.at.z * 9.29 + hit.born * 7.43).sin() * 1234.827;
    n.fract().abs()
}

impl Filings {
    fn ribbon(&mut self, frame: &Frame, a: Vec3, b: Vec3, span: Vec2, start: Vec4, end: Vec4) {
        let Some(side) = (b - a).cross(frame.eye).try_normalize() else {
            return;
        };
        let first = self.positions.len() as u32;
        let corners = [a - side * span.x, a + side * span.x, b - side * span.y, b + side * span.y];
        if corners.iter().any(|p| !frame.visible(p.xz())) {
            return;
        }
        self.positions.extend(corners.map(|p| p.to_array()));
        self.colours.extend([start.to_array(), start.to_array(), end.to_array(), end.to_array()]);
        self.triangles.extend([first, first + 1, first + 2, first + 1, first + 3, first + 2]);
    }

    /// First the edge rolls off the light, then a few angular splinters follow
    /// their own ballistic paths. Widths are in tiles, not pixels.
    pub(super) fn cut(&mut self, frame: &Frame, hit: &Hit, age: f32, emphasis: f32) {
        if age > 0.55 || hit.weight == Weight::Charge {
            return;
        }
        let p = phase(hit);
        let strength = hit.weight.strength() * emphasis.sqrt();
        // An ordinary weapon hits the neighbouring shoulder, not the next
        // rank. Reserve the broader silhouette for a stopped charge or fall.
        let scale = (0.53 + 0.6 * strength)
            * match hit.weight {
                Weight::Footing | Weight::Blow => 0.48,
                Weight::Fall | Weight::Counter => 0.73,
                _ => 1.,
            };
        let side = hit.fan(1., 0.);
        let height = match hit.weight {
            Weight::Footing | Weight::Blow => 0.49 + 0.075 * p,
            _ => 0.66 + 0.18 * p,
        };
        let anchor = hit.at + Vec3::Y * height;
        // Offset only along the live orthographic ray. At a low pitch the
        // default diagonal would lift the flash above the fighter's head.
        let offset = frame.eye * 0.74;
        let pin = anchor + offset;
        let hot = matches!(hit.weight, Weight::Brace | Weight::Stop);
        let edge = if hot { Vec3::new(2.45, 3.24, 4.65) } else { IVORY };
        let duration = 0.083 + 0.054 * strength;
        if age < duration {
            let t = age / duration;
            let turn = if p > 0.5 { 1. } else { -1. };
            let swath = (frame.right * turn + side * 0.34 + Vec3::Y * (0.31 + p * 0.91)).normalize();
            // The edge travels over a hand's breadth. Its centre is the
            // last place to cool: no floating cross or full weapon trail.
            let sheen = (1. - t * t) * emphasis;
            let span = swath * scale * (0.18 + 0.15 * t);
            let centre = pin + span * (t - 0.50);
            let env = if frame.reduced { 0.33 } else { 1. };
            let core = (edge * env).extend(sheen * env);
            let tip = AMBER.extend(0.);
            let width = (0.019 + 0.022 * scale) * sheen.sqrt();
            self.ribbon(frame, centre - span, centre, Vec2::new(0., width), tip, core);
            self.ribbon(frame, centre, centre + span * 0.64, Vec2::new(width, 0.), core, tip);
        }

        if frame.reduced {
            return;
        }
        let count = if scale < 0.52 {
            3
        } else if strength > 0.7 {
            6
        } else {
            4
        };
        for i in 0..count {
            let k = i as f32 * 2.4 + p * std::f32::consts::TAU;
            // Cool chips lifted off the road travel low and tumble back onto
            // it; a smaller hot spray starts higher, where the blades meet.
            if i < 4 && !hit.wet && strength > 0.65 && scale >= 0.52 {
                let (s, c) = (k * 2.7).sin_cos();
                let up = strength * (2.27 + 1.02 * c);
                let lift = age * (up - 9.6 * age);
                if lift > 0. {
                    let at = hit.at + hit.fan(s, c) * (age * (2.0 + 1.12 * p)) + Vec3::Y * (0.056 + lift);
                    let extent = (0.025 + 0.022 * p) * (1. - age);
                    let axis = Vec3::new(c, (k + age * 24.).sin(), -c) * extent;
                    self.ribbon(
                        frame,
                        at - axis,
                        at + axis,
                        Vec2::new(extent * 0.51, 0.),
                        Vec4::new(0.087, 0.044, 0.02, 0.86),
                        Vec4::new(0.48, 0.31, 0.16, 0.73),
                    );
                }
            }
            let (s, c) = k.sin_cos();
            let life = 0.145 + 0.124 * strength + 0.061 * s;
            if age >= life {
                continue;
            }
            let v = (hit.fan(c, s) * (1.90 + 1.2 * p) + Vec3::Y * (0.87 + (k * 3.41).cos() * 1.87)) * scale;
            // Ground contact is a world-space test, before the depth bias.
            let loc = |u: f32| anchor + v * u - Vec3::Y * (9.3 * u * u);
            let u = age / life;
            let tail = loc((age - 0.026).max(0.));
            let tip = loc(age + 0.009);
            if tip.y < hit.at.y + 0.03 {
                continue;
            }
            let fade = (1. - u * u) * emphasis;
            let half = (0.012 + 0.013 * scale + 0.005 * c.abs()) * fade.sqrt();
            self.ribbon(
                frame,
                tail + offset,
                tip + offset,
                Vec2::new(0., half),
                AMBER.extend(0.08 * fade),
                edge.lerp(AMBER, u.sqrt()).extend(0.94 * fade),
            );
        }
    }
}
