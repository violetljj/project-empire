//! Six palette stations in bind space, sampled on the actual animated lining.
//! A split mantle uses two independent three-link strips instead.
use super::{Guide, HashMap, OnceLock, Palette, Score, score};
use bevy::prelude::*;

pub(super) const ROWS: [usize; 6] = [4, 5, 6, 10, 11, 12];

#[derive(Clone, Copy, Default)]
pub(in crate::vat::live) struct Drive {
    pub keys: [u32; 8],
    pub tag: u32,
    pub velocity: Vec3,
    pub turn: f32,
    pub at: Vec2,
}

#[derive(Clone, Copy)]
pub(in crate::vat::live) struct Cut {
    linked: bool,
    split: bool,
    end: f32,
}

impl Cut {
    pub(in crate::vat::live) fn fit(vertices: &[[f32; 3]], links: &[[f32; 2]]) -> Option<Self> {
        let (mut end, mut sides) = (0f32, 0u8);
        for (&[x, y, z], link) in vertices.iter().zip(links) {
            match link[0].round() as u8 {
                18 => {
                    return Some(Self {
                        linked: true,
                        split: false,
                        end: 0.45,
                    });
                }
                34 if y > 0.70 && z < -0.15 => {
                    end = end.max(-z);
                    sides |= if x.abs() <= 0.024 {
                        4
                    } else if x < 0. {
                        1
                    } else {
                        2
                    };
                }
                _ => {}
            }
        }
        (end > 0.15).then_some(Self {
            linked: false,
            split: sides == 3,
            end,
        })
    }

    pub(in crate::vat::live) fn weights(self, p: Vec3, code: u8) -> Option<[u8; 4]> {
        let start = match (self.linked, code) {
            (true, 18) => 0.069,
            (false, 34) if p.y > 0.70 && p.z < -0.15 => 0.15,
            _ => return None,
        };
        let count = if self.split { 3 } else { 6 };
        let start_index = if self.split && p.x > 0. { 3 } else { 0 };
        let u = ((-p.z - start) / (self.end - start)).clamp(0., 1.) * count as f32;
        let i = (u as usize).min(count - 1);
        let a = if i == 0 { 2 } else { ROWS[start_index + i - 1] };
        let b = ROWS[start_index + i];
        Some([
            a as u8 | 16,
            b as u8,
            ((u - i as f32) * 255.).round() as u8,
            0,
        ])
    }
}

type Path = Vec<[i16; 3]>;
type Band = [(u16, u8, Path); 5];
type Data = (bool, bool, usize, usize, [Path; 4], [Band; 6], Vec<Path>);

pub(super) struct Panel {
    pub name: String,
    pub linked: bool,
    pub split: bool,
    skip: std::ops::Range<usize>,
    body: [Path; 4],
    sections: [Band; 6],
    rail: Vec<Path>,
}

pub(super) fn lookup(score: Score) -> Option<&'static Panel> {
    static TABLE: OnceLock<Vec<(&'static Guide, Panel)>> = OnceLock::new();
    let marks = score.marks?;
    TABLE
        .get_or_init(|| {
            let items: HashMap<String, Data> =
                serde_json::from_str(include_str!("panels.json")).expect("compiled mantle probes");
            items
                .into_iter()
                .filter_map(
                    |(id, (linked, split, start, count, body, sections, rail))| {
                        Some((
                            score::guide(&id)?,
                            Panel {
                                name: id,
                                linked,
                                split,
                                skip: start..start + count,
                                body,
                                sections,
                                rail,
                            },
                        ))
                    },
                )
                .collect()
        })
        .iter()
        .find(|(m, _)| std::ptr::eq(*m, marks))
        .map(|(_, panel)| panel)
}

#[derive(Clone, Copy, Default)]
pub(super) struct Sample {
    pub position: Vec3,
    pub u: f32,
    pub original: f32,
}

pub(super) struct Cage {
    pub back: [Vec3; 4],
    pub rail: Option<[Vec3; 2]>,
    pub strips: [[Sample; 5]; 6],
}

impl Panel {
    pub fn width(&self) -> usize {
        if self.split { 3 } else { 6 }
    }

    pub fn initialize(&self, out: &mut Palette) {
        let q = |r: [f32; 8]| Quat::from_xyzw(r[0], r[1], r[2], r[3]);
        for (i, j) in ROWS.into_iter().enumerate() {
            out[j] = out[2];
            if self.linked {
                let t = (i + 1) as f32 / 6.;
                let w = 0.64 * t * t * (3. - 2. * t);
                let rotation = q(out[2]).slerp(q(out[1]), w);
                out[j][..4].copy_from_slice(&rotation.to_array());
                let offset = Vec3::from_slice(&out[2][4..]).lerp(Vec3::from_slice(&out[1][4..]), w);
                out[j][4..7].copy_from_slice(&offset.to_array());
            }
        }
    }

    // Match pose.wesl (including outgoing canter and a clamped cubic
    // around fast attacks). No interpolation into the skipped death clip.
    pub fn sample(&self, keys: [u32; 8]) -> Cage {
        let read = |path: &Path| {
            let tap = |idx: usize| {
                let frame = keys[idx] as usize;
                let i = if frame >= self.skip.end {
                    frame - self.skip.len()
                } else if self.skip.contains(&frame) {
                    0
                } else {
                    frame
                };
                let at = |i: usize| Vec3::from_array(path[i.min(path.len() - 1)].map(f32::from));
                let w = f32::from_bits(keys[idx + 1]);
                let a = at(i);
                let b = at(i + 1);
                let p = a.lerp(b, w);
                if keys[idx + 2] == 0 || i == 0 {
                    return p;
                }
                let lead = (b - at(i - 1)) * 0.5 - (b - a);
                let trail = (at(i + 2) - a) * 0.5 - (b - a);
                (p + w * (1. - w) * lead.lerp(-trail, w)).clamp(a.min(b), a.max(b))
            };
            let mut p = tap(0);
            if keys[7] & 7 != 0 {
                let fade = f32::from_bits(keys[6]);
                p = tap(3).lerp(p, fade * fade * (3. - 2. * fade));
            }
            p * 0.001
        };
        Cage {
            back: self.body.each_ref().map(&read),
            rail: self
                .rail
                .first_chunk::<2>()
                .map(|ab| ab.each_ref().map(&read)),
            strips: self.sections.each_ref().map(|band| {
                band.each_ref().map(|(u, w, path)| Sample {
                    position: read(path),
                    u: f32::from(*u) / 255.,
                    original: f32::from(*w) / 255.,
                })
            }),
        }
    }
}
