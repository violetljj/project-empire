//! Region borders on the battlefield ground (TASK-249 segment 3).
//!
//! Each region of the map's territory wears a soft band along the inside of its border: a crisp line at
//! the edge, fading over half a tile into the region. A held region's band takes its owner's team colour;
//! an unheld one a faint warm white, so two realms meeting show both colours side by side and a contested
//! frontier reads at a glance. The bands are ordinary scenery for the fog (`fog_material.rs`), so they
//! dim and vanish with the ground under them. Owners come from the host's region views and are only
//! re-tinted when they change.
//!
//! An occupation (control without title, GDD §0.6) shows as a border in two colours: the band is built
//! as two halves of alternating tile-long dashes, one in the holder's colour and one in the title
//! holder's, as the minimap hatches the region and the region panel stripes its edge. While control and
//! title agree, both halves wear the same colour and the band reads as one.
use std::sync::Arc;

use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_contracts::map::MapDocument;

use super::battlefield::ground_height;
use super::fog_material::FoggedMaterial;
use super::lab::TEAM_COLOURS;

/// The band: a bright edge, a short shoulder, then a fade to nothing half a tile in.
const PROFILE: [(f32, f32); 3] = [(0.0, 0.85), (0.07, 0.45), (0.5, 0.0)];
/// Bands ride just above the ground; the depth bias keeps the terrain from cutting them.
const LIFT: f32 = 0.05;
const UNHELD: Color = Color::srgba(0.953, 0.918, 0.835, 0.32);

#[derive(Component)]
struct RegionBand {
    index: usize,
    /// Even tile edges carry the holder's colour, odd ones the title holder's.
    title: bool,
    seat: Option<i32>,
}

pub struct RegionsPlugin;

impl Plugin for RegionsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(Update, (spawn_bands, tint_bands).chain());
        }
    }
}

/// Builds one band mesh per region whenever a new map arrives.
fn spawn_bands(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    previous: Query<Entity, With<RegionBand>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut built_for: Local<Option<usize>>,
) {
    let Some(field) = field else { return };
    let key = Arc::as_ptr(&field.document) as usize;
    if *built_for == Some(key) {
        return;
    }
    *built_for = Some(key);
    for entity in &previous {
        commands.entity(entity).despawn();
    }
    let map = &field.document;
    let Some(territory) = map.territory.as_ref() else { return };
    for (index, title) in (0..territory.regions.len()).flat_map(|index| [(index, false), (index, true)]) {
        let Some(mesh) = band_mesh(map, &territory.tile_region_indices, index, title) else { continue };
        commands.spawn((
            RegionBand { index, title, seat: None },
            Mesh3d(meshes.add(mesh)),
            MeshMaterial3d(materials.add(StandardMaterial {
                base_color: UNHELD,
                unlit: true,
                alpha_mode: AlphaMode::Blend,
                cull_mode: None,
                depth_bias: 40.0,
                ..default()
            })),
            Transform::default(),
        ));
    }
}

/// Re-tints a band when its region changes hands. The fog swap may already have replaced the standard
/// material with its fogged copy, so both are handled.
type Bands<'w, 's> = Query<
    'w,
    's,
    (&'static mut RegionBand, Option<&'static MeshMaterial3d<StandardMaterial>>, Option<&'static MeshMaterial3d<FoggedMaterial>>),
>;

fn tint_bands(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    mut bands: Bands,
    mut standard: ResMut<Assets<StandardMaterial>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
) {
    let (Some(runtime), Some(field)) = (runtime, field) else { return };
    let Some(territory) = field.document.territory.as_ref() else { return };
    let sample = runtime.sample_view();
    let Some(regions) = sample.current.regions.as_ref() else { return };
    for (mut band, plain, fog) in &mut bands {
        let Some(id) = territory.regions.get(band.index).map(|r| r.id.as_str()) else { continue };
        let seat = regions.iter().find(|r| r.id == id).and_then(|r| {
            let (holder, title) = (r.controller_player_id.or(r.owner_player_id), r.owner_player_id.or(r.controller_player_id));
            if band.title { title } else { holder }
        });
        if seat == band.seat {
            continue;
        }
        let colour = seat
            .and_then(|owner| field.seats.iter().find(|s| s.player_id == owner))
            .map_or(UNHELD, |seat| TEAM_COLOURS[seat.color_index.max(0) as usize % TEAM_COLOURS.len()]);
        let tinted = match (plain, fog) {
            (Some(material), _) => standard.get_mut(&material.0).map(|mut m| m.base_color = colour).is_some(),
            (_, Some(material)) => fogged.get_mut(&material.0).map(|mut m| m.base.base_color = colour).is_some(),
            _ => false,
        };
        if tinted {
            band.seat = seat;
        }
    }
}

/// Every tile edge between this region and another, as a band reaching into this region. Edges are cut
/// at their midpoint so the band's vertices sit on the ground mesh's half-tile grid. `odd` picks the half
/// of the edges whose tile has odd `x + y`, so neighbouring edges along a border fall in different halves.
fn band_mesh(map: &MapDocument, regions: &[i32], index: usize, odd: bool) -> Option<Mesh> {
    let (w, h) = (map.width, map.height);
    let at = |x: i32, y: i32| {
        if !(0..w).contains(&x) || !(0..h).contains(&y) {
            return None;
        }
        regions.get((y * w + x) as usize).copied()
    };
    let Ok(me) = i32::try_from(index) else { return None };
    let mut positions: Vec<[f32; 3]> = Vec::new();
    let mut colours: Vec<[f32; 4]> = Vec::new();
    let mut indices: Vec<u32> = Vec::new();
    for y in 0..h {
        for x in 0..w {
            if at(x, y) != Some(me) || ((x + y) & 1 == 1) != odd {
                continue;
            }
            // Each side: the neighbour across it, the edge's start and end corners, and the inward normal.
            let (fx, fy) = (x as f32, y as f32);
            let sides = [
                ((x - 1, y), Vec2::new(fx, fy), Vec2::new(fx, fy + 1.0), Vec2::X),
                ((x + 1, y), Vec2::new(fx + 1.0, fy + 1.0), Vec2::new(fx + 1.0, fy), Vec2::NEG_X),
                ((x, y - 1), Vec2::new(fx + 1.0, fy), Vec2::new(fx, fy), Vec2::Y),
                ((x, y + 1), Vec2::new(fx, fy + 1.0), Vec2::new(fx + 1.0, fy + 1.0), Vec2::NEG_Y),
            ];
            for ((nx, ny), from, to, inward) in sides {
                match at(nx, ny) {
                    Some(other) if other != me => {}
                    _ => continue,
                }
                let along = [from, from.lerp(to, 0.5), to];
                let base = positions.len() as u32;
                for (depth, alpha) in PROFILE {
                    for point in along {
                        let p = point + inward * depth;
                        positions.push([p.x, ground_height(map, p.x, p.y) + LIFT, p.y]);
                        colours.push([1.0, 1.0, 1.0, alpha]);
                    }
                }
                for row in 0..PROFILE.len() as u32 - 1 {
                    for col in 0..2 {
                        let a = base + row * 3 + col;
                        let (b, c, d) = (a + 1, a + 3, a + 4);
                        indices.extend_from_slice(&[a, c, b, b, c, d]);
                    }
                }
            }
        }
    }
    if indices.is_empty() {
        return None;
    }
    let normals = vec![[0.0, 1.0, 0.0]; positions.len()];
    Some(
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
            .with_inserted_indices(Indices::U32(indices)),
    )
}
