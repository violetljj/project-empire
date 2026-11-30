use crate::engine::Entity;

const UNPACK_TICKS: i32 = 15;
const PACK_TICKS: i32 = 12;

/// Combat sees readiness before the movement phase advances the packing state.
pub fn ready_to_fire(entity: &mut Entity, tick: u32) -> bool {
    ready(
        &mut entity.siege_deployment,
        &mut entity.siege_transition_tick,
        tick,
    )
}

pub(super) fn ready(state: &mut Option<String>, transition: &mut Option<i32>, tick: u32) -> bool {
    match state.as_deref() {
        None => {
            *state = Some("unpacking".into());
            *transition = Some(tick as i32 + UNPACK_TICKS);
        }
        Some("unpacking") if transition.is_some_and(|at| tick as i32 >= at) => {
            *state = Some("deployed".into());
            *transition = None;
        }
        _ => {}
    }
    state.as_deref() == Some("deployed")
}

/// Keeps an emplaced siege engine stationary until the packing deadline.
pub fn hold_siege_position(entity: &mut Entity, tick: u32, wants_move: bool) -> bool {
    hold(
        &mut entity.siege_deployment,
        &mut entity.siege_transition_tick,
        tick,
        wants_move,
    )
}

pub(super) fn hold(
    state: &mut Option<String>,
    transition: &mut Option<i32>,
    tick: u32,
    wants_move: bool,
) -> bool {
    if state.as_deref() == Some("packing") {
        if transition.is_some_and(|at| (tick as i32) < at) {
            return true;
        }
        *state = None;
        *transition = None;
        return false;
    }
    if wants_move {
        *state = Some("packing".into());
        *transition = Some(tick as i32 + PACK_TICKS);
    } else if state.as_deref() == Some("unpacking")
        && transition.is_some_and(|at| tick as i32 >= at)
    {
        *state = Some("deployed".into());
        *transition = None;
    }
    true
}
