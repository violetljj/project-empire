//! A small light mask, not a second scene camera. Stamp only trees
//! already known to this viewer. The sheet breaks the silhouettes up
//! optically; felling a tree clears its reflection with its root.
mod crossing;
use super::super::water_surface;
use crate::canopy::soil::Root;
use bevy::{
    asset::RenderAssetUsages,
    image::ImageSampler,
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
};
pub(crate) use crossing::Berth;
pub(in crate::battlefield) use crossing::Crossings;
use empire_client_core::BattlefieldMap;
use empire_contracts::map::MapDocument;
use std::collections::BTreeMap;

#[derive(Component)]
pub(in crate::battlefield) struct Mirror {
    texture: Handle<Image>,
    scale: i32,
    trees: BTreeMap<Entity, Silhouette>,
    berths: Vec<(usize, u8)>,
    redraw_berths: bool,
}

#[derive(PartialEq)]
struct Silhouette {
    foot: Vec2,
    radius: f32,
    height: f32,
    fir: bool,
}

fn resolution(map: &MapDocument) -> i32 {
    (1536 / map.width.max(map.height)).clamp(1, 12)
}

impl Mirror {
    // Pop in reverse order: the hull and the pier can cover the same
    // texel. After both leave the water, the original arch must remain.
    fn clear_berths(&mut self, pixels: &mut [u8]) {
        for (i, prior) in self.berths.drain(..).rev() {
            pixels[i] = prior;
        }
    }

    pub(in crate::battlefield) fn new(field: &BattlefieldMap, images: &mut Assets<Image>) -> Self {
        let map = field.document.as_ref();
        let scale = resolution(map);
        let size = Extent3d {
            width: (map.width * scale) as u32,
            height: (map.height * scale) as u32,
            depth_or_array_layers: 1,
        };
        // A bridge or wind-carved spring needs one extra byte to
        // remember the nearest face and its caster. Ordinary lakes stay R8.
        let has_stone = map.bridges.as_ref().is_some_and(|v| !v.is_empty())
            || (map.template_id == "grass_sea"
                && field
                    .water_areas
                    .iter()
                    .any(|pool| crate::wonders::is_spring(map, pool)));
        let (format, clear): (_, &[u8]) = if has_stone {
            (TextureFormat::Rg8Unorm, &[0, 0])
        } else {
            (TextureFormat::R8Unorm, &[0])
        };
        let mut atlas = Image::new_fill(
            size,
            TextureDimension::D2,
            clear,
            format,
            RenderAssetUsages::MAIN_WORLD | RenderAssetUsages::RENDER_WORLD,
        );
        atlas.sampler = ImageSampler::linear();
        Self {
            texture: images.add(atlas),
            scale,
            trees: default(),
            berths: default(),
            redraw_berths: false,
        }
    }
    pub(in crate::battlefield) fn texture(&self) -> Handle<Image> {
        self.texture.clone()
    }
}

fn silhouette(map: &MapDocument, root: &Root, at: &Transform) -> Option<Silhouette> {
    let p = at.translation.xz();
    let [stem, kind] = root.bed;
    let (girth, span, rise) = match kind {
        1 => (0.29, 1.66, 2.73),
        2 => (0.12, 1.1, 3.45),
        3 => (0.18, 1.31, 3.68),
        4 => (0.21, 1.02, 3.42),
        5 => (0.30, 1.22, 2.71),
        _ => (0.27, 1.61, 2.72),
    };
    let scale = stem as f32 / (255. * girth);
    let height = rise * at.scale.y * scale;
    let radius = span * scale;
    // For the isometric lens one vertical tile mirrors to (+1,+1).
    let level = (0..=(height + 1.75).ceil() as i32).find_map(|i| {
        [-radius * 0.6, 0., radius * 0.6]
            .into_iter()
            .find_map(|offset| water_surface(map, p.x + i as f32 + offset, p.y + i as f32 - offset))
    })?;
    let foot = p + Vec2::splat((at.translation.y - level).clamp(0., 2.));
    Some(Silhouette {
        foot,
        height,
        radius,
        fir: kind == 3,
    })
}

impl Silhouette {
    fn stamp(&self, mask: &mut [u8], size: IVec2, scale: f32) {
        let p = self.foot;
        let stride = mask.len() / (size.x * size.y) as usize;
        let lo = ((p - self.radius) * scale)
            .floor()
            .as_ivec2()
            .max(IVec2::ZERO);
        let hi = ((p + self.height + self.radius) * scale)
            .ceil()
            .as_ivec2()
            .min(size);
        for z in lo.y..hi.y {
            for x in lo.x..hi.x {
                let d = (Vec2::new(x as f32, z as f32) + 0.5) / scale - p;
                let t = 0.5 * (d.x + d.y) / self.height;
                if !(0.0..=1.0).contains(&t) {
                    continue;
                }
                let side = (d.x - d.y) * std::f32::consts::FRAC_1_SQRT_2;
                let wobble = (t * 23. + p.y + side * 1.7).sin() * 0.12;
                let span = if self.fir {
                    (1. - t)
                        * (1.21 + wobble + (t * 40. + side * 1.6).cos() * 0.21)
                        * ((t - 0.13) * 9.).clamp(0., 1.)
                } else {
                    (1. - ((t - 0.64) / 0.36).powi(2)).max(0.).sqrt() * (0.94 + wobble)
                };
                let width = self.radius * span.max(0.068 * (1. - t));
                let inside = (0.5 + (width - side.abs()) * 5.).clamp(0., 1.);
                let index = (z * size.x + x) as usize * stride;
                mask[index] = mask[index].max((inside * (1. - 0.48 * t) * 255.) as u8);
            }
        }
    }
}

#[expect(clippy::too_many_arguments, reason = "Bevy injects tree and berth changes separately from the reflection image")]
pub(in crate::battlefield) fn update(
    mut sheets: Query<&mut Mirror>,
    field: Option<Res<BattlefieldMap>>,
    trees: Query<(Entity, &Root, &Transform)>,
    added: Query<(Entity, &Root, &Transform), Added<Root>>,
    mut gone: RemovedComponents<Root>,
    berths: Query<(&Berth, Ref<Visibility>)>,
    mut retired: RemovedComponents<Berth>,
    mut images: ResMut<Assets<Image>>,
) {
    let (Ok(mut sheet), Some(field)) = (sheets.single_mut(), field) else {
        return;
    };
    let mut dirty = false;
    for id in gone.read() {
        dirty |= sheet.trees.remove(&id).is_some();
    }
    let rebuild = sheet.is_added() || field.is_changed();
    let add = |(id, root, at): (Entity, &Root, &Transform)| {
        if let Some(s) = silhouette(&field.document, root, at) {
            sheet.trees.insert(id, s);
            dirty = true;
        }
    };
    if rebuild {
        trees.iter().for_each(add);
    } else {
        added.iter().for_each(add);
    }
    let docks = retired.read().count() > 0
        || sheet.redraw_berths
        || rebuild
        || berths.iter().any(|(_, v)| v.is_changed());
    if !dirty && !docks {
        return;
    }
    let Some(mut image) = images.get_mut(&sheet.texture) else {
        return;
    };
    let size = image.size().as_ivec2();
    let Some(mask) = image.data.as_mut() else {
        return;
    };
    let crossing = mask.len() == 2 * (size.x * size.y) as usize;
    if docks && crossing {
        sheet.clear_berths(mask);
        sheet.redraw_berths = false;
        for (berth, visible) in &berths {
            if *visible == Visibility::Hidden {
                continue;
            }
            for &(index, code) in &berth.0 {
                let Some(dst) = mask.get_mut(index) else {
                    continue;
                };
                if *dst == 0 || code < *dst {
                    sheet.berths.push((index, *dst));
                    *dst = code;
                }
            }
        }
    }
    // Tree felling need not touch a single stone or mooring. Ship
    // movements never update the mask unless a prop yields to a hull.
    if !dirty {
        return;
    }
    if crossing {
        for pixel in mask.as_chunks_mut::<2>().0 {
            pixel[0] = 0;
        }
    } else {
        mask.fill(0);
    }
    for s in sheet.trees.values() {
        s.stamp(mask, size, sheet.scale as f32);
    }
}

#[test]
fn reflected_tops_run_toward_viewer_and_do_not_wrap_at_edge() {
    let size = IVec2::splat(64);
    let mut pixels = vec![0; 4096];
    let s = Silhouette {
        foot: Vec2::new(2., 2.),
        radius: 1.,
        height: 3.,
        fir: true,
    };
    s.stamp(&mut pixels, size, 10.);
    assert_eq!(pixels[14 * 64 + 14], 0);
    assert!(pixels[31 * 64 + 31] > 130);
    assert_eq!(pixels[31 * 64 + 10], 0);
    let mut river = [0, 92].repeat(4096);
    s.stamp(&mut river, size, 10.);
    for (pair, value) in river.as_chunks::<2>().0.iter().zip(&pixels) {
        assert_eq!(*pair, [*value, 92]);
    }
    pixels.fill(0);
    Silhouette {
        foot: Vec2::splat(6.),
        ..s
    }
    .stamp(&mut pixels, size, 10.);
    assert!(pixels[..56 * 64].iter().all(|&p| p == 0));
}
