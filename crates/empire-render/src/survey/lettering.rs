//! Captions use one small, reusable strip. Bevy's default desktop Parley
//! build has no Chinese word segmentation dictionary. These single-line
//! labels need no segmentation: blit their pre-rasterized advances *only*
//! on text changes, not on camera/hover movement. See tools/font-subset.
use bevy::asset::RenderAssetUsages;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

const WIDTH: usize = 640;
const HEIGHT: usize = 30;
const CELL: usize = 18;
const RECORD: usize = 5 + CELL * 22;
const GLYPHS: &[u8] = include_bytes!("../../fonts/survey.alpha");

fn glyph(ch: char) -> Option<&'static [u8; RECORD]> {
    let cells = GLYPHS.as_chunks::<RECORD>().0;
    let cp = (ch as u32).to_be_bytes();
    cells
        .binary_search_by(|c| c[..4].cmp(&cp))
        .ok()
        .map(|i| &cells[i])
}

pub(super) fn strip() -> Image {
    Image::new_fill(
        Extent3d {
            width: WIDTH as u32,
            height: HEIGHT as u32,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        &[255, 244, 214, 0],
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    )
}

pub(super) fn set(
    images: &mut Assets<Image>,
    sprite: &mut ImageNode,
    node: &mut Node,
    text: &str,
) -> f32 {
    let Some(mut image) = images.get_mut(&sprite.image) else {
        return 0.;
    };
    let Some(pixels) = image.data.as_mut() else {
        return 0.;
    };
    for a in pixels[3..].iter_mut().step_by(4) {
        *a = 0;
    }
    let mut pen = 11;
    for ch in text.chars() {
        if pen + CELL > WIDTH {
            break;
        }
        let Some(cell) = glyph(ch).or_else(|| glyph('?')) else {
            continue;
        };
        for (y, row) in cell[5..].as_chunks::<CELL>().0.iter().enumerate() {
            let start = ((4 + y) * WIDTH + pen) * 4;
            for (&alpha, pixel) in row.iter().zip(pixels[start..].as_chunks_mut::<4>().0) {
                pixel[3] = pixel[3].max(alpha);
            }
        }
        pen += cell[4] as usize;
    }
    let width = (pen + 11).min(WIDTH) as f32;
    sprite.rect = Some(Rect::new(0., 0., width, HEIGHT as f32));
    node.width = px(width + 3.);
    node.height = px(HEIGHT as f32);
    (width + 3.) * 0.5
}

#[test]
fn labels_have_real_glyphs_and_advances() {
    assert_eq!(GLYPHS.len() % RECORD, 0);
    // Match the CJK ranges baked by tools/font-subset/subset_survey_font.py.
    // A new hover caption must not silently render question marks.
    let labels = include_str!("../survey.rs").chars().filter(|&ch| {
        matches!(ch,
        '\u{3000}'..='\u{303f}' | '\u{4e00}'..='\u{9fff}' | '\u{ff00}'..='\u{ffef}')
    });
    for ch in "庄园宅邸骑士修会堂皇家粮仓农田桥口占商路占过道地势居民返岗已覆盖资源不足R4×3+25%"
        .chars()
        .chain(labels)
    {
        let cell = glyph(ch).expect("regenerate survey.alpha for the new labels");
        assert!(cell[4] > 0 && cell[5..].iter().any(|&a| a > 0));
    }
}
