// Rim light (ART_DIRECTION §4 and §8: units must separate from the ground under every lighting preset).
// Standard PBR lighting, then a fresnel edge in the sun's colour that grows when the sun is behind the
// subject, the backlit case where a unit's camera-facing side sits in its own shadow.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{alpha_discard, apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::{lights, view},
};

const RIM_STRENGTH: f32 = 0.55;
const RIM_POWER: f32 = 3.0;
// Rim light still reaches faces in shadow, but less: a thin highlight, not a glow.
const RIM_FLOOR: f32 = 0.35;

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var pbr_input = pbr_input_from_standard_material(in, is_front);
    // Single-mesh VAT units: a non-white vertex colour is a team triangle, painted flat in the team colour
    // (what the separate MAT_TEAM_COLOR part used to be), keeping the atlas alpha.
@if(VERTEX_COLORS) {
    if any(in.color.rgb < vec3<f32>(0.999)) {
        pbr_input.material.base_color = vec4<f32>(in.color.rgb, pbr_input.material.base_color.a);
    }
}
    pbr_input.material.base_color = alpha_discard(
        pbr_input.material.flags,
        pbr_input.material.alpha_cutoff,
        pbr_input.material.base_color,
    );
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);

    let n = normalize(pbr_input.N);
    let v = normalize(pbr_input.V);
    let sun = lights.directional_lights[0];
    let fresnel = pow(1.0 - saturate(dot(n, v)), RIM_POWER);
    // 1 when the sun is straight behind the subject (towards the camera), RIM_FLOOR when it is in front.
    let backlight = mix(RIM_FLOOR, 1.0, saturate(dot(-v, sun.direction_to_light) * 0.5 + 0.5));
    // Only edges that face the sun's side of the sky catch it.
    let facing = saturate(dot(n, sun.direction_to_light) + 0.6);
    let rim = sun.color.rgb * view.exposure * fresnel * backlight * facing * RIM_STRENGTH;
    out.color = vec4<f32>(out.color.rgb + rim * pbr_input.material.base_color.rgb * 1.4, out.color.a);

    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
