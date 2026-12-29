//! The weigh hall has twelve radial gores (ford_exchange.canvas). Each
//! course is split in two above a matching dark lining. The old reversed
//! loops fan from opposite corners, so the lining pierces a twisted quad.
//! Give both layers the same grid, diagonal and draw into the same seam.
use super::{Cut, Shell, loom::Cloth};
use bevy::prelude::*;

fn course(s: &Shell, start: usize) -> bool {
    let tile = |i: usize| {
        let [u, v] = s.uv[i];
        (6. * u) as u32 + 6 * (6. * v) as u32
    };
    let p = s.p;
    if p[start][1] < 2.08
        || s.n[start][1] < 0.22
        || !matches!(tile(start), 12 | 13 | 28)
        || p[start + 1] != p[start + 8]
        || p[start + 2] != p[start + 11]
    {
        return false;
    }
    [start, start + 8].into_iter().all(|half| {
        (0..4).all(|corner| {
            let top = half + corner;
            let back = half + 7 - corner;
            p[top][0] == p[back][0]
                && p[top][2] == p[back][2]
                && (0.0205..0.0235).contains(&(p[top][1] - p[back][1]))
                && tile(top) == tile(start)
                && tile(back) == 3
        })
    })
}

pub(super) fn survey(shell: &Shell) -> Vec<usize> {
    let all: Vec<_> = (0..shell.p.len().saturating_sub(15))
        .filter(|&i| course(shell, i))
        .collect();
    if all.len() != 48 {
        return Vec::new();
    }
    // Twelve bays close into a ring. Don't absorb the leather tabs, metal
    // flashing or the separate oak ribs interleaved with the cloth loops.
    for (row, &i) in all.iter().enumerate() {
        let next = all[(row + 4) % 48];
        let a = [i + 9, i + 10].map(|j| shell.p[j]);
        if a != [shell.p[next], shell.p[next + 3]] {
            return Vec::new();
        }
        if row % 4 != 3 {
            let b = all[row + 1];
            if [i + 3, i + 2, i + 10].map(|j| shell.p[j]) != [b, b + 1, b + 9].map(|j| shell.p[j]) {
                return Vec::new();
            }
        }
    }
    all
}

pub(super) fn sew(out: &mut Cloth, shell: &Shell, rows: &[usize]) {
    let lengths = [0., 0.12, 0.44, 0.77, 0.96];
    for gore in rows.as_chunks::<4>().0 {
        for back in [false, true] {
            for half in [0, 1] {
                for (row, &start) in gore.iter().enumerate() {
                    let [a, b, c, d] = [1, 2, 3, 0].map(|i| {
                        shell.thread(start + half * 8 + if back { 7 - i } else { i }, Cut::Fair)
                    });
                    out.patch(
                        [0., 0.27, 0.77, 1.],
                        [0., 0.48, 1.],
                        back,
                        row > 0,
                        |_, j, u, v| {
                            let mut point = a.mix(d, u).mix(b.mix(c, u), v);
                            let t = if half == 0 {
                                0.48 * (1. - u)
                            } else {
                                (1. - u) + 0.48 * u
                            };
                            let f = ((1. - v) * lengths[row] + v * lengths[row + 1]) / 0.96;
                            let pull = 16. * t * (1. - t) * f * (1. - f);
                            let ripple = (point.p.x * 8.6 - point.p.z * 5.9).sin();
                            point.p.y -= pull * (0.006 + u * (1. - u) * (0.046 + 0.019 * ripple));
                            let stitch = if (row == 0 && j == 2) || (row == 1 && j == 0) {
                                0.64
                            } else {
                                1.
                            };
                            let rail = if half == 0 { u } else { 1. - u };
                            let light =
                                0.96 + 0.16 * rail - 0.27 * rail.powi(8) + 0.095 * ripple * pull;
                            point.shade(Vec3::splat(if back { 0.64 } else { light * stitch }))
                        },
                    );
                }
            }
        }
    }
}
