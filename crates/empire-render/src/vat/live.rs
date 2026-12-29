//! Form Study V2, game skeleton. Share the animation clock, not the
//! expensive solver. One palette per visible, close human, not per model
//! vertex or per soldier on the map. No extra draw or scene hierarchy.
mod bridle;
mod buckler;
mod clash;
mod contact;
mod drape;
mod exchange;
mod hooves;
mod rest;
mod room;
mod skin;
mod solve;
use super::{Playback, PoseClock, Response};
use bevy::{prelude::*, render::storage::ShaderBuffer};
pub(super) const BUFFER: Handle<ShaderBuffer> =
    bevy::asset::uuid_handle!("63a6f539-3eef-463b-b3c2-9b52e5a670e0");

#[derive(Clone, Copy)]
struct Bind {
    pelvis: Vec3,
    spine_02: Vec3,
    neck_01: Vec3,
    upperarm_l: Vec3,
    lowerarm_l: Vec3,
    hand_l: Vec3,
    thigh_l: Vec3,
    calf_l: Vec3,
    foot_l: Vec3,
    ball_l: Vec3,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Fit {
    Warden,
    Levy,
    Knight,
    Spear,
    Bow,
    Orchard,
    Indigo,
}

impl Fit {
    fn fitted(self) -> bool {
        matches!(self, Self::Warden | Self::Levy | Self::Knight)
    }

    fn worker(self) -> bool {
        matches!(self, Self::Indigo | Self::Orchard)
    }

    fn bind(self) -> Bind {
        let (b, scale) = match self {
            Self::Spear | Self::Warden | Self::Levy | Self::Knight => (rest::M, 0.50),
            Self::Bow => (rest::F, 0.50),
            Self::Indigo => (rest::F, 0.522),
            Self::Orchard => (rest::M, 0.522 * 1.06 * 0.936),
        };
        // The four outfits have lowered arms, narrower stances and
        // different shoe lasts. Preserve the master's joint lengths.
        let [x, z] = match self {
            Self::Spear | Self::Warden | Self::Levy | Self::Knight => [0.068, 0.012],
            Self::Bow => [0.060, 0.022],
            Self::Orchard => [0.051, -0.019],
            Self::Indigo => [0.046, -0.019],
        };
        let thigh = b.thigh_l * scale;
        let ankle = Vec3::new(x, b.foot_l.y * scale, z);
        let shoulder = b.upperarm_l * scale;
        let elbow = shoulder + Vec3::new(0.035, -b.upperarm_l.distance(b.lowerarm_l) * scale, 0.);
        let wrist = elbow + Vec3::new(0.020, -b.lowerarm_l.distance(b.hand_l) * scale, 0.035);
        Bind {
            pelvis: b.pelvis * scale,
            spine_02: b.spine_02 * scale,
            neck_01: b.neck_01 * scale,
            upperarm_l: shoulder,
            lowerarm_l: elbow,
            hand_l: wrist,
            thigh_l: thigh,
            calf_l: Vec3::new((thigh.x + x) * 0.5, b.calf_l.y * scale, b.calf_l.z * scale),
            foot_l: ankle,
            ball_l: ankle + (b.ball_l - b.foot_l) * scale,
        }
    }
}

// Sixteen joints and four local sole displacements (two per row).
const ROWS: usize = 18;
type Palette = [[f32; 8]; ROWS];
#[derive(Default)]
struct State {
    previous: Palette,
    contact: contact::Stance,
    guard: exchange::Guard,
    posture: room::Posture,
    fencer: clash::Fencer,
    reins: bridle::Reins,
    feet: [Option<Vec3>; 2],
    blend: f32,
    phase: f32,
    last: Vec3,
    last_turn: Quat,
    frame: u64,
}
#[derive(Component)]
pub(super) struct Subject {
    fit: Fit,
    state: Option<Box<State>>,
    gait: contact::Gait,
}

impl Subject {
    pub(super) fn new(fit: Fit, kind: &super::VatUnitKind) -> Self {
        Self {
            fit,
            state: None,
            gait: contact::Gait::new(kind),
        }
    }
}

pub(super) fn setup(mut buffers: ResMut<Assets<ShaderBuffer>>) {
    buffers
        .insert(
            BUFFER.id(),
            ShaderBuffer::with_size(size_of::<[Palette; 2]>() as u64, default()),
        )
        .expect("UUID palette");
}

fn smooth(a: f32, b: f32, t: f32) -> f32 {
    let u = ((t - a) / (b - a)).clamp(0., 1.);
    u * u * (3. - 2. * u)
}

#[derive(Default)]
pub(super) struct Batch {
    rows: Vec<[Palette; 2]>,
    floor: exchange::Floor,
    space: room::Space,
    ring: clash::Ring,
    frame: u64,
    last: usize,
}

// Matched captures keep the same contacts, sample rate and palette layout.
fn serial_riders() -> bool {
    static SERIAL: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *SERIAL.get_or_init(|| std::env::var("EMPIRE_LAB_SERIAL_RIDERS").as_deref() == Ok("1"))
}

pub(super) fn update(
    cameras: Query<(&Camera, &Projection, &GlobalTransform), With<Camera3d>>,
    roots: Query<(
        &Transform,
        Option<&crate::actors::ActorMark>,
        &InheritedVisibility,
    )>,
    mut parts: Query<(
        &ChildOf,
        &GlobalTransform,
        &mut Subject,
        &mut PoseClock,
        &MeshMaterial3d<super::VatMaterial>,
    )>,
    materials: Res<Assets<super::VatMaterial>>,
    (time, playback, reduced): (Res<Time>, Res<Playback>, Res<crate::ReducedEffects>),
    mut batch: Local<Batch>,
    mut buffers: ResMut<Assets<ShaderBuffer>>,
) {
    let Ok((camera, projection, view)) = cameras.single() else {
        return;
    };
    let pixels = super::formation::pixels_per_tile(camera, projection).unwrap_or_default();
    let detail = smooth(80., 123., pixels);
    batch.frame += 1;
    if detail == 0. && batch.last == 0 {
        return;
    }
    static TIMINGS: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    let start = TIMINGS
        .get_or_init(|| std::env::var_os("EMPIRE_RIDER_TIMINGS").is_some())
        .then(std::time::Instant::now);
    batch.rows.clear();
    let dt = (time.delta_secs() * playback.rate()).min(0.1);
    let now = playback.elapsed(time.elapsed()).as_secs_f32();
    let clip = camera.clip_from_view() * Mat4::from(view.affine().inverse());
    let (wall, wrap) = playback.clock(&time);
    // Paired frame-time tests use the same executable, including shaders.
    static PLAIN: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    let plain =
        *PLAIN.get_or_init(|| std::env::var("EMPIRE_LAB_PLAIN_GUARD").as_deref() == Ok("1"));
    let gpu_time = super::response::gpu_time(&playback, &time);
    batch.floor.begin();
    batch.ring.begin(dt);
    if detail > 0. && dt > 0. {
        for (parent, displayed, subject, clock, _) in &parts {
            let p = displayed.translation();
            let ndc = clip.transform_point3(p + Vec3::Y * 0.45);
            if ndc.x.abs() < 1.6
                && ndc.y.abs() < 2.0
                && let Ok((root, Some(mark), visible)) = roots.get(parent.parent())
                && visible.get()
                && mark.hp > 0
            {
                let saddle = (subject.fit == Fit::Knight).then(|| {
                    if plain {
                        return room::Saddle::default();
                    }
                    let pose = subject
                        .state
                        .as_ref()
                        .filter(|s| s.frame + 1 == batch.frame)
                        .map(|s| &s.previous);
                    room::Saddle::local(subject.gait.pacing(), pose).map(|v| p + root.rotation * v)
                });
                batch.floor.add(p, clock.tag.value, saddle);
            }
        }
    }
    for (parent, displayed, mut subject, mut clock, material) in &mut parts {
        let Ok((root, mark, visible)) = roots.get(parent.parent()) else {
            clock.palette = 0;
            subject.state = None;
            continue;
        };
        // The orthographic view is identical for the entire batch.
        let at = displayed.translation();
        let screen = clip.transform_point3(at + Vec3::Y * 0.45);
        if detail == 0. || screen.x.abs() > 1.35 || screen.y.abs() > 1.55 {
            if clock.palette != 0 {
                clock.palette = 0;
            }
            subject.state = None;
            continue;
        }
        let fit = subject.fit;
        let mut gait = subject.gait;
        gait.strike = clock.strike(wall, wrap);
        // Includes the final two-army clearance, unlike the selection root.
        let root = Transform {
            translation: at,
            ..*root
        };
        let state = subject.state.get_or_insert_with(default);
        let reset = state.frame + 1 != batch.frame
            || state.frame == 0
            || (dt > 0. && time.delta_secs() > 0.20)
            || root.translation.distance_squared(state.last) > 0.25;
        let horse = fit == Fit::Knight;
        let health = mark.filter(|m| visible.get() && m.hp > 0).map(|m| m.hp);
        let turn = if horse && !reset && dt > 0. {
            let q = state.last_turn.inverse() * root.rotation;
            q.y * q.w.signum() * 2. / dt
        } else {
            0.
        };
        let mantle = horse && drape::flexible(clock.score);
        let skirt = horse && !reduced.0 && drape::caparison(clock.score);
        let tail = if mantle || skirt {
            materials.get(material.id()).map(|m| {
                let (keys, lift) = if skirt {
                    (
                        [0; 8],
                        drape::pressure(&clock, m.extension.params.canter_lag),
                    )
                } else {
                    (
                        clock.cloth_keys(&m.extension.params, gait.strike, gpu_time),
                        [0; 4],
                    )
                };
                let velocity = if dt > 0. && !reset {
                    root.rotation.inverse() * (root.translation - state.last) / dt
                } else {
                    Vec3::ZERO
                };
                drape::Drive {
                    keys,
                    lift,
                    tag: clock.tag.value,
                    turn,
                    velocity,
                    at: root.translation.xz(),
                }
            })
        } else {
            None
        };
        let mut current = if dt == 0. && !reset {
            let mut pose = state.previous;
            for (i, row) in pose[..16].iter_mut().enumerate() {
                row[7] =
                    if !fit.fitted() && (i == 0 || (4..7).contains(&i) || (10..13).contains(&i)) {
                        detail * smooth(0., 1., state.blend)
                    } else {
                        detail
                    };
            }
            pose
        } else {
            state.solve(
                fit,
                &root,
                clock.tag.value,
                clock.response,
                now,
                dt,
                reset,
                detail,
            )
        };
        if dt > 0. || reset {
            // One visible neighbour lookup shared by the blade and bridle.
            let search = (clock.score.steel
                && gait.strike.is_some_and(|t| (0.18..0.90).contains(&t)))
                || (horse
                    && health.is_some()
                    && gait.strike.is_some());
            let armed = !plain && horse && health.is_some() && clock.score.steel && dt > 0.;
            let routing = armed && gait.strike.is_some_and(|t| (0.02..0.97).contains(&t));
            let Batch { floor, space, .. } = &mut *batch;
            space.clear();
            let opening = if search && dt > 0. {
                floor.opening(&root, clock.tag.value, routing.then_some(&mut *space))
            } else {
                None
            };
            state.guard.play(
                exchange::Frame {
                    opening,
                    tag: clock.tag.value,
                    mounted: fit == Fit::Knight,
                    score: clock.score,
                    dt,
                    reset,
                },
                gait.strike,
                &mut current,
            );
            state
                .contact
                .update(&root, gait, &clock, dt, reset, &mut current);
            if horse {
                state.reins.play(
                    bridle::Frame {
                        id: clock.score.id,
                        strain: clock.strain,
                        phase: gait.strike,
                        opening,
                        turn,
                        dt,
                        reset,
                        steel: clock.score.steel,
                        pacing: gait.pacing(),
                    },
                    &mut current,
                );
                if reset || !armed {
                    state.posture = default();
                }
                if armed {
                    if routing {
                        space.own(room::Saddle::local(gait.pacing(), Some(&current)));
                    }
                    state
                        .posture
                        .play(clock.score, gait.strike, dt, space, &mut current);
                }
            }
        }
        batch.ring.add(
            clash::Frame {
                root,
                tail,
                score: clock.score,
                side: (clock.tag.value >> 3) & 7,
                phase: gait.strike,
                pacing: gait.pacing(),
                mounted: horse,
                alive: health.is_some(),
                reset,
            },
            &mut current,
            &mut state.fencer,
        );
        let previous = if reset || dt == 0. {
            current
        } else {
            state.previous
        };
        // Active rows are written back once after the whole contact pass.
        // Never copy an intermediate 18-joint pose into next-frame history.
        if !batch.ring.active() || serial_riders() {
            state.previous = current;
        }
        state.frame = batch.frame;
        batch.rows.push([current, previous]);
        clock.palette = batch.rows.len() as u32;
    }
    let count = batch.rows.len();
    let contacts = start.map(|_| std::time::Instant::now());
    if count > 0 && batch.ring.active() {
        let Batch { ring, rows, .. } = &mut *batch;
        ring.solve(rows);
        // Pair contacts are resolved against a snapshot, never against
        // whichever neighbour happened to be visited first by the ECS.
        for (_, _, mut subject, clock, _) in &mut parts {
            if clock.palette != 0
                && let Some(s) = subject.state.as_mut()
            {
                let i = clock.palette as usize - 1;
                ring.finish(i, &mut s.fencer, &mut rows[i]);
                s.previous = rows[i][0];
            }
        }
    }
    if let (Some(t), Some(c)) = (start, contacts) {
        info!(target:"empire_client::render::diagnostics","EMPIRE_RIDER_COST rows={count} solve_us={} contacts_us={}",t.elapsed().as_micros(),c.elapsed().as_micros());
    }
    if (count == 0) != (batch.last == 0) {
        debug!(target:"empire_client::render::formation","form skeleton active={count} pixels_per_tile={pixels:.2}");
    }
    batch.last = count;
    if count > 0
        && let Some(mut buffer) = buffers.get_mut(BUFFER.id())
    {
        let capacity = buffer.buffer_size();
        buffer.clear();
        buffer.extend_from_slice(&batch.rows);
        let needed = buffer.buffer_size().next_power_of_two();
        buffer.resize_buffer(capacity.max(needed));
    }
}

#[test]
fn distance_fade_has_quiet_endpoints() {
    for (pixels, expected) in [(27., 0.), (80., 0.), (101.5, 0.5), (135., 1.)] {
        assert_eq!(smooth(80., 123., pixels), expected);
    }
}
