// The lighting setup and camera are shared with the frozen Three.js capture.
struct Globals {
    view_proj: mat4x4<f32>,
    sun_proj: mat4x4<f32>,
    view_dir: vec4<f32>,
    sun_dir: vec4<f32>,
    sky: vec4<f32>,
    ground: vec4<f32>,
    sunlight: vec4<f32>,
    focus_time: vec4<f32>,
    sky_sh: array<vec4<f32>,9>,
    ring_center: vec4<f32>,
    ring_right: vec4<f32>,
    ring_forward: vec4<f32>,
    ring_ink: vec4<f32>,
    ring_influence: vec4<f32>,
};
struct Material {
    color: vec4<f32>,
    emissive_metal: vec4<f32>,
    rough_cut_normal_ao: vec4<f32>,
    flags: vec4<u32>,
    uv_sets: vec4<u32>,
};
@group(0) @binding(0) var<uniform> globals: Globals;
@group(0) @binding(1) var<storage, read> bones: array<mat4x4<f32>>;
@group(1) @binding(0) var<uniform> mat: Material;
@group(1) @binding(1) var base_tex: texture_2d<f32>;
@group(1) @binding(2) var normal_tex: texture_2d<f32>;
@group(1) @binding(3) var orm_tex: texture_2d<f32>;
@group(1) @binding(4) var emit_tex: texture_2d<f32>;
@group(1) @binding(5) var base_samp: sampler;
@group(1) @binding(6) var normal_samp: sampler;
@group(1) @binding(7) var orm_samp: sampler;
@group(1) @binding(8) var emit_samp: sampler;
@group(2) @binding(0) var shadow_map: texture_depth_2d;
@group(2) @binding(1) var shadow_samp: sampler_comparison;

struct Vertex {
    @location(0) p: vec3<f32>,
    @location(1) n: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(3) color: vec4<f32>,
    @location(4) joints: vec4<u32>,
    @location(5) weights: vec4<f32>,
    @location(6) uv1: vec2<f32>,
    @location(7) tangent: vec4<f32>,
    @location(8) pos_scale: vec4<f32>,
    @location(9) yaw_team: vec4<f32>,
    @location(10) palette: u32,
};
struct Varying {
    @builtin(position) clip: vec4<f32>,
    @location(0) world: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec4<f32>,
    @location(3) color: vec4<f32>,
    @location(4) tangent: vec4<f32>,
    @location(5) shadow_pos: vec3<f32>,
};
fn rotate_y(v: vec3<f32>, s: f32, c: f32) -> vec3<f32> {
    return vec3(c*v.x + s*v.z, v.y, -s*v.x + c*v.z);
}
fn transformed(v: Vertex, shadow: bool) -> Varying {
    var p = v.p;
    var n = v.n;
    var t = v.tangent.xyz;
    if v.palette != 0u {
        let joint = v.joints + vec4<u32>(v.palette);
        let m = bones[joint.x]*v.weights.x + bones[joint.y]*v.weights.y
              + bones[joint.z]*v.weights.z + bones[joint.w]*v.weights.w;
        p = (m*vec4(p,1.)).xyz;
        n = (m*vec4(n,0.)).xyz;
        t = (m*vec4(t,0.)).xyz;
    }
    let pennant = mat.flags.z != 0u;
    if pennant && v.uv1.x > .5 {
        let cloth = pennant_pose(v.p, v.pos_scale.xz, v.uv1.y);
        p=cloth[0];
        n=cloth[1];
    }
    let s = sin(v.yaw_team.x);
    let c = cos(v.yaw_team.x);
    let world = rotate_y(p * v.pos_scale.w, s, c) + v.pos_scale.xyz;
    let normal = normalize(rotate_y(n,s,c));
    var out: Varying;
    out.clip = select(globals.view_proj*vec4(world,1.), globals.sun_proj*vec4(world,1.), shadow);
    out.world = world;
    out.normal = normal;
    out.uv = vec4(v.uv,v.uv1);
    let tint_allowed=select(mat.flags.x != 0u,v.uv1.x>.5,pennant);
    let tint = select(mat.color.rgb, v.yaw_team.yzw, tint_allowed && v.yaw_team.y >= 0.);
    out.color = vec4(tint,mat.color.a)*v.color;
    out.tangent = vec4(rotate_y(t,s,c),v.tangent.w);
    out.shadow_pos = (globals.sun_proj*vec4(world+normal*0.045,1.)).xyz;
    return out;
}
@vertex fn vertex_main(v: Vertex) -> Varying { return transformed(v,false); }
@vertex fn vertex_shadow(v: Vertex) -> Varying { return transformed(v,true); }
fn uv_for(uv: vec4<f32>, set_index: u32) -> vec2<f32> { return select(uv.xy,uv.zw,set_index==1u); }
@fragment fn shadow_alpha(v: Varying) {
    if mat.rough_cut_normal_ao.y > 0. {
        let alpha = textureSample(base_tex, base_samp, uv_for(v.uv,mat.uv_sets.x)).a*v.color.a;
        if alpha < mat.rough_cut_normal_ao.y { discard; }
    }
}
const TAP = array<vec2<f32>,17>(
    vec2(-1.,-1.),vec2(0.,-1.),vec2(1.,-1.),vec2(-.5,-.5),vec2(0.,-.5),vec2(.5,-.5),
    vec2(-1.,0.),vec2(-.5,0.),vec2(0.,0.),vec2(.5,0.),vec2(1.,0.),
    vec2(-.5,.5),vec2(0.,.5),vec2(.5,.5),vec2(-1.,1.),vec2(0.,1.),vec2(1.,1.)
);
fn shadow_factor(sp: vec3<f32>) -> f32 {
    let uv = sp.xy * vec2(.5,-.5) + .5;
    if any(uv<vec2(0.)) || any(uv>vec2(1.)) || sp.z>1. || sp.z<0. { return 1.; }
    var sum = 0.;
    for(var i=0u; i<17u; i++) {
        sum += textureSampleCompareLevel(shadow_map,shadow_samp,uv+TAP[i]/2048.,sp.z-0.00015);
    }
    return sum/17.;
}
fn aces_filmic(linear: vec3<f32>) -> vec3<f32> {
    let input = mat3x3<f32>(vec3(.59719,.076,.02840),vec3(.35458,.90834,.13383),vec3(.04823,.01566,.83777));
    let output = mat3x3<f32>(vec3(1.60475,-.10208,-.00327),vec3(-.53108,1.10813,-.07276),vec3(-.07367,-.00605,1.07602));
    let v = input*(linear/.6);
    let fit = (v*(v+.0245786)-.000090537)/(v*(.983729*v+.432951)+.238081);
    return clamp(output*fit,vec3(0.),vec3(1.));
}
@fragment fn fragment_main(v: Varying, @builtin(front_facing) front: bool) -> @location(0) vec4<f32> {
    var base = textureSample(base_tex,base_samp,uv_for(v.uv,mat.uv_sets.x))*v.color;
    if mat.flags.z != 0u {
        base=vec4(pennant_paint(base.rgb,v.uv),base.a);
    }
    let orm = textureSample(orm_tex,orm_samp,uv_for(v.uv,mat.uv_sets.z)).rgb;
    let emission = textureSample(emit_tex,emit_samp,uv_for(v.uv,mat.uv_sets.w)).rgb*mat.emissive_metal.rgb;
    let normal_uv = uv_for(v.uv,mat.uv_sets.y);
    let map_normal = textureSample(normal_tex,normal_samp,normal_uv).xyz*2.-1.;
    let dx=dpdx(v.world); let dy=dpdy(v.world);
    let du=dpdx(normal_uv); let dv=dpdy(normal_uv);
    let sign = select(-1.,1.,front);
    var n = normalize(v.normal)*sign;
    let geometric_rough = max(abs(dpdx(n)),abs(dpdy(n)));
    if base.a < mat.rough_cut_normal_ao.y { discard; }
    if globals.view_dir.w > .5 && mat.flags.w == 0u && fog_unexplored(v.world,globals.focus_time.w) {discard;}
    if mat.flags.y != 0u {
        var t:vec3<f32>; var b:vec3<f32>;
        if abs(v.tangent.w)>.01 {
            t = normalize(v.tangent.xyz)*sign;
            b = normalize(cross(n,t))*v.tangent.w*sign;
        } else {
            let p=cross(dy,n); let q=cross(n,dx);
            t = p*du.x+q*dv.x; b = p*du.y+q*dv.y;
            let iz = sign*inverseSqrt(max(max(dot(t,t),dot(b,b)),1.e-20));
            t*=iz; b*=iz;
        }
        n=normalize(t*map_normal.x*mat.rough_cut_normal_ao.z+b*map_normal.y*mat.rough_cut_normal_ao.z+n*map_normal.z);
    }
    let metal = mat.emissive_metal.w*orm.b;
    let rough = min(1., max(.0525,mat.rough_cut_normal_ao.x*orm.g)+max(max(geometric_rough.x,geometric_rough.y),geometric_rough.z));
    let l=globals.sun_dir.xyz; let view=globals.view_dir.xyz; let h=normalize(l+view);
    let nl=max(dot(n,l),0.); let nh=max(dot(n,h),0.); let nv=max(dot(n,view),0.);
    let vh=max(dot(view,h),0.); let alpha2=rough*rough*rough*rough;
    let f0=mix(vec3(.04),base.rgb,metal);
    let fresnel=f0+(1.-f0)*exp2((-5.55473*vh-6.98316)*vh);
    let ggx_v=.5/max(nl*sqrt(alpha2+(1.-alpha2)*nv*nv)+nv*sqrt(alpha2+(1.-alpha2)*nl*nl),1.e-6);
    let den=nh*nh*(alpha2-1.)+1.;
    let ggx_d=.318309886*alpha2/max(den*den,1.e-9);
    let lambert=base.rgb*((1.-metal)*.318309886);
    let occlusion=shadow_factor(v.shadow_pos);
    let shadow=select(occlusion, mix(1.,occlusion,.85), globals.view_dir.w > .5);
    let sun=globals.sunlight.rgb*(nl*shadow);
    let hemi=mix(globals.ground.rgb,globals.sky.rgb,n.y*.5+.5);
    let ao=mix(1.,orm.r,mat.rough_cut_normal_ao.w);
    let lit=sun*(lambert+fresnel*ggx_v*ggx_d)+hemi*lambert*ao+emission;
    if globals.view_dir.w > .5 {
        let team_glow=select(vec3(0.),v.color.rgb*.045,mat.flags.x!=0u);
        let glow=select(team_glow,base.rgb*(.17*v.uv.z),mat.flags.z!=0u);
        let sky_intensity=select(1.,.38,mat.flags.z!=0u);
        let illuminated=lit+glow+daylight_indirect(n, view, f0, rough, base.rgb*(1.-metal),ao,sky_intensity);
        let fogged=apply_fog(v.world,illuminated,globals.focus_time.w);
        let graded=mix(fogged,grade_daylight(fogged,v.world),fog_grade_visibility(v.world,globals.focus_time.w));
        var display=aces_filmic(graded*1.04);
        if mat.flags.w != 0u {
            let ring=selection_ring(v.world);
            display=mix(display,ring.rgb,ring.a);
        }
        return vec4(display,1.);
    }
    return vec4(aces_filmic(lit),1.);
}
