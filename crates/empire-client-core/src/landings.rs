//! Shared evidence for a sound or a burst of splinters, never a hit test.
//! The caller must already have observed a loss on the same actor.
use bevy::math::Vec2;
use empire_contracts::generated::ProjectileRenderStateKind as Kind;
use empire_host::runner::{EntityView, WorldView};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default)]
pub struct Landings(BTreeMap<(i32, i32), Vec<Arrival>>);

pub struct Arrival {
    pub kind: Kind,
    pub travel: Vec2,
    owner: i32,
    end: Vec2,
}

impl Landings {
    /// We may advance a previously public velocity by **one** tick, and only
    /// if the path is still in view. No target, new launch or hidden endpoint.
    pub fn observed(before: &WorldView, now: &WorldView, accept: impl Fn(Kind) -> bool) -> Self {
        let mut result = Self::default();
        let (Some(old), Some(seat)) = (&before.player_view, &now.player_view) else {
            return result;
        };
        if old.player_id != seat.player_id || now.tick.checked_sub(before.tick) != Some(1) {
            return result;
        }
        let mut flying = None;
        for p in before.projectiles.iter().filter(|p| accept(p.kind)) {
            let live = flying.get_or_insert_with(|| {
                now.projectiles
                    .iter()
                    .map(|q| q.id)
                    .collect::<BTreeSet<_>>()
            });
            if live.contains(&p.id) || (p.vx == 0 && p.vy == 0) {
                continue;
            }
            let (x, y) = (p.x + p.vx, p.y + p.vy);
            let tile = (x.div_euclid(1000), y.div_euclid(1000));
            if seat.is_visible(tile.0, tile.1)
                && seat.is_visible(p.x.div_euclid(1000), p.y.div_euclid(1000))
            {
                result.0.entry(tile).or_default().push(Arrival {
                    kind: p.kind,
                    travel: Vec2::new(p.vx as f32, p.vy as f32) * 0.001,
                    owner: p.owner_id,
                    end: Vec2::new(x as f32, y as f32) * 0.001,
                });
            }
        }
        result
    }

    /// One spent shot cannot sound on a whole formation. Search across
    /// tile edges, not just the victim's cell, and prefer the nearest end.
    pub fn take(&mut self, actor: &EntityView, structural: bool) -> Option<Arrival> {
        if self.0.is_empty() {
            return None;
        }
        let tile = (actor.x.div_euclid(1000), actor.y.div_euclid(1000));
        let at = Vec2::new(actor.x as f32, actor.y as f32) * 0.001;
        let mut best = None;
        let mut limit = 0.55 * 0.55;
        for x in tile.0 - 1..=tile.0 + 1 {
            for y in tile.1 - 1..=tile.1 + 1 {
                let Some(group) = self.0.get(&(x, y)) else {
                    continue;
                };
                for (i, p) in group.iter().enumerate() {
                    let d = p.end.distance_squared(at);
                    if d <= limit
                        && p.owner != actor.owner_id
                        && (structural || !matches!(p.kind, Kind::Boulder | Kind::Cannonball))
                    {
                        best = Some(((x, y), i));
                        limit = d;
                    }
                }
            }
        }
        let (tile, i) = best?;
        Some(self.0.get_mut(&tile)?.swap_remove(i))
    }
}

#[test]
fn a_neighbouring_tile_can_be_closer_but_each_arrival_is_spent_only_once() {
    let mut ends = Landings::default();
    let at = EntityView {
        x: 1005,
        y: 501,
        owner_id: 1,
        ..EntityView::default()
    };
    for (owner, x, kind) in [
        (0, 0.98, Kind::FireStream),
        (0, 1.27, Kind::Cannonball),
        (1, 1.0, Kind::Arrow),
    ] {
        ends.0.entry((x as i32, 0)).or_default().push(Arrival {
            kind,
            travel: Vec2::X,
            owner,
            end: Vec2::new(x, 0.5),
        });
    }
    assert_eq!(ends.take(&at, true).unwrap().kind, Kind::FireStream);
    assert!(ends.take(&at, false).is_none());
    assert_eq!(ends.take(&at, true).unwrap().kind, Kind::Cannonball);
    assert!(ends.take(&at, true).is_none());
}
