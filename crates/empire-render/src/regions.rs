//! Shared, rounded boundaries. Each region owns the inward stroke on its
//! side. Control is the spine; title tints the softer outer edge.
//! The mesh is static; only a change in the seat's published intelligence
//! can change its ink. An unknown realm is not an unheld realm.
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_contracts::generated::RegionView;

use super::fog::FogImage;
use super::fog_material::{FogExtension, FogParams, FoggedMaterial};
use super::lab::TEAM_COLOURS;

mod contour;
mod standards;

const UNHELD: Color = Color::srgba(0.953, 0.918, 0.835, 0.35);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Ink {
    seat: Option<i32>,
    warning: bool,
    unconfirmed: bool,
}

fn ink(report: Option<&RegionView>, title: bool) -> Option<Ink> {
    let region = report?;
    let seat = if title {
        region.owner_player_id.or(region.controller_player_id)
    } else {
        region.controller_player_id.or(region.owner_player_id)
    };
    // The capture report is withheld when a participant is out of sight.
    let warning = title && region.capture.as_ref().is_some_and(|c| c.contested);
    Some(Ink { seat, warning, unconfirmed: region.capture.is_none() })
}

#[derive(Component)]
struct RegionBand {
    index: usize,
    title: bool,
    shown: Option<Ink>,
}

pub struct RegionsPlugin;

impl Plugin for RegionsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            standards::install(app);
            app.add_systems(Update, (spawn_bands, tint_bands).chain());
        }
    }
}

fn spawn_bands(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    fog: Option<Res<FogImage>>,
    previous: Query<Entity, With<RegionBand>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<FoggedMaterial>>,
) {
    let (Some(field), Some(fog)) = (field, fog) else {
        return;
    };
    if !field.is_changed() && !fog.is_changed() {
        return;
    }
    for entity in &previous {
        commands.entity(entity).despawn();
    }
    let map = &field.document;
    let Some(territory) = map.territory.as_ref() else {
        return;
    };
    let bands = contour::bands(map, &territory.tile_region_indices, territory.regions.len());
    for (slot, mesh) in bands.into_iter().enumerate() {
        let Some(mesh) = mesh else { continue };
        commands.spawn((
            RegionBand {
                index: slot / 2,
                title: slot % 2 == 1,
                shown: None,
            },
            Mesh3d(meshes.add(mesh)),
            MeshMaterial3d(materials.add(FoggedMaterial {
                base: StandardMaterial {
                    base_color: UNHELD,
                    unlit: true,
                    alpha_mode: AlphaMode::Blend,
                    cull_mode: None,
                    depth_bias: 40.0,
                    ..default()
                },
                extension: FogExtension {
                    params: FogParams {
                        map: Vec4::new(map.width as f32, map.height as f32, 2., 0.),
                        cut: Vec4::ZERO,
                    },
                    fog: fog.0.clone(),
                },
            })),
            NotShadowCaster,
            Visibility::Hidden,
            Transform::default(),
        ));
    }
}

fn tint_bands(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    mut bands: Query<(
        &mut RegionBand,
        &MeshMaterial3d<FoggedMaterial>,
        &mut Visibility,
    )>,
    mut materials: ResMut<Assets<FoggedMaterial>>,
) {
    let (Some(runtime), Some(field)) = (runtime, field) else {
        return;
    };
    let Some(territory) = field.document.territory.as_ref() else {
        return;
    };
    let sample = runtime.sample_view();
    let regions = sample.current.regions.as_deref().unwrap_or_default();
    for (mut band, handle, mut visible) in &mut bands {
        let id = territory.regions[band.index].id.as_str();
        let next = ink(regions.iter().find(|r| r.id == id), band.title);
        if next == band.shown {
            continue;
        }
        let Some(value) = next else {
            *visible = Visibility::Hidden;
            band.shown = None;
            continue;
        };
        let Some(mut material) = materials.get_mut(handle.id()) else {
            continue;
        };
        material.base.base_color = value
            .seat
            .and_then(|owner| field.seats.iter().find(|s| s.player_id == owner))
            .map_or(UNHELD, |s| {
                TEAM_COLOURS[s.color_index.max(0) as usize % TEAM_COLOURS.len()]
            });
        // A report can withhold capture even when one portion of the
        // boundary is visible. A broken stroke means no current confirmation.
        material.extension.params.map.w = if value.unconfirmed { 2. } else { f32::from(value.warning) };
        *visible = Visibility::Inherited;
        band.shown = next;
    }
}

#[test]
fn missing_intelligence_does_not_paint_a_neutral_or_contested_border() {
    use empire_contracts::generated::{RegionViewCapture, Vec2i};

    assert_eq!(ink(None, false), None);
    let mut report = RegionView {
        id: "r".into(),
        name: String::new(),
        capture_tile: Vec2i { x: 0, y: 0 },
        values: vec![],
        owner_player_id: Some(1),
        controller_player_id: Some(2),
        occupied_value_permille: Some(500),
        capture: None,
    };
    assert_eq!(
        ink(Some(&report), false),
        Some(Ink {
            seat: Some(2),
            warning: false,
            unconfirmed: true,
        })
    );
    assert_eq!(
        ink(Some(&report), true),
        Some(Ink {
            seat: Some(1),
            warning: false,
            unconfirmed: true,
        })
    );
    report.capture = Some(RegionViewCapture {
        player_id: None,
        progress_permille: 0,
        contested: true,
        trade_guarded: None,
    });
    assert!(!ink(Some(&report), true).unwrap().unconfirmed);
    assert!(ink(Some(&report), true).unwrap().warning);
    assert!(!ink(Some(&report), false).unwrap().warning);
}
