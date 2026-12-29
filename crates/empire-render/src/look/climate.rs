//! Light the terrain already chosen for each map. Move the sun and tint
//! skylight, rather than painting a wash over pennants, units and HUD.
use super::{CurrentPreset, GroundMist, TiltShift, look};
use bevy::{
    light::{FogVolume, GlobalAmbientLight},
    post_process::{bloom::Bloom, effect_stack::Vignette},
    prelude::*,
};
use empire_client_core::{BattlefieldMap, GraphicsQuality};

struct Daylight {
    sun: Vec3,
    direct: Color,
    sky: Color,
    haze: Color,
}

fn hour(template: &str) -> Daylight {
    match template {
        // A pine valley at first light; cold reflected light in the
        // shadows, a low honey-coloured edge on the south-facing roofs.
        "blackwood_pass" => Daylight {
            sun: Vec3::new(-44., 33., 32.),
            direct: Color::srgb(1., 0.698, 0.412),
            sky: Color::srgb(0.721, 0.799, 0.96),
            haze: Color::srgb(1., 0.884, 0.758),
        },
        // The damp silver of two floodplains after a shower.
        "twin_river_crossings" => Daylight {
            sun: Vec3::new(22., 42., -45.),
            direct: Color::srgb(1., 0.854, 0.723),
            sky: Color::srgb(0.625, 0.776, 0.963),
            haze: Color::srgb(0.829, 0.956, 0.96),
        },
        // Dry rock and clay, light bounced off the ochre escarpments.
        "golden_basin_highlands" => Daylight {
            sun: Vec3::new(51., 34., 3.),
            direct: Color::srgb(1., 0.794, 0.563),
            sky: Color::srgb(0.684, 0.738, 0.928),
            haze: Color::srgb(1., 0.813, 0.59),
        },
        // Long grasses, high clear sun, short shadows.
        "grass_sea" => Daylight {
            sun: Vec3::new(48., 46., -20.),
            direct: Color::srgb(1., 0.858, 0.647),
            sky: Color::srgb(0.651, 0.754, 0.989),
            haze: Color::srgb(1., 0.917, 0.777),
        },
        // Longwater and custom maps retain the reference afternoon.
        _ => Daylight {
            sun: Vec3::new(40., 35., -37.),
            direct: Color::srgb(1., 0.815, 0.638),
            sky: Color::srgb(0.647, 0.774, 0.978),
            haze: Color::srgb(1., 0.86, 0.68),
        },
    }
}

fn sunlight(day: &Daylight) -> f32 {
    // Keep horizontal irradiance stable despite differences of sun angle.
    let reference = look(super::Preset::GoldenHour);
    let irradiance = reference.sun_lux * reference.sun_dir_from.normalize().y;
    irradiance / day.sun.normalize().y.max(0.45)
}

pub(super) fn relight(
    field: Res<BattlefieldMap>,
    mut suns: Query<(&mut DirectionalLight, &mut Transform)>,
    mut sky: ResMut<GlobalAmbientLight>,
    mut fog: Query<&mut FogVolume, With<GroundMist>>,
) {
    // Reviews and studios can lock a single look across maps.
    if std::env::var_os("EMPIRE_LOOK").is_some() {
        return;
    }
    let day = hour(&field.document.template_id);
    for (mut light, mut transform) in &mut suns {
        light.color = day.direct;
        light.illuminance = sunlight(&day);
        *transform = Transform::from_translation(day.sun).looking_at(Vec3::ZERO, Vec3::Y);
    }
    sky.color = day.sky;
    for mut volume in &mut fog {
        volume.fog_color = day.haze;
    }
    // Exposure, fog density and the visibility texture never depend on the map palette.
}

pub(super) fn comfort_changed(
    reduced: Res<crate::ReducedEffects>,
    quality: Res<GraphicsQuality>,
) -> bool {
    reduced.is_changed() || quality.is_changed()
}

pub(super) fn comfort(
    mut commands: Commands,
    reduced: Res<crate::ReducedEffects>,
    quality: Res<GraphicsQuality>,
    preset: Res<CurrentPreset>,
    mut cameras: Query<(Entity, &mut Vignette), With<Camera3d>>,
) {
    let base = look(preset.0);
    for (camera, mut vignette) in &mut cameras {
        vignette.intensity = if reduced.0 {
            base.vignette * 0.45
        } else {
            base.vignette
        };
        // Remove the passes, not just their visible intensity. Keep SMAA,
        // ground contact shadows and the depth used to reveal hidden units.
        if reduced.0 || *quality == GraphicsQuality::Low {
            commands.entity(camera).remove::<(Bloom, TiltShift)>();
        } else {
            commands.entity(camera).insert(Bloom {
                intensity: base.bloom,
                ..Bloom::NATURAL
            });
            if let Some(shift) = TiltShift::from_env() {
                commands.entity(camera).insert(shift);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn changing_quality_never_turns_bloom_back_on_over_a_comfort_setting() {
        let mut app = App::new();
        app.insert_resource(GraphicsQuality::Low)
            .insert_resource(crate::ReducedEffects(false))
            .insert_resource(CurrentPreset(super::super::Preset::GoldenHour))
            .add_systems(Update, comfort.run_if(comfort_changed));
        let camera = app
            .world_mut()
            .spawn((
                Camera3d::default(),
                Vignette::default(),
                TiltShift::default(),
                Bloom::default(),
            ))
            .id();
        app.update();
        assert!(!app.world().entity(camera).contains::<Bloom>());
        assert!(!app.world().entity(camera).contains::<TiltShift>());
        app.insert_resource(crate::ReducedEffects(true));
        app.insert_resource(GraphicsQuality::High);
        app.update();
        assert!(!app.world().entity(camera).contains::<Bloom>());
        app.insert_resource(crate::ReducedEffects(false));
        app.update();
        assert!(app.world().entity(camera).contains::<Bloom>());
    }
    #[test]
    fn five_distinct_sun_angles_keep_comparable_ground_light() {
        let base = look(crate::look::Preset::GoldenHour);
        let reference = base.sun_lux * base.sun_dir_from.normalize().y;
        let maps = [
            "blackwood_pass",
            "twin_river_crossings",
            "golden_basin_highlands",
            "grass_sea",
            "longwater_demesne",
        ];
        for (i, id) in maps.iter().enumerate() {
            let day = hour(id);
            let irradiance = sunlight(&day) * day.sun.normalize().y;
            assert!((irradiance / reference - 1.).abs() < 0.08);
            for other in &maps[..i] {
                let other = hour(other);
                assert_ne!(other.sky, day.sky);
                assert!(other.sun.angle_between(day.sun) > 0.08);
            }
        }
        assert_eq!(hour("unknown").direct, base.sun_colour);
    }
}
