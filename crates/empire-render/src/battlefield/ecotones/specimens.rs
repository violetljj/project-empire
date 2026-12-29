//! Tapered opaque geometry rather than alpha quads. A pale fold catches
//! grazing light, the foot keeps a cooler, dark value even on an open plain.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;

use super::{Form, Stream};

mod sprays;

#[derive(Default)]
struct Brush {
    points: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    normals: Vec<[f32; 3]>,
    weights: Vec<[f32; 2]>,
}

impl Brush {
    // The camera only sees the upper face, including when a frond bends
    // away from the sun. Normals of neighbours differ across each fold.
    fn face(&mut self, p: [Vec3; 3], shade: Vec3, values: [f32; 3], weight: f32) {
        let mut n = (p[1] - p[0]).cross(p[2] - p[0]).normalize_or(Vec3::Y);
        if n.y < 0. {
            n = -n;
        }
        let pigment = LinearRgba::from(Srgba::rgb(shade.x, shade.y, shade.z)).to_f32_array();
        for (v, value) in p.into_iter().zip(values) {
            let [r, g, b, _] = pigment;
            self.points.push(v.to_array());
            self.colours.push([r * value, g * value, b * value, 1.]);
            self.normals.push(n.to_array());
            self.weights.push([(v.y.max(0.) * weight).min(0.76), 0.]);
        }
    }

    fn blade(&mut self, foot: Vec3, tip: Vec3, width: f32, tint: Vec3) {
        let d = tip - foot;
        let side = Vec3::Y.cross(d).normalize_or(Vec3::X) * width;
        let knee = foot + d * 0.53 + Vec3::Y * (d.length() * 0.15);
        let left = knee - side * 0.60;
        let right = knee + side * 0.46;
        self.face([foot-side, foot+side, left], tint, [0.14, 0.29, 0.67], 2.6);
        self.face([foot+side, right, left], tint, [0.29, 0.85, 0.67], 2.6);
        self.face([left, right, tip], tint, [0.72, 0.94, 1.29], 2.6);
    }

    fn panicle(&mut self, origin: Vec3, tip: Vec3, tint: Vec3, width: f32) {
        let d = tip - origin;
        let side = Vec3::new(0.74, 0., -0.67) * width;
        let shoulder = origin + d * 0.63;
        self.face(
            [origin, shoulder - side * 0.32, shoulder + side * 0.32],
            tint,
            [0.21, 0.61, 0.74],
            2.3,
        );
        let head = shoulder + d * 0.14;
        self.face([shoulder, head - side, tip], tint, [0.83, 1.03, 1.15], 2.3);
        self.face([shoulder, tip, head + side], tint, [0.74, 1.12, 0.87], 2.3);
    }

    fn grasses(&mut self, form: Form, rng: &mut Stream) {
        let (root, sun, height, lean) = match form {
            Form::Rush => (
                Vec3::new(0.15, 0.30, 0.24),
                Vec3::new(0.48, 0.50, 0.28),
                0.225,
                0.05,
            ),
            Form::Plume => (
                Vec3::new(0.23, 0.34, 0.21),
                Vec3::new(0.69, 0.61, 0.38),
                0.21,
                0.09,
            ),
            Form::Feather => (
                Vec3::new(0.39, 0.40, 0.21),
                Vec3::new(0.74, 0.61, 0.31),
                0.18,
                0.14,
            ),
            _ => (
                Vec3::new(0.28, 0.37, 0.17),
                Vec3::new(0.52, 0.52, 0.25),
                0.15,
                0.09,
            ),
        };
        let comb = form == Form::Feather;
        let tone = rng.range(0.80, 1.02);
        // A dark rosette and two smaller satellites. Keep the outside
        // blades low and the pale tips sparse, not a line of white ticks.
        let turn = rng.range(0.0, std::f32::consts::TAU);
        for j in 0..4 {
            let phi = turn + j as f32 * 2.4;
            let scatter = if j == 0 { 0. } else { rng.range(0.44, 1.) };
            let foot = Vec3::new(
                phi.cos() * scatter * 0.36,
                -0.036,
                phi.sin() * scatter * 0.16,
            );
            let h = height * rng.range(0.88, 1.22) * (1. - 0.52 * scatter);
            for i in 0..7 {
                let yaw = i as f32 * 2.4 + phi;
                let fan = Vec3::new(yaw.sin(), 0., yaw.cos());
                let base = foot + fan * rng.range(0.01, 0.05);
                let b = i as f32 / 6.;
                let tip =
                    base + fan * (0.19 - b * 0.15) + Vec3::new(0., h * (0.44 + 0.69 * b), lean);
                let lit = root.lerp(sun, b * rng.range(0.2, if comb { 0.78 } else { 0.61 }));
                self.blade(base, tip, rng.range(0.009, 0.019), lit * tone);
            }
            if form != Form::Sedge && (comb || (j < 2 && rng.unit() < 0.69)) {
                let tip = foot + Vec3::new(rng.range(-0.07, 0.11), h * 1.44, lean * 1.34);
                self.panicle(
                    foot,
                    tip,
                    sun * tone,
                    if form == Form::Rush { 0.019 } else { 0.030 },
                );
            }
        }
    }

    // Ten uneven fans of six to nine fine strands. Bury the dark root,
    // brighten only the last centimetres, part the grass with a common wind.
    fn yarrow(&mut self, rng: &mut Stream, flowering: bool) {
        let sun = Vec3::new(0.372, 0.478, 0.247);
        let shade = Vec3::new(0.166, 0.29, 0.162);
        let hue = rng.range(0.83, 1.04);
        let wind = Vec3::new(rng.range(-0.045, 0.045), 0., 0.052);
        let peak = rng.range(-0.16, 0.16);
        for j in 0..10 {
            let x = rng.range(-0.49, 0.49);
            let foot = Vec3::new(x, -0.028, rng.range(-0.23, 0.20));
            let height = rng.range(0.16, 0.295) * (1. - (x - peak).abs());
            let core = shade.lerp(sun, rng.range(0.06, 0.66)) * hue;
            let phase = rng.range(0., std::f32::consts::TAU);
            for i in 0..(6 + j % 4) {
                let yaw = phase + i as f32 * 2.4;
                let axis = Vec3::new(yaw.sin(), 0., yaw.cos());
                let base = foot + axis * rng.range(0.01, 0.083);
                let side = axis.cross(Vec3::Y) * rng.range(0.007, 0.014);
                let l = rng.unit();
                let tip =
                    base + wind + axis * (0.14 - 0.12 * l) + Vec3::Y * (height * (0.46 + 0.62 * l));
                self.face(
                    [base - side, base + side, tip],
                    core,
                    [0.065, 0.18, rng.range(0.97, 1.46)],
                    2.7,
                );
            }
            if j % 3 != 0 {
                continue;
            }
            let head = foot + Vec3::Y * (height * 1.27) + wind;
            if flowering && j != 0 {
                self.face(
                    [foot - Vec3::X * 0.009, foot + Vec3::X * 0.009, head],
                    core,
                    [0.2, 0.31, 1.13],
                    2.3,
                );
                for k in 0..4 {
                    let angle = phase + k as f32 * std::f32::consts::FRAC_PI_2;
                    let v = Vec3::new(angle.cos(), 0., angle.sin());
                    let side = v.cross(Vec3::Y) * 0.016;
                    let rim = head + v * rng.range(0.024, 0.039) + Vec3::Y * 0.012;
                    self.face(
                        [head, rim - side, rim + side],
                        Vec3::new(0.83, 0.80, 0.59),
                        [0.64, 1.03, 0.91],
                        2.3,
                    );
                }
            } else {
                self.panicle(foot, head, Vec3::new(0.59, 0.56, 0.33), 0.013);
            }
        }
    }

    fn gravel(&mut self, rng: &mut Stream) {
        let vein = Vec3::new(0.332, 0.349, 0.36)
            .lerp(Vec3::new(0.547, 0.461, 0.357), rng.unit());
        let pivot = rng.range(-0.158, 0.158);
        for (i, radius) in [0.143, 0.102, 0.076, 0.053, 0.036].into_iter().enumerate() {
            let reach = 0.139 + 0.058 * i as f32;
            let stone = Vec3::new(
                pivot + rng.range(-reach, reach),
                -radius * rng.range(0.082, 0.209),
                rng.range(-0.146, 0.146),
            );
            let axes = Vec3::new(1.17, rng.range(0.54, 0.86), 0.76) * radius;
            self.stone(
                stone,
                axes,
                rng.range(-0.13, 0.22),
                vein * rng.range(0.69, 1.16),
                rng,
            );
        }
    }

    fn fronds(&mut self, rng: &mut Stream) {
        let leaf = Vec3::new(0.31, 0.46, 0.24);
        for x in [-0.30, 0.12, 0.35] {
            let base = Vec3::new(x, -0.032, rng.range(-0.095, 0.12));
            for j in 0..4 {
                let angle = 1.56 * j as f32 + rng.range(-0.4, 0.4);
                let dir = Vec3::new(angle.cos(), 0., angle.sin());
                let length = rng.range(0.15, 0.257);
                let end = base + dir * length + Vec3::Y * rng.range(0.092, 0.20);
                let tint = leaf * rng.range(0.81, 1.19);
                self.blade(base, end, 0.033, tint);
                for step in [0.45, 0.68] {
                    let node = base.lerp(end, step) + Vec3::Y * 0.027;
                    let side = dir.cross(Vec3::Y) * ((1. - step) * 0.143);
                    for edge in [-side, side] {
                        let point = node + edge + dir * 0.047 + Vec3::Y * 0.016;
                        self.face(
                            [node, node + dir * 0.055, point],
                            tint,
                            [0.52, 0.85, 1.06],
                            1.43,
                        );
                    }
                }
            }
        }
    }

    fn litter(&mut self, rng: &mut Stream) {
        // A fork and its broken sprays, below the ferns. Not a second log.
        let bark = Vec3::new(0.34, 0.26, 0.19);
        let middle = Vec3::new(-0.12, 0.036, 0.);
        for (x, z, width) in [
            (-0.50, 0., 0.056),
            (0.47, 0.16, 0.049),
            (0.25, -0.24, 0.037),
        ] {
            let end = Vec3::new(x, 0.008, z + rng.range(-0.05, 0.05));
            let side = (end - middle).cross(Vec3::Y).normalize() * width;
            let root = middle - 0.044 * Vec3::Y;
            self.face([middle, root + side, end], bark, [1.29, 0.5, 0.92], 0.);
            self.face([middle, end, root - side], bark, [1.35, 0.86, 0.47], 0.);
            for _ in 0..7 {
                let p = middle.lerp(end, rng.range(0.34, 0.93)) - Vec3::Y * 0.021;
                let q = p + Vec3::new(
                    rng.range(-0.135, 0.105),
                    rng.range(0.012, 0.047),
                    rng.range(-0.14, 0.14),
                );
                let needles = Vec3::new(0.39, 0.385, 0.22) * rng.range(0.73, 1.18);
                self.blade(p, q, 0.034, needles);
            }
        }
    }

    fn stone(&mut self, centre: Vec3, radius: Vec3, tilt: f32, shade: Vec3, rng: &mut Stream) {
        let crown = centre + Vec3::Y * radius.y;
        let rim: [Vec3; 6] = std::array::from_fn(|i| {
            let t = i as f32 * std::f32::consts::FRAC_PI_3 + rng.range(-0.22, 0.22);
            let edge = Vec3::new(t.cos(), rng.range(0.46, 0.78), t.sin()) * radius;
            centre + Vec3::new(edge.x, edge.y + tilt * edge.z, edge.z)
        });
        // Each crest tips into the worn shoulder. Share the *direction*
        // across the six cuts without welding the shaded lower rim to it.
        let worn = |p: Vec3| {
            let local = (p - centre) / radius;
            Vec3::new(local.x * 0.52, 1., local.z * 0.79 - tilt).normalize().to_array()
        };
        let foot = |v: Vec3| (v + (v - centre) * 0.085).with_y(-0.037);
        for i in 0..6 {
            let a = rim[i];
            let b = rim[(i + 1) % 6];
            let tone = rng.range(0.88, 1.15);
            let top = [crown, b, a];
            let first = self.normals.len();
            self.face(top, shade, [1.09, 0.91 * tone, tone], 0.);
            self.normals[first..].copy_from_slice(&top.map(worn));
            self.face([a, b, foot(a)], shade, [0.73, 0.71, 0.26], 0.);
            self.face([b, foot(b), foot(a)], shade, [0.71, 0.29, 0.26], 0.);
        }
    }

    fn stones(&mut self, shale: bool, rng: &mut Stream) {
        let tint = if shale {
            Vec3::new(0.51, 0.35, 0.245)
        } else {
            Vec3::new(0.32, 0.36, 0.345)
        };
        let z = rng.range(-0.04, 0.04);
        if shale {
            self.stone(
                Vec3::new(-0.14, 0., z),
                Vec3::new(0.35, 0.095, 0.17),
                0.18,
                tint,
                rng,
            );
            self.stone(
                Vec3::new(-0.15, 0.044, z + 0.043),
                Vec3::new(0.291, 0.087, 0.127),
                0.16,
                tint * 1.04,
                rng,
            );
            self.stone(
                Vec3::new(0.26, 0., z + 0.056),
                Vec3::new(0.235, 0.071, 0.125),
                0.14,
                tint * 0.86,
                rng,
            );
        }
        let count = if shale { 2 } else { 5 };
        for k in 0..count {
            let x = (k as f32 + 0.5) / count as f32 - 0.5 + rng.range(-0.064, 0.064);
            let offset = if shale {
                -0.18
            } else {
                rng.range(-0.136, 0.135)
            };
            let size = rng.range(0.54, 1.15)
                * if shale {
                    0.70
                } else if k == 2 {
                    2.1
                } else {
                    1.
                };
            let shade = tint * rng.range(0.76, 1.18);
            self.stone(
                Vec3::new(x, 0., offset),
                Vec3::new(0.134, 0.087, 0.094) * size,
                0.,
                shade,
                rng,
            );
        }
    }
}

pub(super) fn mesh(form: Form, variant: u8, winter: bool) -> Mesh {
    let mut brush = Brush::default();
    let mut rng = Stream(0x4908_16ce ^ u32::from(variant).wrapping_mul(0x3e47_92ad));
    match form {
        Form::Yarrow => brush.yarrow(&mut rng, !winter && variant == 0),
        Form::Umbel | Form::Sage | Form::Reedmace => brush.sprays(form, &mut rng, winter),
        Form::Gravel => brush.gravel(&mut rng),
        Form::Bracken => brush.fronds(&mut rng),
        Form::Litter => brush.litter(&mut rng),
        Form::Shingle | Form::Shale => brush.stones(form == Form::Shale, &mut rng),
        _ => brush.grasses(form, &mut rng),
    }
    if winter {
        for (colour, p) in brush.colours.iter_mut().zip(&brush.points) {
            let frost = (p[1] * 2.8).clamp(0.12, 0.58);
            *colour = Vec4::from(*colour)
                .lerp(Vec4::new(0.46, 0.51, 0.62, 1.), frost)
                .to_array();
        }
    }
    let mut mesh = Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, brush.points)
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, brush.normals)
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, brush.colours);
    if form.bends() {
        // Bevy's standard fragment stage expects UV0 whenever UV1 is present.
        mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0f32; 2]; brush.weights.len()]);
        mesh.insert_attribute(Mesh::ATTRIBUTE_UV_1, brush.weights);
    }
    mesh
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_wind_stage_gets_both_uv_sets_and_ground_cover_stays_low() {
        for form in [
            Form::Bracken,
            Form::Litter,
            Form::Rush,
            Form::Shingle,
            Form::Shale,
            Form::Sedge,
            Form::Feather,
            Form::Plume,
            Form::Yarrow,
            Form::Umbel,
            Form::Sage,
            Form::Reedmace,
            Form::Gravel,
        ] {
            for i in 0..5 {
                let m = mesh(form, i, false);
                assert_eq!(m.contains_attribute(Mesh::ATTRIBUTE_UV_0), form.bends());
                assert_eq!(m.contains_attribute(Mesh::ATTRIBUTE_UV_1), form.bends());
                assert!((3..=300).contains(&m.count_vertices()));
                let Some(bevy::mesh::VertexAttributeValues::Float32x3(p)) =
                    m.attribute(Mesh::ATTRIBUTE_POSITION)
                else {
                    panic!("missing points")
                };
                assert!(p.iter().all(|[x, y, z]| x.abs() < 0.82
                    && z.abs() < 0.54
                    && (-0.09..0.45).contains(y)));
            }
        }
    }
}
