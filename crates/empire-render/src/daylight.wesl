// Linear HDR. One scattering colour for the ground, crowns and buildings,
// including both cached paths. Use view depth, not height: the tops of
// near roofs should not become blue. Never mix this into undiscovered fog.
import bevy_pbr::render::mesh_view_bindings::{lights, view};

// Battlefield camera offset (40, 40, 40). Same distance for side reviews.
const FOCUS: f32 = 69.282;

fn airlight(rgb: vec3<f32>, world: vec3<f32>, focus: f32) -> vec3<f32> {
    let depth = dot(view.world_position - world, view.world_from_view[2].xyz);
    // A little more separation on the far side of the town. Avoid a
    // constant wash over the centre, even at close zoom.
    let air = 0.245 * smoothstep(0.5, 20.0, depth - focus);
    let sky = lights.ambient_color.rgb * vec3<f32>(0.159, 0.164, 0.177);
    let haze = lights.directional_lights[0].color.rgb * 0.007;
    return mix(rgb, (sky + haze) * view.exposure, air);
}

// The cool diffuse return and the warm reflected earth share the exposure
// of the key. Keep the lower limit proportional to the surface reflectance;
// pale quartz, bark and linen must not all go to the same gray in shade.
fn skylight(rgb: vec3<f32>, base: vec3<f32>) -> vec3<f32> {
    let fill = lights.ambient_color.rgb * 0.118 + lights.directional_lights[0].color.rgb * 0.0026;
    return max(rgb, base * fill * view.exposure);
}
