//! Bind each outfit once at import. Two influences in the existing four-byte
//! vertex stream, retained by all four guard index sets. The fourth byte is
//! the transition from authored drape to the live leg chain.
use super::{Fit, drape, smooth};
use crate::vat::stride::MASK;
use bevy::{mesh::VertexAttributeValues, prelude::*};
mod standard;

fn weight(x: f32) -> u8 {
    (x.clamp(0., 1.) * 255.).round() as u8
}

// Mounted pole and fly share island 15. The fly trails behind Z=0;
// the shaft, blade, grip and sewn edge must keep following the hand.
// A pelisse with authored saddle weights (18) keeps exactly that blend.
// Keep in sync with drape/contacts.mjs.
fn cloth(p: Vec3, code: u8, t: f32) -> Option<[u8; 4]> {
    match code {
        255 if p.y > 1.17 && p.z < 0. => Some([15, 0, weight(smooth(0., -0.22, p.z)), 0]),
        34 if p.y > 0.70 && p.z < -0.16 => Some([2, 14, weight(smooth(-0.16, -0.41, p.z)), 0]),
        18 => Some([2, 14, weight(t), 0]),
        _ => None,
    }
}

// Author sections from the two legacy outfits (groups.json and the obj
// stream, not the order of the prototype). Hands and apron occupy the
// same space in bind pose. Check the seam landmarks before using ranges.
#[derive(Clone, Copy, PartialEq)]
enum Section {
    Cloth,
    Sleeve,
    Hand,
    Tool,
    Shoe,
}

// Two high bits select a sole; six low bits fade the correction up the
// shin. The four bytes of the existing gait stream still suffice.
fn sole(p: Vec3, mount: bool) -> u8 {
    let index = u8::from(p.x < 0.) + 2 * u8::from(mount && p.z < 0.);
    let strength = if mount {
        smooth(0.355, 0.095, p.y) * smooth(0.10, 0.195, p.z.abs())
    } else {
        smooth(0.325, 0.081, p.y)
    };
    let amount = (63. * strength).round() as u8;
    if amount == 0 {
        0
    } else {
        (index << 6) | amount
    }
}

// In the mounted palette the left arm chain is available for the
// cervical base (7), poll (8) and rein fist (9). Row 13 is the leather
// between bit and glove. Weights come from the bind mesh, never from
// a swinging lance or the nearest vertex of the current frame.
fn tack(p: Vec3, code: u8, t: f32, separate: bool) -> Option<[u8; 4]> {
    if code == 17 && p.z > 0.15 && p.y > 0.55 {
        // Behind the withers stay on the saddle. Above the throatlatch
        // the entire skull, ears and muzzle must rotate as one piece.
        let reach = p.z.min(0.15 + (p.y - 0.55) * 1.64);
        let base = smooth(0.15, 0.337, reach);
        let poll = smooth(0.353, 0.502, reach);
        if poll > 0. {
            return Some([7, 8, weight(poll), 0]);
        }
        return Some([7, 1, weight(1. - base), 0]);
    }
    if code == 33 || (!separate && code == 34 && p.z > 0.26) {
        // The horse archer's tack runs to a saddle knot, not a free
        // hand. Its issued mesh has no second joint weight.
        if !separate {
            return Some([8, 2, weight(smooth(0.52, 0.26, p.z)), 0]);
        }
        let along = smooth(0.10, 0.94, t);
        return Some(if along < 0.5 {
            [8, 13, weight(2. * along), 0]
        } else {
            [13, 9, weight(2. * along - 1.), 0]
        });
    }
    if code == 34 && separate && p.x > 0. && p.z > 0.055 {
        // Blend along the forearm, not across the knuckles. The fist,
        // thumb and end of the leather all reach the same rigid row.
        let f = smooth(0.055, 0.164, p.z) * smooth(0.008, 0.049, p.x) * smooth(1.073, 1.016, p.y);
        return Some([2, 9, weight(f), 0]);
    }
    None
}

impl Fit {
    fn sections(self, v: &[[f32; 3]]) -> Option<fn(usize) -> Section> {
        use Section::*;
        let same = |i: usize, height: f32| (v[i][1] - height).abs() < 0.002;
        match self {
            Self::Indigo if v.len() == 7616 && same(4587, 0.738) && same(7227, 0.330) => {
                Some(|i| match i {
                    4587..5044 => Sleeve,
                    5448..6424 => Shoe,
                    6424..7227 => Hand,
                    7227..7616 => Tool,
                    _ => Cloth,
                })
            }
            Self::Orchard if v.len() == 11073 && same(803, 0.350) && same(9805, 0.030) => {
                Some(|i| match i {
                    0..803 => Hand,
                    803..1192 => Tool,
                    6530..6955 | 7053..7478 => Sleeve,
                    9805..10299 | 10579..11073 => Shoe,
                    _ => Cloth,
                })
            }
            _ => None,
        }
    }

    pub(in crate::vat) fn skin(self, mesh: &mut Mesh) {
        let Some(VertexAttributeValues::Float32x3(vertices)) =
            mesh.attribute(Mesh::ATTRIBUTE_POSITION)
        else {
            return;
        };
        if self.fitted() {
            // The fittings are explicit: the blade passes the boots and a
            // hanging rein crosses the saddle. Height cannot identify them.
            let Some(VertexAttributeValues::Float32x2(links)) =
                mesh.attribute(Mesh::ATTRIBUTE_UV_1)
            else {
                return;
            };
            // Mounted archers share the bow and chest island. Never pull
            // their drawing hand off the string to follow a rein.
            let riding = self == Self::Knight;
            let separate = riding && links.iter().any(|p| p[0].round() == 33.);
            // A lance streamer and a full standard share the same grip.
            // Only the latter has a long return. Byte four is unused on
            // that mounted joint (hoof contacts use it on joint 1).
            let standard = mesh
                .indices()
                .filter(|_| separate)
                .and_then(|triangles| standard::cut(vertices, links, triangles));
            let tailored = separate && drape::enabled();
            let skirt = tailored.then(|| drape::Pattern::fit(vertices)).flatten();
            let panel = (tailored && skirt.is_none())
                .then(|| drape::Cut::fit(vertices, links))
                .flatten();
            let joints = links
                .iter()
                .zip(vertices)
                .enumerate()
                .map(|(index, (&[pair, t], &p))| {
                    let code = pair.round() as u8;
                    if let Some(cut) = skirt
                        && let Some(link) = cut.weights(index, Vec3::from(p), code)
                    {
                        return link;
                    }
                    if let Some(cut) = panel
                        && let Some(link) = cut.weights(Vec3::from(p), code)
                    {
                        return link;
                    }
                    if standard.as_ref().is_some_and(|fly| fly[index]) {
                        return [15, 0, weight(smooth(0., -0.22, p[2])), 255];
                    }
                    if separate && let Some(link) = cloth(Vec3::from(p), code, t) {
                        return link;
                    }
                    if riding && let Some(link) = tack(Vec3::from(p), code, t, separate) {
                        // Rigid skull and glove vertices only fetch one row.
                        if link[2] == 255 && link[1] != 1 {
                            return [link[1], link[1], 0, 0];
                        }
                        return link;
                    }
                    let joint = code & 15;
                    // The base island alone carries the legs. Exclude the
                    // stirrups, shield rim and blade even below knee level.
                    let contact = if joint == 1 {
                        sole(Vec3::from(p), self == Self::Knight)
                    } else {
                        0
                    };
                    let other = code >> 4;
                    // A rigid base island never blends with a second joint.
                    // Signal the shared saddle offset without a new vertex stream.
                    let mix = if joint == 1 && other == 1 {
                        u8::from(self == Self::Knight) * 255
                    } else {
                        weight(t)
                    };
                    [joint, other, mix, contact]
                })
                .collect();
            mesh.insert_attribute(MASK, VertexAttributeValues::Uint8x4(joints));
            mesh.remove_attribute(Mesh::ATTRIBUTE_UV_1);
            return;
        }
        let bind = self.bind();
        let sections = self.sections(vertices);
        let joints = vertices
            .iter()
            .enumerate()
            .map(|(index, &point)| {
                let section = sections.map(|lookup| lookup(index));
                let p = Vec3::from(point);
                let (x, y, z) = (p.x.abs(), p.y, p.z);
                let leg = if p.x > 0. { 4 } else { 10 };
                let arm = leg + 3;
                let shaft = self == Self::Spear && z > 0.14;
                let bow = self == Self::Bow
                    && ((p.x > 0.084 && z > 0.086 && y > 0.043) || (x < 0.007 && y < 0.008));
                if shaft || bow {
                    return [if shaft { 15 } else { 9 }, 2, 0, 0];
                }
                if section == Some(Section::Tool) {
                    return [15, 15, 0, 0];
                }
                if section == Some(Section::Hand) {
                    // Don't let wrist flex vary across a fist on the handle.
                    return [arm + 2, arm + 2, 0, 0];
                }
                let tool =
                    section.is_none() && self.worker() && p.x < -0.089 && y > 0.255 && y < 0.52;
                let cuff = if self.worker() { 0.113 } else { 0.125 };
                let sleeve = section.map_or(x > cuff && y > 0.35 && y < bind.neck_01.y, |s| {
                    matches!(s, Section::Sleeve | Section::Hand)
                });
                if tool || sleeve {
                    if tool || y < bind.lowerarm_l.y {
                        return [
                            arm + 1,
                            arm + 2,
                            weight(smooth(bind.lowerarm_l.y, bind.hand_l.y, y)),
                            0,
                        ];
                    }
                    let shoulder = smooth(bind.upperarm_l.y - 0.07, bind.upperarm_l.y + 0.016, y);
                    if shoulder > 0. {
                        return [arm, 2, weight(shoulder), 0];
                    }
                    return [
                        arm,
                        arm + 1,
                        weight(smooth(bind.upperarm_l.y - 0.05, bind.lowerarm_l.y, y)),
                        0,
                    ];
                }
                let below = if self == Self::Indigo {
                    // Full skirt: retain the cloth simulation, solve shoes and
                    // stockings only. The skirt's hem is outside the boot last.
                    section.map_or(
                        y < 0.051 || (y < 0.115 && x < 0.075 && z.abs() < 0.049),
                        |s| s == Section::Shoe,
                    )
                } else {
                    y < bind.thigh_l.y * 0.91
                };
                if below {
                    let h = bind.calf_l.y;
                    let ankle = bind.foot_l.y;
                    let drape = if self == Self::Indigo {
                        smooth(0.115, 0.055, y)
                    } else if self == Self::Orchard {
                        smooth(0.352, 0.24, y)
                    } else {
                        smooth(h + 0.065, h - 0.012, y)
                    };
                    if y < h - 0.052 {
                        return [
                            leg + 1,
                            leg + 2,
                            weight(smooth(ankle + 0.04, ankle - 0.009, y)),
                            weight(drape),
                        ];
                    }
                    return [
                        leg,
                        leg + 1,
                        weight(smooth(h + 0.052, h - 0.052, y)),
                        weight(drape),
                    ];
                }
                if y > bind.neck_01.y - 0.06 && z > -0.095 {
                    return [
                        2,
                        3,
                        weight(smooth(bind.neck_01.y - 0.06, bind.neck_01.y + 0.012, y)),
                        0,
                    ];
                }
                if y < bind.spine_02.y {
                    return [
                        0,
                        1,
                        weight(smooth(bind.pelvis.y - 0.05, bind.spine_02.y, y)),
                        0,
                    ];
                }
                [
                    1,
                    2,
                    weight(smooth(bind.spine_02.y, bind.upperarm_l.y - 0.02, y)),
                    0,
                ]
            })
            .collect();
        mesh.insert_attribute(MASK, VertexAttributeValues::Uint8x4(joints));
    }
}

#[test]
fn flying_cloth_never_lifts_steel_or_seams() {
    assert_eq!(
        cloth(Vec3::new(-0.21, 1.31, -0.26), 255, 0.),
        Some([15, 0, 255, 0])
    );
    assert_eq!(cloth(Vec3::new(-0.21, 1.39, 0.062), 255, 0.), None);
    assert_eq!(cloth(Vec3::new(-0.20, 1.40, 0.004), 255, 0.), None);
    assert_eq!(cloth(Vec3::new(-0.22, 1.03, -0.02), 255, 0.), None);
    assert_eq!(cloth(Vec3::new(0.08, 1.13, -0.13), 34, 0.), None);
    assert_eq!(
        cloth(Vec3::new(0.11, 0.88, -0.44), 34, 0.),
        Some([2, 14, 255, 0])
    );
    assert_eq!(
        cloth(Vec3::new(0.11, 0.88, -0.44), 18, 0.4),
        Some([2, 14, 102, 0])
    );
}

#[test]
fn tack_meets_the_skull_and_fist_but_not_the_blade_or_bow() {
    let palm = Vec3::new(0.075, 0.956, 0.203);
    let jaw = Vec3::new(-0.052, 0.812, 0.677);
    assert_eq!(tack(jaw, 17, 0., true), Some([7, 8, 255, 0]));
    assert_eq!(tack(jaw, 33, 0., true), Some([8, 13, 0, 0]));
    assert_eq!(tack(palm, 33, 1., true), Some([13, 9, 255, 0]));
    assert_eq!(tack(palm, 34, 0., true), Some([2, 9, 255, 0]));
    assert_eq!(tack(jaw, 34, 0., false), Some([8, 2, 0, 0]));
    assert_eq!(tack(palm, 34, 0., false), None);
    assert_eq!(tack(jaw, 255, 0., true), None);
    assert_eq!(tack(Vec3::new(0.11, 0.02, 0.31), 17, 0., true), None);
}
