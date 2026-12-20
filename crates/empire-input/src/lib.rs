//! Native battlefield input reads the host's last published view and submits standard commands.
mod cursor;
mod hotkeys;
mod keyboard;
mod pointer;
mod presentation;
mod zoom;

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
    input::mouse::{MouseScrollUnit, MouseWheel},
    prelude::*,
    window::{PrimaryWindow, WindowEvent, WindowRef},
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

use empire_client_core::{HostRuntime, OrderEchoMode};
use empire_host::{runner::WorldView, view::ViewSample};

pub use empire_client_core::{InputPresentation, InputPresentationReady, OrderEcho, OrderEchoKind};
pub use empire_host::input::{BattlefieldCursor, BuildPreview, TargetOrder};
pub use hotkeys::{BattlefieldBindings, BattlefieldUiShortcut};
use pointer::Pointer;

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
            .insert_resource(ProbeWindowFocus(
                std::env::var("EMPIRE_PROBE_INPUT").as_deref() == Ok("1"),
            ))
            .init_resource::<BattlefieldInput>()
            .init_resource::<Selection>()
            .init_resource::<InputPresentation>()
            .add_message::<WindowEvent>()
            .add_message::<MouseWheel>()
            .add_message::<BattlefieldUiShortcut>()
            .add_systems(Startup, cursor::load)
            .add_systems(Update, cursor::apply.after(read_battlefield))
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
    /// A sheet (menu, help, archive) covers the battlefield: only dismissal shortcuts get through.
    pub modal: bool,
    /// A non-modal HUD layer should consume Cancel before a battlefield order or selection.
    pub dismiss_layer: bool,
    /// Physical client coordinates from a platform that intercepts pointer messages.
    pub cursor_pixels: Option<Vec2>,
}

/// Desktop-probe posts input to a background window without activating it.
#[derive(Resource)]
struct ProbeWindowFocus(bool);

/// Add to the battlefield camera when more than one active 3D camera targets the window.
#[derive(Component)]
pub struct BattlefieldCamera;

// These messages can arrive together between frames. A minimap order
// immediately following a roster click must use the narrowed selection.
enum OverlayRequest {
    Idle(IdleSelection),
    Narrow(u32),
    Move(Vec2, Option<bool>),
}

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
    overlay_requests: VecDeque<OverlayRequest>,
    pending_removal: PendingRemoval,
}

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

    pub fn start_unpacking(&mut self, entity_id: u32, def_id: String) {
        self.cancel_order();
        self.placement
            .start(BuildRequest::UnpackCamp { entity_id, def_id });
    }

    pub fn start_targeting(&mut self, target: impl Into<HudTarget>) {
        match target.into() {
            HudTarget::Order(mode) => {
                self.cancel_order();
                self.target_order = mode;
            }
            HudTarget::SelectIdle(kind) => {
                self.overlay_requests.push_back(OverlayRequest::Idle(kind))
            }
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

    pub fn move_from_minimap(&mut self, tile: Vec2, queued: Option<bool>) {
        self.overlay_requests
            .push_back(OverlayRequest::Move(tile, queued));
    }

    pub fn narrow_selection(&mut self, anchor: u32) {
        self.overlay_requests
            .push_back(OverlayRequest::Narrow(anchor));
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
    zoom: zoom::Zoom,
}

#[derive(SystemParam)]
struct DeviceInput<'w> {
    keys: Res<'w, ButtonInput<KeyCode>>,
    buttons: Res<'w, ButtonInput<MouseButton>>,
    time: Res<'w, Time<Real>>,
    focus: Res<'w, BattlefieldFocus>,
    probe_focus: Res<'w, ProbeWindowFocus>,
    bindings: Res<'w, BattlefieldBindings>,
}

#[derive(SystemParam)]
struct BattlefieldState<'w> {
    host: Option<Res<'w, HostRuntime>>,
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
    mut wheel: MessageReader<MouseWheel>,
    mut events: MessageReader<WindowEvent>,
) {
    let primary = windows.single().ok();
    state
        .input
        .pointer
        .read_edges(primary.map(|(id, _)| id), events.read());
    let wheel_steps = wheel
        .read()
        .filter(|event| primary.is_some_and(|(window, _)| event.window == window))
        .map(|event| match event.unit {
            MouseScrollUnit::Line => event.y,
            MouseScrollUnit::Pixel => event.y / 100.0,
        })
        .sum();
    let Some(host) = state.host.as_deref() else {
        state.input.camera_motion = CameraMotion::default();
        state.input.overlay_requests.clear();
        state.input.capture_pointer();
        return;
    };
    let Some((window_entity, window)) = primary else {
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
    if input.camera_motion.camera != Some(entity) {
        input.camera_motion.zoom = zoom::Zoom::default();
    }
    input.camera_motion.camera = Some(entity);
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
            // Pause, speed and notices can replace only the current view.
            // A load replaces both views, even when restoring the same tick.
            if input
                .sample_identity
                .as_ref()
                .is_some_and(|(previous, _, tick)| {
                    *tick > sample.current.tick
                        || (*tick == sample.current.tick
                            && previous.as_ptr() != Arc::as_ptr(&sample.previous))
                })
            {
                *state.selection = Selection::default();
                input.wall_crews.clear();
                input.cancel_order();
                input.overlay_requests.clear();
                input.pending_removal.clear();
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
        while let Some(request) = input.overlay_requests.pop_front() {
            match request {
                OverlayRequest::Idle(kind) => {
                    input.focus_next_idle(&mut state.selection, &view, kind.tag());
                }
                OverlayRequest::Narrow(anchor) => {
                    if state.selection.narrow_to(anchor, &view.frame) {
                        input.cancel_order();
                        input.pending_removal.clear();
                    }
                }
                OverlayRequest::Move(tile, queued) => {
                    if let Some(command) = targeting::minimap_move(
                        &view.frame,
                        &state.selection,
                        tile,
                        queued.unwrap_or(view.modifiers.shift),
                    ) {
                        input.submit(host, vec![command]);
                    }
                }
            }
        }
    } else {
        input.overlay_requests.clear();
    }
    let window_focused = window.focused || device.probe_focus.0;
    if window_focused && !device.focus.keyboard && device.focus.modal {
        keyboard::handle_modal(&view, &device, &mut state.ui);
    } else if window_focused && !device.focus.keyboard {
        keyboard::handle(
            input,
            &mut state.selection,
            &view,
            &device,
            host,
            &mut state.ui,
        );
    }
    if window_focused {
        let keys = if device.focus.keyboard || device.focus.modal {
            Vec2::ZERO
        } else {
            keyboard::pan_axes(&view, &device)
        };
        let edges = if device.focus.pointer || device.focus.modal {
            Vec2::ZERO
        } else {
            device
                .focus
                .cursor_pixels
                .or_else(|| window.physical_cursor_position())
                .map_or(Vec2::ZERO, |cursor| {
                    edge_pan_axes(
                        cursor,
                        UVec2::new(window.physical_width(), window.physical_height()).as_vec2(),
                    )
                })
        };
        pan_camera(input, &view, keys + edges, device.time.delta_secs());
    }
    if window_focused && !device.focus.pointer && !device.focus.modal {
        // Use the native release/drag sample for picking, too. Winit's last cursor may
        // already have crossed into the HUD (CursorLeft) in the same event batch.
        let cursor = device
            .focus
            .cursor_pixels
            .map(|p| p / window.scale_factor())
            .or_else(|| window.cursor_position());
        if let Some(point) = cursor.filter(|&point| projection.viewport.contains(point)) {
            input.camera_motion.zoom.request(wheel_steps, Some(point));
        }
        let cursor = cursor.or_else(|| input.pointer.released_at(&device.buttons));
        if let Some(point) = cursor {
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
}

fn edge_pan_axes(cursor: Vec2, size: Vec2) -> Vec2 {
    if cursor.cmplt(Vec2::ZERO).any() || cursor.cmpge(size).any() {
        return Vec2::ZERO;
    }
    let edge = |position: f32, extent: f32| {
        let near = position <= 10.0;
        let far = extent - position <= 10.0;
        f32::from(u8::from(far)) - f32::from(u8::from(near))
    };
    Vec2::new(edge(cursor.x, size.x), edge(cursor.y, size.y))
}

fn pan_camera(input: &mut BattlefieldInput, view: &InputView<'_>, axes: Vec2, dt: f32) {
    if axes != Vec2::ZERO {
        let axes = axes.clamp(-Vec2::ONE, Vec2::ONE);
        let forward = *view.pose.forward();
        let right = *view.pose.right();
        let pan = Vec3::new(right.x, 0.0, right.z).normalize_or_zero() * axes.x
            - Vec3::new(forward.x, 0.0, forward.z).normalize_or_zero() * axes.y;
        input.camera_motion.translate += pan.normalize_or_zero() * zoom::pan_speed(view.camera) * dt;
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

type MotionCameras<'w, 's> = Query<
    'w,
    's,
    (
        &'static Camera,
        &'static GlobalTransform,
        &'static mut Transform,
        &'static mut Projection,
        Option<&'static ChildOf>,
    ),
    With<Camera3d>,
>;

fn apply_camera_motion(
    mut input: ResMut<BattlefieldInput>,
    time: Res<Time<Real>>,
    mut cameras: MotionCameras,
    parents: Query<&GlobalTransform>,
) {
    let motion = &mut input.camera_motion;
    if motion.focus.is_none() && motion.translate == Vec3::ZERO && !motion.zoom.active() {
        return;
    }
    let focus = motion.focus.take();
    let translate = std::mem::take(&mut motion.translate);
    let Some((camera, pose, mut transform, mut projection, parent)) = motion
        .camera
        .and_then(|entity| cameras.get_mut(entity).ok())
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
    let delta = offset
        + translate
        + motion
            .zoom
            .advance(camera, pose, &mut projection, time.delta_secs());
    if delta == Vec3::ZERO {
        return;
    }
    transform.translation += parent
        .and_then(|parent| parents.get(parent.parent()).ok())
        .map_or(delta, |parent| {
            parent.affine().inverse().transform_vector3(delta)
        });
}
