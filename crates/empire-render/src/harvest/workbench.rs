//! A split block for the axe, a low breaking plate for the pick. These
//! belong to a workplace, not the carrier: keep them planted while the
//! worker delivers the load. No inventory, stockpile or simulated yield.
use super::{
    reach::{Reach, Stroke},
    station,
};
use crate::{
    ReducedEffects,
    architecture::{Joinery, Kit, Stock, patina},
    battlefield::ground_height,
    regiments::BattleReports,
};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, GraphicsQuality};
use empire_contracts::generated::{ResidentState, ResourceType};
use empire_host::runner::EntityView;
use std::collections::HashMap;

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Tool {
    Axe,
    Pick,
}

impl Tool {
    fn height(self) -> f32 {
        match self {
            Self::Axe => 0.568,
            Self::Pick => 0.184,
        }
    }

    // The newer tools are brought down between the hands. The shorter
    // civic bakes swing at the worker's right. Values are the lower edge
    // of the blade in the 30 Hz VAT, after factoring out cast size.
    fn impact(self, paired: bool) -> Vec3 {
        match (self, paired) {
            (Self::Axe, true) => Vec3::new(-0.043, self.height(), 0.67),
            (Self::Pick, true) => Vec3::new(-0.05, self.height(), 0.535),
            (Self::Axe, false) => Vec3::new(-0.175, 0.323, 0.385),
            (Self::Pick, false) => Vec3::new(-0.176, self.height(), 0.413),
        }
    }

    fn flake(self, stroke: &Stroke) -> Option<u8> {
        let keys: &[f32] = match (self, stroke.paired) {
            (Self::Axe, true) => &[25., 65.],
            (Self::Pick, true) => &[26., 63.],
            (Self::Axe, false) => &[24.],
            (Self::Pick, false) => &[29.],
        };
        keys.iter().find_map(|key| {
            let age = stroke.frame - key;
            (0.0..9.0).contains(&age).then_some(age as u8)
        })
    }

    fn plant(
        self,
        worker: &EntityView,
        aim: Quat,
        stroke: &Stroke,
        map: &BattlefieldMap,
    ) -> Option<Transform> {
        let from = Vec2::new(worker.x as f32, worker.y as f32) * 0.001;
        let contact = self.impact(stroke.paired) * stroke.scale;
        let at = from + (aim * contact).xz();
        let floor = |p: Vec2| ground_height(&map.document, p.x, p.y);
        let base = floor(at);
        let rise = floor(from) + contact.y - base;
        // Never stretch a block up a bank or put one on a bridge.
        if (rise - contact.y).abs() > 0.11
            || crate::battlefield::deck_height(&map.document, at.x, at.y).is_some()
        {
            return None;
        }
        Some(Transform {
            translation: Vec3::new(at.x, base, at.y),
            rotation: aim,
            scale: Vec3::new(stroke.scale, rise / self.height(), stroke.scale),
        })
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Shape(Tool, Option<u8>);

const SAWN: [f32; 3] = [0.54, 0.30, 0.105];
const BARK: [f32; 3] = [0.131, 0.057, 0.019];
const IRON: [f32; 3] = [0.114, 0.103, 0.087];

fn block(k: &mut Kit, tool: Tool) {
    let h = tool.height();
    match tool {
        Tool::Axe => {
            k.drum([0., -0.06, 0.], 0.155, 0.126, 0.43, 9, BARK);
            k.inlay(Stock::Steel, |k| {
                k.drum([0., 0.285, 0.], 0.139, 0.138, 0.034, 9, IRON)
            });
            k.drum([0., 0.37, 0.], 0.126, 0.113, 0.014, 9, SAWN);
            k.drum(
                [0., 0.38, 0.],
                0.082,
                0.09,
                h - 0.392,
                8,
                [0.23, 0.11, 0.042],
            );
            k.drum(
                [0., h - 0.012, 0.],
                0.09,
                0.088,
                0.012,
                8,
                [0.74, 0.49, 0.21],
            );
            k.drum([0.005, h, 0.], 0.048, 0.048, 0.002, 8, SAWN);
            k.beam(
                [-0.006, h + 0.003, -0.081],
                [0.012, h + 0.003, 0.041],
                0.008,
                0.004,
                BARK,
            );
        }
        Tool::Pick => {
            for s in [-1., 1.] {
                k.boxed([0.104 * s, 0.021, 0.], [0.068, 0.145, 0.278], BARK);
                k.boxed([0.104 * s, 0.021, -0.14], [0.062, 0.125, 0.006], SAWN);
            }
            k.inlay(Stock::Limestone, |k| {
                k.taper(
                    [0., 0.064, 0.],
                    [0.289, 0.222],
                    [0.26, 0.195],
                    0.082,
                    [0.24, 0.218, 0.17],
                );
                k.drum(
                    [-0.003, 0.144, 0.],
                    0.106,
                    0.083,
                    h - 0.144,
                    7,
                    [0.37, 0.362, 0.322],
                );
            });
            k.inlay(Stock::Steel, |k| {
                for x in [-0.11, 0.11] {
                    k.boxed([x, 0.112, 0.], [0.025, 0.077, 0.22], IRON);
                }
            });
        }
    }
}

// Several chips, each on its own short ballistic arc. Shared indexed
// frames avoid a per-particle system or crossing a pause with stale timers.
fn flakes(k: &mut Kit, tool: Tool, frame: u8) {
    let t = (frame as f32 + 0.5) / 9.;
    let dye = if tool == Tool::Axe {
        [0.76, 0.48, 0.18]
    } else {
        [0.51, 0.48, 0.42]
    };
    for (i, (x, z, lift)) in [
        (-0.22, -0.067, 0.117),
        (0.143, -0.101, 0.085),
        (0.201, 0.055, 0.141),
        (-0.108, 0.079, 0.066),
    ]
    .into_iter()
    .enumerate()
    {
        let at = Vec3::new(
            x * t,
            tool.height() + 4. * lift * t * (1. - t) - 0.086 * t * t,
            z * t,
        );
        let angle = 8. * t + i as f32 * 2.1;
        let len = if tool == Tool::Axe { 0.022 } else { 0.012 };
        let tip = Vec3::new(angle.cos(), angle.sin(), 0.21) * (len * (1. - t * t));
        k.beam(
            (at - tip).into(),
            (at + tip).into(),
            0.016 * (1. - t * t),
            0.013 * (1. - t * t),
            dye,
        );
    }
}

#[derive(Default)]
struct Models(HashMap<Shape, Handle<Mesh>>);

impl Models {
    fn get(&mut self, meshes: &mut Assets<Mesh>, shape: Shape) -> Mesh3d {
        let h = self.0.entry(shape).or_insert_with(|| {
            let mut k = Kit::default();
            if let Some(frame) = shape.1 {
                flakes(&mut k, shape.0, frame);
                meshes.add(k.finish())
            } else {
                block(&mut k, shape.0);
                let mut mesh = k.finish();
                patina::bake(&mut mesh);
                meshes.add(mesh)
            }
        });
        Mesh3d(h.clone())
    }
}

struct Pad {
    root: Entity,
    at: Transform,
    chips: Option<(Entity, u8)>,
    keep: bool,
}

#[derive(Default)]
pub(super) struct Yard {
    last: Option<(u32, i32, bool)>,
    pads: HashMap<(u32, u32, Tool), Pad>,
    busy: HashMap<u32, Vec<(u32, Vec2)>>,
    models: Models,
}

fn free(places: &[(u32, Vec2)], id: u32, at: &Transform) -> bool {
    places
        .iter()
        .all(|&(other, p)| other == id || at.translation.xz().distance_squared(p) >= 0.27 * 0.27)
}

type Scene<'w> = (
    Res<'w, BattleReports>,
    Option<Res<'w, BattlefieldMap>>,
    Res<'w, Joinery>,
    Res<'w, ReducedEffects>,
    Res<'w, GraphicsQuality>,
);

pub(super) fn place(
    mut commands: Commands,
    (reports, map, joinery, reduced, quality): Scene,
    reach: Reach,
    mut meshes: ResMut<Assets<Mesh>>,
    mut yard: Local<Yard>,
) {
    let Yard {
        last,
        pads,
        models,
        busy,
    } = &mut *yard;
    let view = reports.sample.as_ref().map(|pair| pair.current.as_ref());
    let stamp = view.and_then(|v| Some((v.tick, v.player_view.as_ref()?.player_id, v.observing)));
    if reports.reloaded
        || map.as_ref().is_none_or(|m| m.is_changed())
        || joinery.material.is_none()
        || !matches!((*last, stamp), (Some((t,p,o)), Some((now,q,r))) if p == q && o == r && t <= now)
    {
        for (_, pad) in pads.drain() {
            commands.entity(pad.root).try_despawn();
        }
    }
    *last = stamp;
    let (Some(view), Some(map), Some(material)) = (view, map, joinery.material.as_ref()) else {
        return;
    };
    let Some(player) = view.player_view.as_ref() else {
        return;
    };
    for pad in pads.values_mut() {
        pad.keep = false;
    }
    for group in busy.values_mut() {
        group.clear();
    }
    for (&id, resident) in &view.city_entities {
        let Some(job) = resident.job else { continue };
        if resident.away
            || !matches!(
                resident.resident_state,
                Some(ResidentState::Working | ResidentState::Hauling)
            )
        {
            continue;
        }
        let tool = match view
            .city_entities
            .get(&job)
            .and_then(|s| s.defaults)
            .map(|d| d.resource)
        {
            Some(ResourceType::Gold | ResourceType::Stone) => Tool::Pick,
            Some(ResourceType::Wood) => Tool::Axe,
            _ => continue,
        };
        let Some(worker) = station::visible(view, id).filter(|w| w.owner_id == player.player_id)
        else {
            continue;
        };
        if station::visible(view, job).is_none_or(|s| s.owner_id != player.player_id) {
            continue;
        }
        let berth = station::at(view, worker).and_then(|post| {
            let stroke = reach.stroke(worker, post.clip, post.facing)?;
            let at = tool.plant(worker, post.facing, &stroke, &map)?;
            let chips = if reduced.0 || *quality == GraphicsQuality::Low {
                None
            } else {
                tool.flake(&stroke)
            };
            Some((at, chips))
        });
        let key = (id, job, tool);
        let pad = if let Some((at, _)) = berth {
            // A second worker may take the very same berth while the
            // first delivers. Never put two overlapping tools there.
            let places = busy.entry(job).or_default();
            if !free(places, id, &at) {
                continue;
            }
            places.push((id, at.translation.xz()));
            pads.entry(key).or_insert_with(|| {
                let root = commands
                    .spawn((
                        models.get(&mut meshes, Shape(tool, None)),
                        MeshMaterial3d(material.clone()),
                        at,
                    ))
                    .id();
                Pad {
                    root,
                    at,
                    chips: None,
                    keep: true,
                }
            })
        } else if let Some(old) = pads.get_mut(&key) {
            old
        } else {
            continue;
        };
        pad.keep = true;
        if let Some((at, _)) = berth
            && at.translation.distance_squared(pad.at.translation) > 0.035 * 0.035
        {
            commands.entity(pad.root).insert(at);
            pad.at = at;
        }
        let stage = berth.and_then(|(_, chips)| chips);
        if pad.chips.map(|(_, frame)| frame) == stage {
            continue;
        }
        if let Some(frame) = stage {
            let mesh = models.get(&mut meshes, Shape(tool, Some(frame)));
            let entity = if let Some((old, _)) = pad.chips {
                commands.entity(old).insert(mesh);
                old
            } else {
                commands
                    .spawn((
                        mesh,
                        MeshMaterial3d(material.clone()),
                        Transform::IDENTITY,
                        ChildOf(pad.root),
                    ))
                    .id()
            };
            pad.chips = Some((entity, frame));
        } else if let Some((old, _)) = pad.chips.take() {
            commands.entity(old).try_despawn();
        }
    }
    pads.retain(|&(id, job, _), pad| {
        pad.keep &= busy
            .get(&job)
            .is_none_or(|places| free(places, id, &pad.at));
        if !pad.keep {
            commands.entity(pad.root).try_despawn();
        }
        pad.keep
    });
    busy.retain(|_, places| !places.is_empty());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_colleague_uses_the_vacated_berth_not_a_second_block() {
        let blocks = [(42, Vec2::X)];
        let at = Transform::from_xyz(1.01, 0.16, 0.);
        assert!(free(&blocks, 42, &at));
        assert!(!free(&blocks, 8, &at));
        assert!(free(&blocks, 8, &Transform::IDENTITY));
    }

    #[test]
    fn one_chip_arc_per_baked_impact_not_a_free_running_timer() {
        for (tool, paired, first, second) in [
            (Tool::Pick, true, 26., Some(63.)),
            (Tool::Axe, true, 25., Some(65.)),
            (Tool::Pick, false, 29., None),
            (Tool::Axe, false, 24., None),
        ] {
            let phase = |frame| {
                tool.flake(&Stroke {
                    frame,
                    paired,
                    scale: 1.,
                })
            };
            assert_eq!(phase(first - 0.02), None);
            assert_eq!(phase(first), Some(0));
            assert_eq!(phase(first + 8.7), Some(8));
            assert_eq!(phase(first + 9.), None);
            assert_eq!(phase(second.unwrap_or(0.)), second.map(|_| 0));
        }
    }

    #[test]
    fn the_block_follows_the_shorter_tool_and_the_plate_is_low() {
        for paired in [true, false] {
            let pick = Tool::Pick.impact(paired);
            let axe = Tool::Axe.impact(paired);
            assert!(pick.y < 0.2 && axe.y > 0.3);
            assert!(pick.x < 0. && pick.z > 0.4 && axe.x < 0. && axe.z > 0.35);
        }
    }
}
