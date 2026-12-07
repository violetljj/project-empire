use crate::{
    engine::{Entity, World},
    mechanics::chain::{gap, rect},
};
use empire_contracts::generated::RailMechanic;
use std::collections::{BTreeMap, VecDeque};

#[derive(Default)]
pub(super) struct Layout {
    tracks: BTreeMap<(i32, i32), u32>,
    mines: Vec<(u32, (i32, i32, i32, i32))>,
}

impl Layout {
    pub(super) fn collect(w: &World, owner: i32, r: &RailMechanic) -> Self {
        let mut l = Self::default();
        for e in w.entities.iter().filter(|e| e.hp > 0 && e.is_complete) {
            if e.owner_id == owner && e.def_id == r.track_def_id {
                if let Some(p) = e.tile_x.zip(e.tile_y) {
                    l.tracks.insert(p, e.id);
                }
            } else if (e.owner_id == owner || e.owner_id < 0)
                && e.resource_remaining.is_some_and(|q| q > 0)
                && r.mine_def_ids.contains(&e.def_id)
            {
                l.mines.push((e.id, rect(w, e)));
            }
        }
        l
    }

    /// Adjacent track cells only; proximity to a disconnected island is never a rail connection.
    pub(super) fn trace(
        &self,
        w: &World,
        foundry: &Entity,
        r: &RailMechanic,
    ) -> Option<(u32, Vec<u32>)> {
        self.search(w, foundry, r, |x, y| {
            self.mines
                .iter()
                .find(|(_, span)| gap(*span, (x, y, x, y)) <= r.link_radius_tiles)
                .map(|(id, _)| *id)
        })
    }

    /// A loaded wagon can only rejoin the rail at its current track, never cross a gap on foot.
    pub(super) fn homeward(
        &self,
        w: &World,
        foundry: &Entity,
        cart: &Entity,
        r: &RailMechanic,
    ) -> Option<Vec<u32>> {
        let at = (cart.x.div_euclid(1000), cart.y.div_euclid(1000));
        self.search(w, foundry, r, |x, y| ((x, y) == at).then_some(0))
            .map(|(_, route)| route)
    }

    fn search(
        &self,
        w: &World,
        foundry: &Entity,
        r: &RailMechanic,
        goal: impl Fn(i32, i32) -> Option<u32>,
    ) -> Option<(u32, Vec<u32>)> {
        let span = rect(w, foundry);
        let mut seen = BTreeMap::new();
        let mut queue = VecDeque::new();
        for &(x, y) in self.tracks.keys() {
            if gap(span, (x, y, x, y)) <= r.link_radius_tiles {
                seen.insert((x, y), None);
                queue.push_back((x, y));
            }
        }
        while let Some((x, y)) = queue.pop_front() {
            if let Some(mine) = goal(x, y) {
                let mut route = Vec::new();
                let mut pos = Some((x, y));
                while let Some(p) = pos {
                    route.push(self.tracks[&p]);
                    pos = seen[&p];
                }
                route.reverse();
                return Some((mine, route));
            }
            for p in [(x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)] {
                if self.tracks.contains_key(&p)
                    && let std::collections::btree_map::Entry::Vacant(slot) = seen.entry(p)
                {
                    slot.insert(Some((x, y)));
                    queue.push_back(p);
                }
            }
        }
        None
    }
}
