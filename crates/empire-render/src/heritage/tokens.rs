//! Smaller companions at civic and ceremonial buildings. Not a second
//! town monument or a player-colour rally point.
use super::*;

pub(super) fn carve(k: &mut Casting, style: Tradition) {
    k.taper([0., -0.026, 0.], [0.362, 0.251], [0.24, 0.192], 0.244, ASH);
    match style {
        Tradition::Aegis => {
            k.boxed([0., 0.51, 0.], [0.112, 0.655, 0.092], BARK);
            k.boxed([0., 0.844, 0.], [0.354, 0.054, 0.097], GOLD);
            for s in [-1., 1.] {
                let pts = [
                    [0., 0.306, 0.125],
                    [s * 0.149, 0.531, 0.067],
                    [s * 0.166, 0.804, 0.073],
                    [0., 0.759, 0.115],
                ];
                k.face(&pts, if s > 0. { MARBLE } else { BLUE });
                for edge in pts.windows(2) {
                    k.beam(edge[0], edge[1], 0.019, 0.019, BRONZE);
                }
            }
            k.drum([0., 0.834, 0.], 0.094, 0., 0.208, 6, BRONZE);
        }
        Tradition::Jade => {
            k.drum([0., 0.189, 0.], 0.066, 0.053, 0.433, 8, RED);
            k.drum([0., 0.583, 0.], 0.126, 0.126, 0.059, 8, GOLD);
            k.drum([0., 0.626, 0.], 0.093, 0.126, 0.153, 8, RED);
            k.drum([0., 0.779, 0.], 0.126, 0.091, 0.142, 8, RED);
            for y in [0.673, 0.829] {
                k.drum([0., y, 0.], 0.124, 0.124, 0.013, 8, GOLD);
            }
            k.taper([0., 0.911, 0.], [0.389, 0.263], [0.099, 0.052], 0.141, IRON);
            k.boxed([0., 1.049, 0.], [0.201, 0.042, 0.054], GOLD);
        }
        Tradition::Steppe => {
            k.drum([0., 0.196, 0.], 0.051, 0.041, 0.859, 7, BARK);
            for s in [-1., 1.] {
                k.beam(
                    [0., 0.956, 0.],
                    [s * 0.157, 1.139, 0.],
                    0.051,
                    0.052,
                    MARBLE,
                );
                k.beam([0., 0.921, 0.], [s * 0.141, 0.864, 0.], 0.044, 0.04, BRONZE);
                for i in 0..3 {
                    let x = s * (0.058 + i as f32 * 0.041);
                    k.beam(
                        [x, 0.881, 0.],
                        [x + s * 0.039, 0.342 + i as f32 * 0.105, 0.106],
                        0.034,
                        0.015,
                        [RED, JADE, MARBLE][i],
                    );
                }
            }
        }
        Tradition::North => {
            k.boxed([0., 0.533, 0.], [0.145, 0.688, 0.088], BARK);
            hoop(k, 0.684, 0.084, 0.192, 0.044, BRONZE);
            hoop(k, 0.684, 0.067, 0.151, 0.143, BLUE);
            hoop(k, 0.684, 0.121, 0.062, 0.059, GOLD);
            k.taper([0., 0.85, 0.], [0.135, 0.09], [0.014, 0.025], 0.221, BARK);
        }
        Tradition::Oasis => {
            k.drum([0., 0.194, 0.], 0.078, 0.108, 0.164, 9, BLUE);
            k.drum([0., 0.355, 0.], 0.108, 0.127, 0.234, 9, JADE);
            k.drum([0., 0.583, 0.], 0.131, 0.051, 0.15, 9, BLUE);
            k.drum([0., 0.731, 0.], 0.061, 0.084, 0.104, 9, GOLD);
            for s in [-1., 1.] {
                k.beam(
                    [s * 0.082, 0.689, 0.],
                    [s * 0.176, 0.719, 0.],
                    0.029,
                    0.03,
                    GOLD,
                );
                k.beam(
                    [s * 0.176, 0.719, 0.],
                    [s * 0.1, 0.51, 0.],
                    0.027,
                    0.037,
                    GOLD,
                );
            }
        }
        Tradition::Sun => {
            for i in 0..4 {
                let x = 0.361 - 0.047 * i as f32;
                k.boxed(
                    [0., 0.26 + 0.104 * i as f32, 0.],
                    [x, 0.112, 0.219],
                    [RED, MARBLE, JADE, BRONZE][i],
                );
            }
            for i in -2..=2 {
                let x = i as f32 * 0.082;
                k.beam(
                    [0., 0.571, 0.],
                    [x, 1.077 - x.abs(), 0.],
                    0.043,
                    0.051,
                    if i % 2 == 0 { JADE } else { RED },
                );
            }
            hoop(k, 0.661, 0.125, 0.104, 0.1, GOLD);
        }
        Tradition::Purple => {
            k.drum([0., 0.191, 0.], 0.093, 0.071, 0.513, 10, MARBLE);
            for y in [0.233, 0.633] {
                k.drum([0., y, 0.], 0.112, 0.12, 0.067, 10, BLUE);
            }
            k.boxed([0., 0.729, 0.], [0.32, 0.073, 0.208], GOLD);
            k.dome([0., 0.758, 0.], 0.13, 0.232, 10, JADE);
            k.drum([0., 0.984, 0.], 0.032, 0., 0.163, 8, GOLD);
        }
        Tradition::Forge => {
            k.taper([0., 0.173, 0.], [0.274, 0.201], [0.174, 0.149], 0.36, IRON);
            k.taper(
                [0., 0.527, 0.],
                [0.151, 0.147],
                [0.383, 0.172],
                0.159,
                BRONZE,
            );
            k.boxed([0., 0.708, 0.], [0.39, 0.074, 0.189], IRON);
            k.beam([-0.12, 0.742, 0.], [0.1, 1.054, 0.], 0.057, 0.055, BARK);
            k.beam([-0.014, 1.075, 0.], [0.142, 0.966, 0.], 0.114, 0.119, GOLD);
        }
    }
}
