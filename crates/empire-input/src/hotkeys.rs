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
pub struct BattlefieldBindings(pub Vec<Binding>);

impl Default for BattlefieldBindings {
    fn default() -> Self {
        use BattlefieldUiShortcut as Ui;
        use Shortcut as S;
        Self(Vec::from(include!("hotkeys.generated.rs")))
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
