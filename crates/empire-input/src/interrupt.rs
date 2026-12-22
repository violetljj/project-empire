//! A lost application focus ends gestures, not accepted game orders.
use std::borrow::Cow;

use bevy::{prelude::*, window::WindowEvent};

use super::{BattlefieldInput, Selection};

#[derive(Default)]
pub(super) struct Barrier {
    held: Vec<KeyCode>,
    wait_for_center: bool,
}

impl Barrier {
    pub(super) fn interrupt(
        &mut self,
        input: &mut BattlefieldInput,
        selection: &mut Selection,
        keys: &ButtonInput<KeyCode>,
    ) {
        input.cancel_order();
        input.capture_pointer();
        input.pending_removal.clear();
        input.overlay_requests.clear();
        input.camera_motion.focus = None;
        input.camera_motion.translate = Vec3::ZERO;
        input.camera_motion.zoom = Default::default();
        selection.end_gesture();
        self.held.clear();
        self.held.extend(keys.get_pressed().copied());
        self.wait_for_center = true;
    }

    pub(super) fn observe(
        &mut self,
        event: &WindowEvent,
        window: Option<Entity>,
        keys: &ButtonInput<KeyCode>,
    ) {
        // The OS can resume auto-repeat after Bevy has released every key
        // on focus loss. Such a repeat looks just_pressed to ButtonInput.
        if let WindowEvent::KeyboardInput(key) = event
            && Some(key.window) == window
            && key.repeat
            && keys.just_pressed(key.key_code)
            && !self.held.contains(&key.key_code)
        {
            self.held.push(key.key_code);
        }
    }

    pub(super) fn filter<'a>(
        &mut self,
        keys: &'a ButtonInput<KeyCode>,
    ) -> Cow<'a, ButtonInput<KeyCode>> {
        self.held
            .retain(|&code| keys.pressed(code) && !keys.just_released(code));
        if self.held.is_empty() {
            return Cow::Borrowed(keys);
        }
        let mut safe = keys.clone();
        for &key in &self.held {
            safe.reset(key);
        }
        Cow::Owned(safe)
    }

    pub(super) fn edge(&mut self, cursor: Vec2, size: Vec2) -> Vec2 {
        let axes = super::edge_pan_axes(cursor, size);
        if self.wait_for_center {
            if axes == Vec2::ZERO && cursor.cmpge(Vec2::ZERO).all() && cursor.cmplt(size).all() {
                self.wait_for_center = false;
            }
            return Vec2::ZERO;
        }
        axes
    }
}
