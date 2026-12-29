//! A tileable bed of bent grass and chipped aggregate between the scanned
//! pores and the actual tufts. The three linear channels ride on the noise
//! lattice, so neither the draw list nor the material bindings grow.
use super::add_mip_chain;
use bevy::{
    asset::RenderAssetUsages,
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
};

const SIDE: u32 = 1024;
const BIAS: u32 = 128;
// The high octaves need all 1024 noise corners. The grass pattern is
// warped in world space, so four quadrants can share one painted page.
const PAGE: u32 = SIDE / 2;

// Mirror terrain.wesl::hash at the original signed grid points. This
// channel is always gathered at level zero, never averaged into the others.
fn corner(i: u32) -> u8 {
    let x = (i % SIDE).wrapping_sub(BIAS);
    let y = (i / SIDE).wrapping_sub(BIAS);
    let mut h = x.wrapping_mul(0x9e37_79b9) ^ y.wrapping_mul(0x85eb_ca6b);
    h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
    h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
    let value = (h ^ (h >> 16)) as f32 * (1.0 / 4_294_967_296.0);
    (value * 255.).round() as u8
}

struct Brush(u32);
impl Brush {
    fn unit(&mut self) -> f32 {
        self.0 = self.0.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.0 >> 8) as f32 * (1. / 16_777_216.)
    }

    fn offset(&mut self) -> Vec2 {
        Vec2::new(self.unit(), self.unit()) - Vec2::splat(0.5)
    }
}

fn index(x: i32, y: i32) -> usize {
    let wrap = |v: i32| (v as u32 & (PAGE - 1)) as usize;
    wrap(y) * PAGE as usize + wrap(x)
}

// Grey at the sides, dark at the root, a twist in the taper. Stamp
// across wrap seams. Roots share a patch colour, not a repeated tuft.
fn leaf(pixels: &mut [[u8; 4]], root: Vec2, ray: Vec2, breadth: f32, dry: f32) {
    let along = ray / ray.length_squared();
    let across = ray.normalize().perp() / breadth;
    let bound = 1.35 * breadth;
    let lo = (root.min(root + ray) - bound).floor().as_ivec2();
    let hi = (root.max(root + ray) + bound).ceil().as_ivec2();
    for j in lo.y..=hi.y {
        for i in lo.x..=hi.x {
            let p = Vec2::new(i as f32, j as f32) - root;
            let t = p.dot(along);
            if !(0.0..=1.0).contains(&t) {
                continue;
            }
            let side = p.dot(across) - 0.31 * (4. * t * (1. - t));
            let coverage = (breadth * (1.0 - 0.78 * t - side.abs()) + 0.5).clamp(0., 1.);
            if coverage == 0. {
                continue;
            }
            let blade = 59. + t * 168. + 24. * side;
            let dst = &mut pixels[index(i, j)];
            for (c, value) in [(1, blade), (2, dry * (65. + 190. * t))] {
                dst[c] = (dst[c] as f32 * (1. - coverage) + value * coverage) as u8;
            }
        }
    }
}

// A fractured shoulder and a recessed edge, not a positive white dot.
// The live sun will choose which of the two slopes catches the light.
fn chip(pixels: &mut [[u8; 4]], centre: Vec2, r: f32, twist: f32, lift: f32) {
    let n = (1.5 * r + 1.) as i32;
    let centre = centre.round().as_ivec2();
    for j in -n..=n {
        for i in -n..=n {
            let x = (i as f32 - j as f32 * twist) / r;
            let y = (j as f32 + i as f32 * twist) / r * 1.29;
            let d = x
                .abs()
                .max(y.abs())
                .max(0.67 * (x + y).abs())
                .max(0.79 * (x - y).abs());
            if d > 1.42 {
                continue;
            }
            let cap = (1. - d) * 6.;
            let seam = (1.42 - d) * 3.8;
            let value =
                (cap.clamp(0., 1.) * (1.22 + x * 0.2 - 0.12 * y) - 0.47 * seam.min(1.)) * lift;
            pixels[index(centre.x + i, centre.y + j)][3] = (115. + value * 134.) as u8;
        }
    }
}

pub(super) fn lattice() -> Image {
    let mut pixels = vec![[0, 120, 32, 115]; (PAGE * PAGE) as usize];
    let mut rng = Brush(0x511d_48a1);
    for _ in 0..1175 {
        let root = rng.offset() * PAGE as f32;
        let wind = Vec2::new(-0.3, 0.7) + rng.offset() * 1.74;
        let dry = rng.unit().powi(3);
        let size = 0.58 + rng.unit() * 0.67;
        for _ in 0..10 {
            let direction = (wind + 2.35 * rng.offset()).normalize_or(Vec2::Y);
            let origin = root + rng.offset() * 15. * size;
            let ray = direction * (7. + 13. * rng.unit()) * size;
            leaf(&mut pixels, origin, ray, 0.83 + rng.unit() * 1.51, dry);
        }
    }
    for _ in 0..325 {
        let p = rng.offset() * PAGE as f32;
        let span = 21. + 58. * rng.unit();
        for _ in 0..9 {
            let point = p + rng.offset() * span;
            let r = 1.5 + rng.unit().powi(2) * 5.;
            chip(
                &mut pixels,
                point,
                r,
                rng.unit() - 0.5,
                0.44 + 0.56 * rng.unit(),
            );
        }
    }
    let rgba: Vec<_> = (0..SIDE * SIDE)
        .map(|i| {
            let [_, blade, dry, chip] = pixels[index((i % SIDE) as i32, (i / SIDE) as i32)];
            [corner(i), blade, dry, chip]
        })
        .collect();
    let mut image = Image::new(
        Extent3d {
            width: SIDE,
            height: SIDE,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        rgba.into_flattened(),
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    add_mip_chain(&mut image);
    image
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crossed_edges_do_not_overwrite_the_corner_hash() {
        let mut bed = vec![[70, 120, 32, 115]; (PAGE * PAGE) as usize];
        leaf(&mut bed, Vec2::new(-4., 0.), Vec2::new(9., 0.), 2., 1.);
        chip(&mut bed, Vec2::ZERO, 3., 0., 1.);
        for x in [-1, 0, 1] {
            let [noise, green, straw, stone] = bed[index(x, 0)];
            assert_eq!(noise, 70);
            assert_ne!(green, 120);
            assert!(straw > 32 && stone > 115);
            assert_eq!(index(x, 0), index(x + PAGE as i32, PAGE as i32));
        }
        assert_eq!(corner(BIAS * (SIDE + 1)), 0);
    }
}
