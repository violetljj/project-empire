//! Field colours. A large, recognisable charge is for the player; the
//! counterchanged feathers, bullion chain and turned hems are for close-ups.
//! The reverse is the same woven pattern, not a decal on top of the fly.
use crate::lab::TEAM_COLOURS;
use bevy::prelude::*;

const GILT: [u8; 3] = [232, 170, 79];
const FLAX: [u8; 3] = [246, 222, 169];
const SOOT: [u8; 3] = [47, 28, 27];
const BRONZE: [u8; 3] = [149, 88, 42];

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum Yarn {
    Field,
    Charge,
    Gold,
    Cut,
}
use Yarn::*;

// This is also the cutting pattern for any cloth left on the field.
// Distances are in fractions of a full hoist; positive y is down.
pub(crate) fn badge(seat: u8, p: Vec2) -> Yarn {
    let a = p.abs();
    let x = a.x;
    let y = p.y;
    let r = a.max_element();
    let s = a.min_element();
    let l = x + a.y;
    match seat % 8 {
        0 => {
            // A sun cross with flared limbs inside an annulet.
            if l < 0.078 {
                Gold
            } else if r < 0.307 + 0.28 * s && s < 0.054 + r * r * 0.68 {
                Charge
            } else if (p.length_squared() - 0.062).abs() < 0.009 {
                Gold
            } else {
                Field
            }
        }
        1 => falcon(p),
        2 => {
            // Triple crenellations and a pointed wicket.
            if y < -0.10 && y > -0.317 && x < 0.307 && (y > -0.197 || x > 0.182 || x < 0.059) {
                Charge
            } else if (-0.10..0.297).contains(&y) && x < 0.24 + 0.157 * y {
                if y > 0.025 + x * 0.94 && x < 0.084 {
                    Cut
                } else if (0.13..0.17).contains(&x) && y < 0.03 {
                    Field
                } else if y < -0.061 || y > 0.243 {
                    Gold
                } else {
                    Charge
                }
            } else {
                Field
            }
        }
        3 => {
            // Spearhead and split, swept-back barbs.
            let b = x + (y + 0.34) * 0.34;
            if (0.23..0.30).contains(&b) && y > -0.21 && y < 0.16 {
                Gold
            } else if (x < 0.055 || (x < 0.46 * (y + 0.36) && y < 0.15 + x * 0.38)) && a.y < 0.35 {
                if x < 0.023 && y < 0.115 { Gold } else { Charge }
            } else {
                Field
            }
        }
        4 => {
            // A star hangs between the horns of the crescent.
            if ((p.x - 0.16).abs() + a.y + 0.71 * (p.x - 0.16).abs().min(a.y)) < 0.142 {
                Gold
            } else if (p + Vec2::X * 0.01).length_squared() < 0.106
                && (p - Vec2::X * 0.134).length_squared() > 0.074
            {
                Charge
            } else {
                Field
            }
        }
        5 => {
            // A hart's mask; distinct from the spreading wings of seat 1.
            let jaw = x < 0.146 - y * 0.35 && y > -0.06 && y < 0.32;
            let ear = y > -0.125 && y < 0.026 && x < 0.193 - 0.6 * y && x + y > 0.074;
            if jaw || ear {
                if (x - 0.077).abs() + (y - 0.047).abs() < 0.028 {
                    Cut
                } else {
                    Charge
                }
            } else if x > 0.071
                && y < -0.055
                && y > -0.33
                && ((x + y * 0.85 - 0.059).abs() < 0.044
                    || (y < -0.14
                        && ((x - 0.141).abs() < 0.023 || (y + 0.194).abs() < 0.022)
                        && x < 0.328))
            {
                Gold
            } else {
                Field
            }
        }
        6 => {
            let chevron = y - x * 0.89;
            if x < 0.302 && ((chevron + 0.23).abs() < 0.078 || (chevron + 0.013).abs() < 0.064) {
                Charge
            } else if x + (y - 0.247).abs() < 0.078 {
                Gold
            } else {
                Field
            }
        }
        _ => {
            if l < 0.085 {
                Cut
            } else if r + 2.55 * s < 0.371 {
                Charge
            } else if l + 2.9 * (r - s) < 0.51 {
                Gold
            } else {
                Field
            }
        }
    }
}

fn falcon(p: Vec2) -> Yarn {
    let x = p.x.abs();
    let y = p.y;
    // Profiled head looking into the fly, with a turned beak.
    let head = p - Vec2::new(0.021, -0.178);
    if head.length_squared() < 0.0061 {
        return if head.distance_squared(Vec2::new(0.028, -0.004)) < 0.00031 {
            Cut
        } else {
            Charge
        };
    }
    if (0.073..0.15).contains(&p.x) && (y + 0.19 - p.x * 0.21).abs() < 0.045 - 0.20 * p.x {
        return Gold;
    }
    let wing = x - 0.07;
    if (0.0..0.297).contains(&wing) {
        let lift = y + 0.745 * wing;
        if lift > -0.099 && lift < 0.034 {
            return Charge;
        }
        // Three separated remiges and a gilt leading edge.
        if lift > -0.126 && lift < -0.099 {
            return Gold;
        }
        if lift > 0.047 && lift < 0.134 - 0.128 * wing && wing < 0.27
            || lift > 0.148 && lift < 0.219 - 0.09 * wing && wing < 0.214
        {
            return Charge;
        }
    }
    if x < 0.115 - (y - 0.006).abs() * 0.51 && (-0.191..0.163).contains(&y) {
        return if x + 0.61 * y.abs() < 0.048 {
            Gold
        } else {
            Charge
        };
    }
    if y > 0.103 && y < 0.347 - 0.33 * x && x < 0.48 * y - 0.008 {
        return if (x - 0.15 * y).abs() < 0.01 && y > 0.19 {
            Gold
        } else {
            Charge
        };
    }
    Field
}

pub(super) fn weave(seat: u8, dye: usize, bold: bool) -> Image {
    let colour = TEAM_COLOURS[dye].to_srgba();
    let scale = |v: [u8; 3], k: f32| v.map(|c| (c as f32 * k) as u8);
    let ground = [colour.red, colour.green, colour.blue].map(|c| (c * 221. + 7.) as u8);
    let dark = !bold && matches!(dye, 3 | 4 | 7);
    let border = if dark { SOOT } else { BRONZE };
    let face = if dark { SOOT } else { FLAX };
    crate::marks::colours::loom(|u, v| {
        let edge = v.min(1. - v);
        let hem = edge.min(1.42 * u.min(1. - u));
        let x = (u * 23.).fract();
        let y = (v * 16.).fract();
        if hem < 0.014 {
            return border;
        }
        if hem < 0.042 {
            return if (x.min(1. - x) + y.min(1. - y)) < 0.155 {
                FLAX
            } else {
                GILT
            };
        }
        if hem < 0.061 {
            return scale(ground, 0.60);
        }
        if hem < 0.073 {
            return if dark { SOOT } else { GILT };
        }
        // Hoist sleeve with paired eyes, then a narrow bullion chain.
        if u < 0.108 {
            let eye = Vec2::new(1.6 * (u - 0.076), edge - 0.114).length();
            if eye < 0.014 {
                return SOOT;
            }
            if eye < 0.030 || (u > 0.088 && u < 0.097 && y > 0.19) {
                return GILT;
            }
            return scale(ground, 0.69);
        }
        let p = (Vec2::new(u, v) - Vec2::new(0.408, 0.495)) * Vec2::new(1.36, 1.);
        let field = if bold && u < 0.71 {
            [33, 28, 29]
        } else {
            ground
        };
        if u > 0.69 {
            // The diamond clasp and return braid follow the cut fly.
            let dx = (u - 0.816).abs();
            let dy = (v - 0.50).abs();
            let d = dx * 1.74 + dy * 0.67;
            if d < 0.066
                || (0.118..0.141).contains(&d)
                || (1.25 * dx + (edge - 0.164).abs()) < 0.038
            {
                return if d < 0.066 { face } else { GILT };
            }
            if u > 0.905 && u < 0.922 {
                return border;
            }
            if u > 0.89 || dx < 0.047 {
                return scale(field, 0.84);
            }
        }
        match badge(seat, p) {
            Charge => face,
            Gold => {
                if bold {
                    FLAX
                } else if dark {
                    BRONZE
                } else {
                    GILT
                }
            }
            Cut => SOOT,
            Field => {
                if p.abs().max_element() < 0.388
                    && [Vec2::X, Vec2::Y, Vec2::NEG_X, Vec2::NEG_Y]
                        .into_iter()
                        .any(|d| matches!(badge(seat, p + d * 0.011), Charge | Gold))
                {
                    return if dark { FLAX } else { SOOT };
                }
                let rib = ((u * 4.5 + v * 3.).fract() - 0.5).abs() < 0.036;
                let cross = ((u * 4.5 + 3. - v * 3.).fract() - 0.5).abs() < 0.036;
                if rib || cross {
                    scale(field, 0.915)
                } else {
                    field
                }
            }
        }
    })
}

#[test]
fn the_eight_charges_survive_reduction_and_loss_of_colour() {
    let mut badges = std::collections::BTreeSet::new();
    for seat in 0..8 {
        let mut stencil = 0u64;
        for y in 0..8 {
            for x in 0..8 {
                let p = (Vec2::new(x as f32, y as f32) - 3.5) * 0.09;
                stencil = (stencil << 1) | u64::from(matches!(badge(seat, p), Charge | Gold));
            }
        }
        assert!(stencil.count_ones() >= 9);
        assert!(badges.insert(stencil));
    }
}
