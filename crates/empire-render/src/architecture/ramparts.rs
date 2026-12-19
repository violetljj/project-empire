//! A wall runs along local X, unlike a figure looking along local Z. A gate
//! is one *rigid bay* of that run. Never deform an arch or duplicate the actor:
//! construction, selection and fog belong to the entire surveyed footprint.
use std::collections::HashMap;
use std::f32::consts::FRAC_PI_2;

use bevy::prelude::*;
use empire_client_core::HostRuntime;
use empire_host::runner::EntityView;

use crate::actors::ActorMark;
use crate::battlefield::settlement::Plot;

#[derive(Component)]
pub(super) struct Section {
    gate: Option<Entity>,
    original: Option<Handle<Mesh>>,
    shown: u8,
}

impl Section {
    pub(super) fn from_role(role: &str, part: impl FnOnce() -> Option<Entity>) -> Option<Self> {
        let gate = match role {
            "palisade_gate" | "stone_gate" => Some(part()?),
            "palisade_wall" | "stone_wall" => None,
            _ => return None,
        };
        Some(Self {
            gate,
            original: None,
            shown: 1,
        })
    }
}

// Source id includes the already dressed team's vertex colours. One shared
// mesh for each span, not separate material instances for each opening.
#[derive(Default)]
pub(super) struct Arches(HashMap<(AssetId<Mesh>, u8), Handle<Mesh>>);

fn arcade(bay: &Mesh, count: u8) -> Option<Mesh> {
    let first = -0.5 * f32::from(count - 1);
    let mut whole = bay.clone().try_translated_by(Vec3::X * first).ok()?;
    for n in 1..count {
        let next = bay
            .clone()
            .try_translated_by(Vec3::X * (first + f32::from(n)))
            .ok()?;
        whole.merge(&next).ok()?;
    }
    Some(whole)
}

impl Arches {
    fn span(
        &mut self,
        bay: &Handle<Mesh>,
        count: u8,
        meshes: &mut Assets<Mesh>,
    ) -> Option<Handle<Mesh>> {
        if count == 1 {
            return Some(bay.clone());
        }
        let key = (bay.id(), count);
        if let Some(handle) = self.0.get(&key) {
            return Some(handle.clone());
        }
        let joined = arcade(meshes.get(bay)?, count)?;
        let result = meshes.add(joined);
        self.0.insert(key, result.clone());
        Some(result)
    }
}

fn bearing(live: Option<&EntityView>, spawned: bool, yaw: Quat) -> Option<(Quat, u8)> {
    // A previously observed gate stays as last seen. Loading directly into fog
    // gives only a remembered heading, not a width: do not infer its size from
    // another building with the same model or from neighbouring hidden tiles.
    let Some(e) = live else {
        return spawned.then(|| (yaw * Quat::from_rotation_y(-FRAC_PI_2), 1));
    };
    // For grid buildings the visible radius is half the longer side in milli-tiles.
    let count = (e.radius_milli / 500).clamp(1, 5) as u8;
    Some((
        Quat::from_rotation_y(-(e.facing_milli_deg as f32 * 0.001).to_radians()),
        count,
    ))
}

pub(super) fn align(
    runtime: Option<Res<HostRuntime>>,
    mut walls: Query<(&ActorMark, &mut Section, &mut Plot, &mut Transform)>,
    mut parts: Query<&mut Mesh3d>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut cache: Local<Arches>,
    mut tick: Local<Option<u32>>,
) {
    if walls.is_empty() {
        return;
    }
    let Some(host) = runtime else { return };
    let sample = host.sample_view();
    let current = &sample.current;
    let advanced = tick.replace(current.tick) != Some(current.tick);
    for (mark, mut section, mut plot, mut at) in &mut walls {
        if !advanced && !section.is_added() {
            continue;
        }
        let live = current
            .entities
            .binary_search_by_key(&mark.id, |e| e.id)
            .ok()
            .map(|i| &current.entities[i]);
        let Some((angle, count)) = bearing(live, section.is_added(), at.rotation) else {
            continue;
        };
        if at.rotation != angle {
            at.rotation = angle;
        }
        let Some(piece) = section.gate else { continue };
        let half = Vec2::new(f32::from(count) * 0.5, 0.5);
        if plot.half != half {
            plot.half = half;
        }
        if count == section.shown {
            continue;
        }
        let Ok(mut mesh) = parts.get_mut(piece) else {
            continue;
        };
        let bay = section.original.get_or_insert_with(|| mesh.0.clone());
        if let Some(full) = cache.span(bay, count, &mut meshes) {
            // Changed<Mesh3d> also refreshes the AABB before visibility testing.
            mesh.0 = full;
            section.shown = count;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::VertexAttributeValues;

    #[test]
    fn visible_orientation_and_width_follow_the_run_but_obscured_gates_hold() {
        let mut gate = EntityView {
            radius_milli: 1500,
            ..default()
        };
        let (east, n) = bearing(Some(&gate), true, Quat::IDENTITY).unwrap();
        assert_eq!((east * Vec3::X, n), (Vec3::X, 3));
        gate.facing_milli_deg = 90_000;
        gate.radius_milli = 2500;
        let (south, n) = bearing(Some(&gate), false, east).unwrap();
        assert!((south * Vec3::X).distance(Vec3::Z) < 1e-5);
        assert_eq!(n, 5);
        assert!(bearing(None, false, east).is_none());
        let (remembered, n) = bearing(None, true, Quat::IDENTITY).unwrap();
        assert!((remembered * Vec3::X).distance(Vec3::Z) < 1e-5);
        assert_eq!(n, 1);
    }

    #[test]
    fn every_span_centres_intact_coloured_bays_and_shares_its_mesh() {
        let mut meshes = Assets::<Mesh>::default();
        let mut bay = Mesh::from(Cuboid::new(1., 1.8, 0.65));
        let n = bay.count_vertices();
        let colour = [0.1_f32, 0.3, 0.7, 1.];
        bay.insert_attribute(Mesh::ATTRIBUTE_COLOR, vec![colour; n]);
        let source = meshes.add(bay);
        let mut cache = Arches::default();
        for count in 1..=5 {
            let handle = cache.span(&source, count, &mut meshes).unwrap();
            assert_eq!(cache.span(&source, count, &mut meshes).unwrap(), handle);
            let mesh = meshes.get(&handle).unwrap();
            let positions = mesh
                .attribute(Mesh::ATTRIBUTE_POSITION)
                .unwrap()
                .as_float3()
                .unwrap();
            assert_eq!(positions.len(), n * usize::from(count));
            let Some(VertexAttributeValues::Float32x4(colours)) =
                mesh.attribute(Mesh::ATTRIBUTE_COLOR)
            else {
                panic!()
            };
            assert_eq!(colours, &vec![colour; positions.len()]);
            assert_eq!(mesh.triangles().unwrap().count(), usize::from(count) * 12);
            for (i, block) in positions.chunks_exact(n).enumerate() {
                let offset = i as f32 - f32::from(count) * 0.5;
                for p in block {
                    assert!(p[0] == offset || p[0] == offset + 1.);
                    assert_eq!(p[1].abs(), 0.9);
                    assert_eq!(p[2].abs(), 0.325);
                }
            }
        }
        assert_eq!(cache.0.len(), 4);
    }

    #[test]
    fn span_drives_the_scaffold_and_selection_without_becoming_a_market() {
        for role in ["stone_gate", "palisade_gate"] {
            let mut plot = Plot::new(role, 0, 1, 1.5);
            plot.half = Vec2::new(1.5, 0.5);
            assert!(plot.court());
            assert!(!plot.through());
        }
        assert!(Section::from_role("castle", || panic!()).is_none());
        assert!(Section::from_role("stone_wall", || panic!()).is_some());
    }
}
