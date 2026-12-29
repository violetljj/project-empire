use super::Cut;
use bevy::mesh::{Indices, PrimitiveTopology, VertexAttributeValues};
use bevy::prelude::*;

const HEAD: f32 = 2.04;
// A fixed territorial post, above the pennon on an infantryman's back.
// HEAD remains the seam in the shared, animated cloth mesh.
const LAND_HOIST: f32 = 3.73;
// Room for the deepest conflict swallowtail above the sundial.
const ZENITH_HOIST: f32 = 1.686;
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
    use super::heraldry::Foot;
    if rally { super::heraldry::post(HEAD, Foot::Rally) } else { super::heraldry::post(LAND_HOIST, Foot::Field) }
}

pub(super) fn deck() -> Mesh {
    super::heraldry::post(LAND_HOIST, super::heraldry::Foot::Deck)
}

pub(super) fn zenith() -> Mesh {
    super::heraldry::post(ZENITH_HOIST, super::heraldry::Foot::Zenith)
}

pub(super) fn raise_to_dial(cloth: &mut Transform) {
    cloth.translation.y += ZENITH_HOIST - LAND_HOIST;
}

pub(super) fn votive() -> Mesh {
    super::heraldry::post(LAND_HOIST, super::heraldry::Foot::Cup)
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
    // Physical X is the length of an actual cut thread. At the notch and
    // streamers, two vertices with the same u can be a palm's width apart.
    // Advance a pair of unit phasors instead of computing sin/cos inside
    // the quadrature loop; at most four such grids are built per frame.
    let reach = length / span;
    let beat = if war { 6.7 } else { 4.15 };
    let wind = (t * 1.105 - 0.29).sin();
    let gust = 0.58 + 0.28 * wind + 0.14 * (t * 1.988 + 0.41).sin();
    let full = (0.50 + 0.50 * gust) * if war { 1.14 } else { 1. };
    let veer = 0.093 + 0.125 * (2.26 * t + 0.5 * wind).sin();
    let gather = 0.173 * (11.4 * drop + 0.48).sin();
    let sag = -0.128 + 0.086 * gust;
    let step = reach * 0.125;
    let spin = |angle: f32| {
        let (s, c) = angle.sin_cos();
        Vec2::new(c, s)
    };
    let mut bow = spin(beat * t - 0.96 * drop + 0.5 * gust - 4.43 * step);
    let mut flutter = spin(1.69 * beat * t + 1.28 * drop - 7.91 * step);
    let rotate = spin(-8.86 * step);
    let turn = spin(-15.82 * step);
    // Most of the lifting force is common to the upper and lower edges.
    // Let the creases run diagonally without stretching the embroidered
    // lintel every time the two fork tips come level.
    let lift = spin(0.96 * (drop - 0.51));
    let mut thread = Vec3::ZERO;
    for i in 0..8 {
        let fade = (1. - (i as f32 + 0.5) * step * 3.85).max(0.);
        let fold = veer + full * (0.454 * bow.y + 0.172 * flutter.y) + gather * fade * fade;
        let rise = sag + 0.109 * full * bow.rotate(lift).x;
        thread += Vec3::new(1., rise, fold).normalize();
        bow = bow.rotate(rotate);
        flutter = flutter.rotate(turn);
    }
    Vec3::new(0.018, HEAD - HEIGHT * drop, 0.) + thread * (length * 0.125)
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
        // The silk lighting path needs a continuous second channel.
        // Previously only the much smaller street flags got transmitted light.
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, vec![[1f32, -1.]; uv.len()])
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
fn the_tower_and_the_fork_are_woven_in_the_same_inextensible_warp() {
    for cut in [Cut::Fork, Cut::War] {
        for j in 0..=ROWS {
            let v = j as f32 / ROWS as f32;
            let length = 1.46 - 0.345 * (1. - (2. * v - 1.).abs());
            for tick in 0..64 {
                let now = tick as f32 * 0.196;
                let mut p = point(cut, 0., v, now);
                let mut path = 0.;
                for i in 1..=COLS {
                    let q = point(cut, i as f32 / COLS as f32, v, now);
                    path += p.distance(q);
                    p = q;
                }
                assert!(
                    (path - length).abs() < length * 0.02,
                    "warp: {path} for {length}"
                );
            }
        }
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
