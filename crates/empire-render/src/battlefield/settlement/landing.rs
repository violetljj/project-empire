//! Borrow the water's edge only where a real trading plot has a clear
//! approach. No extra resource, order target or simulated transport link.
use super::{Lot, Paint, clear, is_water, streetscape};
use crate::actors::v2_exists;
use crate::battlefield::{ground_height, water_surface};
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use std::collections::BTreeMap;

const MODEL: &str = "patina/assets/models/landing.glb";
const LIGHTER: &str = "patina/assets/models/barley-ferry.glb";
const RADIUS: i32 = 8;

#[derive(Default)]
pub(super) struct Landings(BTreeMap<(i32, i32, u8, bool), Entity>);

struct Reach {
    key: (i32, i32, u8),
    origin: Vec2,
    outward: Vec2,
    level: f32,
    cost: f32,
    step: Vec2,
    end: Vec2,
}

fn shore(paint: &Paint, p: Vec2, dir: Vec2) -> Option<f32> {
    let map = paint.map;
    let water = |q: Vec2| water_surface(map, q.x, q.y);
    let level = water(p + dir)?;
    // Width of the moored boat plus the overhang of the drying awning.
    // Require a continuous bank at the ramp, but allow a receding corner.
    let across = -dir.perp();
    for i in -1..=1 {
        let bank = p + across * i as f32;
        if water(bank + dir) != Some(level) || water(bank + dir * 2.) != Some(level) {
            return None;
        }
        if i >= 0
            && (water(bank).is_some()
                || !(0.32..0.60).contains(&(ground_height(map, bank.x, bank.y) - level)))
        {
            return None;
        }
    }
    Some(level)
}

// Every berth needs a solid 3×2 rectangle of water. Sampling every other
// row and column must hit it in either orientation, including at map edges.
fn near_water(map: &empire_contracts::map::MapDocument, at: IVec2) -> bool {
    let reach = RADIUS + 2;
    let xs = (at.x - reach).max(0)..=(at.x + reach).min(map.width - 1);
    let zs = (at.y - reach).max(0)..=(at.y + reach).min(map.height - 1);
    zs.step_by(2).any(|z| {
        xs.clone()
            .step_by(2)
            .any(|x| is_water(map.terrain[(z * map.width + x) as usize]))
    })
}

fn choose(paint: &Paint, lots: &[Lot], fixed: &[(Vec2, f32)], i: usize) -> Option<Reach> {
    let lot = lots[i];
    let map = paint.map;
    let at = lot.centre.as_ivec2();
    if !near_water(map, at) {
        return None;
    }
    let mut best: Option<Reach> = None;
    for z in (at.y - RADIUS).max(2)..=(at.y + RADIUS).min(map.height - 3) {
        for x in (at.x - RADIUS).max(2)..=(at.x + RADIUS).min(map.width - 3) {
            let p = Vec2::new(x as f32 + 0.5, z as f32 + 0.5);
            if p.distance_squared(lot.centre) > 68. || water_surface(map, p.x, p.y).is_some() {
                continue;
            }
            for (k, dir) in [Vec2::Y, Vec2::X, Vec2::NEG_Y, Vec2::NEG_X]
                .into_iter()
                .enumerate()
            {
                let Some(level) = shore(paint, p, dir) else {
                    continue;
                };
                let across = -dir.perp();
                let origin = p + dir * 0.57;
                let step = p + across * 0.39;
                let end = lot.entry(step);
                let run = step - end;
                let distance = run.length();
                if !(1.35..=7.4).contains(&distance) || dir.dot(run) < 0.52 * distance {
                    continue;
                }
                // Keep the whole berth out of the bridge deck, not only its centre.
                let bridge = map
                    .bridges
                    .iter()
                    .flatten()
                    .map(|b| {
                        let a = Vec2::new(b.start_tile_x as f32, b.start_tile_y as f32) + 0.5;
                        let span = Vec2::new(
                            (b.end_tile_x - b.start_tile_x) as f32,
                            (b.end_tile_y - b.start_tile_y) as f32,
                        );
                        let q = origin + dir * 0.94;
                        let t = ((q - a).dot(span) / span.length_squared().max(1.)).clamp(0., 1.);
                        q.distance(a + span * t) - b.width_tiles as f32 * 0.5
                    })
                    .fold(12., f32::min);
                if bridge < 2.03 {
                    continue;
                }
                let cost = distance + (bridge - 3.).abs() * 0.48 - lot.front.dot(dir) * 0.77;
                if best.as_ref().is_some_and(|b| cost >= b.cost) {
                    continue;
                }
                let space = |q: Vec2, r: f32| {
                    let d = q - origin - dir * 0.76;
                    d.dot(across).abs() < 1.84 + r && d.dot(dir).abs() < 1.19 + r
                };
                if lots.iter().any(|l| space(l.centre, l.half.max_element()))
                    || fixed.iter().any(|&(q, r)| space(q, r))
                    || streetscape::obstructed(step, end, fixed)
                    || !clear(map, lots, i, i, step, end)
                {
                    continue;
                }
                best = Some(Reach {
                    key: (x, z, k as u8),
                    origin,
                    outward: dir,
                    level,
                    cost,
                    step,
                    end,
                });
            }
        }
    }
    best
}

// One stamp, aligned with the planks in ford_landing.py. The cargo racks are
// on the negative side of the ramp. Porters fan out there before the tracks
// converge on the same clear bend that was surveyed in choose().
fn towpath(paint: &mut Paint, r: &Reach, small: bool, lots: &[Lot], fixed: &[(Vec2, f32)]) {
    let line = r.end - r.step;
    let len = line.length();
    let axis = line / len;
    let bend = axis.perp() * super::curvature(r.step, r.end);
    let across = -r.outward.perp();
    let scale = if small { 0.76 } else { 1. };
    let pad = 2.42;
    // The centreline is already clear, but the flared shoulders can meet
    // crops, construction sites and other owners' yards. Clip at their edge.
    let lo = r.step.min(r.end) - pad;
    let hi = r.step.max(r.end) + pad;
    let overlaps = |p: Vec2, h: Vec2| (p + h).cmpge(lo).all() && (p - h).cmple(hi).all();
    let edges: Vec<_> = lots.iter().filter(|l| overlaps(l.centre, l.half)).collect();
    let rocks: Vec<_> = fixed
        .iter()
        .filter(|(p, h)| overlaps(*p, Vec2::splat(*h)))
        .collect();
    paint.brush(r.step, r.end, pad, |p| {
        let v = p - r.step;
        let along = v.dot(axis);
        let t = (along / len).clamp(0., 1.);
        let arc = 4. * t * (1. - t);
        let d = (v - line * t - bend * arc).length();
        let u = v.dot(across);
        let inland = -v.dot(r.outward);
        let bay = Vec2::new((u / scale + 0.35) * 0.68, (inland - 0.38) / scale);
        if d > 1.1 && bay.length_squared() > 1.65 {
            return Vec4::ZERO;
        }
        if edges.iter().any(|l| l.touches(p, 0.12))
            || rocks
                .iter()
                .any(|&&(q, h)| p.distance_squared(q) < (h + 0.12).powi(2))
        {
            return Vec4::ZERO;
        }
        let wear = 0.075 * (u * 5.8 + inland * 3.2).sin();
        let apron = (1.66 - 1.45 * (bay.length() + wear)).clamp(0., 1.);
        let road = (1.47 - (d + wear) / (0.52 + 0.13 * scale * (1. - t))).clamp(0., 1.);
        // Staggered wet stones at the merchant landing; mostly mud under
        // the grain lighter. Two dark wheel ruts fade before the doorway.
        let sets = apron * if small { 0.35 } else { 0.92 };
        let wet = (1. - (inland + 0.16).max(0.) * 1.32).max(0.) * apron;
        let groove = (1. - (d - 0.29).abs() * 5.9).max(0.) * (arc * len * 0.44).min(1.);
        Vec4::new(road.max(apron), sets, wet * 0.76, groove)
    });
}

impl Landings {
    pub(super) fn berths(&self) -> Vec<(Vec2, Vec2)> {
        self.0
            .keys()
            .map(|&(x, z, k, _)| {
                let outward = [Vec2::Y, Vec2::X, Vec2::NEG_Y, Vec2::NEG_X][k as usize];
                (
                    Vec2::new(x as f32, z as f32) + 0.5 + outward * 0.57,
                    outward,
                )
            })
            .collect()
    }

    pub(super) fn update(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        paint: &mut Paint,
        lots: &[Lot],
        fixed: &[(Vec2, f32)],
    ) {
        let mut old = std::mem::take(&mut self.0);
        if v2_exists(MODEL) {
            let mut choices: Vec<_> = lots
                .iter()
                .enumerate()
                .filter(|(_, l)| {
                    l.plot.ward
                        && l.complete
                        && matches!(l.plot.role.as_str(), "granary" | "market")
                })
                .filter_map(|(i, _)| choose(paint, lots, fixed, i))
                .collect();
            choices.sort_by(|a, b| a.cost.total_cmp(&b.cost).then(a.key.cmp(&b.key)));
            let mut used = Vec::<Vec2>::new();
            let mut lighter = Vec::<Vec2>::new();
            for r in choices {
                // A neighbouring trading reach may use a smaller unloading
                // stage, but not another quay or a whole row of identical boats.
                let nearest = used
                    .iter()
                    .map(|p| p.distance_squared(r.origin))
                    .fold(f32::INFINITY, f32::min);
                let small = nearest < 16. * 16.;
                if small
                    && (nearest < 10. * 10.
                        || !v2_exists(LIGHTER)
                        || lighter
                            .iter()
                            .any(|p| p.distance_squared(r.origin) < 16. * 16.))
                {
                    continue;
                }
                if small {
                    lighter.push(r.origin);
                }
                used.push(r.origin);
                let key = (r.key.0, r.key.1, r.key.2, small);
                let id = old.remove(&key).unwrap_or_else(|| {
                    // High-water pivot of ford_landing.py after the centred glTF export.
                    let (path, depth, offset) = if small {
                        (LIGHTER, 0.72248, 0.09927)
                    } else {
                        (MODEL, 0.69788, 0.10002)
                    };
                    let q = r.origin + r.outward * depth - r.outward.perp() * offset;
                    let frame = Transform::from_xyz(q.x, r.level, q.y)
                        .with_rotation(Quat::from_rotation_y(r.outward.x.atan2(r.outward.y)));
                    commands
                        .spawn((
                            frame,
                            WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path))),
                        ))
                        .id()
                });
                self.0.insert(key, id);
                towpath(paint, &r, small, lots, fixed);
                if used.len() == 8 {
                    break;
                }
            }
            debug!(target:"empire_client::render::battlefield","waterfront: {} berths {:?}",used.len(),used);
        }
        for id in old.into_values() {
            commands.entity(id).try_despawn();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};
    use empire_contracts::map::TerrainType;

    #[test]
    fn inland_filter_keeps_the_outermost_two_water_tiles() {
        let mut map = valley();
        let at = IVec2::new(5, 4);
        assert!(!near_water(&map, at));
        // The last potential bank is x=13. The only water is right at x=14..15.
        for z in 3..=5 {
            for x in 14..=15 {
                map.terrain[z * 16 + x] = TerrainType::DeepWater;
            }
        }
        assert!(near_water(&map, at));
        // An odd scan origin only visits the farther of the two columns.
        assert!(near_water(&map, IVec2::new(11, 4)));
    }

    #[test]
    fn a_berth_needs_open_water_and_an_accessible_bank() {
        let mut map = valley();
        map.elevation.fill(1);
        for i in 8 * 16..12 * 16 {
            map.terrain[i] = TerrainType::ShallowWater;
            map.elevation[i] = 0;
        }
        let mut image = blank(&map);
        let mut paint = Paint {
            cache: None,
            map: &map,
            pixels: image.data.as_mut().unwrap(),
        };
        let plot = Plot::new("granary", 0, 1, 1.);
        let store = Lot::new(
            Entity::PLACEHOLDER,
            &plot,
            &Transform::from_xyz(7., 0., 4.),
            true,
        );
        let r = choose(&paint, &[store], &[], 0).expect("clear river bank");
        assert_eq!(r.outward, Vec2::Y);
        let blocked: Vec<_> = (0..16)
            .map(|x| (Vec2::new(x as f32 + 0.5, 7.5), 0.7))
            .collect();
        assert!(choose(&paint, &[store], &blocked, 0).is_none());
        assert!(shore(&paint, Vec2::new(6., 3.), Vec2::X).is_none());

        let apron = r.step - Vec2::new(0.85, 0.35);
        towpath(&mut paint, &r, false, &[store], &[]);
        assert!(paint.texel(apron)[1] > 120);
        assert!(paint.texel(r.step)[2] > 60);
        assert_eq!(paint.texel(r.step + r.outward), &[0; 4]);
        assert!(paint.pixels.as_chunks::<4>().0.iter().any(|px| px[3] > 70));
        let field = Plot::new("farm", 1, 2, 1.);
        let crop = Lot::new(
            Entity::PLACEHOLDER,
            &field,
            &Transform::from_xyz(apron.x - field.half.x + 0.22, 0., apron.y),
            false,
        );
        paint.pixels.fill(0);
        towpath(&mut paint, &r, false, &[store, crop], &[]);
        assert_eq!(paint.texel(apron), &[0; 4]);
        assert!(paint.texel(r.step)[0] > 150);
    }
}
