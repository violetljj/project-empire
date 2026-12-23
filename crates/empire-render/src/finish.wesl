// The atlas shares one draw, not one finish. Preserve the baked pigment,
// normals and metal map. The geometry's tangent basis keeps the long fibres
// attached to a beam when a house rotates. No per-instance material copies.
import bevy_pbr::render::pbr_types::PbrInput;

fn fleck(p: vec2<f32>) -> f32 {
    let i = bitcast<vec2<u32>>(vec2<i32>(floor(p)));
    let a = vec2<u32>(i.x, i.x + 1u) * 0x9e3779b9u;
    let b = vec2<u32>(i.y, i.y + 1u) * 0x85ebca6bu;
    var v = a.xyxy ^ b.xxyy;
    v = (v ^ (v >> vec4<u32>(16u))) * 0x7feb352du;
    v = (v ^ (v >> vec4<u32>(15u))) * 0x846ca68bu;
    let w = vec4<f32>(v) * (1.0 / 4294967296.0);
    let f = fract(p);
    let t = f * f * (3.0 - 2.0 * f);
    return mix(mix(w.x, w.y, t.x), mix(w.z, w.w, t.x), t.y);
}

// Vary the width of the weathered skirt, not the height of the building.
// Warm grain and cool mineral pitting are continuous weights, not IDs
// inferred from the atlas layout. Neither touches the heraldry or brass.
fn weathered(unworn: PbrInput, tangent: vec4<f32>, relative: vec3<f32>,
             footprint: f32, team: f32, rock: bool) -> PbrInput {
    var p = unworn;
    let base = p.material.base_color;
    let n = normalize(p.world_normal);
    let t = tangent.xyz;
    let b = cross(n, t) * tangent.w;
    let local = vec2<f32>(dot(relative, t), dot(relative, b));
    let world = p.world_position.xyz;
    let face = vec2<f32>(world.x + 0.69 * world.z, world.y + 0.57 * world.z - 0.31 * world.x);
    let build = (1.0 - team) * (1.0 - smoothstep(0.12, 0.65, p.material.metallic));
    let warmth = (base.r - base.b) / (base.r + base.b + 0.045);
    let timber = select(smoothstep(0.17, 0.48, warmth), 0.0, rock);
    let weather = fleck(face * 3.1);
    // Run-off descends along walls, not across UV islands. Break up the
    // lower edge with the same streaks as the rain stain above it.
    let stain = fleck(world.xz * 7.2 + world.y * 0.39);
    let run = smoothstep(0.55, 0.86, stain + (weather - 0.5) * 0.24);
    let roof = select(smoothstep(0.39, 0.67, n.y) * smoothstep(0.9, 1.6, relative.y), 0.0, rock);
    let fine = 1.0 - smoothstep(0.021, 0.086, footprint);
    let knots = vec2<f32>(local.x * 3.1, local.y * 39.0 + 1.17 * weather);
    let pore = fleck(local * 17.7);
    let fibre = fleck(knots);
    let grain = mix(pore, fibre, timber);
    let broken = (grain - 0.5) * fine;
    let low = 1.0 - smoothstep(0.0, 0.27 + 0.28 * stain, relative.y);
    let splash = low * (0.45 + stain * 0.55) * (1.0 - 0.56 * max(n.y, 0.0));
    let occlusion = saturate(1.0 - p.diffuse_occlusion.r);
    // Exposed oak greys on the sunward faces. Protected fibres beneath
    // the eaves hold a deep chestnut. Leave saturated painted trim alone.
    let chroma = max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b));
    let raw = 1.0 - smoothstep(0.60, 0.84, chroma / (max(base.r, max(base.g, base.b)) + 0.06));
    let exposed = (1.0 - occlusion) * (1.0 - low) * (0.44 + 0.56 * weather);
    let silver = raw * exposed * timber;
    let oak = mix(vec3<f32>(0.75, 0.65, 0.57), vec3<f32>(0.86, 0.92, 1.08), silver);
    let chalk = vec3<f32>(0.89, 0.916, 0.953) + (weather - 0.5) * vec3<f32>(0.16, 0.14, 0.12);
    let slate = mix(vec3<f32>(0.64, 0.70, 0.76), vec3<f32>(0.94, 0.97, 1.02), weather);
    let wear = mix(chalk, oak, timber) * mix(vec3<f32>(1.0), slate, roof * raw);
    // Rain catches in shingle laps and at damp wall feet; the exposed
    // centre of a plaster panel stays clean. Never use AO as a colour ID.
    let trapped = smoothstep(0.12, 0.62, occlusion) * roof;
    let lichen = raw * max(trapped, splash) * smoothstep(0.33, 0.73, weather + 0.21 * run);
    let moss = mix(vec3<f32>(1.0), vec3<f32>(0.64, 0.84, 0.51), lichen);
    let recess = (1.0 - 0.47 * occlusion) * (1.0 - 0.59 * splash);
    let pores = 1.0 + broken * mix(0.38, 0.73, timber) - run * raw * (0.11 + 0.13 * low);
    let grey = dot(base.rgb, vec3<f32>(0.30, 0.56, 0.14));
    let pigment = mix(base.rgb, vec3<f32>(grey), silver * 0.24);
    let patina = pigment * wear * moss * recess * pores;
    p.material.base_color = vec4<f32>(mix(base.rgb, patina, build), base.a);
    let tooth = 0.91 + 0.11 * (weather - 0.5) - 0.08 * timber + 0.14 * broken;
    p.material.perceptual_roughness = mix(p.material.perceptual_roughness,
        max(p.material.perceptual_roughness, tooth), build * 0.91);
    p.material.reflectance *= 1.0 - 0.47 * build;
    // Reinforce the scan's own grooves before adding tiny chipped facets.
    let cut = (p.N - n) * (0.52 + 0.31 * timber);
    let ridge = b * broken * 0.46 + t * (pore - 0.5) * fine * (0.39 - 0.32 * timber);
    p.N = normalize(p.N + build * (cut + ridge));
    return p;
}
