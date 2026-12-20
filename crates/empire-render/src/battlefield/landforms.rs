//! Shared fields for the landscape painter. Computed once per map, from
//! public ground alone. No gameplay paths, unit positions or fog history.
//! Five sheets share one sampled texture slot (also on 16-slot adapters).
use bevy::prelude::*;
use bevy::render::render_resource::Extent3d;
use empire_contracts::map::{MapDocument, TerrainType};

pub(super) mod composition;
mod roads;
pub(super) mod runout;

// Odd: texel centres on the original tile centres remain exact samples.
const SCALE: usize = 3;
const LIMIT: f32 = 20.;

pub(super) fn engrave(map: &MapDocument, surface: &[u8]) -> (Extent3d, Vec<u8>) {
    let (w, h) = (map.width as usize, map.height as usize);
    let sheet = w * h * SCALE * SCALE * 4;
    let mut data = vec![0u8; sheet * 5];
    let (albedo, guides) = data.split_at_mut(sheet);
    let (relief, rest) = guides.split_at_mut(sheet);
    let (routes, art) = rest.split_at_mut(sheet);
    let (palette, sediment) = art.split_at_mut(sheet);
    let trail = roads::floodplain(map, surface);
    let surface = trail.as_deref().unwrap_or(surface);
    enlarge(w, h, surface, albedo);
    enlarge(w, h, &drainage(map, surface), relief);
    roads::draw(map, surface, routes);
    composition::compose(map, relief, palette);
    runout::stain(map, sediment);
    (
        Extent3d {
            width: (w * SCALE) as u32,
            height: (h * SCALE) as u32,
            depth_or_array_layers: 5,
        },
        data,
    )
}

// Four chamfer distances in tiles: water, woodland, outcrops, dirt. Slopes
// traced only on the dry side keep riverbanks distinct from high escarpments.
fn drainage(map: &MapDocument, surface: &[u8]) -> Vec<u8> {
    let w = map.width as usize;
    let mut field = Vec::with_capacity(map.terrain.len());
    let dry = |i: usize| !super::is_water(map.terrain[i]);
    let distance = |hit| if hit { 0. } else { LIMIT };
    for (i, &terrain) in map.terrain.iter().enumerate() {
        // The rock scan belongs to exposed escarpments, not to
        // every single playable contour on a grassy hillside.
        let rise = |j: usize| dry(j) && map.elevation[i].abs_diff(map.elevation[j]) >= 2;
        let edge = dry(i)
            && ((i % w > 0 && rise(i - 1))
                || (i % w + 1 < w && rise(i + 1))
                || (i >= w && rise(i - w))
                || (i + w < map.terrain.len() && rise(i + w)));
        field.push(Vec4::new(
            distance(!dry(i)),
            distance(surface[i * 4 + 1] >= 145),
            distance(terrain == TerrainType::Rock || edge),
            distance(terrain == TerrainType::Dirt),
        ));
    }
    carry(w, &mut field);
    field.reverse();
    carry(w, &mut field);
    // A compact blur suppresses the corners of a single-cell rock and
    // carries an inlet around the headland instead of echoing the grid.
    let bottom = map.height as usize - 1;
    let mut bytes = Vec::with_capacity(field.len() * 4);
    for i in (0..field.len()).rev() {
        let (x, y) = (i % w, i / w);
        let horizontal = |r: usize| {
            let start = r * w;
            (field[start + x.saturating_sub(1)] + field[start + x] * 2. + field[start + (x + 1).min(w - 1)])
                * 0.25
        };
        let d = (horizontal(y.saturating_sub(1)) + 2. * horizontal(y) + horizontal((y + 1).min(bottom))) * 0.25;
        bytes.extend(d.to_array().map(|v| (v * 255. / LIMIT).round() as u8));
    }
    bytes
}

fn carry(w: usize, field: &mut [Vec4]) {
    for i in 0..field.len() {
        let mut d = field[i];
        if i % w != 0 {
            d = d.min(field[i - 1] + 1.);
        }
        if i >= w {
            d = d.min(field[i - w] + 1.);
            if i % w != 0 {
                d = d.min(field[i - w - 1] + std::f32::consts::SQRT_2);
            }
            if i % w + 1 < w {
                d = d.min(field[i - w + 1] + std::f32::consts::SQRT_2);
            }
        }
        field[i] = d;
    }
}

fn enlarge(w: usize, h: usize, src: &[u8], out: &mut [u8]) {
    let start = |v: usize| v.saturating_sub(SCALE / 2);
    let axis = |v: usize, end: usize| {
        let i = start(v) / SCALE;
        (i, (i + 1).min(end - 1), start(v) % SCALE)
    };
    for (k, rgba) in out.as_chunks_mut::<4>().0.iter_mut().enumerate() {
        let (x, u, fx) = axis(k % (w * SCALE), w);
        let (y, v, fy) = axis(k / (w * SCALE), h);
        for (c, byte) in rgba.iter_mut().enumerate() {
            let at = |j: usize, i: usize| src[(j * w + i) * 4 + c] as usize;
            let row = |j| at(j, x) * (SCALE - fx) + at(j, u) * fx;
            *byte = ((row(y) * (SCALE - fy) + row(v) * fy + SCALE * SCALE / 2) / (SCALE * SCALE)) as u8;
        }
    }
}

#[test]
fn centres_and_banks_do_not_bleed_into_the_next_row() {
    let mut src = vec![0; 4 * 2 * 3];
    src[4] = 255;
    src[5 * 4 + 3] = 227;
    let mut fine = vec![0; src.len() * SCALE * SCALE];
    enlarge(2, 3, &src, &mut fine);
    let at = |x: usize, y: usize, c: usize| fine[(y * 6 + x) * 4 + c];
    assert_eq!(at(4, 1, 0), 255);
    assert_eq!(at(0, 2, 0), 0);
    assert_eq!(at(2, 1, 0), 85);
    assert_eq!(at(5, 8, 3), 227);
    let mut d = vec![Vec4::splat(LIMIT); 8];
    d[3] = Vec4::ZERO;
    carry(4, &mut d);
    assert_eq!(d[4].x, LIMIT);
    assert_eq!(d[7].x, 1.);
}
