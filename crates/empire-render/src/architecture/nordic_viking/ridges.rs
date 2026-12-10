use super::{CUT, Kit, OAK, SHAKE, TAR};

// A ridge carried beyond both gables, terminating in swept-up carved boards.
// The two forked ends are deliberately visible at the normal game angle.
pub(super) fn keel(k: &mut Kit, x: f32, y: f32, z: f32, w: f32, d: f32) {
    let t = 0.058 * w;
    k.boxed([x, y, z], [t * 1.4, t * 1.15, d], TAR);
    for sign in [-1., 1.] {
        let end = z + sign * d * 0.5;
        let nose = end + sign * w * 0.092;
        k.beam([x, y, end - sign * w * 0.167], [x, y + 0.187 * w, nose], t * 1.3, t, CUT);
        k.beam([x, y + 0.164 * w, nose], [x, y + 0.259 * w, end + sign * w * 0.036], t, t, OAK);
        for hand in [-1., 1.] {
            k.beam([x + hand * w * 0.27, y - w * 0.279, end], [x - hand * w * 0.132, y + w * 0.141, end], t, t, TAR);
        }
    }
}

// The open bell stage sits on a narrow plank pad; its cut sides show daylight
// between the gable and the old stone shoulders.
pub(super) fn loft(k: &mut Kit, at: [f32; 3], w: f32, d: f32, rise: f32) {
    let [x, y, z] = at;
    k.boxed([x, y, z], [w * 0.89, w * 0.09, d * 0.87], OAK);
    for side in [-1., 1.] {
        for end in [-1., 1.] {
            k.boxed([x + w * 0.352 * side, y + rise * 0.5, z + d * 0.357 * end], [w * 0.096, rise, w * 0.096], TAR);
        }
        k.boxed([x + w * side * 0.354, y + rise * 0.30, z], [w * 0.061, rise * 0.275, d * 0.72], CUT);
    }
    let ridge = y + rise + 0.496 * w;
    k.boxed([x, y + rise, z], [w * 1.02, 0.066 * w, d], TAR);
    k.gable([x, y + rise, z], w, d, w * 0.496, SHAKE);
    keel(k, x, ridge, z, w, d);
}
