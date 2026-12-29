//! A packed, unskinned VAT can opt into a distance-driven gait and one
//! synchronized socket without reading animation textures back from the GPU.
use super::{PoseClock, VatBake};
use bevy::prelude::*;
use serde_json::Value;

pub(crate) struct Back {
    pub travel: f32,
    walk: u32,
    poses: Vec<Transform>,
}

impl VatBake {
    // Keep params.gait reserved for the shader's procedural, skinned walk.
    pub(crate) fn gait(&self) -> u32 {
        self.back.as_ref().map_or(self.params.gait, |s| s.walk)
    }
}

impl Back {
    pub(super) fn read(
        meta: &Value,
        names: &[String],
        clips: &[Vec4],
    ) -> Result<Option<Self>, String> {
        let Some(socket) = meta.get("backSocket") else {
            return Ok(None);
        };
        let walk = names
            .iter()
            .position(|n| n == "walk")
            .ok_or("socket needs walk")? as u32;
        let scale = socket["scale"].as_f64().ok_or("missing pack scale")? as f32;
        let travel = socket["travel"].as_f64().ok_or("missing stride")? as f32;
        let frames = meta["frames"].as_u64().ok_or("missing frames")? as usize;
        let rows = socket["poses"].as_array().ok_or("missing poses")?;
        if !(0.1..=4.).contains(&scale)
            || !(0.1..=4.).contains(&travel)
            || rows.len() != frames
            || names.len() > clips.len()
            || clips.iter().take(names.len()).any(|c| {
                c.x < 0.
                    || c.y < 2.
                    || c.x + c.y > frames as f32
                    || c.x.fract() != 0.
                    || c.y.fract() != 0.
            })
        {
            return Err("invalid socket range or scale".into());
        }
        let mut poses = Vec::with_capacity(frames);
        for row in rows {
            let [x, y, z, i, j, k, w]: [f32; 7] =
                serde_json::from_value(row.clone()).map_err(|e| e.to_string())?;
            let translation = Vec3::new(x, y, z);
            let rotation = Quat::from_xyzw(i, j, k, w);
            if !translation.is_finite() || !rotation.is_normalized() {
                return Err("non-rigid socket frame".into());
            }
            poses.push(Transform {
                translation,
                rotation: rotation.normalize(),
                scale: Vec3::splat(scale),
            });
        }
        Ok(Some(Self {
            travel,
            walk,
            poses,
        }))
    }

    fn sample(&self, clip: Vec4, phase: f32) -> Transform {
        let t = phase.clamp(0., 1.) * (clip.y - 1.);
        let left = (t as usize).min(clip.y as usize - 2);
        let i = clip.x as usize + left;
        blend(self.poses[i], self.poses[i + 1], t - left as f32)
    }

    // Same tag, outgoing pose, fade and upper-body pivot as vat/pose.wesl.
    pub(crate) fn follow(
        &self,
        bake: &VatBake,
        clock: &PoseClock,
        phase: f32,
        now: f32,
        wrap: f32,
    ) -> Transform {
        let tag = clock.tag.value;
        let index = (tag & 7) as usize;
        let previous = ((tag >> 6) & 7) as usize;
        let clip = bake.params.clips[index];
        let mut pose = self.sample(clip, phase);
        if previous != index {
            let stepping = tag >= 0xc000_0000;
            let fade = if stepping {
                0.115
            } else if clip.w > 0.5 {
                (clip.z * 0.24).min(0.23)
            } else {
                0.105
            };
            let mut age = if stepping {
                ((tag >> 24) & 63) as f32 * (0.115 / 63.)
            } else {
                now - (tag >> 14) as f32 * 0.02
            };
            if age < -1. {
                age += wrap;
            }
            if age < fade {
                let old = bake.params.clips[previous];
                let outgoing = ((tag >> 9) & 31) as f32 / 31.
                    + (age - 0.5 * age.max(0.).powi(2) / fade) / old.z.max(0.0001);
                let before = self.sample(
                    old,
                    if old.w > 0.5 {
                        outgoing.rem_euclid(1.)
                    } else {
                        outgoing
                    },
                );
                let t = (age / fade).clamp(0., 1.);
                pose = blend(before, pose, t * t * (3. - 2. * t));
            }
        }
        let r = clock.response;
        let hip = Vec3::new(0., 0.31, -0.015);
        let turn = Quat::from_scaled_axis(Vec3::new(r.pitch, r.shoulder, r.shoulder * 0.34));
        pose.translation =
            hip + turn * (pose.translation - hip) + Vec3::new(r.offset.x, -r.sink, r.offset.y);
        pose.rotation = turn * pose.rotation;
        pose
    }
}

fn blend(a: Transform, b: Transform, t: f32) -> Transform {
    Transform {
        translation: a.translation.lerp(b.translation, t),
        rotation: a.rotation.slerp(b.rotation, t),
        scale: a.scale,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn socket_is_optional_and_cannot_sample_the_next_clip() {
        let clips = [Vec4::new(0., 2., 1., 1.)];
        let names = ["walk".to_string()];
        assert!(Back::read(&Value::Null, &names, &clips).unwrap().is_none());
        let mut meta = json!({"frames":2,"backSocket":{"scale":1,"travel":1,
            "poses":[[0,0,0,0,0,0,1],[1,0,0,0,0,0,-1]]}});
        let back = Back::read(&meta, &names, &clips).unwrap().unwrap();
        assert_eq!(back.sample(clips[0], 0.5).translation.x, 0.5);
        assert_eq!(back.sample(clips[0], 1.).translation.x, 1.);
        meta["frames"] = json!(3);
        assert!(Back::read(&meta, &names, &clips).is_err());
    }
}
