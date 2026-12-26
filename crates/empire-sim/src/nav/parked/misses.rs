//! An occupied destination can prompt thousands of lattice expansions even
//! when nothing in the pocket changed. Keep failed proofs for one actor,
//! separately for a terrain detour and its ordinary local destination.
use super::{Disc, MissKey, disc_key};
use crate::math::MILLI_TILE;
use empire_contracts::generated::Vec2i;
use std::sync::Arc;

type DiscKey = (i32, i32, i32, i32);

#[derive(Clone, Copy, Default)]
pub(super) struct Extent {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}

impl Extent {
    pub(super) fn new(start: &Vec2i, goal: &Vec2i) -> Self {
        // Includes every entrance (2.5 * 500) and every start enclosure
        // probe (28.5 * 40), also on early exits before the first expansion.
        Self {
            left: (start.x - 2 * MILLI_TILE).min(goal.x),
            top: (start.y - 2 * MILLI_TILE).min(goal.y),
            right: (start.x + 2 * MILLI_TILE).max(goal.x),
            bottom: (start.y + 2 * MILLI_TILE).max(goal.y),
        }
    }

    pub(super) fn include(&mut self, x: i32, y: i32) {
        // All eight edge endpoints are within half a tile. A pocket BFS
        // supplies tile centres instead, covering the whole tested tile.
        self.left = self.left.min(x - MILLI_TILE / 2);
        self.top = self.top.min(y - MILLI_TILE / 2);
        self.right = self.right.max(x + MILLI_TILE / 2);
        self.bottom = self.bottom.max(y + MILLI_TILE / 2);
    }

    fn nearby(&self, (_, x, y, radius): DiscKey) -> bool {
        // Buckets are assigned by the entire disc AABB and a probe reads
        // its entire tile, not just the point where the probe landed.
        let pad = radius + MILLI_TILE;
        x + pad >= self.left
            && x - pad <= self.right
            && y + pad >= self.top
            && y - pad <= self.bottom
    }
}

pub(super) struct Miss {
    pub(super) key: MissKey,
    pub(super) grid: Arc<()>,
    pub(super) coarse_only: bool,
    pub(super) tested: Extent,
    pub(super) discs: Vec<DiscKey>,
}

impl Miss {
    pub(super) fn exact(&self, discs: &[Disc]) -> bool {
        self.discs.iter().copied().eq(discs.iter().map(disc_key))
    }

    // Compare both sides, including new arrivals. The lattice witness
    // alone says nothing about alternative paths through portals.
    pub(super) fn same_lattice(&self, discs: &[Disc]) -> bool {
        // The eight-disc threshold changes the pocket test at expansion 256.
        (self.discs.len() >= 8) == (discs.len() >= 8) && self.same_in(discs, self.tested)
    }

    // Only after same_lattice has certified self.tested.
    pub(super) fn same_portals(&self, discs: &[Disc], from: &Vec2i, to: &Vec2i) -> bool {
        // All candidate points and every segment between them are in this
        // rectangle. A generating centre is at most radius + 176 units from
        // its point on either axis, including truncation on the second disc;
        // nearby allows a whole extra tile. Non-street searches have no cap.
        let (left, top, right, bottom) = super::portals::street_window(from, to);
        (self.tested.left <= left
            && self.tested.top <= top
            && self.tested.right >= right
            && self.tested.bottom >= bottom)
            || self.same_in(
                discs,
                Extent {
                    left,
                    top,
                    right,
                    bottom,
                },
            )
    }

    fn same_in(&self, discs: &[Disc], area: Extent) -> bool {
        self.discs
            .iter()
            .copied()
            .filter(|&d| area.nearby(d))
            .eq(discs.iter().map(disc_key).filter(|&d| area.nearby(d)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::{
        AgentFrame, LAND, NavGrid, OrcaAgent, ParkedPath, ParkedQuery, TravelProfile,
    };
    use empire_contracts::map::{MapDocument, TerrainType};

    fn map() -> NavGrid {
        let fixture: serde_json::Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut map: MapDocument =
            serde_json::from_value(fixture["config"]["map"].clone()).unwrap();
        map.terrain.fill(TerrainType::Grass);
        map.elevation.fill(0);
        map.bridges = None;
        map.territory = None;
        NavGrid::new(&map)
    }

    fn run(
        work: &mut ParkedPath,
        nav: &NavGrid,
        group: &[OrcaAgent],
        skip: bool,
    ) -> (Vec<Vec2i>, bool) {
        let mut frame = AgentFrame::default();
        frame.rebuild_ordered(group.iter().copied());
        let p = TravelProfile {
            mask: LAND,
            team: Some(1),
            radius: 280,
            excluded_tiles: None,
        };
        let query = ParkedQuery::for_frame(&frame, &group[0], false, |_| false, skip);
        work.around(
            nav,
            &group[0],
            &Vec2i { x: 10500, y: 6500 },
            p,
            &frame,
            query,
            |_| false,
        )
    }

    #[test]
    fn a_far_change_can_reuse_a_failed_search_but_a_near_change_and_open_gate_cannot() {
        for streets in [false, true] {
            retry_after_edits(streets);
        }
    }

    fn retry_after_edits(streets: bool) {
        let mut nav = map();
        nav.street_traffic = streets;
        nav.stamp_obstacle(9, 5, 3, 1, 1, None);
        nav.stamp_obstacle(9, 7, 3, 1, 1, None);
        nav.stamp_obstacle(9, 6, 1, 1, 1, None);
        nav.stamp_obstacle(11, 6, 1, 1, 1, None);
        let actor = |id, x, y| OrcaAgent {
            id,
            x,
            y,
            vx: 0,
            vy: 0,
            radius: 280,
            speed: 80,
            moving: id == 1,
            layer: Some(0),
        };
        let mut group = [
            actor(1, 6500, 6500),
            // Block the ray, but leave room between this inflated disc
            // and the two wall corners when the door opens.
            actor(2, 7900, 6500),
            actor(3, 17500, 17500),
        ];
        let mut cache = ParkedPath::default();
        let slot = (1, false);
        assert_eq!(run(&mut cache, &nav, &group, false), (vec![], true));
        assert!(cache.misses[&slot].exact(&cache.discs));
        let indexed = cache.occupied_buckets.clone();
        group[2].y -= 900;
        assert_eq!(
            run(&mut cache, &nav, &group, false),
            run(&mut ParkedPath::default(), &nav, &group, false)
        );
        assert!(!cache.misses[&slot].exact(&cache.discs));
        assert!(cache.misses[&slot].same_lattice(&cache.discs));
        assert_eq!(cache.occupied_buckets == indexed, streets);
        // A new disc can form a portal past the goal without touching
        // the initial lattice extent. The old proof must not suppress it.
        let from = group[0].position();
        let to = Vec2i { x: 10500, y: 6500 };
        let mut changed = cache.discs.clone();
        changed[1].x = 12800;
        changed[1].y = 6500;
        let mut previous = cache.misses.remove(&slot).unwrap();
        let saved = previous.tested;
        previous.tested = Extent::new(&from, &to);
        assert!(previous.same_lattice(&changed));
        assert!(!previous.same_portals(&changed, &from, &to));
        previous.tested = saved;
        cache.misses.insert(slot, previous);
        group[1].y += 100;
        assert_eq!(run(&mut cache, &nav, &group, false), (vec![], true));
        assert!(cache.misses[&slot].exact(&cache.discs));
        // A skipped fine search is not a proof for an unrestricted retry.
        cache.misses.get_mut(&slot).unwrap().coarse_only = true;
        assert_eq!(run(&mut cache, &nav, &group, false), (vec![], true));
        assert!(!cache.misses[&slot].coarse_only);
        // A second world can have the same generation numbers without
        // the sealed room. Its first visit must ignore the old proof.
        let mut other = map();
        other.street_traffic = streets;
        assert!(other.restore_generations(nav.revision, nav.save_generations()));
        let fresh = run(&mut ParkedPath::default(), &other, &group, false);
        assert!(!fresh.0.is_empty());
        assert_eq!(run(&mut cache, &other, &group, false), fresh);
        nav.stamp_obstacle(9, 6, 1, 1, -1, None);
        let reopened = run(&mut cache, &nav, &group, false);
        assert!(!reopened.0.is_empty());
        assert_eq!(
            reopened,
            run(&mut ParkedPath::default(), &nav, &group, false)
        );
    }
}
