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
    let deep = smoothstep(0.2, 1.04, bed.r + 0.31*(shoal-0.5) + 0.39*(reach-0.48)
        - 0.54*(1.0-sky_view));
    let bank = smoothstep(0.02, 0.67, bed.b*0.76 + bed.g*0.48 + 0.14*(chop-0.5));
    let wash = bed.b + (shoal-0.5)*0.45 + (crest-0.5)*0.28;
    let shore = smoothstep(0.18, 1.0, mix(wash, bed.b, smoothstep(0.67, 1.0, bed.b)));
    let rim = (1.0 - smoothstep(0.022, 0.135, abs(wash - 0.36)))
        * smoothstep(0.38, 0.88, 0.42*shoal + 0.58*wave + (swell-0.5)*0.33);
    var mineral = vec3(1.0);
    if province == 2 {
        mineral = vec3(0.78, 1.0, 1.15);
    } else if province == 4 {
        mineral = vec3(1.14, 1.03, 0.78);
    } else if province == 5 {
        mineral = vec3(0.92, 1.08, 0.94);
    }
    let silt = mix(vec3(0.053,0.121,0.076), vec3(0.16,0.177,0.066), bank * shoal);
    let body = mix(silt, vec3(0.003,0.040,0.046), deep);
    let dye = select(vec3(1.0), vec3(1.14,0.95,0.86), harvest);
    let cover = max(bough * 0.67, span_shade);
    let channel = body * mineral * dye * (0.34+0.59*sky_view) * (1.0-0.57*cover);
    let water = channel * (0.46+0.34*swell+0.39*crest) + 0.137 * rim;
    let density = select(0.645, 0.585, harvest) + 0.32*deep + 0.22*cover - 0.14*bank;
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
    let window = sky_view * (1.0 - bank*0.77) * (1.0 - cover*(0.93 - 0.64*breaks));
    let reflection = mix(vec3(0.032,0.076,0.108), vec3(0.108,0.107,0.085), shoal);
    let moving = (0.18+0.40*swell+0.57*wave+0.29*cap) * (0.59+0.44*reach+0.18*gust);
    let amber = vec3(0.065,0.046,0.026) * (0.22+0.71*wave+0.52*stroke);
    let margin = mix(mix(vec3(0.012,0.018,0.018),vec3(0.040,0.041,0.023),reach*chop), amber, span_shade);
    let reflected = mix(margin, reflection * mineral * moving, window);
    let silver = smoothstep(0.66,0.92,0.51*wave+0.33*cap+0.16*chop);
    let light = smoothstep(0.714,0.93,0.43*stroke+0.26*wave+0.17*cap+0.14*chop);
    let ribbon = (0.09 + 0.91*gust) * window;
    let glints = sky * (reflected + vec3(0.22,0.27,0.30)*silver*ribbon)
        + sun.color.rgb * vec3(0.192,0.132,0.081) * light * ribbon
        + stone * (1.0 - window);
    return Surface(vec4(water, alpha), normal, glints * view.exposure);
}
