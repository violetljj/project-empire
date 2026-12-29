//! Single-mesh buildings: one `MAT_BUILDING_ATLAS` primitive per building, so a kind draws in one batch.
//!
//! The desktop converter leaves the former `MAT_TEAM_COLOR` triangles marked in `COLOR_0.r` and the old
//! per-material vertex grime as grey in `COLOR_0.g`. The standard material multiplies its atlas by the vertex
//! colour, so each kind gets one mesh per team with the final colour written in: the team colour on the
//! marked triangles (their atlas tile is a flat light grey, divided back out), the grime everywhere else.
//! Buildings with the older per-material models keep `lab::dress_instance`'s team-material swap.
mod arris;
mod chisel;
mod cutout;
mod eaves;
mod gallery;
mod selvedge;
pub(crate) use gallery::Gallery;
mod timber;

use crate::battlefield::settlement::Plot;
use std::collections::HashMap;

use bevy::ecs::system::SystemParam;
use bevy::gltf::GltfMaterialName;
use bevy::mesh::VertexAttributeValues;
use bevy::prelude::*;
use bevy::world_serialization::WorldInstanceReady;

use super::lab::{TEAM_COLOURS, Team};

const ATLAS_MATERIAL: &str = "MAT_BUILDING_ATLAS";
/// The team tile in the atlas: sRGB 232 grey, in linear terms.
const TEAM_TILE: f32 = 0.807;

type PaintKey = (AssetId<Mesh>, Option<usize>, bool);

/// Shared by source, team (none on pre-painted masonry), and static roof profile.
#[derive(Resource, Default)]
struct Dressed(HashMap<PaintKey, Handle<Mesh>>, gallery::Patterns);

pub struct BuildingAtlasPlugin;

impl Plugin for BuildingAtlasPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<Dressed>()
            .add_observer(dress)
            .add_systems(PostUpdate, eaves::fit);
        if crate::scene() == crate::Scene::Battlefield {
            app.add_systems(Update, cutout::prepare);
        }
    }
}

#[derive(SystemParam)]
struct Instance<'w, 's> {
    parents: Query<'w, 's, (&'static ChildOf, &'static Transform)>,
    plots: Query<'w, 's, &'static Plot>,
    teams: Query<'w, 's, &'static Team>,
    children: Query<'w, 's, &'static Children>,
    slots: Query<'w, 's, &'static GltfMaterialName>,
}

fn dress(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    instance: Instance,
    mut handles: Query<&mut Mesh3d>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut dressed: ResMut<Dressed>,
) {
    let Instance {
        parents,
        plots,
        teams,
        children,
        slots,
    } = instance;
    let root = ready.entity;
    // A legacy plot can be square, with a rectangular model fitted to it.
    let court = parents.get(root).ok().and_then(|(parent, at)| {
        let actor = parent.parent();
        plots
            .get(actor)
            .is_ok_and(|plot| plot.role() == "barracks" || plot.through())
            .then_some((actor, at.scale.xz().abs()))
    });
    let building = parents
        .get(root)
        .ok()
        .and_then(|(parent, _)| plots.get(parent.parent()).ok())
        .is_some_and(|lot| timber::static_roof(lot.role()));
    let team = teams.get(root).ok().map(|team| team.0 % TEAM_COLOURS.len());
    for entity in children.iter_descendants(root) {
        let Ok(slot) = slots.get(entity) else {
            continue;
        };
        // Ford lots carry pre-tinted RGB, plus separate leaves and flags.
        let ford = building && slot.0 == "MAT_FORD";
        if !ford && slot.0 != ATLAS_MATERIAL {
            continue;
        }
        let Ok(mut mesh) = handles.get_mut(entity) else {
            continue;
        };
        if let Ok((parent, model)) = parents.get(root)
            && let Ok(lot) = plots.get(parent.parent())
            && let Some(rail) = dressed.1.fit(lot.role(), &mesh, &meshes, model.scale)
        {
            commands.entity(parent.parent()).insert(rail);
        }
        let key = (mesh.0.id(), if ford { None } else { team }, building);
        let mut paint = |mesh: &mut Mesh3d, handle: Handle<Mesh>| {
            if let Some((actor, model_scale)) = court.filter(|_| !ford) {
                commands.entity(entity).insert(eaves::Eave {
                    actor,
                    model_scale,
                    full: handle.clone(),
                });
            }
            mesh.0 = handle;
        };
        if let Some(handle) = dressed.0.get(&key) {
            paint(&mut mesh, handle.clone());
            continue;
        }
        let Some(mut fresh) = meshes.get(&mesh.0).cloned() else {
            continue;
        };
        if ford && fresh.contains_attribute(Mesh::ATTRIBUTE_UV_1) {
            // A second ready notification can refer to our dressed shell.
            continue;
        }
        if !ford {
            let Some(colours) = vertex_colours(&fresh, team.map(|t| TEAM_COLOURS[t])) else {
                warn!(target: "empire_client::render::building_atlas", "atlas building mesh without readable vertex colours");
                continue;
            };
            fresh.insert_attribute(Mesh::ATTRIBUTE_COLOR, colours);
        }
        if building {
            timber::settle(&mut fresh);
        }
        if ford {
            chisel::fit(&mut fresh);
        }
        if building {
            selvedge::fit(&mut fresh, &mesh.0, ford);
        }
        let handle = meshes.add(fresh);
        dressed.0.insert(key, handle.clone());
        paint(&mut mesh, handle);
    }
}

/// Final vertex colours: the team colour on marked vertices of an owned building, the grime elsewhere.
fn vertex_colours(source: &Mesh, team: Option<Color>) -> Option<Vec<[f32; 4]>> {
    let Some(VertexAttributeValues::Float32x4(marks)) = source.attribute(Mesh::ATTRIBUTE_COLOR)
    else {
        return None;
    };
    let team = team.map(|colour| {
        let [r, g, b, _] = colour.to_linear().to_f32_array();
        [r / TEAM_TILE, g / TEAM_TILE, b / TEAM_TILE, 1.0]
    });
    Some(
        marks
            .iter()
            .map(|&[mask, grime, ..]| match team {
                Some(colour) if mask > 0.5 => colour,
                _ => [grime, grime, grime, 1.0],
            })
            .collect(),
    )
}

#[cfg(test)]
mod tests {
    use bevy::asset::RenderAssetUsages;
    use bevy::mesh::PrimitiveTopology;

    use super::*;

    #[test]
    fn team_triangles_take_the_team_colour_and_the_rest_keep_their_grime() {
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        );
        mesh.insert_attribute(
            Mesh::ATTRIBUTE_COLOR,
            vec![[1.0, 0.9, 1.0, 1.0], [0.0, 0.8, 1.0, 1.0]],
        );
        let owned = vertex_colours(&mesh, Some(Color::linear_rgb(0.5, 0.25, 0.0))).unwrap();
        assert!((owned[0][0] - 0.5 / TEAM_TILE).abs() < 1e-6 && owned[0][2] == 0.0);
        assert_eq!(owned[1], [0.8, 0.8, 0.8, 1.0]);
        let neutral = vertex_colours(&mesh, None).unwrap();
        assert_eq!(neutral[0], [0.9, 0.9, 0.9, 1.0]);
    }
}
