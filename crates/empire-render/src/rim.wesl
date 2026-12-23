@if(VERTEX_UVS_A && VERTEX_COLORS && VERTEX_OUTPUT_INSTANCE_INDEX)
import bevy_pbr::render::mesh_functions::get_world_from_local;
@if(VERTEX_UVS_A)
import package::finish::fleck;
import package::daylight::{FOCUS, airlight, skylight};
// Rim light (ART_DIRECTION §4 and §8: units must separate from the ground under every lighting preset).
// Standard PBR lighting, then a fresnel edge in the sun's colour that grows when the sun is behind the
// subject, the backlit case where a unit's camera-facing side sits in its own shadow.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{alpha_discard, apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::{lights, view},
};
@if(VERTEX_COLORS)
import package::vat::pose::vat;
@if(VERTEX_COLORS)
import package::vat::carvel::careen;

const RIM_STRENGTH: f32 = 0.36;
const RIM_POWER: f32 = 3.0;
// Rim light still reaches faces in shadow, but less: a thin highlight, not a glow.
const RIM_FLOOR: f32 = 0.24;

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var surface = in;
@if(VERTEX_COLORS)
    let timber = vat.hull.x > 0.0 && in.color.a < 0.5;
@if(VERTEX_COLORS)
    let plank_pixel = fwidth(in.color.xyz);
@if(VERTEX_COLORS)
    surface.color = select(vec4<f32>(min(in.color.r, 1.0), in.color.gba), vec4<f32>(1.0), timber);
    var pbr_input = pbr_input_from_standard_material(surface, is_front);
    // The vertex colour has already multiplied the atlas. Recover its value,
    // not its hue: some cloth tiles have a warm underpaint, others neutral linen.
    // Bound the range so a dark fold cannot erase the team's identifying dye.
@if(VERTEX_COLORS) {
    if timber {
        let atlas = pbr_input.material.base_color;
        let patina = careen(in.color.xyz, plank_pixel, normalize(in.world_normal).y,
            vat.hull, atlas.rgb, pbr_input.material.metallic, pbr_input.diffuse_occlusion.r);
        pbr_input.material.base_color = vec4<f32>(patina.albedo, atlas.a);
        pbr_input.material.perceptual_roughness =
            mix(pbr_input.material.perceptual_roughness, 0.70, patina.wear * 0.36) - patina.wet * 0.20;
        pbr_input.material.metallic = mix(pbr_input.material.metallic, 0.34, patina.brass);
    } else if in.color.r > 1.0 {
        // Keep the atlas weave, seam shading and normal map under the new
        // pigment. The leather belt, skin, buttons and blue panels stay intact.
        let atlas = pbr_input.material.base_color;
        let value = max(atlas.r, max(atlas.g, atlas.b));
        let cloth = (in.color.r - 1.0) * (1.0 - pbr_input.material.metallic);
        let fibre = clamp(0.57 + 3.25 * value, 0.64, 1.48);
        let fold = mix(0.77, 1.03, pbr_input.diffuse_occlusion.r);
        let tint = vat.dress.rgb * fibre * fold;
        pbr_input.material.base_color = vec4<f32>(mix(atlas.rgb, tint, cloth * 0.94), atlas.a);
    } else if any(in.color.rgb < vec3<f32>(0.999)) {
        let atlas = pbr_input.material.base_color;
        let pigment = dot(atlas.rgb, vec3<f32>(1.0)) / max(dot(in.color.rgb, vec3<f32>(1.0)), 0.001);
        let weave = clamp(0.34 + 1.22 * sqrt(max(pigment, 0.0)), 0.51, 1.19);
        let fold = mix(0.57, 1.04, pbr_input.diffuse_occlusion.r);
        pbr_input.material.base_color = vec4<f32>(in.color.rgb * weave * fold, atlas.a);
        pbr_input.material.metallic = 0.0;
        pbr_input.material.perceptual_roughness = clamp(pbr_input.material.perceptual_roughness, 0.68, 0.94);
        pbr_input.material.reflectance = vec3<f32>(0.28);
    }
}
    pbr_input.material.base_color = alpha_discard(
        pbr_input.material.flags,
        pbr_input.material.alpha_cutoff,
        pbr_input.material.base_color,
    );
    // Never give cloth, boots and bare skin the hard specular shoulder
    // of a metal fitting. Keep texture detail in bind UVs, not screen space.
@if(VERTEX_UVS_A && VERTEX_COLORS) {
    let uv = in.uv * vec2<f32>(440.0, 1120.0);
    let pixel = fwidth(uv);
    let detail = 1.0 - smoothstep(0.48, 1.68, length(pixel));
    let nap_uv = vec2<f32>(0.072, 0.033);
    let nap_fade = 1.0 - smoothstep(0.44, 1.35, length(pixel * nap_uv));
    if !timber {
        let base = pbr_input.material.base_color;
        let fibre = (fleck(uv) - 0.5) * detail;
        let dye = 1.0 - smoothstep(0.05, 0.63, pbr_input.material.metallic);
        let rough = pbr_input.material.perceptual_roughness;
        let soft = smoothstep(0.37, 0.83, rough);
        let ao = saturate(pbr_input.diffuse_occlusion.r);
        let form = mix(0.66, 1.0, ao);
        let fall = mix(0.96, 1.0, saturate(pbr_input.N.y));
        let surface_light = form * fall * (1.0 + fibre * 0.35);
        pbr_input.material.base_color = vec4<f32>(base.rgb * mix(1.0, surface_light, dye), base.a);
        pbr_input.material.reflectance *= 1.0 - dye * (0.24 + 0.27 * soft);
        pbr_input.material.perceptual_roughness = mix(rough, max(rough, 0.77 + 0.12 * soft + 0.09 * fibre), dye);
        if vat.waist > 0.0 {
            // Only broad undulations survive at troop scale. They must follow
            // the original cloth islands through a turn, not a world projection.
            let nap = (fleck(uv * nap_uv) - 0.5) * nap_fade;
            let team = any(in.color.rgb < vec3<f32>(0.999));
            let wool = select(saturate(in.color.r - 1.0), 1.0, team);
            var coat = 0.0;
            var dust = 0.0;
            @if(VERTEX_OUTPUT_INSTANCE_INDEX) {
                // The instance pivot is the sole, not sea level. Only broad
                // height masks vary as hooves lift and the rider posts.
                let root = get_world_from_local(in.instance_index);
                let y = (in.world_position.y - root[3].y) / max(length(root[1].xyz), 0.01);
                coat = select(0.0, (1.0 - wool) * (1.0 - smoothstep(vat.waist - 0.08, vat.waist + 0.06, y)),
                    vat.waist > 0.5);
                dust = (1.0 - smoothstep(0.015, 0.18, y)) * dye;
            }
            let n = normalize(pbr_input.world_normal);
            let open = smoothstep(-0.38, 0.79, n.y);
            let absorb = mix(0.74, 1.0, open) * mix(0.85, 1.0, ao);
            let cloth = 1.0 + nap * (0.35 + 0.36 * wool) + fibre * 0.19;
            let hide = mix(vec3<f32>(1.0), vec3<f32>(0.74, 0.68, 0.63), coat);
            let albedo = pbr_input.material.base_color.rgb;
            let worn = albedo * hide * absorb * cloth;
            let earth = vec3<f32>(0.128, 0.081, 0.047) * (0.65 + nap * 0.36);
            let organic = mix(worn, earth, dust * 0.23);
            // Iron picks up a cooler sky and a dull, dark ground. Keep the
            // existing brass colour and let the PBR light provide the hot spot.
            let sky = smoothstep(-0.14, 0.55, reflect(-pbr_input.V, pbr_input.N).y);
            let steel = albedo * mix(vec3<f32>(0.62, 0.56, 0.51), vec3<f32>(0.90, 1.02, 1.14), sky);
            pbr_input.material.base_color = vec4<f32>(mix(steel, organic, dye), base.a);
            let burnish = clamp(rough * 0.88 + 0.17 * (1.0 - ao) + 0.13 * nap, 0.37, 0.80);
            let matte = clamp(pbr_input.material.perceptual_roughness + 0.058 * wool + nap * 0.12, 0.74, 1.0);
            pbr_input.material.perceptual_roughness = mix(burnish, matte, dye);
            pbr_input.material.reflectance *= 1.0 - 0.27 * dye * max(wool, coat);
            @if(VERTEX_TANGENTS) {
                let tangent = in.world_tangent.xyz;
                let seam = (pbr_input.N - n) * (0.28 + 0.45 * wool);
                let ridge = tangent * nap * (0.25 + 0.26 * wool + 0.17 * coat);
                pbr_input.N = normalize(pbr_input.N + dye * (seam + ridge));
            }
        }
    }
}
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
@if(VERTEX_COLORS) {
    if !timber && vat.waist > 0.0 {
        let bounce = skylight(out.color.rgb, pbr_input.material.base_color.rgb,
            pbr_input.N, pbr_input.diffuse_occlusion.r);
        out.color = vec4<f32>(mix(out.color.rgb, bounce, 1.0 - pbr_input.material.metallic), out.color.a);
    }
    // A soft floor for the diffuse cloth return. Preserve lit folds and leave
    // faces, leather, mounts and the rest of the atlas entirely untouched.
    if !timber && any(in.color.rgb < vec3<f32>(0.999)) {
        let floor_rgb = pbr_input.material.base_color.rgb * 0.35;
        out.color = vec4<f32>(out.color.rgb + max(floor_rgb - out.color.rgb, vec3<f32>(0.0)) * 0.65, out.color.a);
    }
}

    let n = normalize(pbr_input.N);
    let v = normalize(pbr_input.V);
    let sun = lights.directional_lights[0];
    let fresnel = pow(1.0 - saturate(dot(n, v)), RIM_POWER);
    // 1 when the sun is straight behind the subject (towards the camera), RIM_FLOOR when it is in front.
    let backlight = mix(RIM_FLOOR, 1.0, saturate(dot(-v, sun.direction_to_light) * 0.5 + 0.5));
    // Only edges that face the sun's side of the sky catch it.
    let facing = saturate(dot(n, sun.direction_to_light) + 0.6);
    let rim = sun.color.rgb * view.exposure * fresnel * backlight * facing * RIM_STRENGTH;
    // A narrow sunward glint on steel. Rough cloth scatters a broader,
    // dyed rim instead of taking the same white flash as a helmet.
    let metal = pbr_input.material.metallic * (1.0 - pbr_input.material.perceptual_roughness);
    let edge = mix(pbr_input.material.base_color.rgb * 0.98, vec3<f32>(1.0, 0.91, 0.78), metal);
    let lit = out.color.rgb + rim * edge * (1.0 + 0.55 * metal);
    // Figures share the air over distant terrain; a lighter veil preserves
    // formation colours behind the first rank without a screen-space outline.
    out.color = vec4<f32>(mix(lit, airlight(lit, in.world_position.xyz, FOCUS), 0.54), out.color.a);

    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
