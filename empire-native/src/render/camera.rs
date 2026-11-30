use crate::scene::Scene;
use glam::{Mat4, Vec3, Vec4};

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
pub struct Globals {
    view_proj: [[f32; 4]; 4],
    sun_proj: [[f32; 4]; 4],
    view_dir: [f32; 4],
    sun_dir: [f32; 4],
    sky: [f32; 4],
    ground: [f32; 4],
    sunlight: [f32; 4],
    focus_time: [f32; 4],
    sky_sh: [[f32; 4]; 9],
    ring_center: [f32; 4],
    ring_right: [f32; 4],
    ring_forward: [f32; 4],
    ring_ink: [f32; 4],
    ring_influence: [f32; 4],
}

pub fn srgb_byte(v: u8) -> f32 {
    let x = v as f32 / 255.;
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}
fn light(rgb: [u8; 3], power: f32) -> [f32; 4] {
    [
        srgb_byte(rgb[0]) * power,
        srgb_byte(rgb[1]) * power,
        srgb_byte(rgb[2]) * power,
        0.,
    ]
}
pub struct Frustum([Vec4; 6]);
impl Frustum {
    fn new(m: Mat4) -> Self {
        let r = m.transpose();
        Self([
            r.w_axis + r.x_axis,
            r.w_axis - r.x_axis,
            r.w_axis + r.y_axis,
            r.w_axis - r.y_axis,
            r.z_axis,
            r.w_axis - r.z_axis,
        ])
    }
    pub fn intersects(&self, lo: [f32; 3], hi: [f32; 3]) -> bool {
        let min = Vec3::from(lo);
        let max = Vec3::from(hi);
        self.0.iter().all(|p| {
            let n = p.truncate();
            n.dot(Vec3::select(n.cmpge(Vec3::ZERO), max, min)) + p.w >= 0.
        })
    }
}
pub fn frame(
    scene: &Scene,
    seconds: f32,
    offset: [f32; 2],
    zoom: f32,
    aspect: f32,
    fog_layers: u32,
) -> (Globals, Frustum, Frustum) {
    let target = Vec3::from(scene.camera_target(seconds)) + Vec3::new(offset[0], 0., offset[1]);
    let eye_offset = Vec3::from(scene.camera_offset);
    let half = scene.camera_height * 0.5 * zoom;
    let vp = Mat4::orthographic_rh(-half * aspect, half * aspect, -half, half, 0.1, 200.)
        * Mat4::look_at_rh(target + eye_offset, target, Vec3::Y);
    let sun_target = Vec3::from(scene.sun_target);
    let authored = scene.terrain_variant == "authored";
    let sun_offset = if authored {
        Vec3::new(-39., 33., 25.)
    } else {
        Vec3::new(-32., 43., 22.)
    };
    let sun = Mat4::orthographic_rh(-36., 36., -27., 27., 0.5, 125.)
        * Mat4::look_at_rh(sun_target + sun_offset, sun_target, Vec3::Y);
    let ring = scene.selected_ground_ring.as_ref();
    let mut globals = Globals {
        view_proj: vp.to_cols_array_2d(),
        sun_proj: sun.to_cols_array_2d(),
        view_dir: eye_offset
            .normalize()
            .extend(if authored { 1. } else { 0. })
            .to_array(),
        sun_dir: sun_offset.normalize().extend(fog_layers as f32).to_array(),
        sky: if authored {
            light([141, 183, 228], 0.50)
        } else {
            light([255, 229, 185], 1.35)
        },
        ground: if authored {
            light([106, 92, 68], 0.50)
        } else {
            light([104, 123, 118], 1.35)
        },
        sunlight: if authored {
            light([255, 231, 196], 3.22)
        } else {
            light([255, 231, 190], 2.2)
        },
        focus_time: target.extend(seconds).to_array(),
        sky_sh: if authored {
            super::daylight::diffuse()
        } else {
            [[0.; 4]; 9]
        },
        ring_center: ring.map_or([0.; 4], |r| r.center),
        ring_right: ring.map_or([0.; 4], |r| r.right),
        ring_forward: ring.map_or([0.; 4], |r| r.forward),
        ring_ink: ring.map_or([0.; 4], |r| r.ink),
        ring_influence: ring.map_or([0.; 4], |r| r.influence),
    };
    globals.sunlight[3] = f32::from(scene.is_live());
    (globals, Frustum::new(vp), Frustum::new(sun))
}
