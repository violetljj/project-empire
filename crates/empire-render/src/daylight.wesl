// Linear HDR. One scattering colour for the ground, crowns and buildings,
// including both cached paths. Use view depth, not height: the tops of
// near roofs should not become blue. Never mix this into undiscovered fog.
import bevy_pbr::render::mesh_view_bindings::{lights, view};
import package::finish::fleck;

// Battlefield camera offset (40, 40, 40). Same distance for side reviews.
const FOCUS: f32 = 69.282;

// Broad openings between cloud banks. Project along the sun so a roof,
// the tree beyond it and the street in between share one patch of light.
// As horizontal irradiance falls the penumbra of the cloud front
// advances across the slope. No wall clock: a paused frame stays put.
fn sunbreak(world: vec3<f32>, clear: f32) -> f32 {
    let dir = lights.directional_lights[0].direction_to_light;
    let p = world.xz - dir.xz * (world.y / max(dir.y, 0.25));
    let q = vec2<f32>(p.x + 0.54 * p.y, p.y - 0.54 * p.x);
    let shelf = q * vec2(0.058, 0.099) + vec2(-0.84, 0.31) * clear;
    let bank = fleck(shelf);
    let roll = fleck(q * 0.186 + vec2(bank * 1.41, -clear));
    let wisps = sin(dot(q, vec2(0.41, -0.57)) + roll * 3.6);
    let aperture = 0.61 * bank + 0.39 * roll + 0.085 * wisps;
    return smoothstep(0.36, 0.76, aperture + clear * 0.185);
}

fn airlight(rgb: vec3<f32>, world: vec3<f32>, focus: f32) -> vec3<f32> {
    let depth = dot(view.world_position - world, view.world_from_view[2].xyz);
    // A little more separation on the far side of the town. Avoid a
    // constant wash over the centre, even at close zoom.
    let distance = depth - focus;
    let sky = lights.ambient_color.rgb * vec3<f32>(0.159, 0.164, 0.177);
    let haze = lights.directional_lights[0].color.rgb * 0.007;
    // Do not give moonlit snow or dark occluded surfaces a second shadow.
    let day = smoothstep(1800.0, 12000.0, lights.directional_lights[0].color.r);
    let sun = lights.directional_lights[0];
    let clear = smoothstep(10500.0, 20400.0, sun.color.r * sun.direction_to_light.y);
    let opening = sunbreak(world, clear);
    // Keep the tiny foreground and the command plane clear. The same
    // light path softens a more distant bank and the troops on it.
    let air = (0.30 + 0.07 * day * (1.0 - clear)) * smoothstep(1.1, 19.5, distance);
    // Cloud shade removes direct irradiance, not diffuse sky. The soft
    // knee keeps a channel from switching abruptly on tinted materials.
    let fill = max(sky * view.exposure * 0.57, vec3(0.0001));
    let direct = rgb * rgb / (rgb + fill);
    let shade = vec3(-0.54, -0.4, -0.184);
    let key = vec3(0.285, 0.162, 0.052);
    let light = rgb + direct * day * mix(shade, key, opening);
    // Distant eaves sit in cool air; dust over a break in the
    // canopy takes the colour of the low sun. Leave the near plane
    // clear and never send that warm component through the night.
    let vapour = mix(vec3(1.0), vec3(0.32 + 1.4 * opening), day);
    let horizon = sky * (1.0 - 0.27 * day) + haze * vapour;
    return mix(light, horizon * view.exposure, air);
}

// Diffuse interreflection: cool, open faces see sky; the undersides
// of beams pick up warmer earth. Conserve crevice contrast under eaves
// instead of clamping the dark end of every channel to a flat colour.
fn skylight(rgb: vec3<f32>, base: vec3<f32>, n: vec3<f32>, ao: f32) -> vec3<f32> {
    let sky = lights.ambient_color.rgb;
    let earth = lights.directional_lights[0].color.rgb * vec3(0.042, 0.035, 0.023);
    let hemisphere = mix(earth, sky, saturate(0.53 + 0.47 * n.y));
    let bounce = base * (sky * 0.056 + hemisphere * 0.28) * view.exposure;
    let return_light = bounce * (0.42 + 0.58 * ao);
    return rgb + return_light * return_light / (rgb + return_light + vec3(0.001)) * 0.79;
}

// Tight contact under boots and sills. Use only live occlusion, never
// the material AO (which would darken every pore in the scanned soil).
fn ground_contact(visibility: f32) -> f32 {
    return mix(0.59, 1.0, smoothstep(0.18, 0.91, visibility));
}

// The leaf atlas already contains two sides of a fold and fine pale veins.
// Bend the lighting normal a little along that fold. The source texel,
// not world noise, stays attached to the spray at every mip level.
fn folded_leaf(normal: vec3<f32>, pigment: vec3<f32>) -> vec3<f32> {
    let green = smoothstep(0.0, 0.035, pigment.g - pigment.r);
    let turn = (smoothstep(0.043, 0.158, pigment.g) - 0.52) * green;
    let n = normalize(normal);
    let along = cross(n, vec3(0.41, 0.7, 0.59));
    return normalize(n + turn * (0.63 * along + vec3(0.0, 0.27, 0.0)));
}

// Broad sky reflection from exposed courses of slate. The micro-normal
// controls which facets see open sky. Keep timber, pointed seams and
// downward-facing eaves dark, even on the same atlas.
fn sky_return(base: vec3<f32>, n: vec3<f32>, v: vec3<f32>, ao: f32) -> vec3<f32> {
    let sky = lights.ambient_color.rgb * view.exposure;
    let upper = smoothstep(0.16, 0.80, n.y);
    let mineral = 1.0 - smoothstep(0.002, 0.052, base.r - base.b);
    let ray = reflect(-v, n);
    let reflected = smoothstep(-0.24, 0.60, ray.y);
    let fresnel = 1.0 - saturate(dot(n, v));
    let grazing = fresnel * fresnel;
    let exposed = upper * mineral * ao * ao;
    // Keep the mineral colour and the seams under the reflection.
    let tint = base / (base + vec3(0.075));
    return sky * (0.002 + (0.052 + grazing * 0.12) * reflected) * exposed * tint;
}

// Translucent sprouts on the shoulder of a bough. Crown normals point
// away from the trunk, not out of the two sides of an individual card.
// Avoid a white Fresnel line around each cutout and preserve dark cores.
fn leaf_light(rgb: vec3<f32>, base: vec3<f32>, n: vec3<f32>, ao: f32) -> vec3<f32> {
    let sun = lights.directional_lights[0];
    let shoulder = saturate(1.0 - abs(dot(n, sun.direction_to_light) - 0.08) * 1.45);
    let open = smoothstep(0.4, 0.97, ao) * (0.52 + 0.48 * saturate(n.y));
    let through = base * vec3(0.87, 1.0, 0.44) * sun.color.rgb * view.exposure;
    let pigment = smoothstep(0.027, 0.155, base.g) - 0.42;
    let volume = 1.0 + 0.34 * pigment * smoothstep(0.0, 0.035, base.g - base.r);
    // Blue spruce cores and lime tips share the live sun. Keep the
    // contribution green-selective: no new tint on russet or pink leaves.
    let green = smoothstep(0.003, 0.05, base.g - base.r);
    let crown = mix(vec3(0.66, 0.88, 1.12), vec3(1.06, 1.03, 0.87), open);
    let needles = skylight(rgb, base, n, ao) * mix(vec3(1.0), crown, green);
    // A translucent yellow-green margin on exposed, young folds;
    // vein colour stays on the twig in both cached and direct draws.
    let rim = green * smoothstep(-0.24, 0.50, pigment) * open * shoulder;
    let scatter = vec3(1.0) * (0.004 + 0.056 * shoulder * shoulder)
        + vec3(0.17, 0.052, 0.007) * rim * rim;
    return (needles + through * scatter * open) * volume;
}
