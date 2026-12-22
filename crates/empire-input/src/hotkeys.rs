use bevy::prelude::*;
use empire_contracts::generated::FormationType;

use super::Modifiers;

pub(super) fn pressed_modifiers(keys: &ButtonInput<KeyCode>) -> Modifiers {
    Modifiers {
        ctrl: keys.any_pressed([KeyCode::ControlLeft, KeyCode::ControlRight]),
        shift: keys.any_pressed([KeyCode::ShiftLeft, KeyCode::ShiftRight]),
        alt: keys.any_pressed([KeyCode::AltLeft, KeyCode::AltRight]),
        meta: keys.any_pressed([KeyCode::SuperLeft, KeyCode::SuperRight]),
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Message)]
pub enum BattlefieldUiShortcut {
    Help,
    Menu,
    DismissLayer,
    Debug,
    PowerScoreboard,
    ToggleAutopilot,
    TechTree,
    SaveMenu,
    Archive,
    QuickSave,
    QuickLoad,
    BuildCategory,
    Chat,
    JumpToAttack,
    ConfirmRemoval,
    DismissRemoval,
}

impl BattlefieldUiShortcut {
    pub fn action(self) -> &'static str {
        match self {
            Self::Help => "help",
            Self::Menu => "menu",
            Self::DismissLayer => "dismiss_layer",
            Self::Debug => "debug",
            Self::PowerScoreboard => "power_scoreboard",
            Self::ToggleAutopilot => "toggle_autopilot",
            Self::TechTree => "tech_tree",
            Self::SaveMenu => "save_menu",
            Self::Archive => "archive",
            Self::QuickSave => "quick_save",
            Self::QuickLoad => "quick_load",
            Self::BuildCategory => "build_category",
            Self::Chat => "chat",
            Self::JumpToAttack => "jump_to_attack",
            Self::ConfirmRemoval => "confirm_removal",
            Self::DismissRemoval => "dismiss_removal",
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Shortcut {
    Cancel,
    AttackMove,
    AttackGroundOrTechTree,
    Patrol,
    Stop,
    Delete,
    Formation(FormationType),
    NextIdleVillager,
    NextIdleMilitary,
    AllIdleVillagers,
    AllMilitary,
    NextIdleTrader,
    NextIdleMonk,
    NextIdleScout,
    FocusSelection,
    FocusTownCenter,
    ReturnCamera,
    ZoomIn,
    ZoomOut,
    Subgroup,
    Rotate,
    Flare,
    Pause,
    Faster,
    Slower,
    RallyOrShelter,
    TownBell,
    Unload,
    Ui(BattlefieldUiShortcut),
}

#[derive(Clone, Copy, Debug)]
pub struct Binding {
    pub action: Shortcut,
    pub code: KeyCode,
    pub ctrl: bool,
    pub shift: bool,
    pub alt: bool,
}

impl Binding {
    pub(super) fn matches(self, keys: &ButtonInput<KeyCode>, modifiers: Modifiers) -> bool {
        keys.just_pressed(self.code)
            && !modifiers.meta
            && self.ctrl == modifiers.ctrl
            && self.shift == modifiers.shift
            && self.alt == modifiers.alt
    }
}

/// Editable native binding table. Defaults follow keyboard-input.ts, input-controller.ts,
/// command-panel.ts and the browser hotkey help. Codes are physical keyboard positions.
#[derive(Resource)]
pub struct BattlefieldBindings {
    pub keys: Vec<Binding>,
    pub(super) speed: f32,
    pub(super) edge_pan: bool,
}

impl Default for BattlefieldBindings {
    fn default() -> Self {
        use BattlefieldUiShortcut as Ui;
        use Shortcut as S;
        let mut keys = Vec::from(include!("hotkeys.generated.rs"));
        // The checked-in table tracks browser compatibility; remove actions
        // without a desktop implementation rather than offering dead keys.
        keys.retain(|b| {
            !matches!(
                b.action,
                S::Ui(Ui::PowerScoreboard | Ui::ToggleAutopilot | Ui::Chat | Ui::Debug)
            )
        });
        for (action, code) in [
            (S::Ui(Ui::JumpToAttack), KeyCode::F3),
            (S::ReturnCamera, KeyCode::Backspace),
        ] {
            keys.push(Binding {
                action,
                code,
                ctrl: false,
                shift: false,
                alt: false,
            });
        }
        Self {
            keys,
            speed: 1.,
            edge_pan: true,
        }
    }
}

impl BattlefieldBindings {
    pub fn set_camera_controls(&mut self, speed_percent: u16, edge_pan: bool) {
        self.speed = f32::from(speed_percent.clamp(50, 200)) / 100.;
        self.edge_pan = edge_pan;
    }

    pub fn reset_shortcuts(&mut self) {
        self.keys = Self::default().keys;
    }

    /// Free single keys only. Do not steal Ctrl shortcuts, card purchases,
    /// menu dismissal, group recall, save/load, or another action's default.
    pub fn set_shortcut(&mut self, action: &str, code: &str) -> bool {
        use KeyCode as K;
        use Shortcut as S;
        let (intent, original) = match action {
            "focus_selection" => (S::FocusSelection, K::Space),
            "focus_town" => (S::FocusTownCenter, K::KeyH),
            "return_camera" => (S::ReturnCamera, K::Backspace),
            "jump_to_attack" => (S::Ui(BattlefieldUiShortcut::JumpToAttack), K::F3),
            "zoom_in" => (S::ZoomIn, K::PageUp),
            "zoom_out" => (S::ZoomOut, K::PageDown),
            "stop" => (S::Stop, K::KeyS),
            "patrol" => (S::Patrol, K::KeyJ),
            "pause" => (S::Pause, K::KeyP),
            _ => return false,
        };
        let key = match code {
            "KeyI" => K::KeyI,
            "KeyK" => K::KeyK,
            "KeyL" => K::KeyL,
            "KeyM" => K::KeyM,
            "KeyN" => K::KeyN,
            "KeyO" => K::KeyO,
            "KeyY" => K::KeyY,
            "F2" => K::F2,
            "F7" => K::F7,
            "Home" => K::Home,
            "End" => K::End,
            "Semicolon" => K::Semicolon,
            "Quote" => K::Quote,
            "Minus" => K::Minus,
            "Equal" => K::Equal,
            _ if code == format!("{original:?}") => original,
            _ => return false,
        };
        let single = |b: &Binding| !b.alt && !b.ctrl && !b.shift;
        if self
            .keys
            .iter()
            .any(|b| single(b) && b.code == key && b.action != intent)
        {
            return false;
        }
        let Some(binding) = self
            .keys
            .iter_mut()
            .find(|b| single(b) && b.action == intent && b.code != K::Pause)
        else {
            return false;
        };
        binding.code = key;
        true
    }
}

pub(super) const COMMAND_CARD_KEYS: [(KeyCode, &str); 12] = [
    (KeyCode::KeyQ, "Q"),
    (KeyCode::KeyW, "W"),
    (KeyCode::KeyE, "E"),
    (KeyCode::KeyR, "R"),
    (KeyCode::KeyA, "A"),
    (KeyCode::KeyD, "D"),
    (KeyCode::KeyF, "F"),
    (KeyCode::KeyG, "G"),
    (KeyCode::KeyZ, "Z"),
    (KeyCode::KeyX, "X"),
    (KeyCode::KeyC, "C"),
    (KeyCode::KeyV, "V"),
];

pub(super) const GROUP_KEYS: [KeyCode; 9] = [
    KeyCode::Digit1,
    KeyCode::Digit2,
    KeyCode::Digit3,
    KeyCode::Digit4,
    KeyCode::Digit5,
    KeyCode::Digit6,
    KeyCode::Digit7,
    KeyCode::Digit8,
    KeyCode::Digit9,
];
