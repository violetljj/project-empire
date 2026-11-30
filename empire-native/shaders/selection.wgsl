// Terrain-projected SelectionRings.ringInk and FieldRings.paint from 7ff0871.
// The caller composites the linear display colours after the daylight look.
fn selection_ring(world: vec3<f32>) -> vec4<f32> {
    if globals.ring_center.w == 0. { return vec4(0.); }
    let delta = world + vec3(0., .050, 0.) - globals.ring_center.xyz;
    let mark = vec2(dot(delta,globals.ring_right.xyz)*globals.ring_right.w,
                    dot(delta,globals.ring_forward.xyz)*globals.ring_forward.w);
    let r = length(mark);
    let aa = max(fwidth(r), .004);
    let stroke = 1. - smoothstep(aa*.16, aa*1.05, abs(r-.88));
    let inner = 1. - smoothstep(0., aa*.88, abs(r-.795));
    let brass = (1. - smoothstep(aa*.15, aa*.9, min(abs(mark.x),abs(mark.y)))) *
                (1. - smoothstep(.020, .037+aa, abs(r-.895)));
    let aura = 1. - smoothstep(.02,.105,abs(r-.87));
    var alpha = max(max(stroke*.90,brass),max(inner*.44,aura*.11));
    alpha = select(0.,alpha,alpha>=.015);
    let ink = mix(globals.ring_ink.rgb,vec3(1.,.89,.6),brass*.8);

    let radius = globals.ring_influence.w;
    let d = length(delta.xz) - radius;
    let field_aa = max(.008,fwidth(d));
    let core = 1. - smoothstep(.014,.019+field_aa,abs(d));
    let halo = 1. - smoothstep(.018,.10+field_aa,abs(d));
    let angle = atan2(delta.z,delta.x);
    let seg = cos(angle*floor(radius*7.));
    let dash = smoothstep(-.43-fwidth(seg),-.38+fwidth(seg),seg);
    let visible = fog_cell(world.xz,i32(fog_phase(globals.focus_time.w))).b>=.5;
    var field_alpha = (.74*core+.17*halo)*dash;
    field_alpha = select(0.,field_alpha,radius>0. && visible && field_alpha>=.01);
    let field_ink = mix(globals.ring_influence.rgb,vec3(1.,.93,.74),.13*core);
    let opacity = alpha + field_alpha*(1.-alpha);
    return vec4((ink*alpha+field_ink*field_alpha*(1.-alpha))/max(.00001,opacity),opacity);
}
