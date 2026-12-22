//! A single owner-only warning at the start of a real rally deadline.
//! Nothing is derived from enemy positions, health deltas, or an inferred loss.
use super::{Signal, WorldView};
use empire_contracts::generated::SIM_TPS;

pub(crate) const CALL: &str = "formation.last_stand";

pub(crate) fn first(last: Option<&WorldView>, now: &WorldView) -> Option<Signal> {
    let prior = last?;
    if prior.paused
        || now.paused
        || prior.observing
        || now.observing
        || now.outcome.is_some()
        || now.tick <= prior.tick
        || now.tick - prior.tick > SIM_TPS
        || now.withdrawal.is_empty()
    {
        return None;
    }
    let a = prior.player_view.as_ref()?;
    let b = now.player_view.as_ref()?;
    if a.player_id != b.player_id {
        return None;
    }
    // Prioritise the shortest live window. A held line has more time, but a
    // genuine deadline all the same. A retreat order is not another alarm.
    now.withdrawal
        .iter()
        .filter_map(|(&id, warning)| {
            let left = warning.remaining_ticks?;
            if left == 0
                || warning.withdrawing
                || prior
                    .withdrawal
                    .get(&id)
                    .is_some_and(|w| w.remaining_ticks.is_some())
                || a.regiments.binary_search_by_key(&id, |r| r.id).is_err()
            {
                return None;
            }
            let r = b.regiments.binary_search_by_key(&id, |r| r.id).ok()?;
            let at = &b.regiments[r].center;
            Some((left, id, Signal::world(CALL, id as u32, at.x, at.y)))
        })
        .min_by_key(|&(left, id, _)| (left, id))
        .map(|(_, _, call)| call)
}

#[test]
fn only_a_new_live_countdown_alerts_its_owner() {
    use empire_host::runner::Withdrawal;
    let (host, _) = empire_host::scenarios::spawn(
        "regiment_clash",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut prior = host.sample_view().current.as_ref().clone();
    prior.paused = false;
    let id = prior.player_view.as_ref().unwrap().regiments[0].id;
    let mut world = prior.clone();
    world.tick += 1;
    let cue = Withdrawal {
        rear: (1000, 0),
        remaining_ticks: Some(48),
        warning_ticks: 48,
        rally_milli: 900,
        remaining_milli: 900,
        withdrawing: false,
    };
    world.withdrawal.insert(id, cue);
    assert_eq!(first(Some(&prior), &world).unwrap().source, id as u32);
    assert_eq!(first(None, &world), None);
    let mut watched = world.clone();
    watched.tick += 1;
    assert_eq!(first(Some(&world), &watched), None);
    world.observing = true;
    assert_eq!(first(Some(&prior), &world), None);
    world.observing = false;
    world.withdrawal.insert(
        id,
        Withdrawal {
            remaining_ticks: None,
            ..cue
        },
    );
    assert_eq!(first(Some(&prior), &world), None);
    world.withdrawal.insert(
        id,
        Withdrawal {
            withdrawing: true,
            ..cue
        },
    );
    assert_eq!(first(Some(&prior), &world), None);
    world.withdrawal.insert(id, cue);
    world.paused = true;
    assert_eq!(first(Some(&prior), &world), None);
    world.paused = false;
    world.tick += SIM_TPS;
    assert_eq!(first(Some(&prior), &world), None);
}
