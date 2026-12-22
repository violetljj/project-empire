//! All charges are in cloth coordinates, including the guard, pommel and
//! two facets of each blade. Nothing floats in front of a moving fold.
use super::Silk;
use crate::lab::TEAM_COLOURS;
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

type Dye = [u8; 3];
const INK: Dye = [44, 24, 31];
const GOLD: Dye = [244, 169, 52];
const CREAM: Dye = [255, 245, 195];
const INDIGO: Dye = [22, 47, 86];

fn sword(p: Vec2, hand: f32) -> Option<Dye> {
    let p = Vec2::new(p.x * hand, p.y);
    let a = p.dot(Vec2::new(0.735, -0.678));
    let b = p.dot(Vec2::new(0.678, 0.735));
    let edge = b.abs();
    let guard = (a + 0.269 - 0.17 * edge).abs();
    if guard < 0.038 && edge < 0.163 {
        return Some(if guard < 0.026 && edge < 0.151 { GOLD } else { INK });
    }
    let pommel = Vec2::new(a + 0.434, b).length();
    if pommel < 0.058 {
        return Some(if pommel < 0.044 { GOLD } else { INK });
    }
    if a < -0.26 {
        return (a > -0.431 && edge < 0.047).then_some(if edge < 0.028 { CREAM } else { INK });
    }
    let half = (0.066 - a * 0.027).min((0.505 - a) * 0.41);
    if edge > half + 0.016 {
        return None;
    }
    Some(if edge > half {
        INK
    } else if b > 0. {
        CREAM
    } else {
        [209, 223, 225]
    })
}

fn tower(p: Vec2) -> bool {
    let x = p.x.abs();
    let y = p.y;
    if y < -0.066 {
        x < 0.294 && y >= -0.30 && (y > -0.176 || x < 0.061 || x > 0.173)
    } else {
        x < 0.23 + y * 0.19 && y <= 0.303 && (x > 0.076 || y < 0.127 - 0.066 * (1. - x / 0.076))
    }
}

fn livery(i: usize) -> Dye {
    let seat = TEAM_COLOURS[i].to_srgba();
    [seat.red, seat.green, seat.blue].map(|c| (c * 250.) as u8)
}

// The timer sits on the broad hoist. The entrant dyes only the two
// streamers. On neutral ground neither player gets a tower or a seat there.
fn raising(u: f32, v: f32, entrant: usize, control: Option<usize>) -> Dye {
    let rim = v.min(1. - v).min(1.4 * u).min(1.4 * (1. - u));
    let edge = if u > 0.38 { rim.min((v - 0.5).abs()).min((v - 0.6).abs()) } else { rim };
    if edge < 0.018 {
        return INK;
    }
    if edge < 0.047 {
        return GOLD;
    }
    if u > 0.42 {
        return livery(entrant);
    }
    if !(0.064..=0.37).contains(&u) {
        return INK;
    }
    let x = (u - 0.215).abs();
    let y = (v - 0.5).abs();
    if y < 0.34 && x < 0.127 && (y > 0.24 || x < 0.45 * y + 0.03) {
        return if y > 0.298 || x > 0.40 * y + 0.012 { INK } else { CREAM };
    }
    control.map(livery).unwrap_or([156, 92, 32])
}

fn stitch(silk: Silk, u: f32, v: f32) -> Dye {
    let p = Vec2::new((u - 0.377) * 1.39, v - 0.50);
    let hem = v.min(1. - v).min(u * 1.4).min((1. - u) * 1.4);
    let rally = silk == Silk::Rally;
    let dark = if rally { INDIGO } else { INK };
    if hem < 0.020 || (0.057..0.075).contains(&hem) {
        return dark;
    }
    if hem < 0.057 {
        return if rally { INDIGO } else { GOLD };
    }
    if u < 0.101 || (!rally && u > 0.90) {
        return if u < 0.068 || u > 0.94 { dark } else { GOLD };
    }
    match silk {
        Silk::Raising { entrant, control } => raising(u, v, entrant, control),
        Silk::CrossedSwords => {
            if let Some(thread) = sword(p, 1.).or_else(|| sword(p, -1.)) {
                return thread;
            }
            // Fire-coloured twin tails against a deeper madder field.
            if u > 0.73 + 0.19 * p.y.abs() { [225, 68, 14] } else { [155, 17, 29] }
        }
        Silk::Open => {
            let r = p.x.abs() + p.y.abs();
            if (0.208..0.341).contains(&r) {
                GOLD
            } else if r < 0.103 {
                CREAM
            } else {
                [63, 60, 60]
            }
        }
        Silk::Occupied { control, title, breach } => {
            // One chevron is recognisable even for identical / desaturated
            // dyes. Leave the tower and its broken-watch seam untouched.
            let seam = u - 0.604 - 0.27 * p.y.abs();
            if seam > 0.053 {
                livery(title)
            } else if seam >= 0. {
                if (0.012..0.041).contains(&seam) { CREAM } else { INK }
            } else {
                stitch(if breach { Silk::BrokenWatch(control) } else { Silk::Castle(control) }, u, v)
            }
        }
        Silk::Castle(i) | Silk::BrokenWatch(i) => {
            let pale = matches!(i, 3 | 4 | 7);
            if let Silk::BrokenWatch(_) = silk {
                // Amber, broken gate in the same livery: the watch has
                // failed, control of the crossing has not changed hands.
                if u > 0.704 {
                    return GOLD;
                }
                if tower(p) {
                    let split = (p.x + p.y * 0.41).abs() < 0.047;
                    return if pale != split { INK } else { GOLD };
                }
            }
            if tower(p) {
                return if pale { INK } else { CREAM };
            }
            livery(i)
        }
        Silk::Rally => {
            let x = u + (v - 0.5).abs() * 0.34;
            if (0.31..0.43).contains(&x) || (0.52..0.64).contains(&x) { INDIGO } else { CREAM }
        }
    }
}

pub(super) fn weave(silk: Silk) -> Image {
    const W: usize = 192;
    const H: usize = 128;
    let mut atlas = Vec::with_capacity(W * H * 4);
    for row in 0..H {
        for col in 0..W {
            let [u, v] = [(col as f32 + 0.5) / W as f32, (row as f32 + 0.5) / H as f32];
            let dye = stitch(silk, u, v);
            let grain = ((col * 17 + row * 7 + col * row) % 11) as f32 * 0.005;
            let yarn = 0.974 - grain + 0.025 * (row % 2) as f32;
            atlas.extend(dye.map(|c| (c as f32 * yarn) as u8));
            atlas.push(255);
        }
    }
    let (data, levels) = crate::mips::mip_chain(atlas, W, H);
    let mut image = Image::new_uninit(
        Extent3d { width: W as u32, height: H as u32, depth_or_array_layers: 1 },
        TextureDimension::D2,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(data);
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

#[test]
fn a_broken_watch_keeps_its_seat_and_changes_its_charge() {
    for i in 0..TEAM_COLOURS.len() {
        let held = Silk::Castle(i);
        let broken = Silk::BrokenWatch(i);
        assert_eq!(stitch(broken, 0.13, 0.50), stitch(held, 0.13, 0.50));
        assert_ne!(stitch(broken, 0.377, 0.50), stitch(held, 0.377, 0.50));
        assert_ne!(stitch(broken, 0.82, 0.50), stitch(held, 0.82, 0.50));
    }
}

#[test]
fn an_entrant_colours_neither_the_tower_nor_the_controller() {
    for entrant in 0..TEAM_COLOURS.len() {
        let holder = (entrant + 1) % TEAM_COLOURS.len();
        let neutral = Silk::Raising { entrant, control: None };
        let transfer = Silk::Raising { entrant, control: Some(holder) };
        assert_ne!(neutral.cut(), Silk::Castle(entrant).cut());
        assert_eq!(stitch(neutral, 0.12, 0.5), [156, 92, 32]);
        assert_eq!(stitch(transfer, 0.12, 0.5), stitch(Silk::Castle(holder), 0.12, 0.5));
        for tip in [0.22, 0.81] {
            assert_eq!(stitch(transfer, 0.75, tip), stitch(Silk::Castle(entrant), 0.12, 0.5));
            assert_eq!(stitch(transfer, 0.75, tip), stitch(neutral, 0.75, tip));
        }
    }
}

#[test]
fn occupation_keeps_the_title_in_the_fly_and_control_in_the_tower() {
    for control in 0..TEAM_COLOURS.len() {
        let title = (control + 1) % TEAM_COLOURS.len();
        let held = Silk::Occupied { control, title, breach: false };
        let broken = Silk::Occupied { control, title, breach: true };
        assert_eq!(stitch(held, 0.13, 0.5), stitch(Silk::Castle(control), 0.13, 0.5));
        assert_eq!(stitch(held, 0.8, 0.5), stitch(Silk::Castle(title), 0.8, 0.5));
        assert_eq!(stitch(broken, 0.8, 0.5), stitch(held, 0.8, 0.5));
        assert_ne!(stitch(held, 0.377, 0.5), stitch(broken, 0.377, 0.5));
        assert_eq!(stitch(held, 0.63, 0.5), CREAM);
    }
}
