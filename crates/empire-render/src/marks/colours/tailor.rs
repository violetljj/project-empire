use super::Cut;
use crate::architecture::Kit;
use bevy::mesh::{Indices, PrimitiveTopology, VertexAttributeValues};
use bevy::prelude::*;

const HEAD: f32 = 2.04;
// A fixed territorial post, above the pennon on an infantryman's back.
// HEAD remains the seam in the shared, animated cloth mesh.
const LAND_HOIST: f32 = 3.73;
const HEIGHT: f32 = 1.04;
const COLS: usize = 18;
const ROWS: usize = 10;

pub(super) fn fastening(rally: bool, scale: f32) -> (f32, Transform) {
    if rally {
        // The little white marker keeps its original size and socket.
        return (scale, Transform::IDENTITY);
    }
    let scale = scale * 1.34;
    let top = LAND_HOIST - HEAD * scale;
    let cloth = Transform::from_xyz(0., top, 0.).with_scale(Vec3::splat(scale));
    (1., cloth)
}

pub(super) fn staff(rally: bool) -> Mesh {
    let mut kit = Kit::default();
    let head = if rally { HEAD } else { LAND_HOIST };
    let bronze = [0.29, 0.122, 0.025];
    let brass = [0.94, 0.52, 0.118];
    let iron = [0.065, 0.052, 0.043];
    let walnut = [0.155, 0.055, 0.017];
    // A sheathed socket, not an area of effect. A short buried skirt
    // reaches into pitched soil and the joints between two bridge bays.
    for (y, bottom, top, h, tint) in [
        (-0.115, 0.176, 0.176, 0.173, iron),
        (0.058, 0.18, 0.138, 0.04, bronze),
        (0.098, 0.13, 0.081, 0.12, iron),
        (0.218, 0.086, 0.076, 0.036, brass),
        (0.254, 0.051, 0.037, head - 0.22, walnut),
        (0.36, 0.061, 0.06, 0.04, bronze),
        (head - HEIGHT - 0.04, 0.055, 0.063, 0.075, brass),
        (head - 0.038, 0.061, 0.069, 0.075, brass),
        (head + 0.037, 0.053, 0.044, 0.054, bronze),
        (head + 0.091, 0.044, 0.10, 0.065, brass),
        (head + 0.156, 0.10, 0.002, 0.187, brass),
    ] {
        kit.drum([0., y, 0.], bottom, top, h, 8, tint);
    }
    // Three gilt nails secure the leather lashing to the pole.
    let lash = if rally { 1. } else { 0.78 };
    for y in [head - 0.14 * lash, head - 0.52 * lash, head - 0.90 * lash] {
        kit.drum([0., y, 0.], 0.05, 0.05, 0.041, 8, bronze);
        kit.beam([0., y + 0.02, 0.039], [0., y + 0.02, 0.063], 0.035, 0.035, brass);
    }
    if !rally {
        treaty_standard(&mut kit, head, bronze, brass, iron);
    }
    kit.finish()
}

// The eight-sided seal and the split, gilded wings distinguish the regional
// post from a regiment's bearer. Leave the 0.56 progress channel uncovered.
fn treaty_standard(k: &mut Kit, top: f32, copper: [f32; 3], gold: [f32; 3], iron: [f32; 3]) {
    let jade = [0.026, 0.161, 0.166];
    let stone = [0.52, 0.415, 0.261];
    for (y, r, end, h, tint) in [
        (-0.17, 0.446, 0.446, 0.226, iron),
        (0.056, 0.436, 0.399, 0.046, stone),
        (0.102, 0.356, 0.339, 0.033, gold),
        (0.135, 0.31, 0.245, 0.15, jade),
        (0.285, 0.261, 0.258, 0.052, copper),
        (0.337, 0.229, 0.14, 0.084, stone),
        (0.421, 0.136, 0.078, 0.281, iron),
        (0.702, 0.102, 0.078, 0.057, gold),
        (top - 0.64, 0.078, 0.078, 0.42, copper),
    ] {
        k.drum([0., y, 0.], r, end, h, 8, tint);
    }
    for i in 0..8 {
        let (x,z) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
        k.beam([x*0.303,0.136,z*0.303],[x*0.217,0.314,z*0.217],0.039,0.036,gold);
    }
    for sign in [-1., 1.] {
        for j in 0..4 {
            let t = j as f32;
            let a = [sign*0.035, top-0.219+0.073*t, -0.10];
            let b = [sign*(0.29+0.051*t), top-0.103+0.115*t, -0.10];
            k.beam(a,b,0.073,0.042,if j==3 {gold} else {copper});
            k.beam([a[0],a[1],-0.078],[b[0],b[1],-0.078],0.019,0.017,gold);
        }
    }
    // Hanging tails are on the reverse side of the mast, not over the timer.
    for (i, len) in [1.17,0.87,0.59].into_iter().enumerate() {
        let x = -0.13 - i as f32 * 0.102;
        for j in 0..8 {
            let p = |u:f32, dx:f32| [x+dx-0.07*u,top-0.11-len*u,-0.103+0.051*(6.*u+i as f32).sin()];
            let t = j as f32/8.;
            let edge = if j==7 { 0. } else { 0.045 };
            k.face(&[p(t,-0.045),p(t+0.125,-edge),p(t+0.125,edge),p(t,0.045)],if j==0 || j==6 {gold} else {jade});
        }
    }
}

fn point(cut: Cut, u: f32, v: f32, t: f32) -> Vec3 {
    let war = cut == Cut::War;
    // The device lies on the broad, uncut part of the field. Only the
    // last third pulls back into the V of the swallowtail.
    let notch = (1. - (2. * v - 1.).abs()) * (3. * u - 2.).max(0.);
    let (length, drop, span) = match cut {
        Cut::Streamers => {
            // Two tapered leaves. Below the bridge of cloth, split at the
            // seam between UV rows 5 and 6. Both tips stay in the same wind.
            let (across, top) = if v <= 0.5 { (2. * v, true) } else { (2.5 * (1. - v), false) };
            let depth = across * (0.44 - 0.155 * u);
            let arrow = (2. * across - 1.).abs() * (2. * u - 1.).max(0.);
            (1.68 * u - 0.32 * arrow, if top { depth } else { 1. - depth }, 1.68)
        }
        Cut::Pennon => (1.57 * u, (v - 0.5) * (0.80 - 0.75 * u) + 0.43, 1.57),
        Cut::Fork | Cut::War => (1.46 * u - 0.345 * notch, v, 1.46),
    };
    // A wave arrives at the notch before the two tips. Driving all three
    // with the same UV would fold the short triangles back through the silk.
    let reach = length / span;
    let beat = if war { 6.7 } else { 4.15 };
    let gust = (t * 1.28 + 0.3).sin();
    let phase = reach * 8.6 - beat * t + 0.68 * v + 0.44 * gust;
    let (wave, slope) = phase.sin_cos();
    let ripple = (1.91 * phase - 0.9 * v + 1.2).sin();
    let fullness = if war { 0.145 } else { 0.098 };
    let fold = reach * (fullness + 0.022 * gust) * (wave + 0.26 * ripple);
    // Shorten the projected length as a fold takes up slack. The lower
    // edge lags behind the head; neither fastening translates in the wind.
    Vec3::new(
        0.018 + length - reach * (0.026 * wave.abs() + 0.015 * gust),
        HEAD - HEIGHT * drop - reach * (0.115 - 0.047 * slope + 0.016 * ripple),
        0.085 * length + fold + 0.046 * reach * (v * 4.4).sin(),
    )
}

pub(super) fn cloth(cut: Cut, now: f32) -> Mesh {
    let mut indices = Vec::with_capacity(COLS * ROWS * 6);
    let mut uv = Vec::new();
    for y in 0..=ROWS {
        for x in 0..=COLS {
            let a = uv.len() as u32;
            let b = a + COLS as u32 + 1;
            uv.push([x as f32 / COLS as f32, y as f32 / ROWS as f32]);
            let split = cut == Cut::Streamers && x >= 7 && y == 5;
            if x < COLS && y < ROWS && !split {
                indices.extend([a, b, a + 1, a + 1, b, b + 1]);
            }
        }
    }
    let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0_f32; 3]; uv.len()])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv)
        .with_inserted_indices(Indices::U32(indices));
    billow(&mut mesh, cut, now);
    mesh
}

pub(super) fn billow(mesh: &mut Mesh, cut: Cut, now: f32) {
    if let Some(VertexAttributeValues::Float32x3(positions)) = mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION) {
        for (i, p) in positions.iter_mut().enumerate() {
            let u = (i % (COLS + 1)) as f32 / COLS as f32;
            let v = (i / (COLS + 1)) as f32 / ROWS as f32;
            *p = point(cut, u, v, now).to_array();
        }
        mesh.compute_area_weighted_normals();
    }
}

#[test]
fn the_socket_and_the_head_stay_put_during_a_takeover() {
    assert_eq!(fastening(true, 0.69), (0.69, Transform::IDENTITY));
    for (cut, scale) in [(Cut::Fork, 0.73), (Cut::Fork, 0.89), (Cut::War, 1.), (Cut::Streamers, 0.98)] {
        let (mast, local) = fastening(false, scale);
        assert_eq!(mast, 1.);
        let top = local.transform_point(point(cut, 0., 0., 0.));
        assert!((top.y - LAND_HOIST).abs() < 1e-5);
        assert!(top.x.abs() < 0.025 && top.z == 0.);
    }
    for (rally, height) in [(true, HEAD), (false, LAND_HOIST)] {
        let mesh = staff(rally);
        let vertices = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
        assert!(vertices.iter().any(|p| p[1] < 0.));
        let end = vertices.iter().map(|p| p[1]).fold(0., f32::max);
        assert!((end - height - 0.343).abs() < 1e-5);
    }
}

#[test]
fn an_infantry_standard_at_the_post_no_longer_covers_the_timer() {
    let up = Transform::from_translation(crate::look::CAMERA_OFFSET).looking_at(Vec3::ZERO, Vec3::Y).up().as_vec3();
    let turn = Quat::from_rotation_y(std::f32::consts::FRAC_PI_4);
    // At rest, the infantry socket and pole top are 0.29 and 1.46 tiles
    // respectively. Test the full timer, not the extreme tips of the silk.
    let clearance = up.y * (0.29 + 1.46);
    let (_, local) = fastening(false, 0.98);
    for i in 0..90 {
        for u in [0.10, 0.215, 0.335] {
            for v in [0.16, 0.5, 0.84] {
                let point = point(Cut::Streamers, u, v, i as f32 * 0.105);
                assert!(up.dot(turn * local.transform_point(point)) > clearance + 0.05);
            }
        }
    }
}

#[test]
fn a_large_gap_is_visible_between_the_two_raising_streamers() {
    let ribbons = cloth(Cut::Streamers, 0.);
    let index = ribbons.indices().unwrap();
    assert_eq!(index.len(), (ROWS * COLS - (COLS - 7)) * 6);
    for step in 0..90 {
        let edge = |v| point(Cut::Streamers, 0.91, v, step as f32 * 0.105);
        assert!(edge(0.50).y > edge(0.60).y + 0.33);
        assert!(edge(0.20).x > edge(0.).x + 0.15);
    }
}

#[test]
fn cloth_keeps_its_hoist_and_never_turns_inside_out() {
    for cut in [Cut::Fork, Cut::War, Cut::Pennon, Cut::Streamers] {
        let mut mesh = cloth(cut, 0.);
        let mut last = Vec3::ZERO;
        let indices = mesh.indices().unwrap().iter().collect::<Vec<_>>();
        for step in 0..120 {
            let t = step as f32 * 0.095;
            billow(&mut mesh, cut, t);
            let ps = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
            for (i, row) in ps.as_chunks::<{ COLS + 1 }>().0.iter().enumerate() {
                assert_eq!(row[0], point(cut, 0., i as f32 / ROWS as f32, 0.).to_array());
            }
            for tri in indices.as_chunks::<3>().0 {
                let [a, b, c] = tri.map(|i| Vec3::from(ps[i]));
                assert!((b - a).cross(c - a).z > 0.);
            }
            let tip = Vec3::from(ps[COLS]);
            assert_ne!(last, tip);
            last = tip;
        }
    }
}
