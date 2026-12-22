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
            let mesh = meshes.add(Mesh::new(
                PrimitiveTopology::TriangleList,
                RenderAssetUsages::default(),
            ));
            let metal = materials.add(StandardMaterial {
                unlit: true,
                alpha_mode: AlphaMode::Blend,
                cull_mode: None,
                ..default()
            });
            let id = commands
                .spawn((
                    Mesh3d(mesh.clone()),
                    MeshMaterial3d(metal),
                    NoFrustumCulling,
                    NotShadowCaster,
                ))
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

const IVORY: Vec3 = Vec3::new(4.95, 3.24, 1.49);
const AMBER: Vec3 = Vec3::new(2.29, 0.56, 0.056);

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
        let corners = [
            a - side * span.x,
            a + side * span.x,
            b - side * span.y,
            b + side * span.y,
        ];
        if corners.iter().any(|p| !frame.visible(p.xz())) {
            return;
        }
        self.positions.extend(corners.map(|p| p.to_array()));
        self.colours
            .extend([start.to_array(), start.to_array(), end.to_array(), end.to_array()]);
        self.triangles
            .extend([first, first + 1, first + 2, first + 1, first + 3, first + 2]);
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
        let scale = (0.53 + 0.6 * strength) * match hit.weight {
            Weight::Footing | Weight::Blow => 0.48,
            Weight::Fall | Weight::Counter => 0.73,
            _ => 1.,
        };
        let side = Vec3::new(hit.across.x, 0., hit.across.y);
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
        let edge = if hot { Vec3::new(3.3, 4.8, 6.8) } else { IVORY };
        let duration = 0.116 + 0.076 * strength;
        if age < duration {
            let t = age / duration;
            let turn = if p > 0.5 { 1. } else { -1. };
            let swath = (frame.right * turn + side * 0.34 + Vec3::Y * (0.31 + p * 0.91)).normalize();
            let normal = frame.eye.cross(swath).normalize_or_zero();
            let end = 1.0 - (1.0 - t).powi(3);
            let start = (t * t * 1.1).min(1.);
            let point = |k: f32| pin + scale * (swath * (k - 0.42) * 1.46 + normal * (k - 0.42).powi(2) * 1.07);
            let mut prev = point(start);
            let mut width = 0.;
            let mut hue = AMBER.extend(0.);
            for i in 1..=7 {
                let u = i as f32 / 7.;
                let pos = point(start + (0.21 + 0.79 * end - start) * u);
                let envelope = (std::f32::consts::PI * u).sin().max(0.) * (1. - t * t);
                let w = scale * envelope * 0.039;
                let lit = AMBER.lerp(edge, u.sqrt()) * emphasis;
                let c = if frame.reduced {
                    (lit * 0.22).extend(0.72 * envelope.sqrt())
                } else {
                    lit.extend(envelope.sqrt())
                };
                self.ribbon(frame, prev, pos, Vec2::new(width, w), hue, c);
                prev = pos;
                width = w;
                hue = c;
            }
            // A brief reflected edge on the opposing face, never a full ring.
            if !frame.reduced && (hot || hit.weight == Weight::Fall && emphasis > 0.74) && t < 0.55 {
                let span = normal * scale * (0.16 + 0.23 * t);
                let white = edge.extend((1. - t / 0.65).max(0.));
                self.ribbon(
                    frame,
                    pin - span,
                    pin,
                    Vec2::new(0., 0.051),
                    AMBER.extend(0.),
                    white,
                );
                self.ribbon(
                    frame,
                    pin,
                    pin + span * 0.63,
                    Vec2::new(0.051, 0.),
                    white,
                    AMBER.extend(0.),
                );
            }
        }

        if frame.reduced {
            return;
        }
        let count = if scale < 0.52 { 4 } else if strength > 0.7 { 11 } else { 5 };
        for i in 0..count {
            let k = i as f32 * 2.4 + p * std::f32::consts::TAU;
            // Cool chips lifted off the road travel low and tumble back onto
            // it; a smaller hot spray starts higher, where the blades meet.
            if i < 6 && !hit.wet && strength > 0.65 && scale >= 0.52 {
                let (s, c) = (k * 2.7).sin_cos();
                let up = strength * (3.27 + 1.57 * c);
                let lift = age * (up - 9.6 * age);
                if lift > 0. {
                    let at = hit.at + Vec3::new(s, 0., c) * (age * (2.6 + 1.5 * p)) + Vec3::Y * (0.056 + lift);
                    let extent = (0.042 + 0.047 * p) * (1. - age);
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
            let life = 0.22 + 0.24 * strength + 0.076 * s;
            if age >= life {
                continue;
            }
            let spray = side * (1.5 - 3. * p);
            let v =
                (Vec3::new(c * (2.25 + 1.29 * p), 1.05 + (k * 3.41).cos() * 2.81, s * 3.23) + spray) * scale;
            // Ground contact is a world-space test, before the depth bias.
            let loc = |u: f32| anchor + v * u - Vec3::Y * (9.3 * u * u);
            let u = age / life;
            let tail = loc((age - 0.075).max(0.));
            let tip = loc(age + 0.027);
            if tip.y < hit.at.y + 0.03 {
                continue;
            }
            let fade = (1. - u * u) * emphasis;
            let half = (0.015 + 0.008 * c.abs()) * scale * fade;
            self.ribbon(
                frame,
                tail + offset,
                tip + offset,
                Vec2::new(0., half),
                AMBER.extend(0.08 * fade),
                edge.lerp(AMBER, u).extend(0.96 * fade),
            );
        }
    }
}
