//! A parade ground needs a way out. The ordinary two-file road starts at
//! the town center; training buildings may be on the other side of town.
use super::super::roads::{Tile, route};
use super::{EntityKind, Footprint, PlayerView, Roads, Yard, recruits};

/// Lots moved away from one doorway must also respect other producers.
/// Start at the actual muster square, not whichever side of the building
/// happens to be nearest the road. A two-file route is preferable; keep the
/// last single file open if the wider column has to turn sideways.
pub(super) fn unaffected(
    roads: &Roads,
    fronts: &[Yard],
    exit: &[Tile],
    site: Footprint,
) -> Vec<Footprint> {
    let mut keep = Vec::new();
    for front in fronts {
        let (x, y) = front.apron(0, 0);
        let door = Footprint {
            x,
            y,
            width: 1,
            height: 1,
        };
        let survey = door.padded(12);
        let join = exit
            .iter()
            .rev()
            .find(|&&tile| survey.covers(tile) && !door.padded(5).covers(tile))
            .or_else(|| exit.first().filter(|&&p| survey.covers(p)));
        let Some(&join) = join else { continue };
        for width in [2, 1] {
            let square = |(x, y)| Footprint {
                x,
                y,
                width,
                height: width,
            };
            let around = square((x + 1 - width, y + 1 - width));
            let Some(path) = route(
                survey,
                around.tiles(),
                |p| square(p).tiles().all(|tile| roads.open(tile)),
                |p| square(p).covers(join),
            ) else {
                continue;
            };
            if !path.iter().any(|&p| square(p).overlaps(site)) {
                keep.extend(path.into_iter().map(square));
            }
            break;
        }
    }
    keep
}

#[derive(Default)]
pub(super) struct Approach {
    pub reserved: Vec<Footprint>,
    camps: Vec<Footprint>,
}

impl Approach {
    // Check replacements too. A detour from the *town* may still exist
    // while the entire muster square gets funnelled into a one-file lane
    // full of returning residents.
    pub(super) fn blocks_yard(&self, town: Footprint, plot: Footprint) -> bool {
        self.camps.iter().any(|&camp| joins(town, plot, camp))
    }
}

// Touching the corner of a building does not close its face. There must
// be positive overlap at both ends, not just two neighbours on one side.
fn joins(a: Footprint, lot: Footprint, b: Footprint) -> bool {
    let across = |west: Footprint, east: Footprint| {
        west.x + west.width == lot.x
            && lot.x + lot.width == east.x
            && west.y < lot.y + lot.height
            && lot.y < west.y + west.height
            && east.y < lot.y + lot.height
            && lot.y < east.y + east.height
    };
    let along = |north: Footprint, south: Footprint| {
        north.y + north.height == lot.y
            && lot.y + lot.height == south.y
            && north.x < lot.x + lot.width
            && lot.x < north.x + north.width
            && south.x < lot.x + lot.width
            && lot.x < south.x + south.width
    };
    across(a, b) || across(b, a) || along(a, b) || along(b, a)
}

/// Prefer other lots if building would cut an existing, charted column
/// route. No movement privileges or permanent restrictions on housing.
pub(super) fn approach(
    view: &PlayerView,
    town: Footprint,
    roads: &Roads,
    exit: &[Tile],
    site: Footprint,
) -> Approach {
    let survey = town.padded(14);
    if !survey.overlaps(site) {
        return Approach::default();
    }
    let toward = exit
        .iter()
        .rev()
        .find(|&&p| !town.padded(10).covers(p))
        .or_else(|| exit.first());
    let mut result = Approach::default();
    for actor in &view.own_entities {
        if actor.hp <= 0 {
            continue;
        }
        let Some(def) = view.resolved_defs.get(&actor.def_id) else {
            continue;
        };
        if def.kind != EntityKind::Building || !def.tags.iter().any(|t| t == "military") {
            continue;
        }
        let hall = Footprint::of(actor, def);
        if !survey.overlaps(hall) {
            continue;
        }
        if !actor.open_passage {
            if recruits(def) && def.footprint.blocks_movement {
                result.camps.push(hall);
            }
            // A solid barracks needs only one working forecourt. Do not
            // move a house if the two-file column can go around it, or
            // when there was no wide path to protect in the first place.
            if !exit.is_empty()
                && view.inward_muster
                && recruits(def)
                && hall.padded(7).overlaps(site)
                && let Some(path) = roads.boulevard(hall, exit, None)
            {
                let blocks = |(x, y)| Footprint {
                    x,
                    y,
                    width: 2,
                    height: 2,
                };
                if path.iter().copied().any(|p| site.overlaps(blocks(p)))
                    && roads.boulevard(hall, exit, Some(site)).is_none()
                {
                    result.reserved.extend(path.into_iter().map(blocks));
                }
            }
            continue;
        }
        // A static camp or house can otherwise grow across the mouth
        // even when a narrow passage is still legally traversable.
        // An open through-hall has two usable side lanes even
        // before we know a road to a distant flag. Preserve the
        // turning spaces while the main exit is still unexplored.
        result.reserved.push(hall.padded(2));
        let Some(toward) = toward else { continue };
        let square = |(x, y)| Footprint {
            x: x - 1,
            y: y - 1,
            width: 3,
            height: 3,
        };
        let path = route(
            survey,
            hall.padded(1).rim(),
            |p| square(p).tiles().all(|q| roads.open(q)),
            |p| square(p).padded(2).covers(*toward),
        );
        if let Some(path) = path {
            result.reserved.extend(path.into_iter().map(square));
        }
    }
    result
}

#[test]
fn a_replacement_lot_must_not_shift_the_blockage_to_another_company() {
    let engine = super::super::super::objective_tests::district_scene();
    let view = engine.world().desktop_player_view(0).unwrap();
    let camp = Footprint {
        x: 3,
        y: 4,
        width: 2,
        height: 2,
    };
    let mut map = Roads::new(&view, camp);
    let front = super::yard(
        &view,
        (3, 4),
        (2, 2),
        Some(&super::Vec2i { x: 14000, y: 5000 }),
    );
    let (x, y) = front.apron(0, 0);
    let street = Footprint {
        x,
        y,
        width: 8,
        height: 2,
    };
    map.mark(street.padded(1), false);
    map.mark(street, true);
    let join = [(x + 7, y)];
    let original = Footprint {
        x,
        y: y + 3,
        ..camp
    };
    let shifting = Footprint {
        x: x + 4,
        y: y + 1,
        ..camp
    };
    let way = unaffected(&map, &[front], &join, original);
    assert!(way.iter().any(|p| p.overlaps(shifting)));
    assert!(!way.iter().any(|p| p.overlaps(original)));
    // A single-file exit still matters, but a building beside it is fine.
    map.mark(
        Footprint {
            y: y + 1,
            height: 1,
            ..street
        },
        false,
    );
    let path = unaffected(&map, &[front], &join, original);
    assert!(path.iter().any(|p| p.covers((x + 4, y))));
    assert!(!path.iter().any(|p| p.overlaps(shifting)));
    assert!(unaffected(&map, &[front], &[], original).is_empty());
}

#[test]
fn avoid_connecting_a_solid_camp_and_the_town_with_a_house() {
    // One tile overlaps each wall. The two faces need not line up.
    let plot = |x, y, width, height| Footprint {
        x,
        y,
        width,
        height,
    };
    let town = plot(5, 3, 4, 4);
    let camp = plot(9, 9, 2, 2);
    let gap = plot(8, 7, 2, 2);
    assert!(joins(town, gap, camp));
    assert!(joins(camp, gap, town));
    assert!(!joins(town, plot(7, 7, 2, 2), camp));
    assert!(!joins(town, plot(9, 7, 2, 2), camp));
    assert!(!joins(town, plot(8, 7, 2, 1), camp));
    assert!(joins(plot(3, 5, 4, 4), plot(7, 8, 2, 2), plot(9, 9, 2, 2)));
    let through = Approach::default();
    assert!(!through.blocks_yard(town, gap));
}
