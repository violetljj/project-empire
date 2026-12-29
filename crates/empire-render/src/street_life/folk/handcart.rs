//! A receiving porter backs the incoming lot under the arcade. The hand
//! points and soles belong to the same distance clock as the two wheels.
use super::{
    BRASS, Frame, HIDE, INK, Kit, Pose, Quat, Role, TAU, Vec3, WOOD, arms, finish, legs, quad, rod,
    shade, wardrobe, work,
};
use bevy::prelude::Mesh;

const R: f32 = 0.56 / std::f32::consts::PI;
const IRON: [f32; 3] = [0.092, 0.078, 0.063];
pub(crate) const KEYS: usize = 20;
// Six spokes per stride. The longer push needs a slightly lower hip so
// an outstretched boot still reaches the cobbles with two 0.165 links.
pub(crate) const PUSH: f32 = 0.672;

fn wheel(k: &mut Kit, x: f32, angle: f32) {
    let hub = Vec3::new(x, R, 0.02);
    let axis = Vec3::X * x.signum();
    let spoke = |i: usize| {
        let (s, c) = (angle + TAU * i as f32 / 20.).sin_cos();
        Vec3::new(0., c, s)
    };
    // A stride is six tenths of a turn. Ten spokes and twenty felloe facets
    // put the first timber exactly over the last at the loop seam.
    for i in 0..20 {
        let a = spoke(i);
        let b = spoke(i + 1);
        let outer = hub + a * R;
        let next = hub + b * R;
        let t = Vec3::X * 0.018;
        let inner = outer - a * 0.024;
        let finish = next - b * 0.024;
        quad(k, [outer - t, next - t, next + t, outer + t], IRON);
        quad(k, [inner + t, finish + t, finish - t, inner - t], HIDE);
        quad(k, [inner + t, outer + t, next + t, finish + t], WOOD);
        quad(k, [inner - t, finish - t, next - t, outer - t], WOOD);
        if i % 2 == 0 {
            rod(k, hub, inner, 0.014, shade(WOOD, 1.32));
        }
    }
    k.dowel(
        hub - axis * 0.024,
        hub + axis * 0.032,
        0.039,
        0.035,
        Vec3::from(HIDE),
    );
    k.dowel(
        hub + axis * 0.032,
        hub + axis * 0.045,
        0.023,
        0.021,
        Vec3::from(BRASS),
    );
}

fn platform(k: &mut Kit, t: f32) {
    let axle = Vec3::new(0.358, R, 0.02);
    k.dowel(axle.with_x(-0.358), axle, 0.027, 0.027, Vec3::from(IRON));
    for side in [-1., 1.] {
        let x = side * 0.243;
        wheel(k, 0.352 * side, t * TAU * 0.6);
        k.boxed([x, 0.38, 0.], [0.059, 0.059, 0.943], HIDE);
        for z in [-0.168, 0.211] {
            k.beam([x, R - 0.013, 0.02], [x, 0.368, z], 0.049, 0.045, WOOD);
        }
        k.boxed([x, R, 0.02], [0.067, 0.067, 0.084], IRON);
        k.beam(
            [x, 0.382, -0.264],
            [side * 0.145, 0.447, -0.613],
            0.038,
            0.033,
            WOOD,
        );
        let end = Vec3::new(side * 0.145, 0.447, -0.60);
        k.dowel(
            end - Vec3::Z * 0.075,
            end + Vec3::Z * 0.047,
            0.016,
            0.018,
            Vec3::from(HIDE),
        );
        k.boxed([x, 0.406, 0.47], [0.061, 0.069, 0.025], INK);
    }
    for i in 0..7 {
        let z = (i as f32 - 3.) * 0.134;
        k.boxed(
            [0., 0.429, z],
            [0.616, 0.042, 0.131],
            shade(WOOD, 1.25 - (i % 3) as f32 * 0.115),
        );
        // Flush nail heads over the two stringers; proud metal would
        // catch the bale runners as they slide off the wagon.
        for x in [-0.243, 0.243] {
            k.boxed([x, 0.4486, z], [0.014, 0.003, 0.015], INK);
        }
    }
    k.boxed([0., 0.463, -0.454], [0.632, 0.046, 0.036], HIDE);
    k.boxed([0., 0.463, 0.454], [0.632, 0.046, 0.036], HIDE);
}

pub(crate) fn barrow(key: usize, style: u8) -> Mesh {
    let mut k = Kit::default();
    let t = key as f32 / KEYS as f32;
    let sway = (t * TAU).sin();
    platform(&mut k, t);
    let style = super::super::STYLES[style as usize];
    let suit = wardrobe::Cloth::cut(style, Role::Carrier, 3);
    let pose = Pose {
        body: Frame {
            root: Vec3::new(-0.014 * sway, 0.317 + 0.016 * sway * sway, -0.831),
            q: Quat::from_rotation_x(0.153) * Quat::from_rotation_y(-0.063 * sway),
        },
        head: Quat::from_rotation_y(0.32 + 0.051 * sway) * Quat::from_rotation_x(0.054),
        hands: [-0.145, 0.145].map(|x| Vec3::new(x, 0.447, -0.60)),
        feet: [work::step(t, -1.), work::step((t + 0.5).fract(), 1.)]
            .map(|p| p.with_z(p.z * (PUSH / 0.56) - 0.831)),
    };
    legs(&mut k, &pose, &suit);
    wardrobe::dress(&mut k, &pose, &suit, Role::Carrier);
    arms(&mut k, &pose, &suit);
    wardrobe::head(&mut k, &pose, &suit, Role::Carrier, style, 3);
    let mut mesh = k.finish();
    finish(&mut mesh);
    mesh
}

#[test]
fn on_every_key_a_boot_is_planted_and_the_landing_plane_is_clear() {
    use bevy::mesh::VertexAttributeValues;
    for key in 0..KEYS {
        let mesh = barrow(key, 0);
        let Some(VertexAttributeValues::Float32x3(p)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)
        else {
            panic!("position stream")
        };
        assert!(
            p.iter().any(|&[_, y, z]| z < -0.60 && y.abs() < 0.001),
            "mid-air at {key}"
        );
        for &[x, y, z] in p {
            assert!(y >= -0.003, "below ground at {key}: {x} {y} {z}");
            if x.abs() <= 0.27 && z.abs() <= 0.432 {
                assert!(y <= 0.4502, "above deck at {key}: {x} {y} {z}");
            }
        }
    }
}
