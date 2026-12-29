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

fn shade(dye: Dye, factor: f32) -> Dye {
    dye.map(|v| (v as f32 * factor).clamp(0., 255.) as u8)
}

// Three crenellations still read as the original keep at strategy zoom.
// Recesses, the stone courses and the pointed wicket live inside its outline;
// none of these finer stitches carries a territorial rule.
fn keep(p: Vec2, seat: usize, pale: bool) -> Dye {
    let x = p.x.abs();
    let y = p.y;
    let field = livery(seat);
    let ground = if pale { INK } else { CREAM };
    if !tower(p) {
        let tooth = Vec2::new(0.014, 0.);
        let warp = Vec2::new(0., 0.014);
        if tower(p + tooth) || tower(p - tooth) || tower(p + warp) || tower(p - warp) {
            return if pale { CREAM } else { INDIGO };
        }
        return field;
    }
    let portal = (y - 0.061).max(0.);
    if y > 0.041 && x < 0.11 && (portal > 0.093 || x < 1.12 * portal) {
        return if x > 0.093 { INDIGO } else { GOLD };
    }
    let pier = x > 0.156;
    let slit = (x - 0.187).abs() + 0.42 * (-0.012 - y).max(0.);
    if slit < 0.021 && (-0.055..0.068).contains(&y) {
        return field;
    }
    if (-0.125..-0.098).contains(&y) || (0.239..0.258).contains(&y) && pier {
        return GOLD;
    }
    if (-0.098..-0.067).contains(&y) || (0.127..0.154).contains(&x) && y >= -0.066 {
        return if pale { [87, 42, 27] } else { [160, 126, 81] };
    }
    if pier && y > -0.06 {
        return shade(ground, if x < 0.20 { 1.04 } else { 0.84 });
    }
    shade(ground, if (y * 18.).fract().abs() < 0.15 { 0.89 } else { 1.0 })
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

// This is a broken watch, not a change of owner. Preserve the towers,
// arrow loops and wicket; cut the break *through* the running stonework.
// A pair of barbs and gilt points still reads on a distant fork.
fn breach(p: Vec2, u: f32, v: f32, seat: usize, pale: bool) -> Dye {
    if u > 0.681 {
        let tip = v.min(1. - v);
        let border = u - 0.714 - 0.14 * tip;
        if border.abs() < 0.012 {
            return INK;
        }
        if border > 0. {
            let knot = (u - 0.832).abs() * 1.27 + (tip - 0.178).abs();
            if knot < 0.021 || (0.052..0.071).contains(&knot) {
                return INK;
            }
            let bright = (0.023..0.052).contains(&knot) || border < 0.029;
            return if bright {
                CREAM
            } else {
                shade(GOLD, 0.98 + 0.13 * (v * 18.).sin())
            };
        }
    }
    if !tower(p) {
        return keep(p, seat, pale);
    }
    let rift = (p.x
        + p.y * 0.43
        + if p.y < -0.018 {
            -0.037
        } else if p.y < 0.118 {
            0.012
        } else {
            -0.024
        })
    .abs();
    let shade_thread = if pale { GOLD } else { INK };
    if rift < 0.035 {
        return shade_thread;
    }
    if rift < 0.048 {
        return if pale { INK } else { CREAM };
    }
    let stitch = keep(p, seat, pale);
    if stitch == livery(seat) {
        return stitch;
    }
    if stitch == GOLD {
        return if pale { GOLD } else { [130, 68, 21] };
    }
    if pale {
        return shade(INK, if p.x.abs() > 0.194 { 1.46 } else { 0.98 });
    }
    let tint = 0.52 + 0.52 * stitch[0] as f32 / 255.;
    shade(GOLD, tint)
}

fn stitch(silk: Silk, u: f32, v: f32) -> Dye {
    let p = Vec2::new((u - 0.377) * 1.39, v - 0.50);
    let hem = v.min(1. - v).min(u * 1.4).min((1. - u) * 1.4);
    let rally = silk == Silk::Rally;
    let dark = if rally { INDIGO } else { INK };
    if hem < 0.014 || (0.047..0.061).contains(&hem) {
        return dark;
    }
    if hem < 0.047 {
        if rally {
            return INDIGO;
        }
        let twist = (u * 34. + v * 21.).fract();
        return if hem < 0.022 {
            [159, 95, 31]
        } else if twist < 0.27 {
            [255, 218, 127]
        } else {
            GOLD
        };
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
                return breach(p, u, v, i, pale);
            }
            if u > 0.67 && u < 0.879 {
                // A little fretwork on the two flying tips. The broken
                // and occupied variants replace this area with their own dye.
                let d = (u - 0.785).abs() * 1.38 + (v.min(1. - v) - 0.18).abs();
                if d < 0.021 || (0.048..0.066).contains(&d) {
                    return GOLD;
                }
            }
            keep(p, i, pale)
        }
        Silk::Rally => {
            let x = u + (v - 0.5).abs() * 0.34;
            if (0.31..0.43).contains(&x) || (0.52..0.64).contains(&x) { INDIGO } else { CREAM }
        }
    }
}

pub(super) fn weave(silk: Silk) -> Image {
    loom(|u, v| stitch(silk, u, v))
}

// Shared finish for strategic marks and physical company colours. Keep
// subsample coverage and the fine twill in the same linear-light mip chain.
pub(crate) fn loom(stitch: impl Fn(f32, f32) -> Dye) -> Image {
    const W: usize = 288;
    const H: usize = 192;
    let at = |col: usize, row: usize, dx: f32, dy: f32| {
        stitch((col as f32 + dx) / W as f32, (row as f32 + dy) / H as f32)
    };
    let field: Vec<_> = (0..W * H).map(|i| at(i % W, i / W, 0.5, 0.5)).collect();
    let mut atlas = Vec::with_capacity(W * H * 4);
    for row in 0..H {
        for col in 0..W {
            let i = row * W + col;
            let mut dye = field[i];
            // Sample the coverage of sloped wickets and filigree only at
            // colour boundaries. Weave once per livery, not per frame.
            if col > 0
                && col + 1 < W
                && row > 0
                && row + 1 < H
                && [i - 1, i + 1, i - W, i + W].into_iter().any(|j| field[j] != dye)
            {
                let dots =
                    [(0.125, 0.375), (0.625, 0.125), (0.375, 0.875), (0.875, 0.625)].map(|(x, y)| at(col, row, x, y));
                dye = std::array::from_fn(|channel| {
                    let power = dots.iter().map(|d| u32::from(d[channel]).pow(2)).sum::<u32>();
                    (power / 4).isqrt() as u8
                });
            }
            // The twill and a quiet lozenge repeat are dyed into the
            // cloth. They filter out with the pattern rather than sparkling.
            let grain = ((col * 17 + row * 7 + col * row) % 11) as f32 * 0.004;
            let twill = (col + 2 * row) % 6 < 2;
            let brocade = ((col + row) % 48).min((col + 48 - row % 48) % 48) < 3;
            let yarn = 0.981 - grain + if twill { 0.065 } else { 0. } - if brocade { 0.064 } else { 0. };
            atlas.extend(shade(dye, yarn));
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
