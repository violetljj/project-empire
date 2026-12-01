//! Native battlefield input reads the host's last published view and submits standard commands.
mod hotkeys;
mod keyboard;
mod order_echo;
mod pointer;
mod presentation;

#[cfg(test)]
mod tests;

use std::{
    collections::{BTreeSet, VecDeque},
    ops::{Deref, DerefMut},
    sync::{Arc, Weak},
};

use bevy::{
    camera::RenderTarget,
    ecs::system::SystemParam,
    prelude::*,
    window::{CursorIcon, PrimaryWindow, SystemCursorIcon, WindowRef},
};
use empire_contracts::generated::SimCommand;
use empire_host::hud::{HudTarget, IdleSelection};
use empire_host::input::{
    BattlefieldContext as HostContext, BuildRequest, Modifiers, Placement,
    Selection as HostSelection, WallCrews, frame, orders, picking,
    picking::{PickGrid, ScreenProjection, ScreenRect, ViewRay},
    selection_orders::PendingRemoval,
    targeting,
};

use crate::host::{HostRuntime, HostSettings, runner::WorldView, view::ViewSample};

pub use empire_host::input::{BattlefieldCursor, BuildPreview, TargetOrder};
pub use hotkeys::{BattlefieldBindings, BattlefieldUiShortcut};
pub(crate) use order_echo::{ORDER_ECHO_LIMIT, OrderEchoMode, PendingOrderEcho};
use pointer::Pointer;
pub use presentation::{InputPresentation, InputPresentationReady, OrderEcho, OrderEchoKind};

/// Bevy resource for the current local seat's input context.
#[derive(Default, Resource)]
pub struct BattlefieldContext(HostContext);

impl Deref for BattlefieldContext {
    type Target = HostContext;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl DerefMut for BattlefieldContext {
    fn deref_mut(&mut self) -> &mut Self::Target {
        &mut self.0
    }
}

/// Bevy resource for the selection, including groups and the active subgroup.
#[derive(Default, Resource)]
pub struct Selection(HostSelection);

impl Deref for Selection {
    type Target = HostSelection;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl DerefMut for Selection {
    fn deref_mut(&mut self) -> &mut Self::Target {
        &mut self.0
    }
}

pub struct InputPlugin;

impl Plugin for InputPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<BattlefieldContext>()
            .init_resource::<BattlefieldBindings>()
            .init_resource::<BattlefieldFocus>()
            .init_resource::<BattlefieldInput>()
            .init_resource::<Selection>()
            .init_resource::<InputPresentation>()
            .add_message::<BattlefieldUiShortcut>()
            .add_systems(
                Update,
                (
                    read_battlefield,
                    apply_camera_motion,
                    presentation::publish.in_set(InputPresentationReady),
                )
                    .chain(),
            );
    }
}

/// WebView sets these flags on focus transitions and when its UI consumes pointer input.
#[derive(Default, Resource)]
pub struct BattlefieldFocus {
    pub keyboard: bool,
    pub pointer: bool,
}

/// Add to the battlefield camera when more than one active 3D camera targets the window.
#[derive(Component)]
pub struct BattlefieldCamera;

#[derive(Default, Resource)]
pub struct BattlefieldInput {
    pub cursor: BattlefieldCursor,
    pub hovered: Option<u32>,
    pub marquee: Option<Rect>,
    pub formation_line: Option<(Vec2, Vec2)>,
    pub target_order: TargetOrder,
    placement: Placement,
    pointer: Pointer,
    pick_grid: PickGrid,
    sample_identity: Option<(Weak<WorldView>, Weak<WorldView>, u32)>,
    patrol: BTreeSet<u32>,
    wall_crews: WallCrews,
    camera_motion: CameraMotion,
    pending_idle_selection: VecDeque<IdleSelection>,
    pending_removal: PendingRemoval,
    paused: Option<bool>,
    external_cursor: bool,
}

#[allow(
    dead_code,
    reason = "Placement and targeting entry points are consumed by the desktop HUD and renderer"
)]
impl BattlefieldInput {
    pub fn start_building(&mut self, def_id: String) {
        self.cancel_order();
        self.placement.start(BuildRequest::Construct(def_id));
    }

    pub fn start_landmark(&mut self, def_id: String, advance: SimCommand) {
        self.cancel_order();
        self.placement
            .start(BuildRequest::Landmark { def_id, advance });
    }

    pub fn start_targeting(&mut self, target: impl Into<HudTarget>) {
        match target.into() {
            HudTarget::Order(mode) => {
                self.cancel_order();
                self.target_order = mode;
            }
            HudTarget::SelectIdle(kind) => self.pending_idle_selection.push_back(kind),
        }
    }

    fn focus_next_idle(&mut self, selection: &mut Selection, view: &InputView<'_>, tag: &str) {
        if selection.select_next_idle(&view.frame, |actor| {
            actor.tags(tag) || (tag == "scout" && actor.def_id == "eagle_scout")
        }) {
            self.camera_motion.focus = selection.center(view.sample);
        }
    }

    /// The camera the battlefield is read through this frame (the HUD minimap draws its footprint).
    pub fn camera(&self) -> Option<Entity> {
        self.camera_motion.camera
    }

    /// Centres the battlefield camera on a ground point (the HUD minimap's jump).
    pub fn focus_on(&mut self, point: Vec3) {
        self.camera_motion.focus = Some(point);
    }

    pub fn pending_build(&self) -> Option<&str> {
        self.placement.request.as_ref().map(BuildRequest::def_id)
    }

    pub fn build_preview(&self) -> &[BuildPreview] {
        &self.placement.preview
    }

    fn cancel_order(&mut self) -> bool {
        let had_order =
            self.placement.request.is_some() || self.target_order != TargetOrder::Context;
        self.placement.cancel();
        self.target_order = TargetOrder::Context;
        self.patrol.clear();
        had_order
    }

    fn capture_pointer(&mut self) {
        self.pointer.clear();
        self.placement.clear_drag();
        self.placement.preview.clear();
        self.marquee = None;
        self.formation_line = None;
        self.hovered = None;
        self.cursor = BattlefieldCursor::Default;
    }

    fn submit(&mut self, host: &HostRuntime, commands: Vec<SimCommand>) {
        self.submit_orders(host, commands, OrderEchoMode::Command);
    }

    fn submit_orders(
        &mut self,
        host: &HostRuntime,
        commands: Vec<SimCommand>,
        mode: OrderEchoMode,
    ) {
        for (index, command) in commands.into_iter().enumerate() {
            self.wall_crews.cancel_for_command(&command);
            // Patrol is a player-selected outbound destination and an automatically queued return.
            let echo = if mode == OrderEchoMode::Patrol && index > 0 {
                OrderEchoMode::FollowUp
            } else {
                mode
            };
            let _ = host.submit_with_echo(command, echo);
        }
    }
}

#[derive(Default)]
struct CameraMotion {
    camera: Option<Entity>,
    focus: Option<Vec3>,
    translate: Vec3,
}

#[derive(SystemParam)]
struct DeviceInput<'w> {
    keys: Res<'w, ButtonInput<KeyCode>>,
    buttons: Res<'w, ButtonInput<MouseButton>>,
    time: Res<'w, Time<Real>>,
    focus: Res<'w, BattlefieldFocus>,
    bindings: Res<'w, BattlefieldBindings>,
}

#[derive(SystemParam)]
struct BattlefieldState<'w> {
    host: Option<Res<'w, HostRuntime>>,
    host_settings: Option<Res<'w, HostSettings>>,
    context: Res<'w, BattlefieldContext>,
    input: ResMut<'w, BattlefieldInput>,
    selection: ResMut<'w, Selection>,
    ui: MessageWriter<'w, BattlefieldUiShortcut>,
}

type Cameras<'w, 's> = Query<
    'w,
    's,
    (
        Entity,
        &'static Camera,
        &'static GlobalTransform,
        &'static RenderTarget,
        Has<BattlefieldCamera>,
    ),
    With<Camera3d>,
>;

fn read_battlefield(
    device: DeviceInput,
    mut state: BattlefieldState,
    windows: Query<(Entity, &Window), With<PrimaryWindow>>,
    cameras: Cameras,
    mut commands: Commands,
) {
    let Some(host) = state.host.as_deref() else {
        state.input.pending_idle_selection.clear();
        state.input.capture_pointer();
        return;
    };
    let Ok((window_entity, window)) = windows.single() else {
        state.input.capture_pointer();
        return;
    };
    let Some((entity, camera, pose, _, _)) = cameras
        .iter()
        .filter(|(_, camera, _, target, _)| {
            camera.is_active
                && match target {
                    RenderTarget::Window(WindowRef::Primary) => true,
                    RenderTarget::Window(WindowRef::Entity(id)) => *id == window_entity,
                    _ => false,
                }
        })
        .max_by_key(|(entity, camera, _, _, explicit)| (*explicit, camera.order, entity.index()))
    else {
        state.input.capture_pointer();
        return;
    };
    let Some(projection) = screen_projection(camera, pose) else {
        state.input.capture_pointer();
        return;
    };
    let input = &mut *state.input;
    input.camera_motion.camera = Some(entity);
    let old_cursor = input.cursor;
    let sample = host.sample_view();
    let frame = frame::Frame::new(&sample.current, &state.context);
    let new_view = input
        .sample_identity
        .as_ref()
        .is_none_or(|(previous, current, _)| {
            previous.as_ptr() != Arc::as_ptr(&sample.previous)
                || current.as_ptr() != Arc::as_ptr(&sample.current)
        });
    if new_view || state.context.is_changed() {
        input.pick_grid.rebuild(&sample, |entity| {
            let actor = frame.entity(entity);
            actor.live().then(|| actor.shape())
        });
        if new_view {
            if input
                .sample_identity
                .as_ref()
                .is_some_and(|(_, _, tick)| *tick >= sample.current.tick)
            {
                *state.selection = Selection::default();
                input.wall_crews.clear();
                input.cancel_order();
                input.pending_idle_selection.clear();
                input.pending_removal.clear();
                input.paused = None;
            }
            input.sample_identity = Some((
                Arc::downgrade(&sample.previous),
                Arc::downgrade(&sample.current),
                sample.current.tick,
            ));
            state.selection.retain_live(&frame);
            if frame.can_submit() {
                for command in input.wall_crews.advance(&frame) {
                    let _ = host.submit_with_echo(command, OrderEchoMode::FollowUp);
                }
            }
        }
    }
    let view = InputView {
        sample: &sample,
        projection: &projection,
        frame,
        camera,
        pose,
        modifiers: hotkeys::pressed_modifiers(&device.keys),
        now: device.time.elapsed_secs_f64(),
    };
    if view.frame.can_submit() {
        while let Some(kind) = input.pending_idle_selection.pop_front() {
            input.focus_next_idle(&mut state.selection, &view, kind.tag());
        }
    } else {
        input.pending_idle_selection.clear();
    }
    if window.focused && !device.focus.keyboard {
        keyboard::handle(
            input,
            &mut state.selection,
            &view,
            &device,
            host,
            state.host_settings.as_deref(),
            &mut state.ui,
        );
    }
    if window.focused && !device.focus.pointer {
        if let Some(point) = window.cursor_position() {
            if projection.viewport.contains(point) || input.pointer.active() {
                pointer::handle(
                    input,
                    &mut state.selection,
                    &view,
                    host,
                    &device.buttons,
                    point,
                );
            } else {
                input.capture_pointer();
            }
        } else {
            input.capture_pointer();
        }
    } else {
        input.capture_pointer();
    }
    // Let WebView own the system cursor while the pointer is over its surface.
    if device.focus.pointer {
        input.external_cursor = true;
    } else if std::mem::take(&mut input.external_cursor) || old_cursor != input.cursor {
        commands
            .entity(window_entity)
            .insert(CursorIcon::from(system_cursor(input.cursor)));
    }
}

fn screen_projection(camera: &Camera, pose: &GlobalTransform) -> Option<ScreenProjection> {
    let viewport = camera.logical_viewport_rect()?;
    Some(ScreenProjection::new(
        camera.clip_from_view() * Mat4::from(pose.affine().inverse()),
        ScreenRect {
            min: viewport.min,
            max: viewport.max,
        },
    ))
}

fn view_ray(ray: Ray3d) -> ViewRay {
    ViewRay::new(ray.origin, *ray.direction)
}

fn system_cursor(cursor: BattlefieldCursor) -> SystemCursorIcon {
    use BattlefieldCursor as C;
    match cursor {
        C::Default => SystemCursorIcon::Default,
        C::Pan => SystemCursorIcon::Grabbing,
        C::Attack | C::CounterAttack | C::Rally | C::Flare => SystemCursorIcon::Crosshair,
        C::Invalid => SystemCursorIcon::NotAllowed,
        _ => SystemCursorIcon::Pointer,
    }
}

struct InputView<'a> {
    sample: &'a ViewSample,
    frame: frame::Frame<'a>,
    projection: &'a ScreenProjection,
    camera: &'a Camera,
    pose: &'a GlobalTransform,
    modifiers: Modifiers,
    now: f64,
}

impl InputView<'_> {
    fn ray(&self, point: Vec2) -> Option<ViewRay> {
        self.camera
            .viewport_to_world(self.pose, point)
            .ok()
            .map(view_ray)
    }

    fn ground(&self, point: Vec2) -> Option<Vec3> {
        let ray = self.ray(point)?;
        self.frame
            .terrain_hit(ray)
            .or_else(|| picking::plane_hit(ray, 0.0))
    }
}

fn apply_camera_motion(
    mut input: ResMut<BattlefieldInput>,
    mut cameras: Query<
        (&Camera, &GlobalTransform, &mut Transform, Option<&ChildOf>),
        With<Camera3d>,
    >,
    parents: Query<&GlobalTransform>,
) {
    if input.camera_motion.focus.is_none() && input.camera_motion.translate == Vec3::ZERO {
        return;
    }
    let CameraMotion {
        camera,
        focus,
        translate,
    } = std::mem::take(&mut input.camera_motion);
    let Some((camera, pose, mut transform, parent)) =
        camera.and_then(|entity| cameras.get_mut(entity).ok())
    else {
        return;
    };
    let offset = if let Some(target) = focus {
        camera
            .logical_viewport_rect()
            .and_then(|rect| camera.viewport_to_world(pose, rect.center()).ok())
            .and_then(|ray| picking::plane_hit(view_ray(ray), target.y))
            .map_or(Vec3::ZERO, |center| target - center)
    } else {
        Vec3::ZERO
    };
    let delta = offset + translate;
    transform.translation += parent
        .and_then(|parent| parents.get(parent.parent()).ok())
        .map_or(delta, |parent| {
            parent.affine().inverse().transform_vector3(delta)
        });
}
