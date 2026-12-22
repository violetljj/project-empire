//! Reserve an existing two-file way out of a busy town. In an older or
//! naturally narrow town, preserve two independent single-file streets.
use super::super::roads::{Tile, route};
use super::{Footprint, PlayerView, Roads};

// Population includes residents, not just the field army. Reserve a
// passing place only when more than a full company is actually here.
// New barracks use their own exit survey, not the crowd's waiting area.
pub(super) fn columns(view: &PlayerView, town: Footprint) -> bool {
    let yard = town.padded(6);
    view.own_entities
        .iter()
        .filter(|a| {
            yard.covers((a.x.div_euclid(1000), a.y.div_euclid(1000)))
                && super::super::soldier(view, a)
        })
        .nth(11)
        .is_some()
}

pub(super) struct Ways<'a> {
    town: Footprint,
    map: &'a Roads,
    wide: Vec<Tile>,
    bays: Option<Bays>,
    pair: Option<Pair<'a>>,
}

impl<'a> Ways<'a> {
    pub(super) fn survey(town: Footprint, map: &'a Roads, crowded: bool) -> Self {
        let wide = map.wide_exit(town, None).unwrap_or_default();
        let pair = if wide.is_empty() {
            Pair::survey(town, map)
        } else {
            None
        };
        Self {
            town,
            map,
            wide,
            bays: crowded.then(|| Bays::survey(town, map)),
            pair,
        }
    }

    /// Verify the original proposal can be rerouted before moving it.
    /// Other candidate lots simply prefer a clear witness. Do not run a
    /// separate city-wide search at every hypothetical orientation.
    pub(super) fn cuts(&self, site: Footprint, original: bool) -> bool {
        if self.bays.as_ref().is_some_and(|b| b.loses_face(site)) {
            return true;
        }
        if let Some(pair) = &self.pair {
            return if original {
                pair.cuts(site)
            } else {
                pair.first
                    .iter()
                    .chain(&pair.second)
                    .any(|&p| site.covers(p))
            };
        }
        self.wide.iter().any(|&(x, y)| site.intersects(x, y, 2, 2))
            && (!original || self.map.wide_exit(self.town, Some(site)).is_none())
    }
}

// A single wide avenue may start on the wrong side of the keep.
// Porters coming home have to be able to pass troops heading out,
// especially where a one-file lane turns around the corner. Keep
// the last *existing* two-by-two pocket on each working face.
struct Bays([Vec<Footprint>; 4]);

impl Bays {
    fn survey(town: Footprint, map: &Roads) -> Self {
        let mut faces: [Vec<_>; 4] = Default::default();
        let mut record = |face: usize, x, y| {
            let pad = Footprint {
                x,
                y,
                width: 2,
                height: 2,
            };
            if pad.tiles().all(|cell| map.open(cell)) {
                faces[face].push(pad);
            }
        };
        for x in town.x..town.x + town.width - 1 {
            record(0, x, town.y - 2);
            record(1, x, town.y + town.height);
        }
        for y in town.y..town.y + town.height - 1 {
            record(2, town.x - 2, y);
            record(3, town.x + town.width, y);
        }
        Self(faces)
    }

    fn loses_face(&self, site: Footprint) -> bool {
        self.0
            .iter()
            .any(|pads| !pads.is_empty() && pads.iter().all(|p| p.overlaps(site)))
    }
}

// A local test on the same chart as the main avenue. Exit by a tile
// beyond the housing belt, not by a short loop inside the courtyard.
fn street(town: Footprint, map: &Roads, blocked: impl Fn(Tile) -> bool) -> Option<Vec<Tile>> {
    let belt = town.padded(12);
    route(
        belt.padded(1),
        town.rim(),
        |p| map.open(p) && !blocked(p),
        |p| !belt.covers(p),
    )
}

/// The nearest known marker can be inside town. In that case a
/// route to the marker is not proof that troops can still leave.
pub(super) struct Outlet<'a> {
    town: Footprint,
    map: &'a Roads,
    path: Vec<Tile>,
}

impl<'a> Outlet<'a> {
    pub(super) fn survey(town: Footprint, map: &'a Roads, nearest: Option<&Tile>) -> Self {
        // A path to a distant marker is already protected by the full
        // chart. With no such marker, do not assume an outlet in fog.
        let path = if nearest.is_some_and(|&at| town.padded(12).covers(at)) {
            street(town, map, |_| false).unwrap_or_default()
        } else {
            Vec::new()
        };
        Self { town, map, path }
    }

    pub(super) fn spans(&self, site: Footprint) -> bool {
        self.path.iter().any(|&at| site.covers(at))
    }

    pub(super) fn sealed_by(&self, site: Footprint) -> bool {
        self.spans(site) && street(self.town, self.map, |p| site.covers(p)).is_none()
    }
}

struct Pair<'a> {
    town: Footprint,
    map: &'a Roads,
    first: Vec<Tile>,
    second: Vec<Tile>,
}

impl<'a> Pair<'a> {
    fn survey(town: Footprint, map: &'a Roads) -> Option<Self> {
        let mut pair = Self {
            town,
            map,
            first: Vec::new(),
            second: Vec::new(),
        };
        pair.first = street(town, map, |_| false)?;
        pair.second = street(town, map, |p| pair.first.contains(&p))?;
        Some(pair)
    }

    fn cuts(&self, site: Footprint) -> bool {
        let hit = |path: &[Tile]| path.iter().any(|&p| site.covers(p));
        let replacement;
        let keep = match (hit(&self.first), hit(&self.second)) {
            (false, false) => return false,
            (false, true) => &self.first,
            (true, false) => &self.second,
            (true, true) => {
                let Some(path) = street(self.town, self.map, |p| site.covers(p)) else {
                    return true;
                };
                replacement = path;
                &replacement
            }
        };
        // A shifted lot may reroute either street. If a greedy second path
        // fails, confirm a real one-tile bottleneck on the surviving one:
        // a tile shared by *all* possible departures must occur on it.
        street(self.town, self.map, |p| site.covers(p) || keep.contains(&p)).is_none()
            && keep
                .iter()
                .any(|&gate| street(self.town, self.map, |p| site.covers(p) || p == gate).is_none())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture() -> (Footprint, Roads, Footprint) {
        let engine = super::super::super::super::objective_tests::district_scene();
        let view = engine.world().desktop_player_view(0).unwrap();
        let town = Footprint {
            x: 2,
            y: 2,
            width: 4,
            height: 4,
        };
        let mut map = Roads::new(&view, town);
        map.mark(town.padded(13), false);
        // Two exit lanes on the same side and a single-width turn. There
        // is no two-by-two boulevard to protect with the usual check.
        for y in [2, 5] {
            map.mark(
                Footprint {
                    x: 6,
                    y,
                    width: 13,
                    height: 1,
                },
                true,
            );
        }
        let house = Footprint {
            x: 9,
            y: 4,
            width: 2,
            height: 2,
        };
        map.mark(house, true);
        (town, map, house)
    }

    #[test]
    fn the_local_queue_does_not_include_outlying_or_sheltered_troops() {
        let (town, _, _) = fixture();
        let mut view = super::super::super::tests::pass();
        let mut actor = view.own_entities[0].clone();
        actor.x = 3_500;
        actor.y = 8_500;
        view.own_entities = (0..11)
            .map(|id| {
                actor.id = id;
                actor.clone()
            })
            .collect();
        let mut away = actor.clone();
        away.id = 20;
        away.x = 21_500;
        view.own_entities.push(away);
        actor.id = 21;
        actor.garrisoned_in_id = Some(60000);
        view.own_entities.push(actor);
        assert!(!columns(&view, town));
        view.own_entities.last_mut().unwrap().garrisoned_in_id = None;
        assert!(columns(&view, town));
    }

    #[test]
    fn keep_one_turn_on_each_working_face_not_every_empty_tile() {
        let (town, mut map, _) = fixture();
        let patch = |x, y, width, height| Footprint {
            x,
            y,
            width,
            height,
        };
        let east = patch(6, 2, 2, 4);
        let south = patch(2, 6, 4, 2);
        map.mark(east, true);
        map.mark(south, true);
        let pads = Bays::survey(town, &map);
        // Two rows near either corner are enough; not one row at each end.
        assert!(!pads.loses_face(patch(7, 2, 2, 2)));
        assert!(!pads.loses_face(patch(6, 4, 2, 2)));
        let middle = patch(7, 3, 2, 2);
        assert!(pads.loses_face(middle));
        assert!(!pads.loses_face(patch(8, 3, 2, 2)));
        // A different face isn't a substitute. Nor does an already
        // narrow edge make a new building on this side a problem.
        map.mark(middle, false);
        let cramped = Bays::survey(town, &map);
        assert!(!cramped.loses_face(east));
        assert!(cramped.loses_face(patch(3, 7, 2, 2)));
    }

    #[test]
    fn the_only_route_beyond_a_local_marker_is_not_a_disposable_side_street() {
        let (town, mut map, house) = fixture();
        let nearby = (7, 5);
        assert!(!Outlet::survey(town, &map, Some(&nearby)).sealed_by(house));
        map.mark(
            Footprint {
                x: 8,
                y: 2,
                width: 1,
                height: 1,
            },
            false,
        );
        let lane = Outlet::survey(town, &map, Some(&nearby));
        assert!(lane.sealed_by(house));
        assert!(!lane.sealed_by(Footprint { y: 7, ..house }));
        // No prior outlet: do not forbid plans on the strength of a road
        // that could exist only beyond the player's chart.
        map.mark(
            Footprint {
                x: 8,
                y: 5,
                width: 1,
                height: 1,
            },
            false,
        );
        assert!(!Outlet::survey(town, &map, Some(&nearby)).sealed_by(house));
    }

    #[test]
    fn a_pocket_behind_the_town_is_not_a_second_gate() {
        let (town, mut map, house) = fixture();
        let pair = Pair::survey(town, &map).unwrap();
        assert!(pair.cuts(house));
        let nook = Footprint {
            x: 1,
            y: 7,
            ..house
        };
        assert!(!pair.cuts(nook));
        map.mark(house, false);
        map.mark(nook.padded(1), true);
        assert!(Pair::survey(town, &map).is_none());
    }

    #[test]
    fn a_real_bypass_keeps_the_original_lot_available() {
        let (town, mut map, house) = fixture();
        let bypass = Footprint {
            x: 8,
            y: 6,
            width: 4,
            height: 1,
        };
        map.mark(bypass, true);
        assert!(!Pair::survey(town, &map).unwrap().cuts(house));
        // Stopping one tile short leaves only a diagonal corner.
        map.mark(Footprint { width: 1, ..bypass }, false);
        assert!(Pair::survey(town, &map).unwrap().cuts(house));
    }

    #[test]
    fn keep_the_longer_two_file_road_even_when_the_flag_approach_is_narrow() {
        let (town, mut map, house) = fixture();
        let avenue = Footprint {
            x: 6,
            y: 2,
            width: 14,
            height: 2,
        };
        map.mark(avenue, true);
        // The last two rows at the flag itself do not form a wide road.
        assert!(map.boulevard(town, &[(17, 5)], None).is_none());
        let encroaches = Footprint { y: 3, ..house };
        // Legal, and two single files would still be able to leave.
        assert!(!Pair::survey(town, &map).unwrap().cuts(encroaches));
        let ways = Ways::survey(town, &map, false);
        assert!(!ways.wide.is_empty());
        assert!(ways.cuts(encroaches, true));
        assert!(!ways.cuts(house, true));

        // A second real avenue is an acceptable alternative, including
        // when the first one is the path found by the initial survey.
        map.mark(Footprint { y: 5, ..avenue }, true);
        let ways = Ways::survey(town, &map, false);
        assert!(ways.cuts(encroaches, false));
        assert!(!ways.cuts(encroaches, true));
    }

    #[test]
    fn keep_the_backup_when_relocating_is_possible_but_do_not_freeze_housing() {
        let (town, mut map, house) = fixture();
        let engine = super::super::super::super::objective_tests::district_scene();
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.population = 24;
        let planner = super::super::Egress::default();
        let place = |roads: &Roads| {
            planner
                .place(&view, &view.resolved_defs["house"], house, town, roads, &[])
                .map(|p| (p.x, p.y))
        };
        // Empty floor on a road is not a spare construction lot. With no
        // other choice, however, preserving the road is only a preference.
        assert_eq!(place(&map), Some((house.x, house.y)));
        let spare = Footprint { y: 6, ..house };
        map.mark(spare, true);
        assert_eq!(place(&map), Some((spare.x, spare.y)));
    }
}
