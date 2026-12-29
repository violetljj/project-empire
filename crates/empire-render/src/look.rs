//! Look development (docs/ART_DIRECTION.md): camera, sun, sky, fog and post for each lighting preset.
//!
//! The north star is the golden-hour bridge frame (TASK-236 ②); the night benchmark is the winter camp (③).
//! `EMPIRE_LOOK` picks the preset (`golden` default, `harvest`, `winter`); `EMPIRE_LAB_ZOOM` sets the ortho height
//! (34 ≈ default play zoom, 16 ≈ the close framing of the reference frames).
use bevy::anti_alias::smaa::Smaa;
use bevy::camera::{Exposure, Hdr, ScalingMode};
use bevy::core_pipeline::tonemapping::Tonemapping;
use bevy::light::{CascadeShadowConfigBuilder, FogVolume, GlobalAmbientLight, VolumetricFog, VolumetricLight};
use bevy::pbr::ScreenSpaceAmbientOcclusion;
use bevy::post_process::bloom::Bloom;
use bevy::post_process::effect_stack::Vignette;
use bevy::prelude::*;
use super::tilt_shift::TiltShift;
use bevy::render::view::{ColorGrading, ColorGradingGlobal, ColorGradingSection, Msaa};

/// Camera sits on the 45° diagonal, as in the browser client.
/// Beyond the map edge: the dark walnut of the table the miniature stands on.
const TABLE: Color = Color::srgb(0.085, 0.072, 0.060);

pub(crate) const CAMERA_OFFSET: Vec3 = Vec3::new(40.0, 40.0, 40.0);

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Preset {
    GoldenHour,
    Harvest,
    WinterNight,
}

impl Preset {
    pub fn from_env() -> Self {
        match std::env::var("EMPIRE_LOOK").as_deref() {
            Ok("winter") => Self::WinterNight,
            Ok("harvest") => Self::Harvest,
            _ => Self::GoldenHour,
        }
    }
}

/// Everything a preset decides, in one place so presets can later blend over a day/season cycle.
struct Look {
    sun_dir_from: Vec3,
    sun_colour: Color,
    sun_lux: f32,
    ambient: Color,
    ambient_brightness: f32,
    ground: Color,
    ground_roughness: f32,
    ev100: f32,
    mist_density: f32,
    mist_colour: Color,
    bloom: f32,
    vignette: f32,
    grading: ColorGrading,
    /// Warm practical lights (windows, fires) for night presets.
    practicals: bool,
}

fn look(preset: Preset) -> Look {
    let mut palette = match preset {
        // Rake the near shopfronts (+Z) at a grazing angle. East-facing gables
        // still get the stronger light, while deep porches pick up the sky.
        Preset::GoldenHour => Look {
            sun_dir_from: Vec3::new(51.0, 35.0, -13.0),
            sun_colour: Color::srgb(1.0, 0.815, 0.638),
            sun_lux: 32_600.0,
            ambient: Color::srgb(0.647, 0.774, 0.978),
            ambient_brightness: 3390.0,
            ground: Color::srgb(0.30, 0.36, 0.18),
            ground_roughness: 0.95,
            ev100: 10.28,
            mist_density: 0.0044,
            mist_colour: Color::srgb(1.0, 0.86, 0.68),
            bloom: 0.082,
            vignette: 0.166,
            grading: ColorGrading {
                global: ColorGradingGlobal { post_saturation: 1.027, ..default() },
                shadows: ColorGradingSection { saturation: 0.825, ..default() },
                midtones: ColorGradingSection { contrast: 1.136, ..default() },
                highlights: ColorGradingSection { gain: 1.018, saturation: 0.944, ..default() },
            },
            practicals: false,
        },
        // Low raking light across the ford. Keep the lit plaster warm but the
        // shadow side of timber, foliage and blue livery in cooler open sky.
        Preset::Harvest => Look {
            sun_dir_from: Vec3::new(51.0, 30.0, -36.0),
            sun_colour: Color::srgb(1.0, 0.785, 0.55),
            sun_lux: 29_600.0,
            ambient: Color::srgb(0.62, 0.735, 0.95),
            ambient_brightness: 2490.0,
            mist_density: 0.0043,
            mist_colour: Color::srgb(1.0, 0.87, 0.70),
            bloom: 0.058,
            vignette: 0.22,
            grading: ColorGrading {
                global: ColorGradingGlobal { post_saturation: 1.055, ..default() },
                shadows: ColorGradingSection { saturation: 0.82, ..default() },
                midtones: ColorGradingSection { contrast: 1.092, ..default() },
                highlights: ColorGradingSection { gain: 1.05, ..default() },
            },
            ..look(Preset::GoldenHour)
        },
        // Cold moonlight over snow, warm windows and a fire; darker exposure, stronger bloom on the lights.
        Preset::WinterNight => Look {
            sun_dir_from: Vec3::new(-30.0, 45.0, 35.0),
            sun_colour: Color::srgb(0.62, 0.74, 1.0),
            sun_lux: 900.0,
            ambient: Color::srgb(0.45, 0.55, 0.85),
            ambient_brightness: 180.0,
            ground: Color::srgb(0.82, 0.86, 0.93),
            ground_roughness: 0.82,
            ev100: 6.9,
            mist_density: 0.008,
            mist_colour: Color::srgb(0.70, 0.78, 1.0),
            bloom: 0.22,
            vignette: 0.32,
            grading: ColorGrading {
                global: ColorGradingGlobal { post_saturation: 0.96, ..default() },
                shadows: ColorGradingSection { saturation: 1.05, ..default() },
                midtones: ColorGradingSection { contrast: 1.08, ..default() },
                highlights: ColorGradingSection { saturation: 1.1, ..default() },
            },
            practicals: true,
        },
    };
    // Keep the same afternoon light for the model town and its playable lots.
    let ward = std::env::var("EMPIRE_WARDS").as_deref() == Ok("1");
    if preset == Preset::Harvest && (ward || std::env::var_os("EMPIRE_FORD_MARKET").is_some()) {
        palette.sun_dir_from = Vec3::new(56., 39., -25.);
        palette.sun_colour = Color::srgb(1., 0.806, 0.578);
        palette.sun_lux = 31_450.;
        palette.ambient = Color::srgb(0.71, 0.773, 0.924);
        palette.ambient_brightness = 2370.;
        palette.grading.global.post_saturation = 1.134;
        palette.grading.midtones.contrast = 1.145;
        palette.vignette = 0.165;
        if ward {
            palette.sun_dir_from = Vec3::new(50., 43., 8.);
            palette.ev100 -= 0.07;
        }
    }
    palette
}

mod casters;
mod climate;
mod contact;
mod mist;
mod receivers;
mod weather;

pub struct LookPlugin;

impl Plugin for LookPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            mist::install(app);
            contact::install(app);
            receivers::install(app);
            app.add_systems(Update, climate::comfort.run_if(climate::comfort_changed));
            // The studio light is a reference, not a second weather clock.
            if std::env::var_os("EMPIRE_LOOK").is_none() {
                weather::install(app);
            }
            if std::env::var("EMPIRE_FULL_SHADOW_BOX").as_deref() != Ok("1") {
                casters::install(app);
            }
        }
        let preset = Preset::from_env();
        let l = look(preset);
        app.insert_resource(GlobalAmbientLight { color: l.ambient, brightness: l.ambient_brightness, ..default() })
            .insert_resource(ClearColor(TABLE))
            .insert_resource(CurrentPreset(preset))
            .add_systems(Startup, stage)
            .add_systems(Update, fit_mist.run_if(resource_exists_and_changed::<empire_client_core::BattlefieldMap>));
    }
}

/// The low mist volume (`stage`), laid over the whole battlefield.
#[derive(Component)]
struct GroundMist;

/// Maps run from tile 0 to their width and height: the mist box covers the map in play, with a margin,
/// instead of a fixed square at the origin whose edge crossed the larger maps (audit 5 P1-10).
fn fit_mist(field: Res<empire_client_core::BattlefieldMap>, mut mist: Query<&mut Transform, With<GroundMist>>) {
    let (width, height) = (field.document.width as f32, field.document.height as f32);
    for mut transform in &mut mist {
        transform.translation = Vec3::new(width / 2.0, 3.0, height / 2.0);
        transform.scale = Vec3::new(width + 24.0, 6.0, height + 24.0);
    }
}

#[derive(Resource)]
pub struct CurrentPreset(pub Preset);

/// `EMPIRE_LAB_FOCUS=x,z` points the camera at a world spot, for close review shots of one building.
fn focus() -> Option<Vec3> {
    let parsed = std::env::var("EMPIRE_LAB_FOCUS").ok().and_then(|v| {
        let (x, z) = v.split_once(',')?;
        Some(Vec3::new(x.trim().parse().ok()?, 0.0, z.trim().parse().ok()?))
    });
    parsed.filter(|p| p.is_finite())
}

fn zoom() -> f32 {
    std::env::var("EMPIRE_LAB_ZOOM").ok().and_then(|v| v.parse::<f32>().ok())
        .filter(|height| height.is_finite() && *height > 0.).unwrap_or(34.0)
}

// Side review of a contact or planted foot. Only opt in for a bounded,
// explicitly framed laboratory close-up. Keep the production diagonal,
// lens and shadow focus distance, and never alter the player camera later.
fn stage_pose(height: f32) -> Transform {
    let target = focus();
    let at = target.unwrap_or(Vec3::ZERO);
    let side = std::env::var("EMPIRE_LAB_SIDE").as_deref() == Ok("1")
        && target.is_some()
        && (2.0..=12.0).contains(&height);
    let offset = if side {
        Vec3::new(1., 0.14, 1.).normalize() * CAMERA_OFFSET.length()
    } else {
        CAMERA_OFFSET
    };
    Transform::from_translation(at + offset).looking_at(at, Vec3::Y)
}

fn stage(
    mut commands: Commands,
    preset: Res<CurrentPreset>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let l = look(preset.0);
    let height = zoom();
    let camera = commands.spawn((
        (
            Camera3d::default(),
            Hdr,
            Msaa::Off,
            // Keep the orthographic projection steady between frames.
            Smaa::default(),
            // Bevy's contact-shadow ray march assumes perspective depth.
            // This orthographic view uses the cascaded shadow maps and SSAO. SSAO costs about 1 ms, and its
            // depth prepass pays for itself: without it the forest's main pass shades every hidden leaf.
            ScreenSpaceAmbientOcclusion::default(),
            Projection::from(OrthographicProjection {
                scaling_mode: ScalingMode::FixedVertical { viewport_height: height },
                ..OrthographicProjection::default_3d()
            }),
            stage_pose(height),
        ),
        Exposure { ev100: l.ev100 },
        Tonemapping::AgX,
        l.grading.clone(),
        Bloom { intensity: l.bloom, ..Bloom::NATURAL },
        Vignette { intensity: l.vignette, ..default() },
        // No distance fog: under an orthographic RTS camera every point is about the same distance away,
        // so distance fog becomes a flat veil over the whole frame. Depth comes from the low mist volume,
        // light and the depth of field instead.
        // Thin low-lying mist, not a full atmospheric volume.
        volumetric_fog(24),
    )).id();
    // The RTS camera sees most of each visible block. Direct instanced draws
    // keep CPU frustum culling and avoid generating indirect commands for
    // both the view and its shadow cascades. Leave the model labs alone.
    if super::scene() == super::Scene::Battlefield {
        commands.entity(camera).insert(bevy::render::view::NoIndirectDrawing);
    }
    // Depth of field does nothing under an orthographic camera; the miniature look is screen-space.
    if let Some(tilt) = TiltShift::from_env() {
        commands.entity(camera).insert(tilt);
    }
    commands.spawn((
        DirectionalLight {
            color: l.sun_colour,
            illuminance: l.sun_lux,
            shadow_maps_enabled: true,
            contact_shadows_enabled: false,
            // A boot or sill should meet its own shadow. Retain normal bias
            // for sloping roofs and for the cutout sprays at grazing angles.
            shadow_normal_bias: 1.16,
            shadow_depth_bias: 0.005,
            ..default()
        },
        VolumetricLight,
        Transform::from_translation(l.sun_dir_from).looking_at(Vec3::ZERO, Vec3::Y),
        shadow_cascades(2),
    ));
    // Low lit dust / ground mist where the light shafts read.
    commands.spawn((
        FogVolume {
            fog_color: l.mist_colour,
            density_factor: l.mist_density,
            // The orthographic lens sees the sun nearly side-on. Scatter
            // a little more across the low shafts without thickening
            // the volume or increasing the number of shadow taps.
            scattering_asymmetry: if preset.0 == Preset::GoldenHour { 0.555 } else { 0.75 },
            ..default()
        },
        Transform::from_xyz(0.0, 3.0, 0.0).with_scale(Vec3::new(150.0, 6.0, 150.0)),
        GroundMist,
    ));
    // The winter studio has a flat floor and fixed practicals. Matches use their own map and doors.
    if preset.0 == Preset::WinterNight && super::scene() != super::Scene::Battlefield {
        commands.spawn((
            Mesh3d(meshes.add(Plane3d::default().mesh().size(240.0, 240.0))),
            MeshMaterial3d(materials.add(StandardMaterial {
                base_color: l.ground,
                perceptual_roughness: l.ground_roughness,
                ..default()
            })),
        ));
    }
    if l.practicals && super::scene() != super::Scene::Battlefield {
        // Windows and doors of the two towns, and a fire between them.
        let warm = Color::srgb(1.0, 0.62, 0.30);
        for (pos, lumens) in [
            (Vec3::new(-9.0, 1.2, 9.0), 60_000.0),
            (Vec3::new(9.0, 1.2, -9.0), 60_000.0),
            (Vec3::new(-6.5, 1.0, 15.0), 25_000.0),
            (Vec3::new(6.5, 1.0, -15.0), 25_000.0),
            (Vec3::new(0.0, 0.6, 0.0), 90_000.0),
        ] {
            commands.spawn((
                PointLight { color: warm, intensity: lumens, range: 14.0, shadow_maps_enabled: false, ..default() },
                Transform::from_translation(pos),
            ));
        }
    }
}

/// The sun's shadow cascades. Two cover the whole orthographic view: a third and fourth only drew the
/// forest into the shadow maps again (2.1 ms at 1080p) with no visible gain.
/// The low graphics setting keeps one (`quality.rs`).
pub(crate) fn shadow_cascades(count: usize) -> bevy::light::CascadeShadowConfig {
    CascadeShadowConfigBuilder { num_cascades: count, maximum_distance: 160.0, first_cascade_far_bound: 40.0, ..default() }.build()
}

/// The low mist's ray march; the medium graphics setting halves it (`quality.rs`).
pub(crate) fn volumetric_fog(steps: u32) -> VolumetricFog {
    VolumetricFog { ambient_intensity: 0.0, step_count: steps, ..default() }
}
