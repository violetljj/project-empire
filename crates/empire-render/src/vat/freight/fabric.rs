//! A bale is seven bevelled solids. The first is the bolt of cloth;
//! the other six form the two lashings. Do not stretch the weave onto
//! rope, ash ribs or brass. All charts are in convoy-workshop/caravans.py.
use crate::vat::stride::MASK;
use bevy::{mesh::VertexAttributeValues as V, prelude::*};

type Cut = [u8; 4];

fn byte(t: f32) -> u8 {
    (t * 255.).round() as u8
}

fn bale(p: &[[f32; 3]], masks: &mut [Cut]) {
    let (lo, hi) = p[..48].iter().fold(
        (Vec3::splat(f32::INFINITY), Vec3::splat(f32::NEG_INFINITY)),
        |(lo, hi), &pt| (lo.min(pt.into()), hi.max(pt.into())),
    );
    let size = hi - lo;
    if size.min_element() < 0.09 || !(0.39..0.55).contains(&size.x) {
        return;
    }
    let local = |i: usize| (Vec3::from(p[i]) - lo) / size;
    // Top straps at 17% and 83% of the width, then down each side.
    for (strap, u) in [(48, 0.17), (192, 0.83)] {
        if !(strap..strap + 48).all(|i| {
            let pt = local(i);
            (pt.x - u).abs() < 0.04 && (pt.y - 1.).abs() < 0.08
        }) {
            return;
        }
    }
    for (i, mask) in masks[..48].iter_mut().enumerate() {
        let [x, y, z] = local(i).to_array().map(byte);
        *mask = [238, x, y, z];
    }
}

fn awning(p: &[[f32; 3]], masks: &mut [Cut], half: f32, rear: f32, nose: f32) {
    // Give the two skins and the four strips of edging identical coordinates.
    if p.iter().any(|&[x, y, z]| {
        x.abs() > half + 0.001 || !(0.79..1.05).contains(&y) || z < rear - 0.001 || z > nose + 0.001
    }) {
        return;
    }
    for (&[x, _, z], m) in p.iter().zip(masks) {
        let u = (z - rear) / (nose - rear);
        let v = (x / half).clamp(-1., 1.).acos() / std::f32::consts::PI;
        *m = [239, byte(u), byte(v), ((nose - rear) * 128.).round() as u8];
    }
}

fn waymarker(p: &[[f32; 3]], masks: &mut [Cut]) {
    // Two 13x3 faces, one millitile apart. Use the fleet's short pennon
    // cut. Socket and finial precede the two skins and remain untouched.
    let top = p.iter().map(|v| v[1]).fold(f32::NEG_INFINITY, f32::max);
    let a = p.iter().map(|v| v[2]).fold(f32::NEG_INFINITY, f32::max);
    let length = a - p.iter().map(|v| v[2]).fold(f32::INFINITY, f32::min);
    if (0.22..0.27).contains(&length)
        && p.iter()
            .all(|v| (-0.36..-0.24).contains(&v[0]) && (0.77..1.09).contains(&v[1]))
    {
        for (m, &[_, y, z]) in masks.iter_mut().zip(p) {
            let u = (a - z) / length;
            let v = (top - y - 0.042 * u * u) / 0.16;
            *m = [247, byte(u), byte(v), (length * 128.).round() as u8];
        }
    }
}

pub(in crate::vat) fn stitch(source: &Mesh, mesh: &mut Mesh) {
    let (Some(V::Float32x3(p)), Some(V::Uint8x4(masks))) = (
        source.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute_mut(MASK),
    ) else {
        return;
    };
    let n = p.len();
    if masks.len() != n {
        return;
    }
    let (start, bolts) = match n {
        19462 => (18668, 2),
        18866 => {
            awning(
                &p[17354..18036],
                &mut masks[17354..18036],
                0.369,
                -1.122,
                -0.162,
            );
            (18036, 2)
        }
        19562 => {
            awning(
                &p[17200..17882],
                &mut masks[17200..17882],
                0.352,
                -1.060,
                -0.582,
            );
            (17882, 5)
        }
        14562 => (8070, 2),
        20977 => (20268, 1),
        _ => (0, 0),
    };
    for i in 0..bolts {
        let a = start + 336 * i;
        bale(&p[a..a + 336], &mut masks[a..a + 336]);
    }
    if matches!(n, 20977 | 20108 | 17399) {
        waymarker(&p[n - 78..], &mut masks[n - 78..]);
    }
}

#[test]
fn wrapping_stops_at_the_cords_and_an_unknown_chest_stays_bare() {
    let mut points = [[0.; 3]; 336];
    let mut masks = [[0; 4]; 336];
    points[3] = [0.5, 0.2, 0.32];
    bale(&points, &mut masks);
    assert!(masks.iter().all(|m| m[0] == 0));
    points[48..96].fill([0.085, 0.2, 0.]);
    points[192..240].fill([0.415, 0.2, 0.]);
    bale(&points, &mut masks);
    assert_eq!(masks[3], [238, 255, 255, 255]);
    assert!(masks[48..].iter().all(|m| m[0] == 0));
}
