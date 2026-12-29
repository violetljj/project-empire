//! The last length of a snapped staff. The heavy hoist is pinned in the
//! dirt; only loose threads of the fly can still catch the valley breeze.
use super::*;
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};

const AXLE: f32 = -0.182;
const STRIPS: usize = 24;
const ROWS: usize = 28;

pub(super) fn pole(k: &mut Kit) {
    scuff(k, [0.118, AXLE + 0.026], 0.478, 0.114, DARK);
    scuff(k, [-0.517, -0.1], 0.235, 0.24, CHAR);
    // Turn the sockets and narrow cord bands in one indexed strip. The
    // bottom part has sheared off and rolled a little down the furrow.
    let mut section = |a: f32, b: f32, r: f32, ink: Rgb| {
        let mut previous = None;
        for x in [a, b] {
            let rim: [Vec3; 8] = std::array::from_fn(|i| {
                let (s, c) = (TAU * i as f32 / 8.).sin_cos();
                Vec3::new(x, 0.034 + r * c, AXLE - r * s)
            });
            previous = Some(k.cambium(rim, Vec3::X, 0., [Vec3::from(ink); 8], |t| [x, t], previous));
        }
    };
    section(-0.233, 0.563, 0.021, WOOD);
    for x in [-0.092, 0.14, 0.409] {
        section(x - 0.021, x + 0.022, 0.029, DARK);
        section(x - 0.015, x + 0.017, 0.031, GOLD);
        section(x + 0.001, x + 0.007, 0.032, SPLIT);
    }
    section(0.47, 0.59, 0.026, IRON);
    section(0.467, 0.489, 0.031, GOLD);
    section(0.562, 0.59, 0.03, GOLD);

    let rim = [
        [0.577, 0.036, AXLE],
        [0.634, 0.032, AXLE - 0.056],
        [0.794, 0.02, AXLE + 0.012],
        [0.623, 0.038, AXLE + 0.053],
    ];
    for i in 0..4 {
        let j = (i + 1) % 4;
        k.face(
            &[rim[j], rim[i], [0.631, 0.067, AXLE]],
            if i < 2 { STEEL } else { EDGE },
        );
        k.face(&[rim[i], rim[j], [0.631, 0.006, AXLE]], IRON);
    }
    k.beam([-0.762, 0.025, -0.08], [-0.35, 0.028, -0.132], 0.041, 0.042, WOOD);
    k.beam([-0.684, 0.024, -0.09], [-0.534, 0.023, -0.109], 0.047, 0.046, DARK);
    k.beam([-0.571, 0.024, -0.104], [-0.555, 0.024, -0.107], 0.051, 0.051, GOLD);
    for (a, b, w) in [
        ([-0.237, 0.033, AXLE], [-0.223, 0.034, AXLE], 0.037),
        ([-0.244, 0.031, -0.171], [-0.302, 0.022, -0.157], 0.014),
        ([-0.216, 0.046, -0.193], [-0.329, 0.039, -0.191], 0.012),
        ([-0.371, 0.03, -0.131], [-0.283, 0.013, -0.129], 0.023),
        ([-0.394, 0.022, -0.116], [-0.313, 0.009, -0.089], 0.01),
    ] {
        k.beam(a, b, w, w, SPLIT);
    }
}

// Tattered hem in *material* space. The two long rips shorten the
// pattern, never stretch the embroidery out to a disintegrating edge.
fn weave(i: usize, j: usize, breeze: f32) -> (Vec3, [f32; 2]) {
    let u = i as f32 / STRIPS as f32;
    let t = j as f32 / ROWS as f32;
    let rip = |at: f32, span: f32| (1. - (u - at).abs() / span).max(0.);
    let missing = 0.076
        + 0.198 * rip(0.292, 0.136)
        + 0.146 * rip(0.71, 0.112)
        + 0.058 * rip(0.51, 0.093)
        + 0.036 * (u * 49.2).sin();
    let v = t - t.powi(3) * missing;
    let grip = (-14. * v).exp();
    let ridge = 0.5 + 0.5 * (16.1 * u + 5.6 * v + (u * 6.2 - v * 4.3).sin()).sin();
    let crimp = (27. * u - 12.6 * v).cos();
    let slack = ((v - 0.54) * 2.2).clamp(0., 1.).powi(2) * (0.27 + 0.73 * crimp.abs());
    let flutter = 0.5 + 0.5 * (breeze - v * 6.5 + u * 3.7).sin();
    let lift = 0.009
        + 0.038 * grip
        + (1. - grip) * (0.029 * ridge.powi(2) + 0.008 * (crimp + 1.))
        + slack * (0.012 + 0.026 * flutter);
    let p = Vec3::new(
        -0.104 + 0.534 * u - v * (0.144 + 0.018 * (u * 6.8).sin()) + 0.005 * slack * flutter,
        lift,
        AXLE + 0.776 * v - slack * flutter * 0.013,
    );
    (p, [0.015625 + 0.46875 * v, 0.03125 + 0.9375 * u])
}

pub(super) fn drape(pole: &mut Mesh, frame: u8) {
    let phase = TAU * f32::from(frame) / f32::from(BREEZE);
    let stride = STRIPS + 1;
    let count = (ROWS + 1) * stride;
    let mut points = Vec::with_capacity(count);
    let mut uv = Vec::with_capacity(count);
    let mut colour = Vec::with_capacity(count);
    let mut triangles = Vec::with_capacity(6 * STRIPS * ROWS);
    for j in 0..=ROWS {
        for i in 0..=STRIPS {
            let (p, st) = weave(i, j, phase);
            let contact = (0.95 - p.y * 18.).clamp(0., 1.);
            let dirt = (0.05 + 0.32 * contact + 0.29 * (j as f32 / ROWS as f32).powi(6)).min(0.77);
            let stained = Vec3::ONE.lerp(Vec3::new(0.49, 0.33, 0.19), dirt);
            colour.push(stained.extend(1.).to_array());
            points.push(p.to_array());
            uv.push(st);
            if i > 0 && j > 0 {
                let d = (j * stride + i) as u32;
                let b = d - stride as u32;
                triangles.extend([b - 1, d - 1, d, b - 1, d, b]);
            }
        }
    }
    // Use shared normals through the folds, never one flat facet per
    // square of fabric. UV.x runs along the fly, not along the staff.
    let mut normals = Vec::with_capacity(count);
    let mut tangents = Vec::with_capacity(count);
    let p = |n: usize| Vec3::from(points[n]);
    for n in 0..count {
        let right = if n % stride == STRIPS { n } else { n + 1 };
        let left = if n.is_multiple_of(stride) { n } else { n - 1 };
        let along = (p(if n + stride < count { n + stride } else { n }) - p(if n >= stride { n - stride } else { n }))
            .normalize();
        normals.push(along.cross(p(right) - p(left)).normalize().to_array());
        tangents.push(along.extend(1.).to_array());
    }
    let silk = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colour)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv)
        .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, tangents)
        .with_inserted_indices(Indices::U32(triangles));
    pole.merge(&silk)
        .expect("one indexed PBR triangle list, matching Kit::finish");
}
