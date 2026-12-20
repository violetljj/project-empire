//! The battlefield has a uniform layer of ground mist and one volumetric sun.
//! Bevy marches a second ray for clustered lights, even in an empty cluster.
//! In this case it produces no radiance and repeats exactly the first ray's
//! transmittance. Retain both stock marches for other lighting configurations.
use std::path::Path;

use bevy::asset::io::embedded::EmbeddedAssetRegistry;
use bevy::light::FogVolume;
use bevy::pbr::ExtractedPointLight;
use bevy::prelude::*;
use bevy::render::{Render, RenderApp, RenderSystems};

const SOURCE: &str = "bevy_pbr/volumetric_fog/volumetric_fog.wesl";
// Marker in the *render copy* of the unused 3-D texture offset, never in
// authored settings. This lane is not available when a density map exists.
const SUN_ONLY: Vec3 = Vec3::splat(-7319.0);

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_STOCK_MIST").as_deref() == Ok("1")
        || app.get_sub_app(RenderApp).is_none()
    {
        return;
    }
    // Bevy registers the shader at plugin build and loads it at RenderStartup.
    // Its pipeline is private. Extend only this in-memory source, once, before
    // that first load. No changes to the registry on disk or the GPU bindings.
    let Some(registry) = app.world().get_resource::<EmbeddedAssetRegistry>() else { return };
    let path = Path::new(SOURCE);
    let Some(asset) = registry.remove_asset(path) else {
        warn!("ground mist: no matching embedded source; retaining Bevy fog");
        return;
    };
    let affine = std::env::var("EMPIRE_PREV_MIST").as_deref() != Ok("1");
    let Some(shader) = specialize(asset.value(), affine) else {
        registry.insert_asset(Default::default(), path, asset.value().to_vec());
        warn!("ground mist: unknown shader version; retaining Bevy fog");
        return;
    };
    registry.insert_asset(Default::default(), path, shader.into_bytes());
    app.sub_app_mut(RenderApp).add_systems(Render, tag_volumes.in_set(RenderSystems::PrepareViews));
    info!("ground mist: sun-only ray path installed, affine taps={affine}");
}

// Only inject at the reviewed point in the exact Bevy 0.20.1 source. If it
// changes, fall back until the loop, uniforms and phase math are rechecked.
fn specialize(bytes: &[u8], affine: bool) -> Option<String> {
    let mut source = std::str::from_utf8(bytes).ok()?.replace("\r\n", "\n");
    let fingerprint = source.bytes().fold(0xcbf2_9ce4_8422_2325u64, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3)
    });
    if fingerprint != 0xa352_da1c_9c7a_2db0 {
        return None;
    }
    let phase = "let phase = henyey_greenstein(neg_LdotV);";
    let at = source.find(phase)? + phase.len();
    let march = include_str!("mist.wesl");
    if affine {
        source.insert_str(at, march);
    } else {
        // A/B: omit the new loop entirely, including its register pressure.
        let (setup, rest) = march.split_once("// Begin affine taps")?;
        let (_, original) = rest.split_once("// End affine taps")?;
        source.insert_str(at, original);
        source.insert_str(at, setup);
    }
    Some(source)
}

// Both point and spot lights are ExtractedPointLight. Ordinary torches
// still light surfaces. Even one volumetric torch restores the whole stock
// pass before uniforms are prepared, including on the frame it appears.
fn tag_volumes(lights: Query<&ExtractedPointLight>, mut volumes: Query<&mut FogVolume>) {
    let local_shafts = lights.iter().any(|light| light.volumetric);
    for mut volume in &mut volumes {
        tag(&mut volume, local_shafts);
    }
}

fn tag(volume: &mut FogVolume, local_shafts: bool) {
    if volume.density_texture.is_none() {
        volume.density_texture_offset = if local_shafts { Vec3::ZERO } else { SUN_ONLY };
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_volumetric_lantern_restores_clustered_marching_immediately() {
        let mut volume = FogVolume::default();
        tag(&mut volume, false);
        assert_eq!(volume.density_texture_offset, SUN_ONLY);
        tag(&mut volume, true);
        assert_eq!(volume.density_texture_offset, Vec3::ZERO);
    }

    #[test]
    fn authored_density_motion_is_never_used_as_scratch_space() {
        let mut volume = FogVolume {
            density_texture: Some(Handle::default()),
            density_texture_offset: Vec3::new(0.25, -0.8, 0.),
            ..default()
        };
        let offset = volume.density_texture_offset;
        for local in [false, true] {
            tag(&mut volume, local);
            assert_eq!(volume.density_texture_offset, offset);
        }
    }

    #[test]
    fn only_extend_the_reviewed_bevy_source_once() {
        let mut app = App::new();
        app.init_resource::<EmbeddedAssetRegistry>()
            .init_resource::<Assets<Mesh>>()
            .add_plugins(bevy::pbr::VolumetricFogPlugin);
        let registry = app.world().resource::<EmbeddedAssetRegistry>();
        let original = registry.remove_asset(Path::new(SOURCE)).expect("embedded Bevy fog");
        let shader = specialize(original.value(), true).expect("reviewed fog shader");
        let reference = specialize(original.value(), false).expect("reference ray march");
        assert!(shader.contains("let uvz_step ="));
        assert!(!reference.contains("let uvz_step ="));
        assert!(reference.contains("let uvz = world_to_directional_light_local"));
        assert!(shader.contains("let first_slice = get_cascade_index"));
        assert!(shader.contains("clustering::view_fragment_cluster_index"));
        assert!(specialize(shader.as_bytes(), true).is_none());
    }
}
