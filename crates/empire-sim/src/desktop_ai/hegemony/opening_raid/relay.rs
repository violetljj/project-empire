//! A local fog frontier eventually runs out around a well explored home.
//! Route the relief patrol back onto an explored approach, not to a hidden
//! enemy or a guessed attack target. All proposals are still ordinary Moves.
use super::super::road;
use super::*;

impl OpeningRaid {
    pub(super) fn relay(&self, view: &PlayerView, at: &Vec2i, toward: (i32, i32)) -> Option<Vec2i> {
        if !self.dispatched
            || view.treaty_remaining_ticks > 0
            || !view.other_players.iter().any(|other| {
                other.team != view.team
                    && !other.defeated
                    && !other.has_truce
                    && other.our_stance == DiplomaticStance::Enemy
            })
        {
            return None;
        }

        // A cheap coarse sample near the far side of the map, only on a
        // failed local survey. The normal patrol resumes when we arrive.
        let mut best = None;
        for dy in (-24..=24).step_by(4) {
            for dx in (-24..=24).step_by(4) {
                let (x, y) = (toward.0 + dx, toward.1 + dy);
                if !road::traversable(view, x, y)
                    || view.is_visible(x, y)
                    || self.visited.contains_key(&scout::key(x, y))
                    || ![(4, 0), (-4, 0), (0, 4), (0, -4)].iter().any(|&(a, b)| {
                        (0..view.map_width).contains(&(x + a))
                            && (0..view.map_height).contains(&(y + b))
                            && !view.is_explored(x + a, y + b)
                    })
                {
                    continue;
                }
                let point = Vec2i {
                    x: x * 1000 + 500,
                    y: y * 1000 + 500,
                };
                let trip = distance(&point, at);
                if trip < 12_000_i64.pow(2) {
                    continue;
                }
                let rank = (dx * dx + dy * dy, trip);
                if best.as_ref().is_none_or(|(score, _)| rank < *score) {
                    best = Some((rank, point));
                }
            }
        }
        best.map(|(_, point)| point)
    }
}
