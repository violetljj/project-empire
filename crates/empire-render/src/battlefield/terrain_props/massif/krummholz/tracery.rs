//! A small cutout plate for the entire escarpment. Luminosity is a
//! multiplier of the local bud colour, never baked sunlight. Each blade
//! tapers to coverage zero; the same silhouette reaches the shadow pass.
use bevy::{
    asset::RenderAssetUsages,
    image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor},
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
};

const TILE: i32 = 128;
const SIDE: usize = 256;

struct Brush {
    page: Vec<[u8; 4]>,
    at: IVec2,
    seed: u32,
}
impl Brush {
    fn next(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.seed >> 8) as f32 / 16_777_216.
    }

    // Fan out from the centre rib, then put a tooth of light along one side.
    fn draw(&mut self, start: Vec2, end: Vec2, radius: f32, ink: f32) {
        let axis = end - start;
        let d = axis.length().max(0.01);
        let dir = axis / d;
        let l = (start.min(end) - radius - 1.)
            .floor()
            .as_ivec2()
            .max(IVec2::splat(1));
        let h = (start.max(end) + radius + 1.)
            .ceil()
            .as_ivec2()
            .min(IVec2::splat(TILE - 2));
        for y in l.y..=h.y {
            for x in l.x..=h.x {
                let delta = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) - start;
                let v = delta.dot(dir) / d;
                if !(-0.015..1.).contains(&v) {
                    continue;
                }
                let normal = delta.perp_dot(dir);
                let width = radius * (1.0 - v * v) * (0.62 + 1.41 * v);
                let a = (0.5 + width - normal.abs()).clamp(0., 1.);
                if a <= 0. {
                    continue;
                }
                let k = ((self.at.y + y) as usize) * SIDE + (self.at.x + x) as usize;
                let p = &mut self.page[k];
                let value = ink * (0.76 + 0.24 * v + 0.09 * normal / radius);
                let old = f32::from(p[3]) / 255.;
                let coverage = a + old * (1. - a);
                let c = (value * a + f32::from(p[0]) * old * (1. - a)) / coverage;
                *p = [
                    c as u8,
                    (c * 1.06) as u8,
                    (c * 0.94) as u8,
                    (coverage * 255.) as u8,
                ];
            }
        }
    }

    // A fir bough has finger-sized gaps between entire sprays, then
    // smaller ones between the needles. Painting fifty overlapping teeth
    // on one broad blade fills both types of gap at the first mip level.
    fn comb(&mut self, larch: bool) {
        let root = Vec2::new(64., 0.5);
        let head = Vec2::new(if larch { 67. } else { 61. }, 126.);
        let pairs = if larch { 6 } else { 7 };
        self.draw(root, head, 3.9, 104.);
        for hand in [-1., 1.] {
            for i in 0..pairs {
                let t = (i as f32 + 0.64 * self.next()) / pairs as f32;
                let pivot = root.lerp(head, 0.063 + 0.827 * t);
                let span = (0.68 + 0.31 * self.next()) * (1. - 0.74 * t * t);
                let rise = (14. + 17. * self.next() + t * 16.).min(121. - pivot.y);
                let tip = pivot + Vec2::new(51. * span * hand, rise);
                let rib = (tip - pivot).normalize();
                let perpendicular = rib.perp() * hand;
                let value = 134. + 71. * self.next();
                self.draw(pivot, tip, if larch { 2.18 } else { 2.68 }, value * 0.74);
                // Keep the rachis dark, and leave the very end of every
                // needle free. Larches have a few light, tufted ends.
                let teeth = if larch { 8 } else { 11 };
                for j in 0..teeth {
                    let u = (j as f32 + 0.82 * self.next()) / teeth as f32;
                    let side = if j % 2 == 0 { 1. } else { -1. };
                    let at = pivot.lerp(tip, 0.13 + 0.74 * u);
                    let axis = rib * (0.48 + 0.61 * self.next())
                        + perpendicular * side * (0.87 - 0.54 * u);
                    let length = (8.5 + 6.9 * self.next()) * (1. - 0.43 * u);
                    let distal = at + axis * length;
                    let edge = distal.clamp(Vec2::splat(2.), Vec2::splat(125.));
                    let fresh = value * (0.8 + 0.51 * self.next() + u * 0.24);
                    self.draw(at, edge, 1.38 + 0.48 * u, fresh);
                    if (j + i) % 3 == 1 {
                        let fork = edge - axis * 3.1 + perpendicular * side * 3.78;
                        self.draw(at.lerp(edge, 0.21), fork, 1.19, fresh * 0.78);
                    }
                }
                self.draw(pivot.lerp(tip, 0.61), tip + rib * 4.2, 1.67, value * 1.14);
            }
        }
        // Peg the leading shoot. A small opaque heart also supplies the
        // bole at (64,64) without a separate texture or a masked trunk.
        self.draw(Vec2::new(64., 53.), Vec2::new(64., 77.), 3.7, 133.);
        self.draw(root.lerp(head, 0.754), head, 3.1, 232.);
    }

    fn spray(&mut self, species: usize) {
        self.at = IVec2::new((species % 2) as i32, (species / 2) as i32) * TILE;
        if species < 2 {
            self.comb(species == 1);
            return;
        }
        let root = Vec2::new(64., 1.);
        let head = Vec2::new(63., 126.);
        let n = if species == 2 { 7 } else { 11 };
        self.draw(root, head, 3.55, 148.);
        for hand in [-1., 1.] {
            for i in 0..n {
                let t = (i as f32 + self.next() * 0.57) / n as f32;
                let foot = root.lerp(head, 0.028 + 0.86 * t);
                let span = (0.66 + 0.32 * self.next()) * (1. - 0.78 * t * t);
                let rise = (16. + 24. * self.next()).min(122. - foot.y);
                let tip = foot + Vec2::new(hand * span * 56., rise);
                let width = if species == 2 { 9.4 } else { 5.6 };
                let light = 159. + 71. * self.next();
                self.draw(foot, tip, width, light);
                let teeth = 4;
                for j in 0..teeth {
                    let a = (j as f32 + self.next() * 0.88) / teeth as f32;
                    let p = foot.lerp(tip, a * 0.91 + 0.07);
                    let sign = if (i + j) % 2 == 0 { 1. } else { -1. };
                    let shift = Vec2::new(
                        hand * (2. + 10. * self.next()),
                        6. + 13. * self.next() * sign,
                    );
                    let end =
                        (p + shift * (0.96 - a * 0.46)).clamp(Vec2::splat(3.), Vec2::splat(125.));
                    let breadth = 4.65;
                    let glint = light * (0.84 + 0.39 * self.next());
                    self.draw(p, end, breadth, glint);
                }
            }
        }
        self.draw(root.lerp(head, 0.57), head, 4.05, 221.);
    }
}

pub(super) fn paint() -> Image {
    let mut brush = Brush {
        page: vec![[0; 4]; SIDE * SIDE],
        at: IVec2::ZERO,
        seed: 0x93ae_2b17,
    };
    for n in 0..4 {
        brush.spray(n);
    }
    let (data, levels) = crate::mips::mip_chain(brush.page.into_flattened(), SIDE, SIDE);
    let mut image = Image::new_uninit(
        Extent3d {
            width: SIDE as u32,
            height: SIDE as u32,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(data);
    image.texture_descriptor.mip_level_count = levels;
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        mag_filter: ImageFilterMode::Linear,
        min_filter: ImageFilterMode::Linear,
        mipmap_filter: ImageFilterMode::Linear,
        ..default()
    });
    image
}
