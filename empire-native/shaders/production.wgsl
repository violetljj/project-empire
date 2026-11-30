// Irradiance / pi from the historical procedural daylight sky, convolved on startup.
fn sky_diffuse(n:vec3<f32>) -> vec3<f32> {
    let c=globals.sky_sh;
    return max(vec3(0.), c[0].xyz + c[1].xyz*n.x + c[2].xyz*n.y + c[3].xyz*n.z
        + c[4].xyz*(n.x*n.y) + c[5].xyz*(n.y*n.z) + c[6].xyz*(3.*n.z*n.z-1.)
        + c[7].xyz*(n.x*n.z) + c[8].xyz*(n.x*n.x-n.y*n.y));
}
fn daylight_indirect(n:vec3<f32>,view:vec3<f32>,f0:vec3<f32>,rough:f32,diffuse:vec3<f32>,ao:f32,env_scale:f32)->vec3<f32> {
    let sky=sky_diffuse(n);
    let r=normalize(mix(reflect(-view,n),n,rough*rough));
    // Approximate rough specular with the convolved sky plus the sun's finite-width highlight.
    let gloss=1.-rough;
    let sun=max(dot(r,globals.sun_dir.xyz),0.);
    let environment=sky_diffuse(r)+vec3(2.45,1.82,1.02)*pow(sun,12.+168.*gloss*gloss)*gloss;
    let nv=max(dot(n,view),0.);
    let dfg=vec4(-1.,-.0275,-.572,.022)*rough+vec4(1.,.0425,1.04,-.04);
    let a004=min(dfg.x*dfg.x,exp2(-9.28*nv))*dfg.x+dfg.y;
    let ab=vec2(-1.04,1.04)*a004+dfg.zw;
    let specular=environment*max(vec3(0.),f0*ab.x+ab.y);
    let rim_dir=normalize(vec3(30.,22.,-38.));
    let rim=vec3(.397,.578,.807)*(.32*max(dot(n,rim_dir),0.)*.318309886);
    return .88*env_scale*ao*(sky*diffuse+specular)+rim*diffuse;
}

// Historical FactionPennants cloth deformation, in flag-local coordinates.
fn pennant_pose(pos:vec3<f32>,anchor:vec2<f32>,working:f32)->mat2x3<f32> {
    let x=max(0.,pos.x-.022);
    let phase=dot(anchor,vec2(.21,.17))-globals.focus_time.w*(2.65+.8*working);
    let wave=6.5*x+phase+pos.y*.8;
    let ripple=10.*x+phase*1.6-pos.y;
    let gust=1.+.36*working;
    let billow=gust*(.10*sin(wave)+.027*sin(ripple));
    let width_scale=1.+.16*working;
    let n=normalize(vec3(-(billow+gust*x*(.65*cos(wave)+.27*cos(ripple)))/width_scale,
                          -gust*x*(.08*cos(wave)-.027*cos(ripple)),1.));
    return mat2x3<f32>(vec3(pos.x*width_scale,pos.y+x*x*(.014*cos(wave)-.023),pos.z+x*billow),n);
}
fn pennant_paint(color:vec3<f32>,uv:vec4<f32>)->vec3<f32> {
    let hem=min(uv.y,1.-uv.y);
    let piping=1.-smoothstep(.022,.035+fwidth(hem),hem);
    let binding=1.-smoothstep(.026,.04+fwidth(uv.x),uv.x);
    let lozenge=abs(uv.x-.20)*1.6+abs(uv.y-.50)*.55;
    let diamond=1.-smoothstep(.068,.081+fwidth(lozenge),lozenge);
    return mix(color,vec3(.81,.61,.28),max(max(piping,binding),diamond)*.86*uv.z);
}
// Port of SsaoGradePass color grading. Its screen-space contact and bloom buffers are separate effects.
fn grade_daylight(lit:vec3<f32>,world:vec3<f32>)->vec3<f32> {
    let luma=max(0.,dot(lit,vec3(.2126,.7152,.0722)));
    let tone=luma/(.52+luma);
    let peak=max(lit.r,max(lit.g,lit.b));
    let chroma=(peak-min(lit.r,min(lit.g,lit.b)))/max(.02,peak);
    let mids=smoothstep(.08,.38,tone)*(1.-smoothstep(.72,.96,tone));
    var graded=mix(vec3(luma),lit,1.+.08*mids*(1.-chroma));
    graded*=mix(vec3(.90,.955,1.075),vec3(1.035,1.01,.97),smoothstep(.10,.62,tone));
    graded*=.97+.32*smoothstep(.12,.60,tone)-.24*smoothstep(.68,.98,tone);
    let beyond=dot(globals.focus_time.xyz-world,globals.view_dir.xyz);
    let scatter=mix(vec3(.22,.42,.68),vec3(1.06,.95,.76),smoothstep(.26,.80,tone));
    graded=mix(graded,scatter*(.25+.72*luma),.075*smoothstep(1.,24.,beyond));
    let clip=globals.view_proj*vec4(world,1.);
    let edge=clip.xy/clip.w;
    return max(vec3(0.),graded*(1.-.032*smoothstep(.34,1.74,dot(edge,edge))));
}
