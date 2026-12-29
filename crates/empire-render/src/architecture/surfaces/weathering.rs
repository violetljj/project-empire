//! Weathering runs along the fibres of cedar, across the faults in stone.
//! Two narrow swatches in the same joinery atlas, not another material,
//! texture fetch or a view-dependent shader. Y wraps on the bark cut.
use super::noise;
use bevy::prelude::*;

pub(super) const HEIGHT: usize = 192;
const GIRTH: i32 = 160;
const EDGE: f32 = (HEIGHT as i32 - GIRTH) as f32 / 2.;

pub(super) fn girth(turn: f32) -> f32 {
    EDGE + turn * GIRTH as f32
}

pub(super) struct Cut {
    pub colour: Vec3,
    pub height: f32,
}

fn soften(x: f32) -> f32 {
    x * x * (3. - 2. * x)
}

// Periodic value noise. Keep the same knot on both banks of a seam.
fn pool(x: f32, y: f32, period: i32) -> f32 {
    let a = x.floor();
    let b = y.floor();
    let left = a as i32;
    let row = b as i32;
    let s = soften(x - a);
    let sample = |r: i32| {
        let index = r.rem_euclid(period) as usize;
        noise(left as usize, index).lerp(noise((left + 1) as usize, index), s)
    };
    sample(row).lerp(sample(row + 1), soften(y - b))
}

fn cut(x: f32, lo: f32, hi: f32) -> f32 {
    soften(((x - lo) / (hi - lo)).clamp(0., 1.))
}

// The distance between the two nearest centres drops to zero where
// scales meet. The lattice wraps round the branch, not across the saw
// cut. Offset the seed indices so the seam isn't a row of equal cells.
fn plates(u: f32, turn: f32) -> (f32, f32) {
    const COUNT: i32 = 17;
    let p = Vec2::new(u / 33., turn * COUNT as f32);
    let base = p.floor().as_ivec2();
    let (mut first, mut second, mut age) = (f32::MAX, f32::MAX, 0.);
    for row in base.y - 1..=base.y + 1 {
        let phase = row.rem_euclid(COUNT) as usize + 137;
        for col in base.x - 1..=base.x + 1 {
            let index = (col + 18) as usize;
            let offset = Vec2::new(noise(index, phase), noise(index, phase + 41));
            let point = Vec2::new(col as f32, row as f32) + Vec2::splat(0.5) + offset * 0.89;
            let d = point.distance_squared(p);
            if d < first {
                second = first;
                first = d;
                age = noise(index, phase + 83);
            } else {
                second = second.min(d);
            }
        }
    }
    (second.sqrt() - first.sqrt(), age)
}

pub(super) fn cedar(x: usize, y: usize) -> Cut {
    let u = x as f32;
    let v = (y as f32 - EDGE) / GIRTH as f32;
    let grit = noise(x, y % GIRTH as usize);
    let pitch = pool(u / 73., v * 5., 5);
    let curl = pool(u / 34., v * 10., 10);
    let dent = pool(u / 11., v * 21., 21);
    let warp = v + 0.076 * pitch + 0.039 * curl + 0.02 * dent + 0.005 * grit;
    let (bevel, age) = plates(u + curl * 12. + dent * 5., warp);
    let strip = pool(u / 41., warp * 33., 33);
    let bark = pool(u / 21., warp * 61., 61);
    let fibres = pool(u / 12., warp * 87., 87);
    // Each scale sheds along just part of its rim. Darken the exposed
    // bed and leave a narrow bright lip, broken by fibres and shifting
    // lichens. Long deep splits run through several scales at a time.
    let rough = bevel + grit * 0.052;
    let crack = 1. - cut(rough, 0.008, 0.154);
    let lip = (1. - cut((rough - 0.195).abs(), 0.01, 0.104)) * cut(bark + age, -0.26, 0.29);
    let seam = pool(u / 76. + dent * 0.42, warp * 14., 14);
    let deep = 1. - cut(seam.abs(), 0.017, 0.109);
    let peel = cut(dent + 0.64 * strip + grit * 0.29, 0.16, 0.41);
    let flake = 0.29 * bark + 0.245 * fibres + 0.22 * dent + 0.22 * grit;
    let hollow = 0.56 * deep + crack * (0.39 + 0.37 * curl);
    let light = 0.739 + 0.28 * strip + 0.275 * age + flake + lip * 0.22 - hollow;
    let grey = Vec3::new(0.99, 1.14, 1.31);
    let bud = Vec3::new(1., 0.90, 0.77);
    let dye = bud.lerp(grey, cut(pitch + strip * 0.54, -0.18, 0.28));
    let dry = dye * light.clamp(0.101, 0.98) + Vec3::splat(0.21 * peel);
    let lichen = cut(
        curl - pitch * 0.47 + (bark + grit) * 0.28 - hollow * 0.6,
        0.29,
        0.56,
    );
    Cut {
        colour: dry.lerp(
            Vec3::new(0.42, 0.774, 0.415) + Vec3::splat(fibres * 0.51),
            lichen,
        ),
        height: 0.52 + flake * 0.67 + strip * 0.38 + lip * 0.157 + peel * 0.208 - hollow * 0.97,
    }
}

// Mineral intrusion, lime staining and clusters of pores. Cracks stop
// inside the block. No painted mortar: the real joint casts its own shade.
pub(super) fn lime(x: usize, y: usize) -> Cut {
    let p = Vec2::new(x as f32, y as f32);
    let vein = |p: Vec2| pool(p.x + 7.3, p.y, 512);
    let fines = noise(x, y);
    let quartz = vein(p / 4.);
    let stain = vein(p / 57.);
    let rind = vein(p / 16. + Vec2::splat(quartz * 0.56));
    let warp = p + Vec2::new(24. * stain + 7. * rind, 11. * rind + 3. * quartz);
    let fault = vein((warp + Vec2::new(0., 0.32 * p.x)) / 37.);
    let slit = (1. - cut(fault.abs(), 0.004, 0.047)) * cut(rind - stain, -0.29, 0.22);
    let pits = cut(fines + quartz * 0.6 - rind * 0.27, 0.32, 0.61);
    let speckle = fines * 0.176 + quartz * 0.20 + rind * 0.22;
    let mark = cut(
        stain + 0.69 * rind + 0.33 * quartz + 0.18 * fines,
        0.14,
        0.37,
    );
    let face = Vec3::new(0.99, 1., 1.).lerp(Vec3::new(0.53, 0.63, 0.36), mark * 0.77);
    let light = 0.81 - 0.206 * fault + speckle - 0.23 * pits - 0.39 * slit;
    Cut {
        colour: face * light.clamp(0.14, 1.),
        height: 0.53 + speckle * 0.81 - 0.31 * pits - 0.41 * slit + 0.13 * mark,
    }
}

// A lengthwise cut, not a tiled array of planks. A single thin brace,
// turned stave or narrow strake must not acquire extra black panel joints.
// The fibres converge around the heart of a knot and part again beyond it.
// Both colour and relief are made once, in the same patch of the old atlas.
pub(super) fn heartwood(x: usize, y: usize) -> Cut {
    let u = x as f32;
    let v = y as f32;
    let dust = noise(x, y);
    let long = pool(u / 133., v / 29., 347);
    let drift = pool(u / 93., v / 12., 347);
    // One oblique group per billet, with ample clear wood between knots.
    let row = y / 88;
    let dx = (u - (253. + noise(361, row) * 381.)) * 0.043;
    let dy = (v - (44. + row as f32 * 88. + noise(135, row) * 24.)) * 0.11;
    let swell = 1. / (1. + dx * dx + dy * dy);
    let bend = v + 37. * dy * swell + 8.4 * long + 3.7 * drift;
    let fibre = pool(u / 54., bend * 0.33, 347);
    let check = pool(u / 39., bend * 0.78 + 0.85 * fibre, 659);
    let sap = cut(fibre + 0.46 * long - 0.28 * drift, 0.04, 0.41);
    let groove = cut(check + fibre * 0.27 + dust * 0.11, 0.21, 0.52);
    let heart = cut(swell, 0.46, 0.88);
    let ridge = groove * (0.69 + drift * 0.42) + 0.83 * heart;
    let grain = 0.17 * dust - 0.12 * check + 0.14 * drift + 0.20 * long;
    let light = (0.79 + grain + 0.12 * sap - 0.42 * ridge).clamp(0.22, 1.);
    let silver = cut(long - 0.31 * drift + 0.15 * dust, -0.16, 0.34);
    let tint = Vec3::new(1., 0.95, 0.89).lerp(Vec3::new(0.92, 1.025, 1.19), silver);
    Cut {
        colour: (tint * light).min(Vec3::ONE),
        height: 0.61 + 0.49 * grain - 0.32 * ridge + 0.07 * sap,
    }
}
