@if(VERTEX_UVS_A && VERTEX_COLORS && VERTEX_OUTPUT_INSTANCE_INDEX)
import bevy_pbr::render::mesh_functions::{get_world_from_local, get_tag};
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
@if(VERTEX_UVS_A && VERTEX_COLORS)
import package::vat::sailcloth::{sailcloth, bale};

const RIM_STRENGTH: f32 = 0.36;
const RIM_POWER: f32 = 3.0;
// Rim light still reaches faces in shadow, but less: a thin highlight, not a glow.
const RIM_FLOOR: f32 = 0.24;

// At formation distance the same shader is still in use. Do not hash
// four texels for a contribution which has already faded out.
@if(VERTEX_UVS_A && VERTEX_COLORS)
fn nap_at(at: vec2<f32>, coverage: f32) -> f32 {
    if coverage <= 0.0 { return 0.0; }
    return (fleck(at) - 0.5) * coverage;
}

// A dropped skirt opens out from the belt; the short upper layer
// pulls in at the collar. Around a horse the tension runs from the
// cantle or the chest instead. Use the rest cut, not the animated
// height (nor an atlas UV which jumps at a facing or an embroidery).
// xy: direction across the fold in bind XZ. z: slope. w: dyed return.
@if(VERTEX_UVS_A && VERTEX_COLORS && VERTEX_OUTPUT_INSTANCE_INDEX)
fn gathers(p: vec3<f32>, mounted: bool) -> vec4<f32> {
    var t: vec2<f32>;
    var phase: f32;
    var hang: f32;
    var pinch: f32;
    if mounted && p.y < 0.795 {
        let x = abs(p.x);
        let dz = p.z - select(-0.313, 0.236, p.z > 0.0);
        let a = atan2(dz, max(x, 0.001));
        let drop = smoothstep(0.315, 0.74, p.y);
        // Bend the folds around both quarters. A broader, tauter
        // crown covers the rump; leave the tail slit and girth sewn.
        t = vec2<f32>(-sign(p.x) * dz, x);
        hang = smoothstep(0.015, 0.113, x) * smoothstep(0.014, 0.15, abs(p.z))
             * (1.0 - smoothstep(0.673, 0.795, p.y)) * (1.0 - 0.47 * drop);
        phase = 11.0 * a + 1.14 * sin(3.0 * a + drop) + drop * (1.19 + 0.65 * sin(2.0 * a));
        pinch = 1.0 - smoothstep(0.008, 0.058, abs(p.y - 0.578 + 0.085 * dz));
    } else {
        let y = p.y - select(0.0, 0.362, mounted);
        let z = (p.z - select(0.012, -0.010, mounted)) * 1.22;
        let a = atan2(p.x, select(z, 0.001, abs(p.x) + abs(z) < 0.001));
        let cape = smoothstep(0.512, 0.564, y);
        // The collar gathers on a different bias from the two
        // panels over the thighs. Use whole turns across the seam.
        t = vec2<f32>(z, -p.x);
        hang = smoothstep(0.24, 0.326, y) * (1.0 - smoothstep(0.699, 0.757, y))
             * (1.0 - smoothstep(0.116, 0.151, abs(p.z)))
             * (1.0 - smoothstep(0.138, 0.181, abs(p.x)));
        phase = 7.0 * a + 0.94 * sin(3.0 * a + 1.46 * cape) + 1.75 * cape
              + (y - 0.525) * (3.2 + 4.3 * sin(2.0 * a));
        pinch = 1.0 - smoothstep(0.008, 0.052, abs(y - 0.518 - 0.017 * sin(a)));
    }
    // Narrow valleys absorb light. Round shoulders carry it across
    // the grain; avoid black lines or a white satin highlight.
    let radius = length(t);
    hang *= smoothstep(0.031, 0.081, radius);
    let crest = cos(phase);
    let hollow = max(-crest, 0.0);
    let slope = sin(phase) * (0.30 - 0.12 * crest) * hang;
    let shade = (0.105 * crest - 0.175 * hollow * hollow - 0.13 * pinch) * hang;
    return vec4<f32>(t / max(0.001, radius), slope, shade);
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var surface = in;
@if(VERTEX_TANGENTS && VERTEX_COLORS) {
    if vat.waist > 0.0 {
        surface.world_tangent.w = sign(in.world_tangent.w);
    }
}
@if(VERTEX_COLORS)
    var paint = in.color;
@if(VERTEX_COLORS)
    var fitting = false;
@if(VERTEX_COLORS)
    let sewn = vat.wind != 0.0 && in.color.a < -0.5;
@if(VERTEX_UVS_A && VERTEX_COLORS && VERTEX_OUTPUT_INSTANCE_INDEX) {
    if sewn {
        let dye = vat.teams[(get_tag(in.instance_index) >> 3u) & 7u].rgb;
        let dyed = select(-1.0, -3.0, in.color.a < -2.5) - in.color.a;
        paint = vec4<f32>(mix(vec3<f32>(1.0), dye, saturate(dyed)), 1.0);
    } else if vat.waist > 0.0 || vat.guard_atlas != 0u {
        fitting = in.color.r > 2.5;
        if in.color.r < 0.0 {
            let dye = vat.teams[(get_tag(in.instance_index) >> 3u) & 7u].rgb;
            paint = vec4<f32>(mix(vec3<f32>(1.0), dye, saturate(-in.color.r)), 1.0);
        } else {
            paint = vec4<f32>(select(1.0 + in.color.r, 1.0, fitting), 1.0, 1.0, 1.0);
        }
    }
}
@if(VERTEX_COLORS)
    let timber = vat.hull.x > 0.0 && paint.a < 0.5;
@if(VERTEX_COLORS)
    let plank_pixel = fwidth(in.color.xyz);
@if(VERTEX_COLORS)
    surface.color = select(vec4<f32>(min(paint.r, 1.0), paint.gba), vec4<f32>(1.0), timber);
    var pbr_input = pbr_input_from_standard_material(surface, is_front);
@if(VERTEX_UVS_A && VERTEX_COLORS && VERTEX_OUTPUT_INSTANCE_INDEX)
    let soft_panel = vat.guard_atlas != 0u && in.color.r < -0.5 && pbr_input.material.metallic < 0.18;
    // The vertex colour has already multiplied the atlas. Recover its value,
    // not its hue: some cloth tiles have a warm underpaint, others neutral linen.
    // Bound the range so a dark fold cannot erase the team's identifying dye.
@if(VERTEX_COLORS) {
    if timber {
        let atlas = pbr_input.material.base_color;
        let patina = careen(paint.xyz, plank_pixel, normalize(in.world_normal).y,
            vat.hull, atlas.rgb, pbr_input.material.metallic, pbr_input.diffuse_occlusion.r);
        pbr_input.material.base_color = vec4<f32>(patina.albedo, atlas.a);
        pbr_input.material.perceptual_roughness =
            mix(pbr_input.material.perceptual_roughness, 0.70, patina.wear * 0.36) - patina.wet * 0.20;
        pbr_input.material.metallic = mix(pbr_input.material.metallic, 0.34, patina.brass);
    } else if paint.r > 1.0 {
        // Keep the atlas weave, seam shading and normal map under the new
        // pigment. The leather belt, skin, buttons and blue panels stay intact.
        let atlas = pbr_input.material.base_color;
        let value = max(atlas.r, max(atlas.g, atlas.b));
        let cloth = (paint.r - 1.0) * (1.0 - pbr_input.material.metallic);
        let fibre = clamp(0.57 + 3.25 * value, 0.64, 1.48);
        let fold = mix(0.77, 1.03, pbr_input.diffuse_occlusion.r);
        let tint = vat.dress.rgb * fibre * fold;
        pbr_input.material.base_color = vec4<f32>(mix(atlas.rgb, tint, cloth * 0.94), atlas.a);
    } else if any(paint.rgb < vec3<f32>(0.999)) {
        let atlas = pbr_input.material.base_color;
        let pigment = dot(atlas.rgb, vec3<f32>(1.0)) / max(dot(paint.rgb, vec3<f32>(1.0)), 0.001);
        // The guard atlas stores neutral optical density, not a finished
        // dye. The linear ramp keeps the shadow inside each gathered pleat.
        let legacy = clamp(0.34 + 1.22 * sqrt(max(pigment, 0.0)), 0.51, 1.19);
        // Physical pixels per map tile, independent of the mesh switch.
        // The heraldry becomes a handful of pixels on a wide battlefield.
        let density = 0.5 * abs(view.clip_from_view[1][1]) * view.viewport.w;
        let close = smoothstep(31.0, 116.0, density);
        let woven = mix(0.75 + 0.48 * legacy, clamp(3.15 * pigment, 0.085, 0.92), close);
        let weave = select(legacy, woven, vat.guard_atlas != 0u);
        let fold = mix(0.57, 1.04, pbr_input.diffuse_occlusion.r);
        pbr_input.material.base_color = vec4<f32>(paint.rgb * weave * fold, atlas.a);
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
    @if(VERTEX_OUTPUT_INSTANCE_INDEX)
    let span = length(fwidth(in.color.gba));
    @if(VERTEX_OUTPUT_INSTANCE_INDEX)
    var cut_coverage = 0.0;
    @if(VERTEX_OUTPUT_INSTANCE_INDEX) {
        if soft_panel && span < 0.047 {
            let p = in.color.gba;
            let mounted = vat.guard_atlas == 5u;
            let y = p.y - select(0.0, 0.362, mounted);
            let tunic = abs(p.x) < 0.181 && abs(p.z) < 0.151 && y > 0.24 && y < 0.757;
            let skirt = mounted && p.y > 0.24 && p.y < 0.795 && abs(p.z) < 0.59;
            if skirt || tunic {
                let density = 0.5 * abs(view.clip_from_view[1][1]) * view.viewport.w;
                cut_coverage = smoothstep(36.0, 77.0, density) * (1.0 - smoothstep(0.017, 0.047, span));
            }
        }
    }
    let detail = 1.0 - smoothstep(0.48, 1.68, length(pixel));
    let nap_uv = vec2<f32>(0.072, 0.033);
    let nap_fade = 1.0 - smoothstep(0.44, 1.35, length(pixel * nap_uv));
    if sewn {
        let tex = pbr_input.material.base_color;
        let light = clamp(0.56 + 0.48 * dot(pbr_input.N, lights.directional_lights[0].direction_to_light), 0.0, 1.0);
        var yarn: vec3<f32>;
        if in.color.a < -2.5 {
            yarn = bale(tex.rgb, in.color.xyz, plank_pixel);
        } else {
            yarn = sailcloth(tex.rgb, in.color.xyz, plank_pixel.xy, light);
        }
        pbr_input.material.base_color = vec4<f32>(yarn, tex.a);
        pbr_input.material.metallic = 0.0;
        pbr_input.material.perceptual_roughness = 0.91;
        pbr_input.material.reflectance = vec3<f32>(0.19);
    } else if fitting {
        // Independently modelled attachments do not own an atlas island.
        // Shade the sculpted normal instead of sampling arbitrary armour.
        pbr_input.material.base_color = vec4<f32>(in.color.gba, 1.0);
        pbr_input.N = normalize(pbr_input.world_normal);
        pbr_input.material.metallic = 0.0;
        pbr_input.material.perceptual_roughness = 0.86;
        pbr_input.material.reflectance = vec3<f32>(0.19);
        pbr_input.diffuse_occlusion = vec3<f32>(0.92);
        pbr_input.material.emissive = vec4<f32>(0.0);
    } else if !timber {
        let base = pbr_input.material.base_color;
        let fibre = nap_at(uv, detail);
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
            let nap = nap_at(uv * nap_uv, nap_fade);
            let team = any(paint.rgb < vec3<f32>(0.999));
            let wool = select(saturate(paint.r - 1.0), 1.0, team);
            var coat = 0.0;
            var dust = 0.0;
            var lot = 0.0;
            @if(VERTEX_OUTPUT_INSTANCE_INDEX) {
                // The instance pivot is the sole, not sea level. Dust
                // stops catching light as hooves lift.
                let root = get_world_from_local(in.instance_index);
                // Stature belongs to the individual and survives every
                // clip/LOD change. A ratio cancels common studio scales.
                let height = max(length(root[1].xyz), 0.01);
                let y = (in.world_position.y - root[3].y) / height;
                let build = height / max(length(root[0].xyz), 0.01) - 1.0;
                lot = sin(237.0 * build);
                // Coat follows the bind pose even while the horse rears.
                // A horse's neck rises above its saddle. The taller camel
                // has a different rig; keep its original blanket mask.
                let p = in.color.gba;
                let crest = smoothstep(0.19, 0.33, p.z) * (1.0 - smoothstep(0.08, 0.14, abs(p.x)));
                let shoulder = vat.waist + select(0.30 * crest, 0.0, vat.waist > 0.8);
                coat = select(0.0, (1.0 - wool) * (1.0 - smoothstep(shoulder - 0.08, shoulder + 0.06, p.y)),
                    vat.waist > 0.5);
                dust = (1.0 - smoothstep(0.015, 0.18, y)) * dye;
            }
            let n = normalize(pbr_input.world_normal);
            let open = smoothstep(-0.38, 0.79, n.y);
            let absorb = mix(0.74, 1.0, open) * mix(0.85, 1.0, ao);
            let cloth = 1.0 + nap * (0.24 + 0.16 * wool) + fibre * 0.19;
            let hide = mix(vec3<f32>(1.0), vec3<f32>(0.65, 0.68, 0.76), coat);
            let albedo = pbr_input.material.base_color.rgb;
            // Different dye lots and weathered cuffs without shifting
            // heraldic hue. Reserve the warmest return for worn leather.
            let lightness = dot(albedo, vec3<f32>(0.28, 0.59, 0.13));
            let fade = wool * (0.055 + 0.18 * saturate(0.49 + nap + 0.36 * lot)) * open;
            let wash = mix(albedo, vec3<f32>(lightness), fade);
            let tawny = smoothstep(0.013, 0.08, albedo.r - albedo.b) * (1.0 - wool);
            let patina = vec3<f32>(1.0, 0.96, 0.92) + lot * vec3<f32>(0.18, 0.23, 0.26);
            let oiled = mix(vec3<f32>(1.0), patina, tawny);
            // The shoulders see the bleaching sun; a recessed wool fold
            // retains its dye instead of reflecting light like satin.
            let bolt = 0.79 + lot * 0.15 + (open - 0.55) * 0.36;
            var worn = wash * hide * absorb * cloth * oiled * mix(1.0, bolt, wool);
            @if(VERTEX_OUTPUT_INSTANCE_INDEX) {
                // Cloth gathers at the belt. Horse cloth hangs across
                // the flank instead of down a human chest. Coarse folds
                // disappear before they undersample at formation scale.
                let bind = in.color.gba;
                let riding = vat.waist > 0.5;
                let across = select(bind.x + 0.29 * bind.z, bind.z + 0.3 * bind.x, riding);
                let drop = bind.y - vat.waist;
                let close = 1.0 - smoothstep(0.008, 0.038, span);
                let fine = 1.0 - smoothstep(0.003, 0.012, span);
                var tension = 0.5;
                var crease = 0.0;
                if close > 0.0 && cut_coverage < 1.0 {
                    tension = fleck(vec2<f32>(across * 23.0, drop * 8.0 + 0.39 * lot));
                    let grain = vec2<f32>(across + 0.14 * drop + 0.022 * tension, drop - 0.29 * across);
                    crease = fleck(grain * vec2<f32>(76.0, 14.0)) - 0.5;
                }
                let waist_band = 1.0 - smoothstep(0.01, 0.085, abs(drop - 0.042));
                let pleat = (0.54 * crease + 0.33 * (tension - 0.5)) * close;
                let gathered = 1.0 + pleat * (0.85 + 0.34 * waist_band) - 0.25 * waist_band;
                // Make white binding read as flax rather than bright trim.
                let flax = smoothstep(0.24, 0.58, lightness) * (1.0 - wool);
                worn *= mix(vec3<f32>(1.0), vec3<f32>(0.78, 0.70, 0.57), flax);
                worn *= mix(1.0, gathered, wool * (1.0 - cut_coverage));
                // Some lamellar plates and cuffs occupy a single atlas
                // texel. Lay a matte nap along the cut in bind space;
                // neither camera distance nor a turn may drag the grain.
                let panel = (1.0 - smoothstep(0.006, 0.12, length(pixel))) * close;
                let cut = vec2<f32>(bind.x + 0.55 * bind.z, bind.y - 0.24 * bind.z);
                let hide_grain = nap_at(54.0 * cut, panel);
                // Let the weave follow the cut of the tunic even on
                // textured panels. Keep it off the horse and bare skin.
                let weave = max(panel, wool * close);
                let twill = nap_at(cut * vec2<f32>(161.0, 244.0), weave * fine);
                worn *= 1.0 + 0.34 * hide_grain + 0.48 * twill - panel * 0.09;
                // Worn boot tops and the fold at the ankle interrupt
                // the silhouette without putting stripes on horse legs.
                if !riding && close > 0.0 {
                    let leg = 1.0 - smoothstep(0.095, 0.135, abs(bind.x));
                    let cuff = bind.y + 0.005 * sin(72.0 * bind.z) + 0.0015 * tension;
                    let trim = 1.0 - smoothstep(0.002, 0.006, abs(cuff - 0.104));
                    let under = 1.0 - smoothstep(0.003, 0.012, abs(cuff - 0.097));
                    worn *= 1.0 + close * leg * (trim * 0.28 - under * 0.27);
                }
                if riding {
                    let flank = fleck(bind.zy * 11.0 + lot) - 0.5;
                    let sock = 1.0 - smoothstep(0.05, 0.22, bind.y + 0.04 * flank);
                    // A bay darkens down the legs and along the spine. Warm
                    // light still picks out the shoulder and rib cage.
                    let back = smoothstep(0.39, 0.54, bind.y) * (1.0 - smoothstep(0.03, 0.145, abs(bind.x)));
                    let bay = mix(vec3<f32>(0.79, 0.81, 0.86), vec3<f32>(0.29, 0.26, 0.25), max(sock, back * 0.73));
                    var shade = bay * (1.0 + 0.13 * flank * close);
                    // A directional short coat rather than cloudy paint.
                    let slope = smoothstep(0.23, 0.40, bind.y);
                    let lay = vec2<f32>(bind.x + bind.z * (0.73 - 0.43 * slope), bind.y + 0.27 * bind.z);
                    let fur = nap_at(lay * vec2<f32>(170.0, 49.0), fine);
                    shade *= 1.0 + 0.42 * fur;
                    if vat.waist < 0.8 {
                        // Long locks run down the tail, not across the hocks.
                        // Preserve the short coat on either side of the mane.
                        let tail = smoothstep(0.395, 0.45, -bind.z);
                        let mane = smoothstep(0.57, 0.70, bind.y) * smoothstep(0.12, 0.24, bind.z)
                            * (1.0 - smoothstep(0.32, 0.39, bind.z)) * (1.0 - smoothstep(0.01, 0.057, abs(bind.x)));
                        let nose = smoothstep(0.44, 0.535, bind.z) * (1.0 - smoothstep(0.63, 0.745, bind.y));
                        let locks = nap_at(vec2<f32>(bind.x * 148.0 + bind.z * 19.0, bind.y * 12.0), fine);
                        let hair = vec3<f32>(0.23, 0.21, 0.22) * (1.0 + 1.18 * locks);
                        shade = mix(shade, hair, max(tail, mane)) * (1.0 - 0.54 * nose);
                    }
                    worn *= mix(vec3<f32>(1.0), shade, coat);
                }
            }
            let earth = vec3<f32>(0.128, 0.081, 0.047) * (0.65 + nap * 0.36);
            let organic = mix(worn, earth, dust * 0.23);
            // Iron picks up a cooler sky and a dull, dark ground. Keep the
            // existing brass colour and let the PBR light provide the hot spot.
            let sky = smoothstep(-0.14, 0.55, reflect(-pbr_input.V, pbr_input.N).y);
            let steel = albedo * mix(vec3<f32>(0.39, 0.35, 0.33), vec3<f32>(0.79, 0.97, 1.16), sky);
            pbr_input.material.base_color = vec4<f32>(mix(steel, organic, dye), base.a);
            // Break the uniform silver reflection on plate. Broad and
            // fine hammer marks stay in the material's tangent frame.
            let hammer = nap_at(uv * vec2<f32>(0.33, 0.16), nap_fade);
            let burnish = clamp(rough * 0.92 + 0.18 * (1.0 - ao) + 0.21 * nap + 0.13 * hammer, 0.48, 0.85);
            let matte = clamp(pbr_input.material.perceptual_roughness + 0.058 * wool + nap * 0.12, 0.74, 1.0);
            pbr_input.material.perceptual_roughness = mix(burnish, matte, dye);
            pbr_input.material.reflectance *= 1.0 - 0.27 * dye * max(wool, coat);
            @if(VERTEX_TANGENTS) {
                // A tucked fold loses the broad sky response; the crown
                // stays dry and bright. No screen-space dirt or outlines.
                let pocket = saturate(abs(in.world_tangent.w) - 1.0);
                let cover = pocket * (0.80 + 0.20 * dye);
                pbr_input.material.base_color *= vec4<f32>(vec3<f32>(1.0 - 0.66 * cover), 1.0);
                pbr_input.diffuse_occlusion *= 1.0 - 0.57 * cover;
                pbr_input.material.reflectance *= 1.0 - 0.37 * cover;
                let tangent = in.world_tangent.xyz;
                let seam = (pbr_input.N - n) * (0.31 + 0.24 * wool);
                let ridge = tangent * nap * (0.21 + 0.12 * wool - 0.08 * coat);
                let planish = tangent * (0.17 * hammer + 0.12 * nap);
                pbr_input.N = normalize(pbr_input.N + mix(planish, seam + ridge, dye));
            }
        }
        @if(VERTEX_OUTPUT_INSTANCE_INDEX) {
            // Leave the baked material alone on distant ranks and
            // steeply foreshortened panels. Resolve masks before doing
            // the polar mapping or fetching another instance frame.
            if cut_coverage > 0.0 {
                let fold = gathers(in.color.gba, vat.guard_atlas == 5u);
                let axes = get_world_from_local(in.instance_index);
                let across = axes[0].xyz * fold.x + axes[2].xyz * fold.y;
                let normal = pbr_input.N;
                let tangent = across - normal * dot(across, normal);
                let slope = fold.z * cut_coverage / max(length(across), 0.001);
                pbr_input.N = normalize(normal + tangent * slope);
                let pigment = pbr_input.material.base_color;
                let shade = fold.w * cut_coverage;
                pbr_input.material.base_color = vec4<f32>(pigment.rgb * (1.0 + shade), pigment.a);
                pbr_input.diffuse_occlusion *= 1.0 + min(shade, 0.0) * 0.37;
            }
        }
    }
}
    // Broaden highlights only where a pixel spans changing normals.
    // Preserve a polished continuous plate and suppress distant sparkles.
    let dn = fwidth(pbr_input.N);
    let variance = min(0.17, 0.13 * dot(dn, dn));
    let gloss = pbr_input.material.perceptual_roughness;
    pbr_input.material.perceptual_roughness = min(1.0, sqrt(gloss * gloss + variance));
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
@if(VERTEX_COLORS) {
    if !timber && vat.waist > 0.0 {
        let bounce = skylight(out.color.rgb, pbr_input.material.base_color.rgb,
            pbr_input.N, pbr_input.diffuse_occlusion.r);
        out.color = vec4<f32>(mix(out.color.rgb, bounce, 1.0 - pbr_input.material.metallic), out.color.a);
    }
    if vat.guard_atlas != 0u {
        // A broad, view-dependent environment lobe for burnished plate.
        // Use the live sun and sky, including their exposure at dusk; the
        // warm horizon is deliberately much darker than the open sky.
        let normal = normalize(pbr_input.N);
        let reflection = reflect(-normalize(pbr_input.V), normal);
        let occlusion = saturate(pbr_input.diffuse_occlusion.r);
        let base = pbr_input.material.base_color.rgb;
        let blur = pbr_input.material.perceptual_roughness;
        let roof = smoothstep(-0.36 * blur, 0.53 * blur, reflection.y);
        let ambient = lights.ambient_color.rgb * view.exposure;
        let direct = lights.directional_lights[0].color.rgb * view.exposure;
        let horizon = mix(vec3<f32>(0.11, 0.08, 0.06), vec3<f32>(0.64, 0.78, 1.02), roof);
        let sunward = saturate(dot(reflection, lights.directional_lights[0].direction_to_light));
        let bank = smoothstep(0.12, 0.65, reflection.y) * (1.0 - smoothstep(0.65, 1.0, reflection.y));
        let glint = (0.48 * bank + 0.74 * sunward * sunward) * (1.0 - blur);
        let env = ambient * horizon * (0.84 + glint) + direct * (0.025 + 0.23 * roof);
        let polish = smoothstep(0.29, 0.74, pbr_input.material.metallic);
        let exposed = mix(0.45, 1.0, occlusion);
        let steel = out.color.rgb * (0.44 + 0.27 * roof) + base * env * exposed;
        let wrap = saturate(dot(normal, normalize(vec3<f32>(-0.32, 0.77, 0.55))) * 0.5 + 0.5);
        let diffuse = out.color.rgb * (0.61 + 0.31 * wrap) * (0.63 + 0.37 * occlusion);
        out.color = vec4<f32>(mix(diffuse, steel, polish), out.color.a);
    }
    // A soft floor for the diffuse cloth return. Preserve lit folds and leave
    // faces, leather, mounts and the rest of the atlas entirely untouched.
    if !timber && any(paint.rgb < vec3<f32>(0.999)) {
        let floor_rgb = pbr_input.material.base_color.rgb * (0.14 + 0.14 * pbr_input.diffuse_occlusion.r);
        let cloth = out.color.rgb + max(floor_rgb - out.color.rgb, vec3<f32>(0.0)) * 0.65;
        // A second daylight lobe from the open side of the diorama.
        // Return warm light through the dye, not around its silhouette.
        // Use one shoulder for all channels so folds retain their hue.
        let day = smoothstep(1800.0, 12000.0, lights.directional_lights[0].color.r);
        let vault = saturate(0.42 + dot(pbr_input.N, vec3(0.53, 0.55, 0.18)));
        let wrap = vec3(1.12, 1.28, 1.46) + vec3(6.43, 4.38, 2.82) * (vault * vault);
        let shoulder = day / (1.0 + 1.24 * max(cloth.r, max(cloth.g, cloth.b)));
        out.color = vec4<f32>(cloth + floor_rgb * wrap * shoulder, out.color.a);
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
