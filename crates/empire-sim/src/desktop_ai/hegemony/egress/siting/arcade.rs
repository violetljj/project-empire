//! A market can borrow a through street, not simply grow into a bigger box.
//! Try two local orientations only on a fresh, uncommitted economy order.
use super::super::roads::Tile;
use super::*;

pub(super) fn flexible(view: &PlayerView, def: &EntityDef) -> bool {
    // A second network node is measured against an exact link radius by
    // the economy planner. Leave that order alone, as for a border mission.
    let Some(rule) = view
        .desktop_city
        .as_ref()
        .and_then(|c| c.rules.as_ref())
        .and_then(|r| r.network.as_ref())
    else {
        return true;
    };
    let node = |d: &EntityDef| d.tags.iter().any(|tag| rule.building_tags.contains(tag));
    !node(def)
        || !view
            .own_entities
            .iter()
            .any(|e| e.hp > 0 && view.resolved_defs.get(&e.def_id).is_some_and(node))
}

pub(super) fn same_ward(view: &PlayerView, old: Footprint, site: Footprint) -> bool {
    let Some(ward) = view
        .desktop_city
        .as_ref()
        .and_then(|c| c.rules.as_ref())
        .and_then(|r| r.ward.as_ref())
    else {
        return true;
    };
    let district = |p: Footprint| {
        (
            p.x.div_euclid(ward.grid_size_tiles),
            p.y.div_euclid(ward.grid_size_tiles),
        )
    };
    district(site) == district(old)
}

pub(super) struct Street<'a> {
    pub town: Footprint,
    pub map: &'a Roads,
    pub exit: &'a [Tile],
    pub fronts: &'a [Yard],
}

impl Street<'_> {
    // A clear line to the town square is a useful secondary avenue even
    // when the flag lies on another side. Require a real continuation at
    // the far end; two blind pockets beside a shop are not an avenue.
    fn towards_square(&self, a: Tile, b: Tile) -> bool {
        let dx = (a.0 - b.0).signum();
        let dy = (a.1 - b.1).signum();
        if !self.map.open((b.0 - dx, b.1 - dy)) {
            return false;
        }
        for step in 1..=6 {
            let p = (a.0 + step * dx, a.1 + step * dy);
            if self.town.covers(p) {
                return true;
            }
            if !self.map.open(p) {
                break;
            }
        }
        false
    }

    fn score(&self, p: Footprint) -> Option<u32> {
        let wings = p.wings();
        let blocked = |t| wings.iter().any(|w| w.covers(t));
        if self.exit.iter().any(|&t| blocked(t)) {
            return None;
        }
        let mut square = false;
        for (a, b) in p.mouths() {
            if !self.map.open(a) || !self.map.open(b) {
                return None;
            }
            square |= self.towards_square(a, b) || self.towards_square(b, a);
        }
        // The shops must run *parallel* to the axis of travel. Merely
        // touching an exit (e.g. the inside of a bend) is not enough.
        let main =
            self.exit.iter().filter(|&&t| p.covers(t)).count() >= p.width.min(p.height) as usize;
        if !main && !square {
            return None;
        }
        let clear = |t| self.map.open(t) && !blocked(t);
        if self
            .fronts
            .iter()
            .any(|&front| p.padded(3).covers(front.apron(0, 0)) && !roomy(front, clear))
            || self.map.severs(p, blocked)
        {
            return None;
        }
        // A main route can run through the hall, then double back at a
        // tree wall. Prefer a proven opening ahead of each door, without
        // forbidding a real bend if the town has no other legal option.
        Some(2 * blind_ends(p, |t| self.map.open(t)) + u32::from(!main))
    }

    pub(super) fn choose(
        &self,
        view: &PlayerView,
        def: &EntityDef,
        old: Footprint,
        span: i32,
        reserved: impl Fn(Footprint) -> bool,
    ) -> Option<Footprint> {
        let origin = Vec2i { x: old.x, y: old.y };
        let depth = old.height;
        let mut plan = def.clone();
        let mut best = None;
        for (width, height) in [(span, depth), (depth, span)] {
            plan.footprint.tiles_x = Some(width);
            plan.footprint.tiles_y = Some(height);
            let site = |x, y| Footprint {
                x,
                y,
                width,
                height,
            };
            let chosen = preparation::build_matching(view, &plan, &origin, 0..=2, |cx, cy| {
                let p = site(cx - width / 2, cy - height / 2);
                if reserved(p)
                    || !same_ward(view, old, p)
                    || !p
                        .tiles()
                        .all(|(x, y)| view.is_visible(x, y) && self.map.open((x, y)))
                {
                    return None;
                }
                self.score(p)
            });
            if let Some(SimCommand::Build {
                tile_x: x,
                tile_y: y,
                ..
            }) = chosen
            {
                let p = site(x, y);
                let rank = (self.score(p)?, (x - old.x).abs().max((y - old.y).abs()));
                if best.is_none_or(|(key, _)| rank < key) {
                    best = Some((rank, p));
                }
            }
        }
        best.map(|(_, p)| p)
    }
}

fn blind_ends(hall: Footprint, open: impl Fn(Tile) -> bool) -> u32 {
    let mut near = false;
    let mut far = false;
    for (a, b) in hall.mouths() {
        let dx = (b.0 - a.0).signum();
        let dy = (b.1 - a.1).signum();
        near |= open((a.0 - dx, a.1 - dy));
        far |= open((b.0 + dx, b.1 + dy));
    }
    u32::from(!near) + u32::from(!far)
}

#[test]
fn a_hall_with_at_least_one_way_forward_at_each_end_beats_a_forced_turn() {
    for rotate in [false, true] {
        let hall = Footprint {
            x: 8,
            y: 8,
            width: if rotate { 3 } else { 4 },
            height: if rotate { 4 } else { 3 },
        };
        let rank = |clear: &[Tile]| {
            blind_ends(hall, |(x, y)| {
                let point = if rotate { (y, x) } else { (x, y) };
                clear.contains(&point)
            })
        };
        // Two free mouths alone, followed immediately by walls.
        assert_eq!(rank(&[(9, 7), (10, 7), (9, 11), (10, 11)]), 2);
        assert_eq!(rank(&[(9, 6), (10, 6)]), 1);
        assert_eq!(rank(&[(9, 6), (10, 12)]), 0);
        assert_eq!(rank(&[(10, 6), (9, 12)]), 0);
    }
}
