use empire_contracts::generated::{
    DesktopHudAction, DesktopHudActionKind as Kind, EntityDef, EntityKind,
};

use super::rules::tagged;

const SHORTCUT_POOL: [&str; 12] = ["Q", "W", "E", "R", "A", "D", "F", "G", "Z", "X", "C", "V"];

// Keep the bottom row tied to the same tools while the city's build strip is open.
// These are bindings, not unlocks: availability is still decided by the command card.
const CITY_TOOLS: [(&str, &str); 3] = [
    ("build/house", "Z"),
    ("build/farm", "X"),
    ("build/granary", "C"),
];

pub(super) fn assign_hotkeys<'a>(
    actions: &mut [DesktopHudAction],
    city: bool,
    selected: impl Iterator<Item = &'a EntityDef>,
) {
    // Some native shortcuts are active for this selection even when the card has no button for them.
    let mut formation = false;
    let mut shelter = false;
    let mut town_bell = false;
    for def in selected {
        match def.kind {
            EntityKind::Unit => {
                formation |= def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty());
                shelter |= tagged(def, "villager");
            }
            EntityKind::Building => town_bell |= tagged(def, "town_center"),
            _ => {}
        }
    }
    let planning = city && actions.iter().any(|a| a.kind == Kind::Build);
    if planning {
        for action in actions
            .iter_mut()
            .filter(|a| a.kind == Kind::Build && a.enabled)
        {
            if let Some((_, key)) = CITY_TOOLS.iter().find(|(id, _)| action.id == *id) {
                action.hotkey = Some((*key).to_owned());
            }
        }
    }
    let slots = SHORTCUT_POOL.map(|key| {
        // Never recycle a locked or unaffordable tool's key for another building or purchase.
        if planning && CITY_TOOLS.iter().any(|(_, tool)| *tool == key) {
            return None;
        }
        let native = match key {
            "F" => true,
            "Q" | "W" | "E" => formation,
            "G" => shelter,
            "V" => town_bell,
            _ => false,
        };
        let taken = native
            || actions
                .iter()
                .any(|action| action.hotkey.as_deref() == Some(key));
        (!taken).then_some(key)
    });
    let mut remaining = slots.into_iter().flatten();
    for action in actions.iter_mut().filter(|action| {
        action.enabled
            && action.hotkey.is_none()
            && matches!(
                action.kind,
                Kind::Train | Kind::Build | Kind::Research | Kind::Draft
            )
    }) {
        action.hotkey = remaining.next().map(str::to_owned);
    }
}

#[cfg(test)]
#[test]
fn shortcuts_follow_card_order_and_skip_reserved_keys_and_disabled_actions() {
    let action = |kind, enabled, hotkey: Option<&str>| DesktopHudAction {
        id: String::new(),
        kind,
        label: String::new(),
        enabled,
        cost: None,
        hotkey: hotkey.map(str::to_owned),
    };
    let mut actions = [
        action(Kind::Train, true, None),
        action(Kind::Build, false, None),
        action(Kind::Research, true, None),
        action(Kind::Build, true, None),
        action(Kind::Train, true, None),
        action(Kind::Build, true, None),
        action(Kind::Build, true, None),
        action(Kind::Build, true, None),
        action(Kind::Target, true, Some("A")),
        action(Kind::Target, true, Some("G")),
    ];
    assign_hotkeys(&mut actions, false, std::iter::empty());
    assert_eq!(
        actions.each_ref().map(|action| action.hotkey.as_deref()),
        [
            Some("Q"),
            None,
            Some("W"),
            Some("E"),
            Some("R"),
            Some("D"),
            Some("Z"),
            Some("X"),
            Some("A"),
            Some("G")
        ],
    );
}
