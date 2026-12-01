//! Scenery belongs to the ground surface. It has no simulation entity or collision footprint.
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use empire_client_core::BattlefieldMap;
use empire_host::battlefield::DecorationKind;

use super::{BattlefieldSurface, ground_height};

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
    let bark = materials.add(Color::srgb(0.24, 0.16, 0.10));
    let wood = materials.add(Color::srgb(0.51, 0.37, 0.22));
    let timber = meshes.add(Cylinder::new(1.0, 1.0).mesh().resolution(9));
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
        let (scene, scale) = match prop.kind {
            DecorationKind::Pebbles => (&pebbles, 0.33),
            DecorationKind::Shrub => (&shrub, 0.58),
            DecorationKind::Waystone => (&waystone, 0.78),
            DecorationKind::FallenLog => {
                // A broken limb and exposed heartwood keep a fallen trunk legible at game scale.
                commands
                    .spawn((BattlefieldSurface, at, Visibility::default()))
                    .with_children(|p| {
                        let log = Transform::from_xyz(0., 0.12, 0.)
                            .with_rotation(Quat::from_rotation_x(std::f32::consts::FRAC_PI_2));
                        for (material, transform) in [
                            (&bark, log.with_scale(Vec3::new(0.12, 0.98, 0.12))),
                            (&wood, log.with_scale(Vec3::new(0.095, 0.99, 0.095))),
                            (
                                &bark,
                                Transform::from_xyz(0.04, 0.23, -0.18)
                                    .with_rotation(Quat::from_rotation_z(-0.55))
                                    .with_scale(Vec3::new(0.045, 0.26, 0.045)),
                            ),
                        ] {
                            p.spawn((
                                Mesh3d(timber.clone()),
                                MeshMaterial3d(material.clone()),
                                transform,
                            ));
                        }
                    });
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
