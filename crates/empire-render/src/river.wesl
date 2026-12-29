//! A reflected bank broken by the same waves as the lit water. The sheet
//! owns no scene camera or screen history. Its input colour carries depth,
//! bank weight, the outer seam, and the opening in the far bank.
import package::finish::fleck;
import bevy_pbr::render::{pbr_bindings, mesh_view_bindings::{globals, lights, view}};

struct Surface {
    water: vec4<f32>,
    normal: vec3<f32>,
    reflection: vec3<f32>,
}

// Decode the caster before filtering. A linear blend of two packed
// heights could look up a third, unrelated tile. Each tap supplies
// coverage and reflected sun only for that exact charted surface.
fn pier(pixel: vec2<i32>, size: vec2<i32>, scale: vec2<f32>, span: vec2<f32>,
        chart: texture_2d<f32>, dir: vec3<f32>) -> vec2<f32> {
    let xy = clamp(pixel, vec2<i32>(0), size - 1);
    let g = textureLoad(pbr_bindings::base_color_texture, xy, 0).g;
    if g == 0.0 { return vec2(0.0); }
    let code = u32(round(255.0 * g));
    let h = f32((code >> 2u) - 1u);
    let foot = vec2<i32>(floor((vec2<f32>(xy) + 0.5 - h) / scale));
    let known = textureLoad(chart, clamp(foot, vec2<i32>(0), vec2<i32>(span)-1), 0).r;
    let face = code & 3u;
    let wall = select(dir.x, dir.z, face == 2u);
    let bevel = dot(dir.xz, vec2(0.707));
    let lit = select(wall, bevel, face == 3u);
    return vec2(1.0, select(max(lit, 0.0), 0.0, face == 0u)) * step(0.5, known);
}

fn river(pos: vec2<f32>, bed: vec4<f32>, span: vec2<f32>, province: i32,
         harvest: bool, chart: texture_2d<f32>) -> Surface {
    let t = globals.time;
    // Long broken trains across the wind, a few faster capillary waves
    // riding up the first crest. Fade these before they alias at map zoom.
    let fine = 1.0 - smoothstep(0.023, 0.060, length(fwidth(pos)));
    let shoal = fleck(pos * 0.77);
    let reach = fleck(pos * 0.19 + vec2(0.0, 0.009*t));
    let swell = fleck(pos * 1.12 + vec2(-0.13*t, 0.07*t));
    let bend = pos + vec2(swell * 0.32, shoal * 0.36);
    let wind = vec2(bend.x - 0.89 * bend.y, bend.y + 0.89 * bend.x);
    let stroke = fleck(wind * vec2(1.42, 8.4) + vec2(0.12*t, 0.57*t));
    let wave = fleck(wind * vec2(3.57, 14.2) + vec2(-0.07*t, 0.92*t));
    let cap = mix(0.5, fleck(wind * vec2(6.9, 26.1) + vec2(-0.48*t, 1.26*t)), fine);
    let chop = fleck(vec2(bend.x - 0.16 * bend.y, bend.y + 0.16 * bend.x)
        * vec2(2.9, 6.4) + vec2(-0.44*t, 0.67*t));
    let crest = 0.49*wave + 0.34*stroke + 0.17*chop;

    // The reflection is optically displaced; the terrain's waterline
    // and the crossing actors' actual footing never move with the wind.
    let offset = vec2(0.18,-0.18) * (wave + cap - 1.0)
        + vec2(0.57,0.57) * (wave + 0.37*chop + 0.30*cap - 0.835);
    let at = pos + offset * (0.63 + 0.37*fine);
    let mask = textureSampleLevel(pbr_bindings::base_color_texture,
        pbr_bindings::base_color_sampler, at / span, 0.0).rg;
    let bough = smoothstep(0.058, 0.86, mask.r + 0.19*(cap-0.5));
    let sun = lights.directional_lights[0];
    var span_shade = 0.0;
    var stone = vec3(0.0);
    if mask.g > 0.0 {
        // The second byte exists only near a crossing. Filter light
        // and occupancy separately to keep the underside dark while
        // warm, narrow strokes cling to the lit sides of each pier.
        let size = vec2<i32>(textureDimensions(pbr_bindings::base_color_texture));
        let scale = vec2<f32>(size) / span;
        let st = at * scale - 0.5;
        let p = vec2<i32>(floor(st));
        let f = fract(st);
        let dir = sun.direction_to_light;
        let a = pier(p, size, scale, span, chart, dir);
        let b = pier(p+vec2<i32>(1,0), size, scale, span, chart, dir);
        let c = pier(p+vec2<i32>(0,1), size, scale, span, chart, dir);
        let d = pier(p+vec2<i32>(1,1), size, scale, span, chart, dir);
        let beam = mix(mix(a,b,f.x), mix(c,d,f.x), f.y);
        span_shade = beam.x;
        stone = sun.color.rgb * vec3(0.041,0.032,0.019)
            * beam.y * (0.43+0.86*stroke);
    }

    // The last pixels of the sheet must reach zero alpha even at a
    // concave bank. No hard outlines around the submerged gravel bars.
    let sky_view = smoothstep(0.30, 0.98, bed.a + 0.17*(crest-0.5));
    // A shelf of pale sand is visible on shoals through the glassy part of
    // the wave. Depth still comes from the river mesh: never suggest a dry
    // crossing in the channel, even when it is just one tile across.
    let shallows = 1.0 - smoothstep(0.30, 0.86, bed.r);
    let deep = smoothstep(0.19, 1.02, bed.r + 0.27*(shoal-0.5) + 0.35*(reach-0.48)
        - 0.36*(1.0-sky_view));
    let bank = smoothstep(0.02, 0.69, bed.b*0.78 + bed.g*0.48 + 0.12*(chop-0.5));
    let wash = bed.b + (shoal-0.5)*0.47 + (crest-0.5)*0.26;
    let shore = smoothstep(0.13, 1.0, mix(wash, bed.b, smoothstep(0.65, 1.0, bed.b)));
    // Interrupted, lapping threads. Gate by the physical seam so an open
    // stretch of dark water never sprouts an isolated stripe of foam.
    let lap = abs(wash - 0.38 + 0.18 * (swell - 0.5));
    let rim = (1.0 - smoothstep(0.018, 0.101, lap)) * smoothstep(0.02, 0.21, bed.b)
        * smoothstep(0.37, 0.82, 0.41*shoal + 0.59*wave + (swell-0.5)*0.36);
    var mineral = vec3(1.0);
    if province == 2 {
        mineral = vec3(0.78, 1.0, 1.15);
    } else if province == 4 {
        mineral = vec3(1.14, 1.03, 0.78);
    } else if province == 5 {
        mineral = vec3(0.92, 1.08, 0.94);
    } else if province == 6 {
        mineral = vec3(1.11, 1.02, 0.87);
    }
    let sand = smoothstep(0.34,0.76,0.66*shoal+0.34*reach) * shallows;
    let silt = mix(vec3(0.041,0.113,0.106), vec3(0.193,0.172,0.093), sand);
    let body = mix(silt, vec3(0.003,0.035,0.042), deep);
    let dye = select(vec3(1.0), vec3(1.14,0.95,0.86), harvest);
    let cover = max(bough * 0.86, span_shade);
    let channel = body * mineral * dye * (0.44+0.54*sky_view) * (1.0-0.64*cover);
    let water = channel * (0.54+0.26*swell+0.38*crest) + vec3(0.23,0.24,0.21) * rim;
    let density = select(0.669, 0.61, harvest) + 0.30*deep + 0.20*cover
        - 0.12*bank - 0.15*sand*(1.0 - crest);
    let alpha = min(0.987,density) * (1.0-shore);
    let normal = normalize(vec3(0.11*(chop-0.5),1.0,0.17*(crest-0.5)));

    // Open water takes the cool sky; gaps in the far shore pick up a
    // warmer echo of the sun. Broken, narrow glints rather than white
    // speckles against every dark tree. Keep moonlight on the same path.
    let sky = lights.ambient_color.rgb;
    let gust = smoothstep(0.31, 0.74, reach+0.44*(swell-0.5));
    // Break the reflection into warm strokes of stone and colder
    // troughs. The fraction of open sky changes with the wave slope.
    let breaks = smoothstep(0.58, 0.82, wave*0.46 + cap*0.27 + chop*0.27);
    let window = sky_view * (1.0 - bank*0.77) * (1.0 - cover*(0.96 - 0.59*breaks));
    // Long dark pools under the far bank. Only wave facets facing the
    // opening take the sun: broad warm ribbons punctuated by hard glints.
    // At command height fall back to the broad stroke before capillaries alias.
    let reflection = mix(vec3(0.024,0.048,0.087), vec3(0.085,0.11,0.093), reach);
    let moving = (0.08+0.44*swell+0.58*wave+0.41*stroke) * (0.48+0.42*reach+0.32*gust);
    let amber = vec3(0.065,0.046,0.026) * (0.22+0.71*wave+0.52*stroke);
    let margin = mix(mix(vec3(0.012,0.018,0.018),vec3(0.040,0.041,0.023),reach*chop), amber, span_shade);
    let reflected = mix(margin, reflection * mineral * moving, window);
    let silver = smoothstep(0.62,0.92,0.44*wave+0.29*cap+0.27*chop);
    let facet = 0.52*stroke+0.27*wave+0.13*cap+0.08*chop;
    let light = smoothstep(0.69,0.94,facet);
    let flare = smoothstep(0.44,0.82,facet) * smoothstep(0.35,0.78,shoal*0.7+swell*0.3);
    let ribbon = (0.055 + 0.945*gust) * window;
    let glints = sky * (reflected + vec3(0.17,0.23,0.29)*silver*ribbon)
        + sun.color.rgb * (vec3(0.17,0.13,0.10) * light + vec3(0.034,0.024,0.014) * flare) * ribbon
        + stone * (1.0 - window);
    return Surface(vec4(water, alpha), normal, glints * view.exposure);
}
