//! Fit the local seat's purely visual ward to the streets already on screen.
//! Keep the authored panels, not individual triangles: a cap, its earth lift
//! and its footing all end at the same reveal. Never cut the gate in half.
use super::{Portal, WardShell};
use crate::battlefield::{ground_height, settlement::Plot};
use bevy::mesh::{Indices, VertexAttributeValues};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::map::{MapDocument, TerrainType};

#[derive(Clone, Copy)]
struct Bay {
    mid: Vec2,
    half: Vec2,
}

impl Bay {
    fn new(x: f32, z: f32, width: f32, depth: f32) -> Self {
        Self {
            mid: Vec2::new(x, z),
            half: Vec2::new(width, depth) * 0.5,
        }
    }

    fn place(self, centre: Vec2, turns: u8) -> Self {
        let mut b = self;
        for _ in 0..turns {
            b.mid = -b.mid.perp();
            b.half = b.half.yx();
        }
        b.mid += centre;
        b
    }

    fn touches(&self, lot: Self) -> bool {
        ((lot.mid - self.mid).abs() - self.half - lot.half).max_element() < 0.42
    }

    // A ward spans twelve tiles. The field at its centre says little
    // about either corner. Step whole panels down a slope; withhold a
    // panel rather than canting a gate or hanging a sill off a cliff.
    fn bed(&self, map: &MapDocument, gate: bool) -> Option<f32> {
        let min = (self.mid - self.half).floor().as_ivec2();
        let max = (self.mid + self.half).ceil().as_ivec2();
        for z in min.y..max.y {
            for x in min.x..max.x {
                if x < 0 || z < 0 || x >= map.width || z >= map.height {
                    return None;
                }
                match map.terrain[(z * map.width + x) as usize] {
                    TerrainType::Dirt if !gate => return None,
                    TerrainType::Rock | TerrainType::ShallowWater | TerrainType::DeepWater => {
                        return None;
                    }
                    _ => {}
                }
            }
        }
        let mut low = ground_height(map, self.mid.x, self.mid.y);
        let mut high = low;
        let probe = self.half - Vec2::splat(0.029);
        for d in [probe, Vec2::new(-probe.x, probe.y)] {
            for p in [self.mid + d, self.mid - d] {
                let h = ground_height(map, p.x, p.y);
                low = low.min(h);
                high = high.max(h);
            }
        }
        // Only the buried part of the stone foundation may disappear.
        (high - low <= if gate { 0.105 } else { 0.159 }).then_some(low)
    }
}

// Bays in task271_east_water.py, in the exported +Z south frame.
// Bay zero is the principal feature (gateway or scaffold with its pennant).
fn panels(complete: bool) -> Vec<Bay> {
    let mut bays = Vec::with_capacity(36);
    let mut run = |x: f32, z: f32, span: f32, n: i32, vertical: bool| {
        let step = span / n as f32;
        for i in 0..n {
            let shift = (i as f32 + 0.5) * step - span * 0.5;
            bays.push(if vertical {
                Bay::new(x, z + shift, 0.36, step)
            } else {
                Bay::new(x + shift, z, step, 0.36)
            });
        }
    };
    if complete {
        for x in [-5.77, 5.77] {
            run(x, 0., 11.54, 7, true);
        }
        run(0., -5.77, 11.54, 7, false);
        for x in [-3.62, 3.62] {
            run(x, 5.77, 4.30, 3, false);
        }
        bays.insert(0, Bay::new(0., 5.08, 3.38, 1.84));
    } else {
        run(-5.77, -2.20, 5.50, 6, true);
        run(-3.33, -5.77, 4.77, 5, false);
        run(5.77, 2., 4.42, 5, true);
        run(-5.77, 3.52, 2.78, 3, true);
        for x in [-4.24, -2.87, 0.93] {
            bays.push(Bay::new(x, 5.77, 0.84, 0.2));
        }
        bays.insert(0, Bay::new(3.93, 4.97, 3.42, 2.06));
    }
    for x in [-5.77, 5.77] {
        for z in [-5.77, 5.77] {
            bays.push(Bay::new(x, z, 0.46, 0.46));
        }
    }
    bays
}

#[derive(Default)]
struct Plan {
    turns: u8,
    keep: u64,
    rise: Vec<f32>,
}

fn layout(bays: &[Bay], lots: &[Bay], origin: Vec3, map: &MapDocument, complete: bool) -> Plan {
    // Prefer the usual south gate unless it would stand on a roof. A
    // road may pass through an open gate. With no possible gateway keep
    // the longest surviving perimeter rather than a stray corner peg.
    let mut best = Plan::default();
    for turns in 0..4 {
        let mut plan = Plan {
            turns,
            keep: 0,
            rise: vec![0.; bays.len()],
        };
        for (index, local) in bays.iter().enumerate() {
            let bay = local.place(origin.xz(), turns);
            if !lots.iter().any(|lot| bay.touches(*lot))
                && let Some(y) = bay.bed(map, index == 0 && complete)
            {
                plan.keep |= 1 << index;
                plan.rise[index] = y - origin.y;
            }
        }
        if plan.keep & 1 != 0 {
            return plan;
        }
        if plan.keep.count_ones() > best.keep.count_ones() {
            best = plan;
        }
    }
    best
}

// Find the smallest containing panel in the baked atlas. At a coplanar
// joint, sample just inside the face so each wall retains its own end cap.
fn panel(bays: &[Bay], a: Vec3, b: Vec3, c: Vec3) -> usize {
    let inset = (b - a).cross(c - a).normalize_or_zero().xz() * 0.015;
    let lo = a.min(b).min(c).xz() - inset;
    let hi = a.max(b).max(c).xz() - inset;
    // The horizontal runs extend into the four corner returns and the
    // gate cheeks. Their vertical closing faces still belong to the runs.
    // The stone, earth and coping are 0.29 to 0.36 tiles thick.
    let span = hi - lo;
    let end = span.min_element() < 0.0001
        && (0.275..0.367).contains(&span.max_element())
        && a.y.max(b.y).max(c.y) < 1.11
        && (((hi + lo) * 0.5).abs().max_element() - 5.77).abs() < 0.025;
    if !end && bays[0].mid.x == 0. && lo.x >= -1.70 && hi.x <= 1.70 && lo.y > 4. {
        return 0; // both cheeks, posts, hangings and tiles travel with the gate
    }
    let mut best = f32::INFINITY;
    let mut slot = 0;
    for (i, bay) in bays.iter().enumerate() {
        if end && (i == 0 || i >= bays.len() - 4) {
            continue;
        }
        let outside = (hi - bay.mid).max(bay.mid - lo) - bay.half;
        let score =
            outside.max_element().max(0.) * 128. + ((hi + lo) * 0.5 - bay.mid).length_squared();
        if score < best {
            best = score;
            slot = i;
        }
    }
    slot
}

fn opened(source: &Mesh, bays: &[Bay], plan: &Plan) -> Option<Mesh> {
    let VertexAttributeValues::Float32x3(xyz) = source.attribute(Mesh::ATTRIBUTE_POSITION)? else {
        return None;
    };
    let ids: Vec<_> = source.indices()?.iter().collect();
    let mut active = Vec::with_capacity(ids.len());
    let mut part = source.clone();
    let VertexAttributeValues::Float32x3(target) = part.attribute_mut(Mesh::ATTRIBUTE_POSITION)?
    else {
        return None;
    };
    for tri in ids.as_chunks::<3>().0 {
        let i = panel(
            bays,
            xyz[tri[0]].into(),
            xyz[tri[1]].into(),
            xyz[tri[2]].into(),
        );
        if plan.keep & (1 << i) != 0 {
            for &v in tri {
                // Always read from the original: a vertex can be shared
                // by several faces in the atlas.
                target[v][1] = xyz[v][1] + plan.rise[i];
                active.push(v as u32);
            }
        }
    }
    Some(part.with_inserted_indices(Indices::U32(active)))
}

#[derive(Default)]
pub(super) struct Mount {
    full: Option<Handle<Mesh>>,
    mask: Option<u64>,
}

#[expect(clippy::too_many_arguments, reason = "Bevy injects plot changes, ward meshes and portal queries independently")]
pub(super) fn fit(
    field: Option<Res<BattlefieldMap>>,
    mut wards: Query<(Entity, &mut WardShell, &mut Transform, &mut Visibility), Without<Plot>>,
    mut razed: RemovedComponents<Plot>,
    plots: Query<(Ref<Plot>, Ref<Transform>)>,
    children: Query<&Children>,
    mut handles: Query<&mut Mesh3d>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut commands: Commands,
    gates: Query<&Portal>,
) {
    let removed = razed.read().count() != 0;
    let Some(field) = field else { return };
    if wards.is_empty() {
        return;
    }
    let changed = removed || plots.iter().any(|(p, t)| p.is_changed() || t.is_changed());
    for (root, mut shell, mut at, mut visibility) in &mut wards {
        if shell.mount.full.is_some() && !changed {
            continue;
        }
        // The scene has one dressed atlas. Keep its original handle on this
        // ward so rebuilding a neighbouring house can restore every panel.
        let Some(id) = children
            .iter_descendants(root)
            .find(|&id| handles.contains(id))
        else {
            continue;
        };
        let Ok(mut mesh) = handles.get_mut(id) else {
            continue;
        };
        let centre = at.translation.xz();
        let lots: Vec<_> = plots
            .iter()
            .filter_map(|(plot, position)| {
                let front = (position.rotation * Vec3::Z).xz();
                let half = front.abs() * plot.half.y + front.perp().abs() * plot.half.x;
                let mid = position.translation.xz();
                (((mid - centre).abs() - half).max_element() < 6.6).then_some(Bay { mid, half })
            })
            .collect();
        let bays = panels(shell.complete);
        let plan = layout(
            &bays,
            &lots,
            at.translation,
            &field.document,
            shell.complete,
        );
        let keep = plan.keep;
        let rotation = Quat::from_rotation_y(f32::from(plan.turns) * std::f32::consts::FRAC_PI_2);
        if at.rotation != rotation {
            at.rotation = rotation;
        } else if shell.mount.mask == Some(keep) {
            continue;
        }
        let full = shell.mount.full.clone().unwrap_or_else(|| mesh.0.clone());
        let Some(source) = meshes.get(&full) else {
            continue;
        };
        let unchanged = keep == (1 << bays.len()) - 1 && plan.rise.iter().all(|&y| y.abs() < 0.001);
        mesh.0 = if keep == 0 || unchanged {
            full.clone()
        } else if let Some(trimmed) = opened(source, &bays, &plan) {
            meshes.add(trimmed)
        } else {
            full.clone()
        };
        *visibility = if keep == 0 {
            Visibility::Hidden
        } else {
            Visibility::Inherited
        };
        let gate = Portal {
            mid: bays[0].place(centre, plan.turns).mid,
            front: (rotation * Vec3::Z).xz(),
            paved: shell.complete,
        };
        if keep & 1 != 0 && gates.get(root).ok() != Some(&gate) {
            commands.entity(root).insert(gate);
        } else if keep & 1 == 0 && gates.contains(root) {
            commands.entity(root).remove::<Portal>();
        }
        shell.mount = Mount {
            full: Some(full),
            mask: Some(keep),
        };
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_whole_scaffold_and_the_gate_travel_together() {
        for complete in [false, true] {
            let bays = panels(complete);
            let feature = bays[0];
            let point = Vec3::new(feature.mid.x, 0., feature.mid.y);
            assert_eq!(panel(&bays, point, point, point), 0);
            let house = Bay::new(feature.mid.x, feature.mid.y, 2., 2.);
            assert!(feature.touches(house));
            for n in 1..4 {
                assert!(!feature.place(Vec2::ZERO, n).touches(house));
            }
        }
    }

    #[test]
    fn the_coping_and_its_end_stop_at_the_same_pier() {
        let bays = panels(true);
        let cap = panel(
            &bays,
            Vec3::new(-1.47, 0., 5.6),
            Vec3::new(-1.47, 0.17, 5.6),
            Vec3::new(-1.47, 0.17, 5.94),
        );
        let ledge = Vec3::new(-2.19, 1.01, 5.77);
        assert_eq!(cap, panel(&bays, ledge, ledge, ledge));
        assert_ne!(cap, 0);
    }

    #[test]
    fn removing_a_house_frees_the_survey_bays_in_front_of_it() {
        let bays = panels(false);
        let lot = Bay::new(-5., 0., 2., 2.);
        let open = |lots: &[Bay]| {
            bays.iter()
                .filter(|b| !lots.iter().any(|lot| b.touches(*lot)))
                .count()
        };
        assert!(open(&[lot]) < bays.len());
        assert_eq!(open(&[]), bays.len());
    }
}
