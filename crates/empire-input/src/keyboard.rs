use bevy::prelude::*;
use empire_host::hud::{HudAction, HudContext, HudState};
use empire_host::input::selection_orders::{
    RemovalIntent, SelectionIntent, SelectionOrder, selected_order,
};

use empire_client_core::{HostRuntime, HostSettings};

use super::{
    BattlefieldInput, DeviceInput, InputView, Selection, TargetOrder,
    frame::Frame,
    hotkeys::{BattlefieldUiShortcut as Ui, COMMAND_CARD_KEYS, GROUP_KEYS, Shortcut as S},
    picking::positions,
};

pub(super) fn handle(
    input: &mut BattlefieldInput,
    selection: &mut Selection,
    view: &InputView<'_>,
    device: &DeviceInput<'_>,
    host: &HostRuntime,
    settings: Option<&HostSettings>,
    ui: &mut MessageWriter<Ui>,
) {
    let modifiers = view.modifiers;
    let frame = &view.frame;
    if !modifiers.alt && !modifiers.meta {
        for (index, key) in GROUP_KEYS.into_iter().enumerate() {
            if device.keys.just_pressed(key) && selection.group(index, modifiers, view.now, frame) {
                input.camera_motion.focus = selection.center(view.sample);
            }
        }
    }
    let claimed_keys = command_card_keys(input, selection, view, device, host);
    for binding in &device.bindings.0 {
        if !binding.matches(&device.keys, modifiers) || claimed_keys.contains(&binding.code) {
            continue;
        }
        match binding.action {
            S::Cancel => {
                input.pending_removal.clear();
                if !input.cancel_order() {
                    if selection.ids.is_empty() {
                        ui.write(Ui::Menu);
                    } else {
                        selection.clear();
                    }
                }
            }
            S::FocusSelection => input.camera_motion.focus = selection.center(view.sample),
            S::FocusTownCenter => {
                input.camera_motion.focus = positions(view.sample)
                    .find(|(entity, _)| {
                        entity.owner_id == frame.local_id()
                            && frame.entity(entity).def_id == "town_center"
                    })
                    .map(|(_, point)| point);
            }
            S::Rotate => {
                input.placement.rotate(frame);
            }
            S::Subgroup => {
                if !input.placement.rotate(frame) {
                    let models = selection
                        .actors(frame)
                        .map(|actor| actor.view.model_index)
                        .collect::<std::collections::BTreeSet<_>>();
                    if models.len() >= 2 {
                        selection.cycle_subgroup(frame);
                    } else {
                        ui.write(Ui::JumpToAttack);
                    }
                }
            }
            S::Ui(action) => {
                ui.write(action);
            }
            S::Pause => {
                let paused = input
                    .paused
                    .get_or_insert_with(|| settings.is_some_and(|settings| settings.paused));
                *paused = !*paused;
                let _ = host.set_paused(*paused);
            }
            action if frame.can_submit() => command_key(input, selection, view, host, ui, action),
            _ => {}
        }
    }
    pan_keys(input, view, device);
}

fn command_card_keys(
    input: &mut BattlefieldInput,
    selection: &Selection,
    view: &InputView<'_>,
    device: &DeviceInput<'_>,
    host: &HostRuntime,
) -> Vec<KeyCode> {
    let frame = &view.frame;
    let modifiers = view.modifiers;
    if modifiers.ctrl || modifiers.shift || modifiers.alt || modifiers.meta || !frame.can_submit() {
        return Vec::new();
    }
    let mut pressed = COMMAND_CARD_KEYS
        .into_iter()
        .filter(|(code, _)| device.keys.just_pressed(*code))
        .peekable();
    if pressed.peek().is_none() {
        return Vec::new();
    }
    let selected_ids: Vec<_> = selection.ids.iter().copied().collect();
    let context = HudContext {
        local_player_id: frame.context.local_player_id,
        read_only: frame.context.read_only,
    };
    let Some(card) = HudState::for_frame(frame.view, &selected_ids, Some(context)) else {
        return Vec::new();
    };
    let mut claimed_keys = Vec::new();
    for (code, key) in pressed {
        let Some(action) = card.resolve_hotkey(key) else {
            continue;
        };
        // A gate being placed owns its rotate shortcut.
        let rotates_gate = device.bindings.0.iter().any(|binding| {
            binding.code == code
                && binding.action == S::Rotate
                && binding.matches(&device.keys, modifiers)
        }) && input.placement.rotate(frame);
        if !rotates_gate {
            match action {
                HudAction::Command(command) => {
                    let _ = host.submit(command.clone());
                }
                HudAction::Build(id) => input.start_building(id.clone()),
                _ => continue,
            }
        }
        claimed_keys.push(code);
    }
    claimed_keys
}

fn command_key(
    input: &mut BattlefieldInput,
    selection: &mut Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    ui: &mut MessageWriter<Ui>,
    action: S,
) {
    let frame = &view.frame;
    match action {
        S::NextIdleVillager
        | S::NextIdleMilitary
        | S::NextIdleTrader
        | S::NextIdleMonk
        | S::NextIdleScout => {
            let tag = match action {
                S::NextIdleVillager => "villager",
                S::NextIdleMilitary => "military",
                S::NextIdleTrader => "trade",
                S::NextIdleMonk => "monk",
                _ => "scout",
            };
            input.focus_next_idle(selection, view, tag);
        }
        S::AllIdleVillagers => {
            selection.select_all(frame, |actor| actor.idle() && actor.tags("villager"))
        }
        S::AllMilitary => selection.select_all(frame, |actor| actor.tags("military")),
        S::Delete => remove(input, selection, view, host, ui),
        S::Flare => toggle_mode(input, TargetOrder::Flare),
        _ => dispatch_selection_order(input, selection, frame, host, ui, action),
    }
}

fn dispatch_selection_order(
    input: &mut BattlefieldInput,
    selection: &Selection,
    frame: &Frame<'_>,
    host: &HostRuntime,
    ui: &mut MessageWriter<Ui>,
    action: S,
) {
    let order = match action {
        S::AttackMove => SelectionOrder::AttackMove,
        S::AttackGroundOrTechTree => SelectionOrder::AttackGround,
        S::Patrol => SelectionOrder::Patrol,
        S::Stop => SelectionOrder::Stop,
        S::Formation(formation) => SelectionOrder::Formation(formation),
        S::RallyOrShelter => SelectionOrder::RallyOrShelter,
        S::TownBell => SelectionOrder::TownBell,
        S::Unload => SelectionOrder::Unload,
        _ => return,
    };
    match selected_order(frame, selection, input.target_order, order) {
        SelectionIntent::None => {}
        SelectionIntent::Target(mode) => toggle_mode(input, mode),
        SelectionIntent::Patrol(members) => {
            input.start_targeting(TargetOrder::Patrol);
            input.patrol = members;
        }
        SelectionIntent::Commands(commands) => input.submit(host, commands),
        SelectionIntent::TechTree => {
            ui.write(Ui::TechTree);
        }
    }
}

fn remove(
    input: &mut BattlefieldInput,
    selection: &mut Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    ui: &mut MessageWriter<Ui>,
) {
    match input
        .pending_removal
        .request(&view.frame, selection, view.now)
    {
        RemovalIntent::None => {}
        RemovalIntent::Confirm => {
            ui.write(Ui::ConfirmRemoval);
        }
        RemovalIntent::Command(command) => {
            input.submit(host, vec![command]);
            selection.clear();
        }
    }
}

fn toggle_mode(input: &mut BattlefieldInput, mode: TargetOrder) {
    let deactivate = input.target_order == mode;
    input.cancel_order();
    if !deactivate {
        input.target_order = mode;
    }
}

fn pan_keys(input: &mut BattlefieldInput, view: &InputView<'_>, device: &DeviceInput<'_>) {
    if view.modifiers.alt || view.modifiers.ctrl || view.modifiers.meta {
        return;
    }
    let key = |code| f32::from(u8::from(device.keys.pressed(code)));
    let x = key(KeyCode::ArrowRight) - key(KeyCode::ArrowLeft);
    let y = key(KeyCode::ArrowDown) - key(KeyCode::ArrowUp);
    if x == 0.0 && y == 0.0 {
        return;
    }
    let forward = *view.pose.forward();
    let right = *view.pose.right();
    let pan = Vec3::new(right.x, 0.0, right.z).normalize_or_zero() * x
        - Vec3::new(forward.x, 0.0, forward.z).normalize_or_zero() * y;
    input.camera_motion.translate += pan.normalize_or_zero() * 24.0 * device.time.delta_secs();
}
