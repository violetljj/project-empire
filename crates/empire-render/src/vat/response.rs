//! Only a transient (a launch, pivot or recovery) needs more than the ordinary
//! VAT tag. Keep both samples together: a GPU row number is not a stable id.
use bevy::{mesh::MeshTag, prelude::*, render::storage::ShaderBuffer};

pub(super) const BUFFER: Handle<ShaderBuffer> =
    bevy::asset::uuid_handle!("a8d6b152-f14a-45eb-b72a-b9b9e3661b6f");
// Between the last wall-clock tick (180003 << 14) and the stride tags (0xc...).
const INDIRECT: u32 = 0xb000_0000;

#[derive(Clone, Copy, Default, PartialEq)]
pub(crate) struct Response {
    pub shoulder: f32,
    pub gear: f32,
    pub pitch: f32,
    pub sink: f32,
    pub brace: f32,
    pub offset: Vec2,
    pub grade: Vec4,
    pub focus: f32,
    pub pivot: f32,
    pub load: f32,
}

impl Response {
    fn row(self, tag: u32) -> [u32; 16] {
        [
            tag,
            self.shoulder.to_bits(),
            self.gear.to_bits(),
            self.pitch.to_bits(),
            self.sink.to_bits(),
            self.brace.to_bits(),
            self.offset.x.to_bits(),
            self.offset.y.to_bits(),
            self.grade.x.to_bits(),
            self.grade.y.to_bits(),
            self.grade.z.to_bits(),
            self.grade.w.to_bits(),
            self.focus.to_bits(),
            self.pivot.to_bits(),
            0,
            0,
        ]
    }
}

#[derive(Component)]
pub(crate) struct PoseClock {
    pub tag: MeshTag,
    pub response: Response,
    pub(super) palette: u32,
    pub(super) score: super::score::Score,
    phase: f32,
    old_phase: f32,
    previous_tag: u32,
    previous: Response,
}

impl PoseClock {
    pub(super) fn new(tag: MeshTag) -> Self {
        Self {
            palette: 0,
            score: default(),
            phase: 0.,
            old_phase: 0.,
            previous_tag: tag.value,
            tag,
            response: Response::default(),
            previous: Response::default(),
        }
    }

    pub(super) fn issued(tag: MeshTag, id: u32, bake: &super::VatBake) -> Self {
        let mut pose = Self::new(tag);
        pose.score = super::score::Score::new(id, bake);
        pose
    }

    fn publish(&mut self, rows: &mut Vec<[[u32; 16]; 2]>, paused: bool) -> u32 {
        let tag = self.score.outgoing(self.tag.value);
        let old = std::mem::replace(&mut self.previous_tag, tag);
        let previous_phase = std::mem::replace(&mut self.old_phase, self.phase);
        if previous_phase == 0.
            && self.phase == 0.
            && self.palette == 0
            && self.response == Response::default()
            && self.previous == Response::default()
        {
            return tag;
        }
        let index = rows.len() as u32;
        let mut current = self.response.row(tag);
        current[14] = self.palette;
        current[15] = self.phase.to_bits();
        let mut previous = if paused {
            current
        } else {
            self.previous.row(old)
        };
        // Both histories live together at this frame's palette index.
        previous[14] = self.palette;
        if !paused {
            previous[15] = previous_phase.to_bits();
        }
        rows.push([current, previous]);
        self.previous = self.response;
        INDIRECT | (index << 6) | (tag & 63)
    }
}

pub(super) fn setup(mut buffers: ResMut<Assets<ShaderBuffer>>) {
    buffers
        .insert(BUFFER.id(), ShaderBuffer::with_size(128 * 64, default()))
        .expect("a UUID asset has no stale generation");
}

pub(super) fn publish(
    mut parts: Query<(&mut PoseClock, &mut MeshTag)>,
    mut rows: Local<Vec<[[u32; 16]; 2]>>,
    playback: Res<super::Playback>,
    mut buffers: ResMut<Assets<ShaderBuffer>>,
    time: Res<Time>,
) {
    let wrap = time.wrap_period().as_secs_f32();
    let now = playback
        .elapsed(time.elapsed())
        .as_secs_f64()
        .rem_euclid(wrap as f64) as f32;
    rows.clear();
    for (mut pose, mut gpu) in &mut parts {
        let key = pose
            .score
            .sample(pose.tag.value, now, wrap)
            .map_or(0., |t| 1. + t);
        if pose.phase != key {
            pose.phase = key;
        }
        let value = pose.publish(&mut rows, playback.paused());
        if gpu.value != value {
            *gpu = MeshTag::new(value);
        }
    }
    if !rows.is_empty()
        && let Some(mut buffer) = buffers.get_mut(BUFFER.id())
    {
        // Retain GPU capacity so a change in headcount doesn't invalidate
        // material bind groups. Upload only the live prefix.
        let capacity = buffer.buffer_size();
        buffer.clear();
        buffer.extend_from_slice(&rows);
        let needed = buffer.buffer_size().next_power_of_two();
        buffer.resize_buffer(capacity.max(needed));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn previous_pose_follows_its_owner_across_repacking_pause_and_landing() {
        let mut clock = PoseClock::new(MeshTag::new(0x0012_0018));
        let mut rows = Vec::new();
        clock.tag = MeshTag::new(0xc000_0019);
        clock.response.gear = -0.2;
        assert_eq!(clock.publish(&mut rows, false), INDIRECT | 25);
        assert_eq!(rows[0][1][0], 0x0012_0018);
        clock.response.gear = -0.3;
        assert_eq!(clock.publish(&mut rows, false), INDIRECT | 64 | 25);
        assert_eq!(rows[1][1], rows[0][0]);
        rows.clear();
        clock.publish(&mut rows, true);
        assert_eq!(rows[0][0], rows[0][1]);
        clock.tag = MeshTag::new(0x0000_121b);
        clock.response = Response::default();
        clock.publish(&mut rows, false);
        assert_eq!(rows[1][1][0], 0xc000_0019);
        assert_eq!(clock.publish(&mut rows, false), 0x0000_121b);
    }
}
