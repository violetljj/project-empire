//! A public countdown reveals a lead, not the location of the winning flags.
//! RegionView holds the last sighting; only our own aggregate is current.
use super::{
    BTreeMap, Intent, PlayerView, RegionView, Route, Vec2i, capture, opposition, pressure,
    realm_holds, trade_interest,
};

pub(super) fn select<'a>(
    view: &'a PlayerView,
    intent: Intent,
    delayed: &BTreeMap<String, u32>,
    ongoing: Option<&str>,
    nearest: impl Fn(&Vec2i) -> i64,
) -> Option<&'a RegionView> {
    let regions = view.regions.as_deref()?;
    let contested = |region: &RegionView| {
        region.controller_player_id.is_some_and(|id| {
            intent
                .rival
                .is_some_and(|rival| opposition(view, id, rival))
        })
    };
    let disruption = intent.intercept && intent.route == Some(Route::Economy);
    let race = intent.intercept && intent.route == Some(Route::Diplomacy);
    let mut check_holds = false;
    let mut can_draw_level = false;
    if race {
        let rival = intent.rival?;
        if view.treaty_remaining_ticks > 0 || !opposition(view, rival, rival) {
            return None;
        }
    }
    // At a protracted standstill both sides may still remember the same
    // hidden outpost as friendly even though neither has a victory clock.
    let audit = intent.stalled && !intent.intercept && view.treaty_remaining_ticks == 0;
    if (race || audit)
        && let Some(progress) = &view.hegemony_progress
    {
        let d = &progress.diplomacy;
        let mut held = 0;
        let mut theirs = 0;
        for region in regions {
            let weight = region.occupied_value_permille.unwrap_or(1000);
            if realm_holds(view, region) {
                held += weight;
            } else if contested(region) {
                theirs += weight;
            }
        }
        // A missing half-district matters. Never infer which garrison
        // changed hands, and don't compare a vassal to the sovereign's total.
        check_holds =
            view.overlord_id.is_none() && d.controlled_region_milli.is_some_and(|ours| held > ours);
        // The public leader can have more districts than we have seen.
        // A nearby unclaimed flag may still tie the race unless the
        // known deficit alone is already greater than one full flag.
        let ours = d
            .controlled_region_milli
            .unwrap_or(d.controlled_regions * 1000);
        can_draw_level = race && theirs - ours <= 1000;
    }
    regions
        .iter()
        .filter(|r| !delayed.contains_key(&r.id))
        // Economic clocks reveal no road; only a known endpoint is relevant.
        .filter(|r| !disruption || trade_interest(view, r))
        .filter(|r| {
            let tile = &r.capture_tile;
            if realm_holds(view, r) {
                return check_holds
                    && view.is_explored(tile.x, tile.y)
                    && !view.is_visible(tile.x, tile.y);
            }
            contested(r)
                || (!intent.intercept || can_draw_level && view.is_explored(tile.x, tile.y))
                    && r.controller_player_id.is_none()
                    && r.owner_player_id.is_none()
        })
        .min_by_key(|r| {
            let enemy = contested(r);
            let at = capture(r);
            (
                if race || audit && check_holds {
                    false
                } else if intent.is_stockpiling() || intent.settle_frontier && !intent.intercept {
                    enemy
                } else {
                    !enemy
                },
                !r.capture.as_ref().is_some_and(|c| {
                    c.player_id == Some(view.player_id) && c.progress_permille > 0
                }),
                intent.is_stockpiling() && !trade_interest(view, r),
                // Unconfirmed marks should beat a distant siege, not a
                // comparable known intercept. Keep the same route en route.
                nearest(&at).isqrt()
                    + i64::from(pressure(view, &at)) * 4_000
                    + if race && !enemy { 5_000 } else { 0 }
                    - if ongoing == Some(r.id.as_str()) {
                        12_000
                    } else {
                        0
                    },
                r.id.as_str(),
            )
        })
}
