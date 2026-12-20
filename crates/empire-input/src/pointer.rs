use bevy::{input::ButtonState, prelude::*, window::WindowEvent};

use empire_client_core::HostRuntime;

use super::{
    BattlefieldCursor, BattlefieldInput, InputView, Selection, TargetOrder,
    orders::{context_orders, cursor},
    picking::{ScreenRect, milli, plane_hit},
    targeting::{FormationLine, formation_members, target_orders, within_map},
};

#[derive(Default)]
pub(super) struct Pointer {
    primary: Option<Primary>,
    right: Option<RightPress>,
    middle: Option<Vec2>,
    cursor: Option<Vec2>,
    left_down: Option<Vec2>,
    left_up: Option<Vec2>,
    right_up: Option<Vec2>,
}

impl Pointer {
    // ButtonInput knows which edges occurred, but Window holds only the final cursor.
    // Keep the actual corners even when a whole drag arrives between rendered frames.
    pub fn read_edges<'a>(
        &mut self,
        window: Option<Entity>,
        events: impl Iterator<Item = &'a WindowEvent>,
    ) {
        self.left_down = None;
        self.left_up = None;
        self.right_up = None;
        for event in events {
            match event {
                WindowEvent::CursorMoved(e) if Some(e.window) == window => {
                    self.cursor = Some(e.position);
                }
                WindowEvent::CursorLeft(e) if Some(e.window) == window => self.cursor = None,
                WindowEvent::WindowFocused(e) if Some(e.window) == window && !e.focused => {
                    self.clear();
                }
                WindowEvent::MouseButtonInput(e)
                    if Some(e.window) == window
                        && e.button == MouseButton::Right
                        && e.state == ButtonState::Released =>
                {
                    self.right_up = self.cursor;
                }
                WindowEvent::MouseButtonInput(e)
                    if Some(e.window) == window && e.button == MouseButton::Left =>
                {
                    match e.state {
                        ButtonState::Pressed => self.left_down = self.cursor,
                        ButtonState::Released => self.left_up = self.cursor,
                    }
                    trace!("selection {:?} at {:?}", e.state, self.cursor);
                }
                _ => {}
            }
        }
    }

    // A release followed by CursorLeft in the same update is still a valid
    // command. Leaving before release (or losing focus) records no endpoint.
    pub fn released_at(&self, buttons: &ButtonInput<MouseButton>) -> Option<Vec2> {
        if buttons.just_released(MouseButton::Right) {
            self.right_up
        } else if buttons.just_released(MouseButton::Left) {
            self.left_up
        } else {
            None
        }
    }

    pub fn active(&self) -> bool {
        self.primary.is_some() || self.right.is_some() || self.middle.is_some()
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }
}

enum Primary {
    Placement,
    Select {
        start: Vec2,
        hit: Option<u32>,
        boxed: bool,
    },
}

struct RightPress {
    start: Vec2,
    last: Vec2,
    ground: Option<Vec3>,
    hit: Option<u32>,
    shift: bool,
    cancelled: bool,
    moved: bool,
    attack: bool,
    line_members: Vec<u32>,
}

pub(super) fn handle(
    input: &mut BattlefieldInput,
    selection: &mut Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    buttons: &ButtonInput<MouseButton>,
    screen: Vec2,
) {
    let frame = &view.frame;
    let hit = view
        .ray(screen)
        .and_then(|ray| input.pick_grid.pick(ray, view.sample.alpha, frame));
    let target = hit.map(|h| h.target);
    // The highlight previews left selection; the action cursor previews right click.
    input.hovered =
        if input.target_order == TargetOrder::Context && input.placement.request.is_none() {
            hit.map(|h| h.selection)
        } else {
            target
        };
    let ground = view.ground(screen);
    let ship_or_actor = target.and_then(|id| frame.by_id(id));
    input.formation_line = None;

    if buttons.just_pressed(MouseButton::Middle) {
        input.pointer.middle = Some(screen);
        input.pointer.primary = None;
        input.pointer.right = None;
        input.placement.clear_drag();
        input.marquee = None;
    }
    if let Some(last) = input.pointer.middle {
        if buttons.pressed(MouseButton::Middle) {
            pan(input, view, last, screen);
            input.pointer.middle = Some(screen);
            input.cursor = BattlefieldCursor::Pan;
            return;
        }
        input.pointer.middle = None;
    }

    if buttons.just_pressed(MouseButton::Right) {
        begin_right(input, selection, view, screen, ground, target);
        input.pointer.primary = None;
        input.marquee = None;
    }
    if input.pointer.right.is_some() {
        right_release(input, selection, view, host, buttons, screen, ground);
        if input
            .pointer
            .right
            .as_ref()
            .is_some_and(|press| press.moved && press.line_members.is_empty())
        {
            input.cursor = BattlefieldCursor::Pan;
            return;
        }
    } else {
        primary(input, selection, view, host, buttons, screen, ground);
    }

    if input.placement.request.is_some() {
        input.placement.update(frame, ground, view.modifiers.shift);
        input.cursor = if input
            .placement
            .preview
            .iter()
            .any(|site| site.issue.is_none())
        {
            BattlefieldCursor::Build
        } else {
            BattlefieldCursor::Invalid
        };
        return;
    }
    let selected: Vec<_> = selection.actors(frame).collect();
    input.cursor = cursor(
        frame,
        &selected,
        ship_or_actor,
        ground.map(milli),
        input.target_order,
        view.modifiers.shift,
    );
}

fn primary(
    input: &mut BattlefieldInput,
    selection: &mut Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    buttons: &ButtonInput<MouseButton>,
    screen: Vec2,
    ground: Option<Vec3>,
) {
    let frame = &view.frame;
    let shift = view.modifiers.shift;
    if buttons.just_pressed(MouseButton::Left) {
        if input.placement.request.is_some() && frame.can_submit() {
            if let Some(point) = ground {
                input.placement.begin(frame, point);
            }
            input.pointer.primary = Some(Primary::Placement);
        } else if input.target_order != TargetOrder::Context && frame.can_submit() {
            let selected: Vec<_> = selection.actors(frame).collect();
            let commands = target_orders(
                frame,
                &selected,
                input.hovered.and_then(|id| frame.by_id(id)),
                ground.map(milli),
                input.target_order,
                shift,
                &input.patrol,
            );
            let successful = !commands.is_empty();
            if input.target_order == TargetOrder::Patrol {
                input.submit_orders(host, commands, super::OrderEchoMode::Patrol);
            } else {
                input.submit(host, commands);
            }
            let keep = shift
                && matches!(
                    input.target_order,
                    TargetOrder::AttackMove | TargetOrder::Rally
                );
            if !keep && (successful || input.target_order == TargetOrder::AttackMove) {
                input.cancel_order();
            }
        } else {
            let start = input.pointer.left_down.unwrap_or(screen);
            if !view.projection.viewport.contains(start) {
                return;
            }
            input.pointer.primary = Some(Primary::Select {
                start,
                hit: pick_at(input, view, start, screen),
                boxed: false,
            });
        }
    }
    let end = input.pointer.left_up.unwrap_or(screen);
    if let Some(Primary::Select { start, hit, boxed }) = &mut input.pointer.primary {
        let threshold: f32 = if hit.is_some() { 14.0 } else { 10.0 };
        *boxed |= end.distance_squared(*start) >= threshold.powi(2);
        input.marquee = (*boxed).then(|| Rect::from_corners(*start, end));
    }
    if buttons.just_released(MouseButton::Left) {
        match input.pointer.primary.take() {
            Some(Primary::Placement) if frame.can_submit() => {
                input.placement.update(frame, ground, shift);
                let selected: Vec<_> = selection.actors(frame).collect();
                let line = input
                    .pending_build()
                    .and_then(|id| frame.definition(id))
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "wall" || tag == "stakes"));
                let orders = input.placement.commit(frame, &selected, shift);
                if line {
                    // Save the builder queue before moving commands, after cancelling an older crew.
                    input
                        .wall_crews
                        .replace_from(&orders, frame.view.tick, shift);
                    for command in orders {
                        let _ = host.submit(command);
                    }
                } else {
                    input.submit(host, orders);
                }
            }
            Some(Primary::Placement) => input.placement.clear_drag(),
            Some(Primary::Select {
                start, boxed: true, ..
            }) => {
                selection.marquee(
                    frame,
                    view.sample,
                    view.projection,
                    ScreenRect::from_corners(start, end),
                    view.modifiers,
                );
                trace!(
                    "marquee {start:?} to {end:?}: {} selected",
                    selection.ids.len()
                );
            }
            Some(Primary::Select { hit, .. }) => {
                selection.click(
                    pick_at(input, view, end, screen).or(hit),
                    frame,
                    view.sample,
                    view.projection,
                    view.modifiers,
                    view.now,
                );
            }
            None => {}
        }
        input.marquee = None;
    } else if !buttons.pressed(MouseButton::Left) {
        input.pointer.primary = None;
        input.placement.clear_drag();
        input.marquee = None;
    }
}

fn pick_at(
    input: &BattlefieldInput,
    view: &InputView<'_>,
    point: Vec2,
    screen: Vec2,
) -> Option<u32> {
    if point == screen {
        input.hovered
    } else {
        view.ray(point)
            .and_then(|ray| input.pick_grid.pick(ray, view.sample.alpha, &view.frame))
            .map(|hit| hit.selection)
    }
}

fn begin_right(
    input: &mut BattlefieldInput,
    selection: &Selection,
    view: &InputView<'_>,
    screen: Vec2,
    ground: Option<Vec3>,
    hit: Option<u32>,
) {
    let frame = &view.frame;
    let attack = input.target_order == TargetOrder::AttackMove;
    let cancelled = (input.placement.request.is_some()
        || input.target_order != TargetOrder::Context)
        && !attack;
    if cancelled {
        input.cancel_order();
    }
    let formation = frame.can_submit()
        && !cancelled
        && (attack
            || frame.context.prefer_formation_drag
            || view.modifiers.shift
            || view.modifiers.alt)
        && ground.is_some_and(|point| within_map(frame, &milli(point)));
    let line_members = if formation {
        formation_members(frame, selection)
    } else {
        Vec::new()
    };
    input.pointer.right = Some(RightPress {
        start: screen,
        last: screen,
        ground,
        hit,
        shift: view.modifiers.shift,
        cancelled,
        moved: false,
        attack,
        line_members,
    });
}

fn right_release(
    input: &mut BattlefieldInput,
    selection: &Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    buttons: &ButtonInput<MouseButton>,
    screen: Vec2,
    ground: Option<Vec3>,
) {
    let Some(mut press) = input.pointer.right.take() else {
        return;
    };
    let release = buttons.just_released(MouseButton::Right);
    if !release && !buttons.pressed(MouseButton::Right) {
        return;
    }
    press.moved |= press.start.distance_squared(screen) >= 36.0;
    if !press.moved && release {
        if press.attack {
            input.cancel_order();
        }
        if press.cancelled || press.attack || !view.frame.can_submit() {
            return;
        }
        let selected: Vec<_> = selection.actors(&view.frame).collect();
        let orders = context_orders(
            &view.frame,
            &selected,
            press.hit.and_then(|id| view.frame.by_id(id)),
            press.ground.map(milli),
            press.shift,
        );
        input.submit(host, orders);
    } else if press.moved {
        if press.line_members.is_empty() {
            pan(input, view, press.last, screen);
        } else if let Some(line) = press
            .ground
            .zip(ground)
            .and_then(|(start, end)| FormationLine::from_drag(&view.frame, start, end))
        {
            if release && view.frame.can_submit() {
                let ids = std::mem::take(&mut press.line_members);
                input.submit(
                    host,
                    vec![line.order(
                        view.frame.local_id(),
                        ids,
                        press.attack,
                        view.modifiers.shift,
                    )],
                );
                if press.attack && !view.modifiers.shift {
                    input.cancel_order();
                }
            } else if !release {
                input.formation_line = Some(line.endpoints());
            }
        }
    }
    if !release {
        press.last = screen;
        input.pointer.right = Some(press);
    }
}

fn pan(input: &mut BattlefieldInput, view: &InputView<'_>, previous: Vec2, screen: Vec2) {
    let location = |point| view.ray(point).and_then(|ray| plane_hit(ray, 0.0));
    if let Some((before, after)) = location(previous).zip(location(screen)) {
        input.camera_motion.translate += before - after;
    }
}
