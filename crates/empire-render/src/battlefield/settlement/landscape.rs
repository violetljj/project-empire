//! Modular yards and local waterfronts in play. Rebuild with the street mask,
//! never per frame. Only public terrain and the player's known lots feed the batch.
use super::{Lot, Paint, banks, courts, lofts::Portal};
use crate::fog_material::{FogExtension, FogParams, FoggedMaterial};
use bevy::asset::RenderAssetUsages;
use bevy::ecs::system::SystemParam;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use std::collections::BTreeMap;

mod leaves;
mod orchard;
mod plaza;
mod margins;
mod garden;
mod kerbs;
mod commons;
mod stores;
mod loom;
pub(super) use plaza::Plaza;

#[derive(Default)]
pub(super) struct MeshBuilder {
    points: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    indices: Vec<u32>,
    sprays: Vec<leaves::Spray>,
}

impl MeshBuilder {
    pub(super) fn len(&self) -> usize {
        self.indices.len() / 3 + self.sprays.len() * 2
    }

    fn face<const N: usize>(&mut self, points: [Vec3; N], pigment: Vec3) {
        let base = self.points.len() as u32;
        let normal = (points[1] - points[0])
            .cross(points[2] - points[0])
            .normalize_or(Vec3::Y);
        let rgb = pigment.clamp(Vec3::ZERO, Vec3::ONE);
        let rgba = LinearRgba::from(Srgba::rgb(rgb.x, rgb.y, rgb.z)).to_f32_array();
        self.points.extend(points.map(|p| p.to_array()));
        self.normals.extend([normal.to_array(); N]);
        self.colours.extend([rgba; N]);
        self.indices.extend([base, base + 1, base + 2]);
        if N == 4 {
            self.indices.extend([base, base + 2, base + 3]);
        }
    }

    pub(super) fn tri(&mut self, a: Vec3, b: Vec3, c: Vec3, colour: Vec3) {
        self.face([a, b, c], colour);
    }

    pub(super) fn quad(&mut self, a: Vec3, b: Vec3, c: Vec3, d: Vec3, colour: Vec3) {
        self.face([a, b, c, d], colour);
    }

    pub(in crate::battlefield::settlement) fn finish(self) -> Mesh {
        Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
        .with_inserted_indices(Indices::U32(self.indices))
    }
}

// Only the bank and non-modular lots depend on the full neighbourhood.
// Keep modular thresholds and courts in small independently cullable blocks.
type Block = (i32, i32);
#[derive(PartialEq)]
struct Frontage {
    root: Entity,
    front: Vec2,
    door_milli: i16,
    patches: u32,
    shop: bool,
    planting: Option<orchard::Bed>,
}

type Neighbours<'a> = (&'a [Lot<'a>], &'a [(Vec2, f32)]);
type Streets<'a> = (&'a super::ward::Fronts, &'a std::collections::BTreeSet<(usize, usize)>);

struct Built {
    signature: Vec<Frontage>,
    courts: Vec<Plaza>,
    leaves: Vec<leaves::Spray>,
    entity: Entity,
}

#[derive(Default)]
struct Batches {
    blocks: BTreeMap<Block, Built>,
    margins: Option<Entity>,
    fittings: Option<Entity>,
    shore: banks::Shore,
    reeds: Option<Entity>,
    bank_leaves: Vec<leaves::Spray>,
    commons_leaves: Vec<leaves::Spray>,
    foliage: Option<Entity>,
    leaf_material: Option<Handle<FoggedMaterial>>,
    material: Option<Handle<FoggedMaterial>>,
}

#[derive(SystemParam)]
pub(in crate::battlefield) struct Landscape<'w, 's> {
    pub(super) beds: super::outcrops::Outcrops<'w, 's>,
    preset: Res<'w, super::CurrentPreset>,
    reports: Option<Res<'w, crate::regiments::BattleReports>>,
    meshes: ResMut<'w, Assets<Mesh>>,
    materials: ResMut<'w, Assets<FoggedMaterial>>,
    server: Res<'w, AssetServer>,
    saved: Local<'s, Batches>,
}

impl Landscape<'_, '_> {
    pub(super) fn rebuild(
        &mut self,
        commands: &mut Commands,
        paint: &mut Paint,
        (lots, fixed): Neighbours<'_>,
        (shops, roads): Streets<'_>,
        fog: Handle<Image>,
        reset: bool,
    ) {
        let saved = &mut *self.saved;
        if let Some(entity) = saved.margins.take() {
            commands.entity(entity).try_despawn();
        }
        if let Some(entity) = saved.fittings.take() {
            commands.entity(entity).try_despawn();
        }
        if reset {
            for built in std::mem::take(&mut saved.blocks).into_values() {
                commands.entity(built.entity).try_despawn();
            }
            if let Some(entity) = saved.reeds.take() {
                commands.entity(entity).try_despawn();
            }
            saved.shore = banks::Shore::default();
            if let Some(entity) = saved.foliage.take() {
                commands.entity(entity).try_despawn();
            }
            saved.bank_leaves.clear();
            saved.commons_leaves.clear();
            saved.leaf_material = None;
            saved.material = None;
        }
        let harvest = self.preset.0 == super::Preset::Harvest;
        let mut batch = MeshBuilder::default();
        margins::dress(&mut batch, paint, lots, &self.beds);
        stores::dress(&mut batch, paint, (lots, fixed), shops);
        let mut fittings = MeshBuilder::default();
        let mut pitches = crate::street_life::Pitches::default();
        if !harvest {
            let mut clear = std::borrow::Cow::Borrowed(fixed);
            if let Some(sample) = self.reports.as_deref().and_then(|r| r.sample.as_ref()) {
                for wagon in crate::street_life::parked(&sample.current) {
                    clear.to_mut().push(wagon);
                }
            }
            garden::dress(&mut fittings, paint, (lots, &clear), shops, &mut pitches);
            kerbs::dress(&mut batch, paint, (lots, fixed));
            commons::dress(&mut batch, &mut fittings, paint, (lots, fixed), roads);
        }
        commands.insert_resource(pitches);
        if !harvest
            && fittings.len() == 0
            && batch.len() == 0
            && saved.blocks.is_empty()
            && saved.reeds.is_none()
            && saved.commons_leaves.is_empty()
            && !lots.iter().any(|l| l.plot.street())
        {
            return;
        }
        let material = saved.material.get_or_insert_with(|| {
            let map = Vec4::new(paint.map.width as f32, paint.map.height as f32, -1., 0.);
            let material = FoggedMaterial {
                base: StandardMaterial {
                    double_sided: true,
                    cull_mode: None,
                    perceptual_roughness: 0.96,
                    reflectance: 0.16,
                    ..default()
                },
                extension: FogExtension {
                    params: FogParams {
                        map,
                        cut: Vec4::ZERO,
                    },
                    fog,
                },
            };

            self.materials.add(material)
        });
        let mut leaves_changed = saved.commons_leaves != fittings.sprays;
        saved.commons_leaves = std::mem::take(&mut fittings.sprays);
        if fittings.len() > 0 {
            // The stall canopy and drying line cast real sun shadows.
            saved.fittings = Some(commands.spawn((
                Mesh3d(self.meshes.add(fittings.finish())),
                MeshMaterial3d(material.clone()),
            )).id());
        }
        let mut spawn = |commands: &mut Commands, batch: MeshBuilder| {
            let mut block = commands.spawn((
                Mesh3d(self.meshes.add(batch.finish())),
                MeshMaterial3d(material.clone()),
            ));
            // Street wear has contact shading in the ground mask. These tiny
            // pieces should receive building shadows, not duplicate every
            // threshold and herb in the sun's shadow cascades.
            if !harvest {
                block.insert(bevy::light::NotShadowCaster);
            }
            block.id()
        };
        let mut neighbourhoods = BTreeMap::<Block, Vec<usize>>::new();
        for (i, &lot) in lots.iter().enumerate() {
            if !lot.plot.street() {
                if harvest {
                    courts::furnish(lot, paint, lots, &mut batch);
                }
            } else if lot.complete && lot.connects() && !lot.plot.field() {
                let block = (lot.centre / 16.).floor().as_ivec2();
                neighbourhoods
                    .entry((block.x, block.y))
                    .or_default()
                    .push(i);
            }
        }
        let old_yards = batch.len();
        let replacement = if harvest {
            banks::grow(paint, lots, &mut batch, &mut saved.shore)
        } else {
            banks::quay::grow(paint, lots, shops.landing.berths(), &mut saved.shore)
        };
        let mut banks = batch.len() - old_yards;
        if let Some(mut reeds) = replacement {
            if let Some(entity) = saved.reeds.take() {
                commands.entity(entity).try_despawn();
            }
            banks += reeds.len();
            leaves_changed |= saved.bank_leaves != reeds.sprays;
            saved.bank_leaves = std::mem::take(&mut reeds.sprays);
            if !reeds.indices.is_empty() {
                saved.reeds = Some(spawn(commands, reeds));
            }
        }
        if batch.len() > 0 {
            saved.margins = Some(spawn(commands, batch));
        }
        let mut old = std::mem::take(&mut saved.blocks);
        let mut rebuilt = 0;
        let mut yards = old_yards;
        let mut crowns = Vec::new();
        let mut beds = 0;
        for (block, indices) in neighbourhoods {
            let signature: Vec<_> = indices
                .iter()
                .map(|&i| {
                    let lot = lots[i];
                    let shop = shops.occupied(lot.root);
                    let planting = if shop {
                        None
                    } else {
                        orchard::plan(lot, paint, (lots, fixed), &mut crowns)
                    };
                    beds += usize::from(planting.is_some());
                    Frontage {
                        root: lot.root,
                        front: lot.front,
                        door_milli: lot.door_milli,
                        patches: super::thresholds::edge(lot, paint, None),
                        shop,
                        planting,
                    }
                })
                .collect();
            // Keep the landing in its nearest arcade block, including the
            // holes where a new building interrupts the inset stone border.
            let courts: Vec<_> = shops
                .lofts
                .courts
                .iter()
                .copied()
                .filter(|p| p.block == block)
                .collect();
            if old
                .get(&block)
                .is_some_and(|b| b.signature == signature && b.courts == courts)
            {
                saved
                    .blocks
                    .insert(block, old.remove(&block).expect("matched block"));
                continue;
            }
            let mut mesh = MeshBuilder::default();
            for court in &courts {
                court.inlay(paint, &mut mesh);
            }
            for (&i, front) in indices.iter().zip(&signature) {
                let lot = lots[i];
                super::thresholds::edge(lot, paint, Some(&mut mesh));
                if let Some(bed) = front.planting {
                    bed.plant(lot, paint, &mut mesh);
                } else if lot.plot.ward && !front.shop {
                    courts::furnish(lot, paint, lots, &mut mesh);
                }
            }
            if mesh.len() > 0 {
                // Recutting a stone border next to an unchanged garden
                // shouldn't reupload every tree in town.
                let previous = old.get(&block).map_or(&[][..], |b| b.leaves.as_slice());
                leaves_changed |= previous != mesh.sprays;
                yards += mesh.len();
                rebuilt += 1;
                saved.blocks.insert(
                    block,
                    Built {
                        signature,
                        courts,
                        leaves: std::mem::take(&mut mesh.sprays),
                        entity: spawn(commands, mesh),
                    },
                );
            }
        }
        for (block, retired) in old {
            leaves_changed |= !retired.leaves.is_empty() && !saved.blocks.contains_key(&block);
            commands.entity(retired.entity).try_despawn();
        }
        if leaves_changed {
            saved.regrow(commands, &mut self.meshes, &mut self.materials, &self.server);
        }
        debug!(target:"empire_client::render::battlefield","settlement: {yards} courtyard + {banks} bank triangles rebuilt, {rebuilt}/{} blocks, {beds} gardens incl. {} fruit trees",saved.blocks.len(),crowns.len());
    }
}

pub(super) const BRIDGE_REACH: f32 = 14.;

struct Approach {
    end: Vec2,
    target: usize,
    price: f32,
    // The far side of a verified passage, and whose back street it serves.
    exit: Option<(Vec2, i32)>,
}

// Rank first; only probe trees, ground and building corners until the first
// clear candidate. On either bank a rotated arcade can face either way.
fn approach(
    paint: &Paint,
    lots: &[Lot],
    doors: &[Portal],
    fixed: &[(Vec2, f32)],
    start: Vec2,
    out: Vec2,
    harvest: bool,
) -> Option<Approach> {
    let mut choices = Vec::new();
    let price = |end: Vec2| {
        let d = end - start;
        let len = d.length();
        ((0.5..=BRIDGE_REACH).contains(&len) && d.dot(out) >= 0.45 * len)
            .then_some(len + d.perp_dot(out).abs())
    };
    for (target, &lot) in lots.iter().enumerate() {
        let civic = lot.plot.civic();
        let frontage = lot.plot.street() && lot.connects() && !lot.plot.field();
        if !lot.complete || !(frontage || harvest && civic) {
            continue;
        }
        let end = lot.entry(start);
        if let Some(cost) = price(end) {
            choices.push(Approach {
                end,
                target,
                price: if civic { cost } else { cost + 8. },
                exit: None,
            });
        }
    }
    for &door in doors {
        let inward = door.front * out.dot(door.front).signum();
        if inward.dot(out) < 0.5 {
            continue;
        }
        let end = door.centre - inward * 1.16;
        if let Some(cost) = price(end) {
            choices.push(Approach {
                end,
                target: lots.len(),
                price: cost * 0.76,
                exit: Some((door.centre + inward * 1.16, door.owner)),
            });
        }
    }
    choices.sort_by(|a, b| a.price.total_cmp(&b.price));
    choices.into_iter().find(|c| {
        !super::streetscape::obstructed(start, c.end, fixed)
            && super::clear(paint.map, lots, c.target, c.target, start, c.end)
    })
}

// A bridge brings a pair of worn tracks right up to the nearest civic yard.
// Bow the track toward the destination; stop at the deck instead of painting
// through it. Only clear, same-bank approaches can become streets.
pub(super) fn routes(
    paint: &mut Paint,
    lots: &[Lot],
    doors: &[Portal],
    fixed: &[(Vec2, f32)],
    harvest: bool,
) -> (Vec<Vec2>, Vec<Plaza>) {
    let mut gates = Vec::new();
    let mut courts = Vec::new();
    for bridge in paint.map.bridges.iter().flatten() {
        let a = Vec2::new(bridge.start_tile_x as f32, bridge.start_tile_y as f32) + 0.5;
        let b = Vec2::new(bridge.end_tile_x as f32, bridge.end_tile_y as f32) + 0.5;
        for (gate, opposite) in [(a, b), (b, a)] {
            let out = (gate - opposite).normalize_or_zero();
            let start = gate + out * 0.35;
            let width = (bridge.width_tiles as f32 * 0.36).clamp(0.57, 1.21);
            let choice = approach(paint, lots, doors, fixed, start, out, harvest);
            let end = if let Some(track) = choice {
                if let Some((exit, owner)) = track.exit {
                    gates.push(exit.midpoint(track.end));
                    if let Some(court) =
                        Plaza::lay(paint, lots, fixed, start, track.end, out, width)
                        && !courts.iter().any(|other: &Plaza| other.overlaps(&court))
                    {
                        courts.push(court);
                    }
                    let inward = (exit - track.end).normalize();
                    let back = lots
                        .iter()
                        .enumerate()
                        .filter(|(_, l)| l.complete && l.plot.owner == owner && l.plot.civic())
                        .map(|(i, l)| (i, l.entry(exit)))
                        .filter(|&(i, p)| {
                            let d = p - exit;
                            (0.5..=super::REACH).contains(&d.length())
                                && d.dot(inward) >= 0.56 * d.length()
                                && !super::streetscape::obstructed(exit, p, fixed)
                                && super::clear(paint.map, lots, i, i, exit, p)
                        })
                        .min_by(|a, b| {
                            a.1.distance_squared(exit)
                                .total_cmp(&b.1.distance_squared(exit))
                        });
                    if let Some((_, door)) = back {
                        paint.lane(exit, door, true);
                    }
                }
                track.end
            } else {
                let stub = start + out * 1.15;
                if !harvest
                    || super::streetscape::obstructed(start, stub, fixed)
                    || !super::clear(paint.map, lots, lots.len(), lots.len(), start, stub)
                {
                    continue;
                }
                stub
            };
            let delta = end - start;
            let bend = super::curvature(start, end);
            let side = delta.normalize().perp();
            paint.brush(start, end, width + 1.2, |p| {
                let t = ((p - start).dot(delta) / delta.length_squared()).clamp(0., 1.);
                let d = p.distance(start + t * delta + side * (bend * 4. * t * (1. - t)));
                let width = width * (1.08 - 0.39 * (t * std::f32::consts::PI).sin());
                let edge = (1.58 - d / width).clamp(0., 1.);
                let setts = (1. - 2.4 * t).max(0.).max((2.75 * t - 1.75).max(0.));
                let groove = (1. - (d - 0.295).abs() * 5.3).max(0.);
                Vec4::new(edge, edge * setts, 0., groove * edge * (1. - setts))
            });
        }
    }
    (gates, courts)
}

#[cfg(test)]
mod tests;
