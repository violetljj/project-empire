// The saddle fall still drives the lance, hands and both brass collars.
// Release the entire sewn cut around that moving line as the rider lands.
import package::vat::body::Pose;

fn roll_about(p: vec3<f32>, axis: vec3<f32>, s: f32, c: f32) -> vec3<f32> {
    return p*c + cross(axis,p)*s + axis*dot(axis,p)*(1.0-c);
}

fn let_fall(pose: Pose, clip: vec4<f32>, frame: u32, weight: f32) -> Pose {
    let key = (f32(frame) + weight - clip.x) / max(1.0,clip.y - 1.0);
    if key <= 0.652 { return pose; }
    // The staff still turns in the glove while the rider settles. Fit its
    // line to the collars of the three long mounted standards, not to the
    // outline of any one emblem. Use the actual radius, not the flat cut:
    // a bent triangle can have almost coincident corners in the last key.
    let turn = smoothstep(0.72,1.0,key);
    let land = smoothstep(0.704,0.936,key);
    let axis = normalize(vec3<f32>(0.103 - 0.027*land - 0.019*turn,-0.189,1.0));
    let grip = vec3<f32>(0.540 - 0.006*land,0.614 - 0.018*land,0.412);
    let offset = pose.position - grip;
    let radius = length(offset - axis * dot(offset,axis));
    let lag = 0.061*radius;
    let drop = smoothstep(0.652+lag,0.931+lag,key);
    // The outer point has a clear run; the inner pleat catches the
    // rider's raised elbow. Ease that whole fold, never clamp vertices.
    let held = 1.0 - smoothstep(0.43,0.795,pose.position.z);
    let ripple = sin(radius*7.0 + pose.position.z*7.0 - key*4.0);
    let angle = -drop * (1.88 - 0.212*held + 0.032*ripple);
    let s = sin(angle);
    let c = cos(angle);
    return Pose(grip + roll_about(offset,axis,s,c), roll_about(pose.normal,axis,s,c));
}
