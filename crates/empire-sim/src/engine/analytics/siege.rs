//! Optional, single-tick observation only. The arena correlates these
//! impacts with orders by source AND target; collateral is not a direct hit.
use super::MatchTracker;

const MAX_PER_TICK: usize = 4096;

#[derive(Clone, Default)]
pub(super) struct Impacts {
    tick: u32,
    entries: Vec<(u32, u32, u32)>,
    truncated: u32,
}

impl MatchTracker {
    /// Disabled for normal matches and saves. Does not require a command tape.
    pub fn observe_building_damage(&mut self) {
        self.impacts.get_or_insert_with(Impacts::default);
    }

    pub(crate) fn building_hit(&mut self, tick: u32, source: u32, target: u32, loss: u32) {
        let Some(hits) = &mut self.impacts else {
            return;
        };
        if tick != hits.tick {
            hits.tick = tick;
            hits.entries.clear();
        }
        if hits.entries.len() < MAX_PER_TICK {
            hits.entries.push((source, target, loss));
        } else {
            hits.truncated = hits.truncated.saturating_add(1);
        }
    }

    /// (attacker, building, actual HP removed), in resolution order.
    pub fn building_damage(&self, tick: u32) -> &[(u32, u32, u32)] {
        self.impacts
            .as_ref()
            .filter(|h| h.tick == tick)
            .map_or(&[], |h| h.entries.as_slice())
    }

    pub fn truncated_building_hits(&self) -> u32 {
        self.impacts.as_ref().map_or(0, |h| h.truncated)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn opt_in_tick_only_and_explicit_truncation() {
        let mut tracker = MatchTracker::default();
        tracker.building_hit(4, 2, 3, 10);
        assert!(tracker.building_damage(4).is_empty());
        tracker.observe_building_damage();
        for _ in 0..=MAX_PER_TICK {
            tracker.building_hit(4, 2, 3, 12);
        }
        assert_eq!(tracker.truncated_building_hits(), 1);
        assert_eq!(tracker.building_damage(4).len(), MAX_PER_TICK);
        assert!(tracker.building_damage(5).is_empty());
        tracker.building_hit(6, 8, 1, 3);
        assert_eq!(tracker.building_damage(6), &[(8, 1, 3)]);
        assert!(tracker.building_damage(4).is_empty());
    }
}
