//! Scenery belongs to the ground surface. It has no simulation entity or collision footprint.
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use empire_client_core::BattlefieldMap;
use empire_host::battlefield::DecorationKind;

use super::{BattlefieldSurface, ground_height};

mod windfall;

pub(super) fn spawn(
    commands: &mut Commands,
    field: &BattlefieldMap,
    assets: &AssetServer,
    meshes: &mut Assets<Mesh>,
    materials: &mut Assets<StandardMaterial>,
) {
    if field.decorations.is_empty() {
        return;
    }
    let bark = materials.add(StandardMaterial {
        perceptual_roughness: 0.92,
        ..default()
    });
    let timber = meshes.add(windfall::mesh());
    let model = |path| assets.load(GltfAssetLabel::Scene(0).from_asset(path));
    let pebbles = model("models/v2/v2_rock.glb");
    let shrub = model("models/v2/v2_shrub.glb");
    let waystone = model("models/props/prop_waystone_milestone.glb");
    for prop in &field.decorations {
        let x = prop.tile_x as f32 + 0.5;
        let z = prop.tile_y as f32 + 0.5;
        let yaw =
            std::f32::consts::FRAC_PI_2 - (prop.facing_milli_deg as f32 / 1000.0).to_radians();
        let at = Transform::from_xyz(x, ground_height(&field.document, x, z), z)
            .with_rotation(Quat::from_rotation_y(yaw));
        let size = 0.88 + (prop.facing_milli_deg % 251) as f32 * 0.001;
        let (scene, scale) = match prop.kind {
            DecorationKind::Pebbles => (&pebbles, 0.36 * size),
            DecorationKind::Shrub => (&shrub, 0.58 * size),
            DecorationKind::Waystone => (&waystone, 0.78),
            DecorationKind::FallenLog => {
                // Fit the trunk to the terrain at its two contact points, not just the pivot.
                let axis = at.rotation * Vec3::Z * (0.45 * size);
                let a = ground_height(&field.document, x - axis.x, z - axis.z);
                let b = ground_height(&field.document, x + axis.x, z + axis.z);
                let pitch = (a - b).atan2(0.90 * size);
                let mut log = at.with_scale(Vec3::splat(size));
                log.rotation *= Quat::from_rotation_x(pitch);
                log.translation.y = (a + b) * 0.5 + 0.105 * size;
                commands.spawn((
                    BattlefieldSurface,
                    Mesh3d(timber.clone()),
                    MeshMaterial3d(bark.clone()),
                    log,
                ));
                continue;
            }
        };
        commands.spawn((
            BattlefieldSurface,
            at.with_scale(Vec3::splat(scale)),
            WorldAssetRoot(scene.clone()),
        ));
    }
    info!(target: "empire_client::render::battlefield", "battlefield: {} ground decorations", field.decorations.len());
}
