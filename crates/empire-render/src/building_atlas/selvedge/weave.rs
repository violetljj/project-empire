//! Tailor over the authored control cage, not a world- or screen-space
//! noise field. The ridge, both rails and the joints between bays stay put.
use super::{
    Cut, Shell,
    loom::{Cloth, Thread},
};
use bevy::prelude::*;

const WARP: [f32; 7] = [0., 0.094, 0.276, 0.5, 0.726, 0.907, 1.];

fn arch(t: f32) -> f32 {
    4. * t * (1. - t)
}

fn dye(shell: &Shell, cut: Cut, start: usize) -> Vec3 {
    // Retain the actual atlas dyes. The very pale council madder needs a
    // little more depth to read as the same cloth in the direct sun.
    let red = match cut {
        Cut::Gallery => {
            // The arcade and the through-market pack this swatch at
            // different scales. Average the whole bolt, not a corner.
            let strip = &shell.uv[start..start + cut.stride()];
            strip.iter().map(|uv| uv[0]).sum::<f32>() > 0.825 * strip.len() as f32
        }
        Cut::Council => shell.uv[start][0] > 1. / 6.,
        Cut::Fair => return Vec3::ONE,
    };
    if red {
        Vec3::new(0.96, 0.78, 0.69)
    } else {
        Vec3::new(1.02, 1., 0.93)
    }
}

fn canopy(out: &mut Cloth, shell: &Shell, cut: Cut, start: usize, back: bool) {
    let knots: &[f32] = match cut {
        Cut::Gallery => &[0., 0.53, 1.],
        Cut::Council => &[0., 0.275, 0.5, 0.725, 1.],
        Cut::Fair => &[0., 0.33, 0.72, 1.],
    };
    let thread = dye(shell, cut, start);
    for (row, edge) in knots.windows(2).enumerate() {
        let [a, b, c, d] = cut.quad(start, row, back).map(|i| shell.thread(i, cut));
        let span = edge[1] - edge[0];
        // Finish the catenary *between* courses. Don't lower the supports
        // as another global roof deformer would do. The council's tent has
        // a sharp change of slope at the actual ridgepole.
        let ridge = cut == Cut::Council;
        let camber = match cut {
            Cut::Gallery => 0.23 * span * span,
            Cut::Council => {
                if row == 0 || row == 3 {
                    0.018
                } else {
                    0.052
                }
            }
            Cut::Fair => 0.029,
        };
        out.patch(
            WARP,
            [0., 0.28, 0.675, 1.],
            back,
            row != 0 && !(ridge && row == 2),
            |i, _, u, t| {
                let mut point = a.mix(d, u).mix(b.mix(c, u), t);
                let v = edge[0] * (1. - t) + edge[1] * t;
                let pull = if ridge {
                    arch((v * 2.).fract())
                } else {
                    arch(v)
                };
                let phase = point.p.x * 8.31 + point.p.z * 3.61;
                // Stitched edges take more tension than the centre of a gore.
                // Bias the small diagonal tuck from one end, not every seam.
                let gather = arch(u) * (1. + 0.31 * (phase + 6.2 * u - v * 3.8).sin());
                let crease = 0.013 * gather + 0.007 * phase.sin();
                point.p.y -= camber * t * (1. - t) + pull * crease;
                let piping = [0.62, 1.16, 1.04, 0.96, 1., 1.08, 0.70][i];
                let fold = 1. - pull * (0.097 * gather + 0.034 * phase.cos());
                let light = if back {
                    Vec3::new(0.61, 0.54, 0.51)
                } else {
                    Vec3::splat(1.07 - 0.27 * (1. - v).powi(8))
                };
                point.shade(thread * light * (piping * fold))
            },
        );
    }
}

// Preserve the old atlas across the two halves of a scallop, but round
// the triangular tip. The three control points need not be at equal height.
fn bow([a, b, c]: [Thread; 3], u: f32) -> Thread {
    let mut p = if u <= 0.5 {
        a.mix(b, u * 2.)
    } else {
        b.mix(c, u * 2. - 1.)
    };
    p.p.y = a.p.y * (1. - u) + c.p.y * u + (b.p.y - (a.p.y + c.p.y) * 0.5) * arch(u);
    p
}

fn skirt(out: &mut Cloth, shell: &Shell, cut: Cut, start: usize, back: bool) {
    let hem = start + cut.courses() * 8;
    let [a, l, m, r, b] = [0, 1, 2, 3, 4].map(|i| {
        let rev = cut == Cut::Gallery && back;
        shell.thread(hem + if rev { 9 - i } else { i }, cut)
    });
    let thread = dye(shell, cut, start);
    let lining = if back {
        Vec3::new(0.54, 0.44, 0.39)
    } else {
        Vec3::ONE
    };
    let end = |u| {
        let top = a.mix(b, u);
        let mut tip = bow([l, m, r], u);
        // Roll over the hard timber. Below the rail the lobe hangs a little
        // farther forward, but never into the banner or out of a narrow lot.
        let room = match cut {
            Cut::Gallery => (1.487 - tip.p.z).min(0.030),
            Cut::Council => 0.021,
            Cut::Fair => 0.014,
        };
        let turn = (12.4 * top.p.x + top.p.y * 1.53).sin();
        tip.p.z += room * (0.71 + 0.27 * turn);
        tip.p.y -= arch(u) * (0.010 + 0.005 * turn);
        (top, tip)
    };
    out.patch(
        WARP,
        [0., 0.30, 0.55, 0.73, 0.87, 1.],
        back,
        false,
        |i, j, u, v| {
            let (top, tip) = end(u);
            let mut p = top.mix(tip, v);
            // Turn the last few millimetres back under the hem. The shadow
            // under this folded lip belongs to the cloth, never to the rod.
            p.p.z += arch(v) * (0.007 + 0.006 * arch(u));
            if cut != Cut::Fair {
                p.p.z += [0., 0., 0., 0., 0.003, -0.004][j];
            }
            let braid = match j {
                0 => Vec3::splat(0.58),
                2 => Vec3::splat(0.68),
                3 if cut != Cut::Fair => Vec3::new(1.37, 1.20, 0.90),
                5 => Vec3::splat(0.51),
                _ => Vec3::ONE,
            };
            let pinch = [0.69, 1.02, 1.07, 1., 0.94, 1.09, 0.72][i];
            p.shade(thread * braid * lining * pinch)
        },
    );
    if cut == Cut::Fair {
        // Only the orchard and dyers use a separate strip of honey silk.
        // Its UVs must never interpolate through to a neighbouring swatch.
        let [l0, l1, m1, r1, r0, m0] = [5, 6, 7, 8, 9, 10].map(|i| shell.thread(hem + i, cut));
        out.patch(WARP, [0., 0.61, 1.], back, true, |_, j, u, v| {
            let a = bow([l0, m0, r0], u);
            let b = bow([l1, m1, r1], u);
            let mut p = a.mix(b, v);
            p.p += end(u).1.p - a.p;
            p.p.z += [0., 0.004, -0.003][j];
            p.shade(lining * [0.86, 1.19, 0.52][j])
        });
    }
}

pub(super) fn sew(out: &mut Cloth, shell: &Shell, cut: Cut, start: usize) {
    for back in [false, true] {
        canopy(out, shell, cut, start, back);
        skirt(out, shell, cut, start, back);
    }
}
