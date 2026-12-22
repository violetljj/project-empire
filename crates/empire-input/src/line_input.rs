//! One-handed alternative to holding the right button. Both gestures use
//! the same endpoint validation, line preview, member filter and Move.
use super::{
    BattlefieldInput, InputView, Selection,
    picking::milli,
    targeting::{FormationLine, formation_members, within_map},
};
use bevy::prelude::Vec3;
use empire_client_core::HostRuntime;

pub(super) struct Anchor {
    start: Vec3,
    members: Vec<u32>,
}

pub(super) fn place(
    input: &mut BattlefieldInput,
    selection: &Selection,
    view: &InputView<'_>,
    host: &HostRuntime,
    ground: Option<Vec3>,
    click: bool,
) {
    let frame = &view.frame;
    if !frame.can_submit() {
        input.cancel_order();
        return;
    }
    let Some(point) = ground.filter(|p| within_map(frame, &milli(*p))) else {
        if click {
            input.feedback.signal("invalid", 0)
        }
        return;
    };
    let Some(anchor) = &input.line_anchor else {
        if click {
            let members = formation_members(frame, selection);
            if members.is_empty() {
                input.feedback.signal("lost", 0);
                input.cancel_order();
            } else {
                input.line_anchor = Some(Anchor {
                    start: point,
                    members,
                });
            }
        }
        return;
    };
    let Some(line) = FormationLine::from_drag(frame, anchor.start, point) else {
        if click {
            input.feedback.signal("short_line", 0)
        }
        return;
    };
    if !click {
        input.formation_line = Some(line.endpoints());
        return;
    }
    let ids = formation_members(frame, selection);
    if ids.is_empty()
        || ids
            .iter()
            .any(|id| anchor.members.binary_search(id).is_err())
        || anchor.members.iter().any(|id| {
            ids.binary_search(id).is_err() && frame.by_id(*id).is_some_and(|actor| actor.live())
        })
    {
        input.feedback.signal("changed", 0);
    } else {
        input.submit(
            host,
            vec![line.order(frame.local_id(), ids, false, view.modifiers.shift)],
        );
    }
    input.cancel_order();
}
