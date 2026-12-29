//! Direct bakes share one set of animation keys across all draws of a part.
//! Keep both samples together: a GPU row number is not a stable id.
use bevy::{mesh::MeshTag, prelude::*, render::storage::ShaderBuffer};
mod keys;

// Response + Keys in pose.wesl, current then previous. No extra bind group.
type Pair = [[u32; 24]; 2];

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
    pub elevation: f32,
}

impl Response {
    fn row(self, tag: u32) -> [u32; 24] {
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
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
        ]
    }
}

#[derive(Component)]
pub(crate) struct PoseClock {
    pub tag: MeshTag,
    pub response: Response,
    /// Post-propagation torso load. Consumed once, independently of gait
    /// updates, so that a resting actor cannot retain a previous injury.
    pub(crate) strain: Vec3,
    pub(super) palette: u32,
    pub(super) score: super::score::Score,
    /// (clip, exact release key) for one observed shot. Kept across the
    /// outgoing blend only; never a new animation clock or a GPU slot.
    pub(crate) release: Option<(u32, f32)>,
    phase: f32,
    old_phase: f32,
    previous_tag: u32,
    previous: Response,
    previous_keys: Option<keys::Keys>,
}

impl PoseClock {
    pub(crate) fn strike(&self, now: f32, wrap: f32) -> Option<f32> {
        if let Some((clip, phase)) = self.release
            && clip == self.tag.value & 7
        {
            return Some(phase);
        }
        self.score.sample(self.tag.value, now, wrap)
    }

    fn outgoing(&self) -> u32 {
        let tag = self.tag.value;
        if let Some((clip, phase)) = self.release
            && (tag >> 6) & 7 == clip && tag & 7 != clip
        {
            // A cancelled follow-through must not blend the spent arrow
            // back into a hand. Round forward to the first empty bow.
            let old = (phase.max(0.62) * 31.).ceil() as u32;
            return (tag & !(31 << 9)) | (old.min(31) << 9);
        }
        self.score.outgoing(tag)
    }

    // Use the same outgoing phase, canter delay and crossfade as publish().
    pub(super) fn cloth_keys(
        &self,
        params: &super::VatParams,
        strike: Option<f32>,
        wall: f32,
    ) -> [u32; 8] {
        keys::sample(
            params,
            self.outgoing(),
            strike.map_or(0., |t| 1. + t),
            wall,
            false,
        )
    }

    pub(super) fn new(tag: MeshTag) -> Self {
        Self {
            palette: 0,
            score: default(),
            release: None,
            phase: 0.,
            old_phase: 0.,
            previous_tag: tag.value,
            tag,
            response: Response::default(),
            strain: Vec3::ZERO,
            previous: Response::default(),
            previous_keys: None,
        }
    }

    pub(super) fn issued(tag: MeshTag, id: u32, bake: &super::VatBake) -> Self {
        let mut pose = Self::new(tag);
        pose.score = super::score::Score::new(id, bake);
        pose
    }

    fn publish(
        &mut self,
        rows: &mut Vec<Pair>,
        paused: bool,
        direct: Option<(&super::VatParams, f32)>,
    ) -> u32 {
        let tag = self.outgoing();
        let strain = std::mem::take(&mut self.strain);
        let mut response = self.response;
        response.shoulder -= strain.x;
        response.focus -= strain.x * 0.18;
        response.pitch += strain.z;
        response.sink += strain.y;
        let old = std::mem::replace(&mut self.previous_tag, tag);
        let previous_phase = std::mem::replace(&mut self.old_phase, self.phase);
        let plain = previous_phase == 0.
            && self.phase == 0.
            && self.palette == 0
            && response == Response::default()
            && self.previous == Response::default();
        let plan = direct.map(|(params, time)| {
            let mut keys = keys::sample(params, tag, self.phase, time, plain);
            // The low nibble carries transition mode. Save the collar
            // angle in the unused upper half of the *same* history row.
            keys[7] |= ((response.elevation.clamp(0., 1.) * 65535.).round() as u32) << 16;
            keys
        });
        let last = std::mem::replace(&mut self.previous_keys, plan);
        if plain && plan.is_none() {
            return tag;
        }
        let index = rows.len() as u32;
        let mut current = response.row(tag);
        current[14] = self.palette;
        current[15] = self.phase.to_bits();
        if let Some(plan) = plan {
            current[16..].copy_from_slice(&plan);
        }
        let mut previous = if paused {
            current
        } else {
            self.previous.row(old)
        };
        // Both histories live together at this frame's palette index.
        previous[14] = self.palette;
        if !paused {
            previous[15] = previous_phase.to_bits();
            if plan.is_some() {
                if let Some(last) = last {
                    previous[16..].copy_from_slice(&last);
                } else {
                    // First appearance: there is no earlier vertex history.
                    previous = current;
                }
            }
        }
        rows.push([current, previous]);
        self.previous = response;
        INDIRECT | (index << 6) | (tag & 63)
    }
}

pub(super) fn setup(mut buffers: ResMut<Assets<ShaderBuffer>>) {
    buffers
        .insert(
            BUFFER.id(),
            ShaderBuffer::with_size((size_of::<Pair>() * 64) as u64, default()),
        )
        .expect("a UUID asset has no stale generation");
}

pub(super) fn gpu_time(playback: &super::Playback, time: &Time) -> f32 {
    let shift = playback.uniform(time.wrap_period());
    let raw = time.elapsed_secs_wrapped() * (1. - shift.x) + shift.y;
    raw.rem_euclid(time.wrap_period().as_secs_f32())
}

pub(super) fn publish(
    mut parts: Query<(
        &mut PoseClock,
        &mut MeshTag,
        &MeshMaterial3d<super::VatMaterial>,
    )>,
    materials: Res<Assets<super::VatMaterial>>,
    mut rows: Local<Vec<Pair>>,
    playback: Res<super::Playback>,
    mut buffers: ResMut<Assets<ShaderBuffer>>,
    time: Res<Time>,
) {
    let (now, wrap) = playback.clock(&time);
    rows.clear();
    // Use the same wrapped f32 clock and pause mapping as Bevy globals.
    // Score::sample intentionally keeps its pre-existing higher precision.
    let wall = gpu_time(&playback, &time);
    for (mut pose, mut gpu, material) in &mut parts {
        let key = pose.strike(now, wrap).map_or(0., |t| 1. + t);
        if pose.phase != key {
            pose.phase = key;
        }
        let direct = materials
            .get(material.id())
            .filter(|m| m.extension.direct)
            .map(|m| (&m.extension.params, wall));
        let value = pose.publish(&mut rows, playback.paused(), direct);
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
    fn a_spent_arrow_is_not_restored_by_tag_rounding_pause_or_a_turn_to_walk() {
        let mut clock = PoseClock::new(MeshTag::new(3));
        clock.release = Some((3, 0.62));
        for wall in [0., 0.02, 100., 3599.99] {
            assert_eq!(clock.strike(wall, 3600.), Some(0.62));
        }
        // Launch is interrupted by a walk; don't retime the outgoing
        // weapon with the actor's ordinary wind-up score.
        clock.tag = MeshTag::new(0xc000_0001 | (3 << 6) | (16 << 9));
        assert_eq!(clock.strike(0., 3600.), None);
        let prior = clock.outgoing();
        assert!(((prior >> 9) & 31) as f32 / 31. >= 0.62);
        assert_eq!((prior ^ clock.tag.value) & !(31 << 9), 0);
    }

    #[test]
    fn absorbing_a_blow_does_not_accumulate_on_or_erase_the_stride() {
        let mut clock = PoseClock::new(MeshTag::new(24));
        clock.response.pitch = 0.04;
        let mut rows = Vec::new();
        let load = Vec3::new(0.07, 0.022, -0.14);
        clock.strain = load;
        clock.publish(&mut rows, false, None);
        let loaded = rows[0][0];
        assert_eq!(f32::from_bits(loaded[4]), load.y);
        assert_eq!(f32::from_bits(loaded[1]), -load.x);
        assert!((f32::from_bits(loaded[3]) + 0.10).abs() < 1e-6);
        assert_eq!(clock.response.pitch, 0.04);
        clock.strain = load;
        clock.publish(&mut rows, true, None);
        assert_eq!(rows[1], [loaded, loaded]);
        clock.publish(&mut rows, false, None);
        assert_eq!(rows[2][1], loaded);
        assert_eq!(rows[2][0][4], 0);
        assert_eq!(f32::from_bits(rows[2][0][3]), 0.04);
    }

    #[test]
    fn direct_keys_follow_the_actor_not_its_previous_buffer_slot() {
        let mut p = super::super::VatParams {
            fps: 10.,
            clip_count: 1,
            ..default()
        };
        p.clips[0] = Vec4::new(7., 11., 1., 0.);
        let mut a = PoseClock::new(MeshTag::new(24));
        let mut b = PoseClock::new(MeshTag::new(32));
        let mut rows = Vec::new();
        a.response.elevation = 0.294;
        assert_eq!(a.publish(&mut rows, false, Some((&p, 0.1))), INDIRECT | 24);
        let first = rows[0][0];
        assert_eq!(first[16], 8);
        assert!(((first[23] >> 16) as f32 / 65535. - 0.294).abs() < 1e-5);
        a.response.elevation = 0.;
        assert_eq!(first, rows[0][1]);
        rows.clear();
        b.publish(&mut rows, false, Some((&p, 0.5)));
        a.publish(&mut rows, false, Some((&p, 0.3)));
        assert_eq!(rows[1][1], first);
        assert_eq!(rows[1][0][16], 10);
        assert_eq!(rows[1][0][23] >> 16, 0);
        a.response.elevation = 0.15;
        a.publish(&mut rows, true, Some((&p, 0.3)));
        assert_eq!(rows[2][0], rows[2][1]);
    }

    #[test]
    fn previous_pose_follows_its_owner_across_repacking_pause_and_landing() {
        let mut clock = PoseClock::new(MeshTag::new(0x0012_0018));
        let mut rows = Vec::new();
        clock.tag = MeshTag::new(0xc000_0019);
        clock.response.gear = -0.2;
        assert_eq!(clock.publish(&mut rows, false, None), INDIRECT | 25);
        assert_eq!(rows[0][1][0], 0x0012_0018);
        clock.response.gear = -0.3;
        assert_eq!(clock.publish(&mut rows, false, None), INDIRECT | 64 | 25);
        assert_eq!(rows[1][1], rows[0][0]);
        rows.clear();
        clock.publish(&mut rows, true, None);
        assert_eq!(rows[0][0], rows[0][1]);
        clock.tag = MeshTag::new(0x0000_121b);
        clock.response = Response::default();
        clock.publish(&mut rows, false, None);
        assert_eq!(rows[1][1][0], 0xc000_0019);
        assert_eq!(clock.publish(&mut rows, false, None), 0x0000_121b);
    }
}
