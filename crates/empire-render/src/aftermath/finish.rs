//! One draw per find. The right half of a small linear atlas contains
//! worn oak and oxidised hardware; the left is the fallen company's silk.
//! Colour and alloy maps survive every alpha step and every gust.
use super::*;
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageSampler, ImageSamplerDescriptor};
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

const SIDE: usize = 128;
const GOLD: Vec3 = Vec3::new(0.718, 0.41, 0.12);
const LINEN: Vec3 = Vec3::new(0.872, 0.769, 0.525);

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Badge {
    Company(u8),
    SunCross,
    Wind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub(super) struct Silk {
    team: usize,
    badge: Badge,
}

impl Silk {
    pub fn of(site: DropSite, team: usize, steppe: bool) -> Self {
        let badge = if site.carrier.is_some_and(|c| c.issued) {
            if steppe { Badge::Wind } else { Badge::SunCross }
        } else {
            Badge::Company(site.owner.rem_euclid(8) as u8)
        };
        Self { team, badge }
    }
}

#[derive(Default)]
pub(super) struct Workshop {
    grain: Option<Handle<Image>>,
    dyes: BTreeMap<Option<Silk>, Handle<Image>>,
    surfaces: BTreeMap<(Option<Silk>, u8), Handle<FoggedMaterial>>,
}

impl Workshop {
    pub fn clear(&mut self) {
        self.surfaces.clear();
        self.dyes.retain(|key, _| key.is_none());
    }

    pub fn material(
        &mut self,
        assets: &AssetServer,
        map: &MapDocument,
        fog: &FogImage,
        silk: Option<Silk>,
        alpha: u8,
    ) -> MeshMaterial3d<FoggedMaterial> {
        let material = self.surfaces.entry((silk, alpha)).or_insert_with(|| {
            let metal = self.grain.get_or_insert_with(|| assets.add(swatch(None, true)));
            let paint = self.dyes.entry(silk).or_insert_with(|| assets.add(swatch(silk, false)));
            assets.add(FoggedMaterial {
                base: StandardMaterial {
                    base_color: Color::linear_rgba(1., 1., 1., f32::from(alpha) / f32::from(FULL)),
                    base_color_texture: Some(paint.clone()),
                    metallic_roughness_texture: Some(metal.clone()),
                    perceptual_roughness: 1.,
                    metallic: 1.,
                    reflectance: 0.28,
                    alpha_mode: if alpha == FULL {
                        AlphaMode::Opaque
                    } else {
                        AlphaMode::Blend
                    },
                    double_sided: true,
                    cull_mode: None,
                    ..default()
                },
                extension: FogExtension {
                    params: FogParams {
                        map: Vec4::new(map.width as f32, map.height as f32, -1., 0.),
                        cut: Vec4::ZERO,
                    },
                    fog: fog.0.clone(),
                },
            })
        });
        MeshMaterial3d(material.clone())
    }
}

// Follow the cutting patterns: the issued west-European sun cross has
// flared linen arms within a gilt ring and a lozenge at its heart. The
// steppe's wind glyph is a hooked open diamond. Fallback colours carry
// the same charges as the living banner.
fn embroidered(badge: Badge, p: Vec2, dye: Vec3, dark: bool) -> Vec3 {
    let outer = p.y.min(1. - p.y).min(p.x);
    if outer < 0.023 || (outer - 0.063).abs() < 0.006 {
        return if outer < 0.023 { GOLD } else { LINEN };
    }
    let q = (p - Vec2::new(0.356, 0.5)) * Vec2::new(1.46, 1.);
    let a = q.abs();
    match badge {
        Badge::SunCross => {
            let r = a.max_element();
            let s = a.min_element();
            if a.x + a.y < 0.065 {
                return GOLD;
            }
            if r < 0.302 + s * s * 1.12 && s < 0.052 + r * r * 0.87 {
                return LINEN;
            }
            let arrow = p.x + 0.57 * a.y;
            if (a.length() - 0.227).abs() < 0.021
                || (a.y < 0.264 && ((arrow - 0.748).abs() < 0.026 || (arrow - 0.855).abs() < 0.019))
            {
                return GOLD;
            }
        }
        Badge::Wind => {
            if (a.y + 1.13 * a.x - 0.348).abs() < 0.035 || (q - Vec2::new(0., 0.072)).length() < 0.053 {
                return LINEN;
            }
            let horn = Vec2::new(a.x, q.y) - Vec2::new(0.334, 0.114);
            if ((horn.length() - 0.089).abs() < 0.022 && (horn.x > -0.036 || horn.y > 0.))
                || (q.y > 0.095 && (a.x + q.y * 1.19 - 0.416).abs() < 0.036)
            {
                return GOLD;
            }
        }
        Badge::Company(seat) => {
            use crate::regiments::brocade::{Yarn, badge};
            return match badge(seat, q) {
                Yarn::Field => dye,
                Yarn::Gold => GOLD,
                Yarn::Charge if !dark => LINEN,
                _ => Vec3::new(0.06, 0.032, 0.016),
            };
        }
    }
    dye
}

fn swatch(silk: Option<Silk>, surface: bool) -> Image {
    let mut data = Vec::with_capacity(SIDE * SIDE * 8);
    let dye = silk.map(|s| {
        let [r, g, b, _] = crate::lab::TEAM_COLOURS[s.team].to_linear().to_f32_array();
        Vec3::new(r, g, b) * 0.84 + Vec3::new(0.019, 0.012, 0.007)
    });
    for y in 0..SIDE {
        for x in 0..2 * SIDE {
            let grain = ((x * 83 + y * 173 + x * y * 71) % 179) as f32 / 178.;
            let streak = (x as f32 * 0.193 + y as f32 * 0.124).sin();
            let mottling = (x as f32 * 0.27 - y as f32 * 0.64).cos() * streak;
            let colour = if x < SIDE {
                if surface {
                    Vec3::new(1., 0.92 + 0.06 * grain, 0.)
                } else if let (Some(s), Some(ground)) = (silk, dye) {
                    let p = (Vec2::new(x as f32, y as f32) - 3.5) / 120.;
                    let ink = embroidered(s.badge, p, ground, matches!(s.team, 3 | 4 | 7));
                    let thread = if (x / 2 + y).is_multiple_of(2) { 0.072 } else { -0.067 };
                    let mud = (0.31 * grain + 0.23 * mottling + 0.16 * streak + p.x * 0.61 - 0.558).clamp(0., 0.87);
                    let earth = Vec3::new(0.123, 0.063, 0.025);
                    ink.lerp(earth, mud) * (0.914 + thread + 0.127 * grain + 0.114 * mottling)
                } else {
                    Vec3::ONE
                }
            } else if y < SIDE / 2 {
                if surface {
                    Vec3::new(1., 0.846 + 0.13 * grain, 0.)
                } else {
                    let fibre = (y as f32 * 2.8 + 0.68 * streak).sin();
                    Vec3::splat(0.839 + 0.131 * grain + 0.069 * fibre + 0.036 * mottling)
                }
            } else {
                let rust = (0.53 * mottling + 0.61 * grain - 0.418).clamp(0., 1.);
                if surface {
                    Vec3::new(1., 0.414 + 0.182 * grain + 0.37 * rust, 0.664 - 0.53 * rust)
                } else {
                    Vec3::splat(0.91 + 0.093 * grain).lerp(Vec3::new(0.54, 0.432, 0.31), rust)
                }
            };
            data.extend(colour.to_array().map(|v| (v * 255. + 0.5) as u8));
            data.push(255);
        }
    }
    let (mips, levels) = crate::mips::mip_chain(data, SIDE * 2, SIDE);
    let mut image = Image::new_uninit(
        Extent3d {
            width: (SIDE * 2) as u32,
            height: SIDE as u32,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(mips);
    image.texture_descriptor.mip_level_count = levels;
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        anisotropy_clamp: 4,
        ..ImageSamplerDescriptor::linear()
    });
    image
}
