//! Two shared cutout atlases for the four-cell arched sprays. One raster
//! per species, not per tree. Mip coverage, silhouettes, depth and shadow
//! passes use the very same alpha; no additional draw or vertex stream.
use super::Crown;
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::mesh::VertexAttributeValues;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

const CELL: usize = 256;
const SIZE: usize = CELL * 2;

#[derive(Default)]
pub(crate) struct Sprigs {
    oak: Option<Handle<Image>>,
    pine: Option<Handle<Image>>,
}

impl Sprigs {
    pub(crate) fn dress(
        &mut self,
        species: &Crown,
        mesh: &Mesh,
        base: &mut StandardMaterial,
        images: &mut Assets<Image>,
    ) {
        let slot = match species {
            Crown::Oak => &mut self.oak,
            Crown::Pine => &mut self.pine,
            _ => return,
        };
        let Some(VertexAttributeValues::Float32x2(uv)) = mesh.attribute(Mesh::ATTRIBUTE_UV_0)
        else {
            return;
        };
        if uv.is_empty()
            || !uv.len().is_multiple_of(2)
            || !uv.as_chunks::<2>().0.iter().all(|p| {
                matches!(p[0][0], 0.0 | 0.5) && p[1][0] == p[0][0] + 0.5 && p[0][1] == p[1][1]
            })
        {
            return;
        }
        // single_leaf_texture guarantees that any emission shares UV0.
        let tex = slot.get_or_insert_with(|| images.add(atlas(matches!(species, Crown::Pine))));
        base.base_color_texture = Some(tex.clone());
        if base.emissive_texture.is_some() {
            base.emissive_texture = Some(tex.clone());
        }
    }
}

fn atlas(pine: bool) -> Image {
    let clear = if pine {
        [65, 84, 52, 0]
    } else {
        [61, 85, 30, 0]
    };
    let mut rgba = clear.repeat(SIZE * SIZE);
    for cell in 0..4 {
        let mut twig = Twig {
            rgba: &mut rgba,
            offset: (cell / 2 * SIZE + cell % 2) * CELL,
            seed: 137 + cell as u32 * 2371,
        };
        if pine {
            twig.fir(cell);
        } else {
            twig.oak(cell);
        }
    }
    let (pixels, levels) = crate::mips::mip_chain(rgba, SIZE, SIZE);
    let mut image = Image::new_uninit(
        Extent3d {
            width: SIZE as u32,
            height: SIZE as u32,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(pixels);
    image.texture_descriptor.mip_level_count = levels;
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        min_filter: ImageFilterMode::Linear,
        mag_filter: ImageFilterMode::Linear,
        mipmap_filter: ImageFilterMode::Linear,
        anisotropy_clamp: 4,
        ..default()
    });
    image
}

// Local coordinates are texels from the root, y towards the tip. Evaluate
// coverage only inside each blade's box; no per-pixel search over leaves.
struct Twig<'a> {
    rgba: &'a mut [u8],
    offset: usize,
    seed: u32,
}

impl Twig<'_> {
    fn jitter(&mut self) -> f32 {
        self.seed = self.seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (self.seed >> 8) as f32 / 8388608. - 1.
    }

    fn stroke(&mut self, a: Vec2, b: Vec2, r: f32, tint: Vec3, lobes: bool) {
        let d = b - a;
        let axis = d / d.length_squared().max(0.01);
        let side = d.normalize_or_zero().perp() / r;
        let low = (a.min(b) - 1.3 * r).max(Vec2::ONE).as_uvec2();
        let high = (a.max(b) + 1.3 * r)
            .min(Vec2::splat(CELL as f32 - 2.))
            .as_uvec2();
        for y in low.y..=high.y {
            for x in low.x..=high.x {
                let p = Vec2::new(x as f32, y as f32) - a;
                let t = p.dot(axis);
                if !(0.0..=1.0).contains(&t) {
                    continue;
                }
                let v = p.dot(side);
                let (width, light) = if lobes {
                    // Round lobes, fine alternation along the midrib. A
                    // darker half and raised veins give each blade a fold.
                    let arch = 4. * t * (1. - t);
                    let s = v - 0.17 * arch;
                    let rib = (t * 26. - s.abs() * 1.8 + s * 0.55).cos();
                    let blade = arch.sqrt() * (0.53 + 0.70 * t) * (0.91 + 0.24 * rib);
                    if s.abs() > blade {
                        continue;
                    }
                    let vein = if s.abs() < 0.051 {
                        0.24
                    } else {
                        0.07 * rib.max(0.)
                    };
                    (
                        1.4,
                        0.86 + 0.25 * t + 0.106 * s.signum() - 0.07 * s.abs() + vein,
                    )
                } else {
                    (1.0 - 0.57 * t, 0.84 + 0.24 * t + 0.085 * v)
                };
                if v.abs() > width {
                    continue;
                }
                let at = 4 * (self.offset + (CELL - 1 - y as usize) * SIZE + x as usize);
                let [red, green, blue] = (tint * light).to_array();
                self.rgba[at..at + 4].copy_from_slice(&[red as u8, green as u8, blue as u8, 255]);
            }
        }
    }

    fn oak(&mut self, cell: usize) {
        let bend = [-19., 24., -10., 14.][cell];
        let bark = Vec3::new(99., 79., 48.);
        let mut root = Vec2::new(128., 0.);
        let pigment = Vec3::new(66., 91., 33.) * [0.88, 1.08, 0.99, 1.02][cell];
        let mut blades = Vec::new();
        for i in 0..10 {
            let t = i as f32 / 9.;
            let side = if (i + cell).is_multiple_of(2) {
                1.
            } else {
                -1.
            };
            let joint = Vec2::new(
                128. + bend * t * t + 3. * self.jitter(),
                19. + 164. * t + 5. * self.jitter(),
            );
            self.stroke(root, joint, 3.8 - 2.2 * t, bark, false);
            root = joint;
            let angle = 0.20 + t * 0.59 + self.jitter() * 0.24;
            let axis = Vec2::new(side * angle.cos(), angle.sin());
            let spur = joint + axis * (57. - 23. * t + self.jitter() * 11.);
            self.stroke(joint, spur, 2.3, bark, false);
            // Stagger the leaf pairs along a longer twig, leaving
            // sky between the fingers instead of a solid green paddle.
            for (offset, dist) in [(-1.18, 0.38), (1.06, 0.55), (-0.67, 0.81), (0.24, 0.96)] {
                let p = joint.lerp(spur, dist);
                let a = angle + offset + 0.17 * self.jitter();
                let len = (49. + 11. * self.jitter()) * (1.07 - 0.20 * t);
                let tip = p + Vec2::new(side * a.cos(), a.sin()) * len;
                let shade = 0.71 + 0.19 * t + 0.27 * dist + 0.16 * self.jitter();
                blades.push((
                    p,
                    tip,
                    len * (0.24 + 0.052 * self.jitter()),
                    pigment * shade,
                ));
            }
        }
        blades.push((
            root,
            root + Vec2::new(0.48 * bend, 63.),
            15.,
            pigment * 1.13,
        ));
        for (p, tip, width, tint) in blades {
            self.stroke(p, tip, width, tint, true);
        }
    }

    fn fir(&mut self, cell: usize) {
        let bark = Vec3::new(103., 77., 51.);
        let mut last = Vec2::new(128., 0.);
        let bend = [16., -12., -17., 6.][cell];
        let tint = Vec3::new(79., 102., 62.) * [0.9, 1.04, 1.09, 0.94][cell];
        for i in 0..17 {
            let t = i as f32 / 16.;
            let hand = if (i + cell).is_multiple_of(2) {
                1.
            } else {
                -1.
            };
            let at = Vec2::new(128. + bend * t * t, 9. + 193. * t);
            self.stroke(last, at, 4.2 - 2.1 * t, bark, false);
            last = at;
            let a = 0.31 + 0.78 * t + 0.16 * self.jitter();
            let dir = Vec2::new(hand * a.cos(), a.sin());
            let tip = at + dir * (88. - 60. * t * t + 13. * self.jitter());
            self.stroke(at, tip, 2.6, bark, false);
            let bough = tint * (0.85 + 0.15 * t + self.jitter() * 0.16);
            for j in 0..24 {
                let f = j as f32 / 24.;
                let root = at.lerp(tip, f);
                let sign = if j % 2 == 0 { 1. } else { -1. };
                let angle = a + sign * (0.83 - 0.46 * f + 0.22 * self.jitter());
                let length = 26. + 8. * self.jitter() - 7. * t - 4. * f;
                let needle = root + Vec2::new(hand * angle.cos(), angle.sin()) * length;
                let pigment = bough * (0.85 + 0.36 * f + self.jitter() * 0.19);
                self.stroke(root, needle, 2.83 - 0.44 * f, pigment, false);
            }
        }
    }
}

#[test]
fn sprigs_hold_open_sky_without_losing_the_branch_at_play_zoom() {
    for pine in [true, false] {
        let image = atlas(pine);
        let pixels = image.data.as_ref().unwrap();
        let mut offset = 0;
        for side in [512, 256, 128, 64, 32] {
            let end = offset + side * side * 4;
            let visible = pixels[offset..end]
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[3] >= 120)
                .count();
            let cover = visible as f32 / (side * side) as f32;
            assert!(
                (0.19..0.63).contains(&cover),
                "pine={pine} size={side}: {cover}"
            );
            offset = end;
        }
    }
}
