//! A single lightning-split cedar against each outer jamb. Springing
//! roots grip the actual projecting ledges; the gate opening stays clear.
use super::{CUT, Kit, TAU, creepers, quad};
use bevy::prelude::*;

const BARK: Vec3 = Vec3::new(0.109, 0.060, 0.033);
const FURROW: Vec3 = Vec3::new(0.036, 0.023, 0.016);
type Knot = (Vec3, f32);

// Hermite centreline, measured at the forks. Transport the cross section
// from one ring to the next: using a fresh horizontal reference at each
// bend flips the ridges over when a limb doubles back towards the stone.
fn sweep<const N: usize>(k: &mut Kit, path: &[Knot], phase: f32, split: bool) {
    let tangent = |i: usize| {
        let p = path[i].0;
        let a = path[i.saturating_sub(1)].0;
        let b = path[(i + 1).min(path.len() - 1)].0;
        ((p - a).normalize_or_zero() + (b - p).normalize_or_zero()).normalize_or(Vec3::Y)
    };
    // Sample by length rather than knot index. A knot added to turn a
    // tight corner should not stretch the bark on the entire limb.
    let extent = path
        .windows(2)
        .map(|p| p[0].0.distance(p[1].0))
        .sum::<f32>();
    let mut distance = 0.;
    let steps = if N >= 9 { 3 } else { 2 };
    let mut guide = Vec3::Z;
    let mut last = None;
    for (i, pair) in path.windows(2).enumerate() {
        let (a, base) = pair[0];
        let (b, tip) = pair[1];
        let length = a.distance(b);
        let u = tangent(i) * length;
        let v = tangent(i + 1) * length;
        for step in usize::from(i != 0)..=steps {
            let t = step as f32 / steps as f32;
            let s = 1. - t;
            let centre = a.lerp(b, t * t * (1. + 2. * s)) + (u * s - v * t) * (s * t);
            let axis = (u * (s * (1. - 3. * t)) + (b - a) * (6. * s * t) + v * (t * (3. * t - 2.)))
                .normalize_or(Vec3::Y);
            guide = (guide - axis * guide.dot(axis)).normalize_or(axis.any_orthonormal_vector());
            let side = guide.cross(axis);
            let radius = base * s + tip * t;
            let end = split && i + 2 == path.len() && step == steps;
            let run = i as f32 + t;
            let rim: [Vec3; N] = std::array::from_fn(|j| {
                let angle = TAU * j as f32 / N as f32;
                let (sn, cs) = (angle + phase + 0.11 * (run + phase).sin()).sin_cos();
                let lobe = 1.
                    + 0.119 * (angle * 3. + run * 0.41).cos()
                    + 0.076 * (angle * 5. + phase).sin();
                let split_end = if end {
                    let tooth = (angle * 4. + phase).sin().max(0.);
                    axis * radius * (tooth.powi(3) * 1.17 + 0.264 * cs)
                } else {
                    Vec3::ZERO
                };
                centre + (guide * (cs * 0.89) + side * sn) * radius * lobe + split_end
            });
            let furrow = |j: usize| (j as f32 * 23.71 + phase + run * 0.19).sin();
            let silver = ((centre.y - 1.8) * 0.147).clamp(0., 0.39);
            let pigment = std::array::from_fn(|j| {
                let grain = FURROW.lerp(BARK, 0.85 + 0.32 * furrow(j));
                let wood = grain.lerp(Vec3::new(0.169, 0.131, 0.093), silver);
                // Water darkens the heel. Moss takes the hollows on the
                // underside of the arm, never the entire root uniformly.
                let under = (centre - rim[j]).y / radius.max(0.001);
                let stain = (0.37 - centre.y * 0.51 + 0.28 * furrow(j)).clamp(0., 0.79);
                let moss = (0.11 + 0.39 * under - 0.24 * furrow(j)).clamp(0., 0.84);
                wood.lerp(Vec3::new(0.043, 0.052, 0.015), moss) * (1. - 0.45 * stain)
            });
            // One turn closes exactly on the periodic 160-texel stripe.
            // Shorter branches pick up different lengths and knots.
            let along = (distance + length * t) / extent.max(0.001);
            let bark = |turn: f32| {
                let span = (0.39 + extent * 0.131).min(1.);
                let cut = (1. - span) * (0.5 + 0.5 * phase.sin());
                let skew = 0.034 * (along * 12. + phase).sin();
                let twist = 0.015 * (along * 16. + TAU * turn).sin();
                crate::architecture::surfaces::bark_uv(cut + span * along, turn + skew + twist)
            };
            last = Some(k.cambium(
                rim,
                axis,
                (base - tip) / length.max(0.001),
                pigment,
                bark,
                last,
            ));
            if end {
                for j in 0..N {
                    let m = (j + 1) % N;
                    // Ochre sapwood around a scooped, rain-darkened core.
                    let hollow = centre - axis * radius * 0.23;
                    let l = rim[j].lerp(hollow, 0.33);
                    let r = rim[m].lerp(hollow, 0.33);
                    quad(k, [rim[m], rim[j], l, r], CUT * (0.61 + 0.24 * furrow(j)));
                    k.face(
                        &[r, l, hollow].map(|p| p.to_array()),
                        (BARK * 0.72).to_array(),
                    );
                }
            }
        }
        distance += length;
    }
}

// The age of the trunk reads in the silhouette. One crown reaches over
// the old road cut (outwards only); the other ends in wet, split wood.
pub(super) fn cedar(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    let shoulder = v(-0.773, 2.206, 0.181);
    let split = v(-0.763, 2.866, 0.04);
    let crook = v(if tall { -0.676 } else { -0.708 }, 1.779, 0.492);
    let foot = v(if tall { -0.614 } else { -0.535 }, 0.83, 0.588);
    // Follow the exposed buttress from the soil to the crown in a single
    // sweep. Its grain runs through the fork; only the buried side of the
    // older stem ends at the fork, fully within the collar.
    let mut trunk = vec![
        // Tuck behind the loose slab. A root which came back out on
        // its front face read as a severed finger stuck to the stone.
        (v(-0.083, -0.948, 0.331), 0.017),
        (v(-0.209, -0.532, 0.513), 0.046),
        (v(-0.477, -0.246, 0.722), 0.073),
        (v(if tall { -0.651 } else { -0.548 }, 0.127, 0.756), 0.107),
        (v(if tall { -0.72 } else { -0.623 }, 0.412, 0.596), 0.123),
        (foot, 0.134),
        (v(if tall { -0.502 } else { -0.425 }, 1.053, 0.691), 0.148),
        (v(-0.515, 1.299, 0.585), 0.154),
        (crook, 0.178),
        (v(-0.747, 1.993, 0.329), 0.232),
        (shoulder, 0.293),
        (split, 0.253),
    ];
    sweep::<13>(
        k,
        &[
            (v(-1.086, -0.89, -0.37), 0.447),
            (v(-0.93, 0.144, -0.116), 0.39),
            (v(-0.869, 0.925, 0.063), 0.324),
            (v(-0.876, 1.556, 0.079), 0.267),
            (v(-0.847, 1.914, 0.108), 0.244),
            (shoulder, 0.171),
            (shoulder + v(0., 0.252, -0.056), 0.074),
        ],
        1.12 + dir,
        false,
    );
    if tall {
        let fork = v(-1.513, 3.782, -0.191);
        let elbow = v(-1.972, 4.12, -0.022);
        trunk.extend([
            (v(-1.038, 3.333, -0.146), 0.231),
            (fork, 0.174),
            (v(-1.61, 4.149, -0.24), 0.099),
            (v(-1.56, 4.401, -0.359), 0.061),
        ]);
        sweep::<10>(
            k,
            &[
                (fork, 0.149),
                (elbow, 0.112),
                (v(-2.461, 4.229, -0.034), 0.065),
                (v(-2.736, 4.392, -0.18), 0.013),
            ],
            2.74,
            false,
        );
        sweep::<7>(
            k,
            &[
                (elbow, 0.071),
                (v(-2.098, 4.401, -0.103), 0.052),
                (v(-2.059, 4.599, -0.157), 0.029),
                (v(-2.17, 4.738, -0.104), 0.005),
            ],
            0.67,
            false,
        );
        // One live side shoot survives the split.
        let bud = v(-2.19, 4.044, 0.354);
        sweep::<7>(
            k,
            &[
                (elbow, 0.052),
                (v(-2.081, 4.06, 0.218), 0.038),
                (bud, 0.018),
            ],
            dir,
            false,
        );
        for i in 0..5 {
            let a = i as f32 * 2.4;
            creepers::frond(
                k,
                bud,
                v(
                    -0.29 + 0.26 * a.cos(),
                    0.19 * a.sin(),
                    0.22 + 0.174 * a.sin(),
                ),
                a,
            );
        }
    } else {
        trunk.extend([
            (v(-0.95, 3.203, 0.093), 0.195),
            (v(-1.221, 3.531, -0.16), 0.135),
        ]);
        sweep::<9>(
            k,
            &[
                (split, 0.128),
                (v(-0.711, 3.218, -0.187), 0.092),
                (v(-0.864, 3.456, -0.32), 0.057),
            ],
            3.7,
            true,
        );
    }
    sweep::<16>(k, &trunk, dir, true);
    roots(k, dir, crook, foot, tall);
}

fn roots(k: &mut Kit, dir: f32, crook: Vec3, foot: Vec3, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    let heel = v(if tall { -1.126 } else { -0.991 }, 0.589, 0.668);

    // The far buttress grips the outer ledge and dives into the slope.
    sweep::<9>(
        k,
        &[
            (crook, 0.127),
            (v(-0.864, 1.471, 0.37), 0.101),
            (v(-0.945, 0.977, 0.508), 0.116),
            (heel, 0.141),
            (v(-1.216, 0.327, 0.742), 0.107),
            (v(-1.361, 0.18, 0.506), 0.073),
            (v(-1.628, -0.422, 0.285), 0.016),
        ],
        1.3,
        false,
    );
    sweep::<6>(
        k,
        &[
            (heel, 0.077),
            (v(-1.279, 0.413, 0.437), 0.057),
            (v(-1.396, 0.081, 0.205), 0.033),
            (v(-1.681, -0.417, 0.103), 0.007),
        ],
        4.3,
        false,
    );
    // Fingers part just under the lowest course. One jams between the
    // beds, the other doubles back and disappears into the cut bank.
    let spur = v(if tall { -0.53 } else { -0.404 }, 0.342, 0.657);
    sweep::<7>(
        k,
        &[
            (foot, 0.071),
            (v(-0.542, 0.602, 0.603), 0.056),
            (spur, 0.051),
            (v(-0.39, 0.19, 0.618), 0.039),
            (v(-0.372, 0.071, 0.67), 0.029),
            (v(-0.172, -0.285, 0.792), 0.01),
        ],
        -0.82,
        false,
    );
    if !tall {
        sweep::<6>(
            k,
            &[
                (spur, 0.042),
                (v(-0.265, 0.309, 0.561), 0.034),
                (v(-0.099, 0.335, 0.512), 0.021),
                (v(-0.059, 0.273, 0.402), 0.008),
            ],
            0.29,
            false,
        );
    }
    // The heel needs to clear the high side of the hewn seat before
    // dropping to the lower ledge. Bend over the lip only after the
    // first fork, or the lower branch emerges alone from the cliff.
    let lock = v(if tall { -0.925 } else { -0.819 }, 0.213, 1.008);
    let elbow = v(-0.875, -0.371, 1.209);
    sweep::<8>(
        k,
        &[
            (heel, 0.094),
            (v(-1.058, 0.497, 0.846), 0.081),
            (lock, 0.093),
            (v(-0.982, -0.094, 1.193), 0.066),
            (elbow, 0.049),
            (v(-0.78, -0.608, 1.359), 0.035),
            (v(-0.84, -0.923, 1.285), 0.01),
        ],
        -2.1,
        false,
    );
    if tall {
        sweep::<6>(
            k,
            &[
                (lock, 0.048),
                (v(-0.713, 0.04, 0.813), 0.036),
                (v(-0.482, -0.045, 0.851), 0.03),
                (v(-0.372, -0.219, 0.978), 0.018),
                (v(-0.153, -0.317, 0.823), 0.007),
            ],
            2.2,
            false,
        );
    }
    let knee = v(-0.283, 0.807, 0.541);
    sweep::<7>(
        k,
        &[
            (foot, 0.079),
            (v(-0.448, 0.804, 0.567), 0.061),
            (knee, 0.052),
            (v(-0.126, 0.64, 0.515), 0.043),
            (v(0.082, 0.607, 0.518), 0.031),
            (v(0.19, 0.63, 0.432), 0.014),
        ],
        3.61,
        false,
    );
    if tall {
        sweep::<6>(
            k,
            &[
                (knee, 0.029),
                (v(-0.271, 0.661, 0.506), 0.023),
                (v(-0.361, 0.548, 0.489), 0.016),
                (v(-0.29, 0.343, 0.403), 0.006),
            ],
            0.99,
            false,
        );
    } else {
        sweep::<6>(
            k,
            &[
                (crook, 0.058),
                (v(-0.557, 1.738, 0.541), 0.038),
                (v(-0.493, 1.65, 0.566), 0.031),
                (v(-0.367, 1.633, 0.502), 0.023),
                (v(-0.29, 1.542, 0.432), 0.007),
            ],
            0.16,
            false,
        );
    }
    // A runner has lifted the cornice and exposed a pale split in its edge.
    let exit = v(-0.336, 2.623, 0.603);
    sweep::<8>(
        k,
        &[
            (v(-0.773, 2.866, 0.04), 0.117),
            (v(-0.509, 2.821, 318. / 1000.), 0.088),
            (v(-0.353, 2.724, 0.478), 0.069),
            (exit, 0.052),
            (v(-0.266, 2.486, 0.611), 0.042),
            (v(-0.173, 2.397, 0.557), 0.027),
            (v(-0.112, 2.344, 0.448), 0.012),
        ],
        0.56,
        false,
    );
}
