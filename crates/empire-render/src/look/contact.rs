//! Orthographic ground contact for Bevy's SSAO pass. Specialize the two
//! private stages together or neither. Keep stock bindings and denoising.
use std::path::Path;

use bevy::{asset::io::embedded::EmbeddedAssetRegistry, prelude::*};

const DEPTH: &str = "bevy_pbr/ssao/preprocess_depth.wesl";
const AO: &str = "bevy_pbr/ssao/ssao.wesl";

pub(super) fn install(app: &mut App) {
    let Some(registry) = app.world().get_resource::<EmbeddedAssetRegistry>() else {
        return;
    };
    let depth = Path::new(DEPTH);
    let ao = Path::new(AO);
    let (first, second) = (registry.remove_asset(depth), registry.remove_asset(ao));
    let patch = first
        .as_ref()
        .zip(second.as_ref())
        .and_then(|(d, a)| specialize(d.value(), a.value()));
    if let Some((d, a)) = patch {
        registry.insert_asset(Default::default(), depth, d.into_bytes());
        registry.insert_asset(Default::default(), ao, a.into_bytes());
        info!("orthographic contact: focus-relative depth and world-space kernel");
    } else {
        for (path, source) in [(depth, first), (ao, second)] {
            if let Some(source) = source {
                registry.insert_asset(Default::default(), path, source.value().to_vec());
            }
        }
        warn!("orthographic contact: unrecognized shaders, keeping Bevy SSAO");
    }
}

fn specialize(depth: &[u8], ao: &[u8]) -> Option<(String, String)> {
    let depth = std::str::from_utf8(depth).ok()?;
    let ao = std::str::from_utf8(ao).ok()?;
    // A half float close to 1.0 can quantize half a tile away. Subtract
    // the camera focus before storing, while depth is still full precision.
    let gather = "let depths = textureGather(input_depth,";
    let point = depth.find(gather)?;
    let end = point + depth[point..].find(';')? + 1;
    let mut pre = depth.to_owned();
    pre.insert_str(
        end,
        &format!(
            r#"
    if view.clip_from_view[3][3] == 1.0 {{
        let focus = view.clip_from_view * vec4(0.0, 0.0, -{:.6}, 1.0);
        depths = (depths - focus.z) * view.view_from_clip[2][2];
    }}"#,
            super::CAMERA_OFFSET.length()
        ),
    );
    // The parallel-ray kernel reads only level zero, including its edge
    // gathers. Exit as a whole workgroup before Bevy builds the four
    // perspective mips. Never branch on a per-pixel value before barriers.
    let mip1 = "let depth_mip1 = weighted_average(";
    if let Some(split) = pre.find(mip1) {
        let first_level = &pre[..split];
        if first_level.matches("textureStore(preprocessed_depth_mip0,").count() == 4
            && !first_level.contains("workgroupBarrier")
        {
            pre.insert_str(split, "if view.clip_from_view[3][3] == 1.0 { return; }\n    ");
        }
    }
    let edge = "let scale = depth_center * 0.011;";
    let entry = "var pixel_depth = calculate_neighboring_depth_differences(pixel_coordinates);";
    if !ao.contains(edge)
        || !ao.contains(entry)
        || !ao.contains("let sample_scale = (-0.5 * safe_radius")
    {
        return None;
    }
    pre = pre.replacen(gather, "var depths = textureGather(input_depth,", 1);
    let kernel = ao
        .replace(
            edge,
            "let scale = select(depth_center * 0.011, 0.055, view.clip_from_view[3][3] == 1.0);",
        )
        .replace(entry, &format!("{entry}\n{}", include_str!("contact.wesl")));
    Some((pre, kernel))
}

#[test]
fn actual_embedded_ao_specializes_once_and_preserves_perspective() {
    let mut app = App::new();
    app.add_plugins((MinimalPlugins, AssetPlugin::default()))
        .init_asset::<bevy::shader::Shader>()
        .add_plugins(bevy::pbr::ScreenSpaceAmbientOcclusionPlugin);
    let registry = app.world().resource::<EmbeddedAssetRegistry>();
    let depth = registry
        .remove_asset(Path::new(DEPTH))
        .expect("depth prefilter");
    let ao = registry
        .remove_asset(Path::new(AO))
        .expect("occlusion kernel");
    let (pre, kernel) = specialize(depth.value(), ao.value()).expect("compatible SSAO");
    assert!(pre.contains("depths - focus.z"));
    let (zero, higher) = pre
        .split_once("if view.clip_from_view[3][3] == 1.0 { return; }")
        .expect("uniform exit before reduction");
    assert_eq!(zero.matches("textureStore(preprocessed_depth_mip0,").count(), 4);
    assert!(!zero.contains("workgroupBarrier"));
    assert!(higher.contains("textureStore(preprocessed_depth_mip4,"));
    assert!(kernel.contains("let open_sky"));
    assert!(kernel.contains("let view_vec = normalize(-pixel_position);"));
    assert!(specialize(pre.as_bytes(), kernel.as_bytes()).is_none());
}

#[test]
fn projection_changes_must_not_leave_half_a_depth_conversion() {
    assert!(specialize(b"let depths = textureGather(input_depth, p);", b"").is_none());
    assert!(
        specialize(
            b"",
            b"var pixel_depth = calculate_neighboring_depth_differences(pixel_coordinates);"
        )
        .is_none()
    );
}
