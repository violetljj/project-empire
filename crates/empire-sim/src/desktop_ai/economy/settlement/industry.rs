//! Optional work for idle residents. Initial supply, recovery and
//! civilisation-specific projects are scheduled separately.
use super::{Sites, WorkplaceStopReason};

pub(super) fn can_add_shift(sites: &Sites, id: &str) -> bool {
    let mut producing = false;
    let mut stranded = false;
    for (index, site) in sites
        .view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.def_id == id)
        .enumerate()
    {
        if index >= 5 {
            return false;
        }
        if !site.is_complete {
            continue;
        }
        if let Some(post) = sites.city.places.get(&site.id) {
            stranded |= post.stop_reason == Some(WorkplaceStopReason::Blocked);
            producing |= post.stop_reason.is_none()
                && post.workers.as_ref().is_some_and(|crew| crew.assigned > 0);
        }
    }
    // With no working source a replacement may be essential. Once we
    // have one, restore the interrupted line before opening another:
    // more porters on the same street can block the outbound army too.
    !(producing && stranded)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
    use crate::engine::PlayerView;
    use empire_contracts::generated::{WorkPriority, WorkersView};

    #[test]
    fn restore_an_existing_line_without_vetoing_its_only_replacement() {
        let mut engine = opening_with_rival("landingBuff", false);
        let mill = "lumber_camp";
        let west = place_for(&mut engine, mill, 0, 15, 6);
        let east = place_for(&mut engine, mill, 0, 11, 6);
        let mut view = engine.world().desktop_player_view(0).unwrap();
        let available = |v: &PlayerView| {
            can_add_shift(&Sites::observe(v, v.desktop_city.as_ref().unwrap()), mill)
        };
        let city = view.desktop_city.as_mut().unwrap();
        for id in [west, east] {
            let post = city.places.entry(id).or_default();
            post.workers = Some(WorkersView {
                assigned: 3,
                slots: 3,
                priority: WorkPriority::Normal,
            });
            post.stop_reason = Some(WorkplaceStopReason::Blocked);
        }
        assert!(available(&view));
        let clear = |v: &mut PlayerView, id| {
            v.desktop_city
                .as_mut()
                .unwrap()
                .places
                .get_mut(&id)
                .unwrap()
                .stop_reason = None
        };
        clear(&mut view, west);
        assert!(!available(&view));
        clear(&mut view, east);
        assert!(available(&view));
    }
}
