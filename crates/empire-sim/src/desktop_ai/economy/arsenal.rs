//! Lay a compact production line around a surveyed deposit. If its mine is exhausted
//! or a track is destroyed, extend the same foundry to the nearest usable deposit.
use super::placement::{Plot, Sites, tile};
use crate::engine::{PlayerView, VisibleEntityView, muster::Yard, plots};
use empire_contracts::generated::{DesktopHudRailStatus, EntityDef, EntityKind, SimCommand, Vec2i};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

type Cell = (i32, i32);
const SIDES: [Cell; 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];

pub(super) fn gap(a: Plot, b: Plot) -> i32 {
    (a.x - b.x - b.width + 1)
        .max(b.x - a.x - a.width + 1)
        .max(0)
        + (a.y - b.y - b.height + 1)
            .max(b.y - a.y - a.height + 1)
            .max(0)
}

pub(super) fn footprint(entity: &VisibleEntityView, def: &EntityDef) -> Plot {
    let w = entity
        .footprint_tiles_x
        .or(def.footprint.tiles_x)
        .unwrap_or(1);
    let h = entity
        .footprint_tiles_y
        .or(def.footprint.tiles_y)
        .unwrap_or(1);
    Plot {
        x: (entity.x - w * 500).div_euclid(1000),
        y: (entity.y - h * 500).div_euclid(1000),
        width: w,
        height: h,
    }
}

fn around(anchor: Plot, def: &EntityDef, radius: i32) -> impl Iterator<Item = Plot> + '_ {
    let w = def.footprint.tiles_x.unwrap_or(1);
    let h = def.footprint.tiles_y.unwrap_or(1);
    (anchor.y - radius - h + 1..anchor.y + anchor.height + radius)
        .flat_map(move |y| {
            (anchor.x - radius - w + 1..anchor.x + anchor.width + radius)
                .map(move |x| Plot::new(x, y, def))
        })
        .filter(move |plot| (1..=radius).contains(&gap(anchor, *plot)))
}

// A company needs room for two files at its actual door. This is a preference:
// a village with only a single-file lane can still raise a levy.
pub(in crate::desktop_ai) fn yard(
    view: &PlayerView,
    corner: Cell,
    size: Cell,
    rally: Option<&Vec2i>,
) -> Yard {
    Yard::project_producer(
        (view.map_width, view.map_height),
        (
            corner.0 * 1000 + size.0 * 500,
            corner.1 * 1000 + size.1 * 500,
        ),
        rally,
        corner,
        size,
    )
}

pub(in crate::desktop_ai) fn roomy(yard: Yard, open: impl Fn(Cell) -> bool) -> bool {
    let file = |side| open(yard.apron(side, 0)) && open(yard.apron(side, 1));
    // A clear straight exit costs a few tile probes. Check bends only when
    // needed: a two-by-two courtyard with no outlet is not a street.
    file(0)
        && (file(-1) || file(1))
        && (open(yard.apron(0, 2)) && open(yard.apron(0, 3))
            || exit_reaches_street(yard.apron(0, 0), open))
}

#[derive(PartialEq, Eq)]
enum Access {
    Open,
    Tight,
    Shut,
}

pub(in crate::desktop_ai) fn can_muster_at(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    muster_exit(
        view,
        footprint(actor, &view.resolved_defs[&actor.def_id]),
        None,
        actor.rally_point.as_ref(),
    ) != Access::Shut
}

pub(in crate::desktop_ai) fn can_muster_from_plan(
    view: &PlayerView,
    def: &EntityDef,
    center_x: i32,
    center_y: i32,
) -> bool {
    let mut plot = Plot::new(center_x, center_y, def);
    plot.x -= plot.width / 2;
    plot.y -= plot.height / 2;
    muster_exit(view, plot, None, None) != Access::Shut
}

fn muster_exit(
    view: &PlayerView,
    shop: Plot,
    furnace: Option<Plot>,
    rally: Option<&Vec2i>,
) -> Access {
    let yard = yard(view, (shop.x, shop.y), (shop.width, shop.height), rally);
    let origin = if view.inward_muster {
        yard.apron(0, 0)
    } else {
        (shop.x + shop.width / 2, shop.y + shop.height)
    };
    let mut obstacles = vec![shop];
    obstacles.extend(furnace);
    let deposits = view.surveyed_cells();
    for actor in view.survey_actors().filter(|e| e.hp > 0) {
        if (actor.x / 1000 - origin.0).abs() > 10 || (actor.y / 1000 - origin.1).abs() > 10 {
            continue;
        }
        let def = &view.resolved_defs[&actor.def_id];
        if def.footprint.blocks_movement && (!view.inward_muster || def.kind != EntityKind::Unit) {
            let area = footprint(actor, def);
            let size = (area.width, area.height);
            if actor.open_passage {
                obstacles.extend(plots::wings((area.x, area.y), size).map(
                    |(x, y, width, height)| Plot {
                        x,
                        y,
                        width,
                        height,
                    },
                ));
            } else {
                obstacles.push(area);
            }
        }
    }
    let open = |(x, y): Cell| {
        x >= 0
            && y >= 0
            && x < view.map_width
            && y < view.map_height
            // The original local probe ignores even known obstacles beyond
            // ten tiles from the front door. Keep that limit for side exits.
            && !((x - origin.0).abs() <= 10 && (y - origin.1).abs() <= 10 && deposits(x, y))
            && !obstacles
                .iter()
                .any(|p| (p.x..p.x + p.width).contains(&x) && (p.y..p.y + p.height).contains(&y))
            && (view.is_bridge_tile(x, y)
                || !matches!(
                    view.tile_terrain(x, y),
                    Some(
                        empire_contracts::map::TerrainType::DeepWater
                            | empire_contracts::map::TerrainType::ShallowWater
                            | empire_contracts::map::TerrainType::Rock
                    )
                ))
    };
    if !view.inward_muster {
        // Classic nearest-tile spawning keeps its old south-door fallback.
        return if !open(origin) || exit_reaches_street(origin, open) {
            Access::Open
        } else {
            Access::Shut
        };
    }
    if roomy(yard, open) {
        return Access::Open;
    }
    if exit_reaches_street(origin, open) {
        return Access::Tight;
    }
    // A walled-in front isn't a sealed producer: the desktop spawner also
    // checks side doors. Do not mistake a lone empty pocket for a way out.
    let (x, y) = (shop.x, shop.y);
    let (right, bottom) = (x + shop.width, y + shop.height);
    let mut sides = (x..right)
        .flat_map(|i| [(i, y - 1), (i, bottom)])
        .chain((y..bottom).flat_map(|j| [(x - 1, j), (right, j)]));
    if sides.any(|p| p != origin && exit_reaches_street(p, open)) {
        Access::Tight
    } else {
        Access::Shut
    }
}

fn exit_reaches_street(origin: Cell, open: impl Fn(Cell) -> bool) -> bool {
    if !open(origin) {
        return false;
    }
    // Reaching distance three ends the search, so only the 5x5 interior
    // can enter the queue. Its one-tile rim includes every probed neighbour.
    let mut queue = [origin; 25];
    let (mut head, mut tail) = (0, 1);
    let mut visited = [false; 49];
    visited[24] = true;
    while head < tail {
        let (x, y) = queue[head];
        head += 1;
        for (dx, dy) in SIDES {
            let next = (x + dx, y + dy);
            let (u, v) = (next.0 - origin.0, next.1 - origin.1);
            let index = ((v + 3) * 7 + u + 3) as usize;
            if std::mem::replace(&mut visited[index], true) || !open(next) {
                continue;
            }
            if u.abs().max(v.abs()) >= 3 {
                return true;
            }
            queue[tail] = next;
            tail += 1;
        }
    }
    false
}

fn existing<'a>(sites: &'a Sites, def: &EntityDef) -> Option<&'a VisibleEntityView> {
    sites
        .view
        .own_entities
        .iter()
        .find(|e| e.hp > 0 && e.def_id == def.id)
}

// A scout can disclose a distant mine without making it a safe
// industrial site. Use the same local reach as line defence. Only a
// disclosed hostile building matters; fog is not a placement oracle.
fn isolated_mine(sites: &Sites, home: &VisibleEntityView, mine: Plot) -> bool {
    use super::garrison::LINE_REACH;
    let view = sites.view;
    if mine.within(home, LINE_REACH) {
        return false;
    }
    let mut resolve = crate::desktop_ai::observed_def(view);
    view.visible_enemies.iter().any(|e| {
        e.owner_id >= 0
            && e.hp > 0
            && mine.within(e, LINE_REACH)
            && resolve(&e.def_id).is_some_and(|d| d.kind == EntityKind::Building)
    }) && !view.own_entities.iter().any(|e| {
        e.hp > 0
            && e.is_complete
            && mine.within(e, LINE_REACH)
            && (sites.city.workplaces.contains_key(&e.def_id)
                || view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|d| d.tags.iter().any(|t| t == "town_center")))
    })
}

pub(super) fn project(sites: &Sites, home: &VisibleEntityView) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?;
    let chain = rule.chain.as_ref()?;
    let rail = rule.rail.as_ref()?;
    let view = sites.view;
    let forge = view.resolved_defs.get(&chain.foundry_def_id)?;
    let shop = view.resolved_defs.get(&chain.armory_def_id)?;
    let track = view.resolved_defs.get(&rail.track_def_id)?;
    let existing_forge = existing(sites, forge);
    // The line only needs its mine survey when choosing a new furnace or
    // reconnecting inactive tracks. Do not rescan the forest while operating.
    let deposits = || {
        let mut mines: Vec<_> = view
            .discovered_resources
            .iter()
            .filter(|e| {
                e.resource_remaining.is_some_and(|amount| amount > 0)
                    && rail.mine_def_ids.contains(&e.def_id)
            })
            .collect();
        mines.sort_by_key(|e| {
            (
                (e.x - home.x) as i64 * (e.x - home.x) as i64
                    + (e.y - home.y) as i64 * (e.y - home.y) as i64,
                e.id,
            )
        });
        mines
            .iter()
            .filter_map(|e| Some(footprint(e, view.resolved_defs.get(&e.def_id)?)))
            .collect::<Vec<_>>()
    };
    let radius = rail.link_radius_tiles;
    let eligible = |def: &EntityDef| {
        def.age as u8 <= view.age as u8
            && sites.city.available.contains(&def.id)
            && sites.affords(def)
    };
    let Some(furnace) = existing_forge else {
        if !eligible(forge) {
            return None;
        }
        for mine in deposits() {
            if isolated_mine(sites, home, mine) {
                continue;
            }
            for link in around(mine, track, radius).filter(|&p| sites.fits(track, p)) {
                if let Some(foundation) = around(link, forge, radius).find(|&p| {
                    sites.fits(forge, p)
                        && around(p, shop, 1).any(|q| {
                            gap(q, link) > 0
                                && sites.fits(shop, q)
                                && muster_exit(view, q, Some(p), None) != Access::Shut
                        })
                }) {
                    return Some(sites.order(forge, foundation));
                }
            }
        }
        return None;
    };
    if !furnace.is_complete {
        return None;
    }
    let source = footprint(furnace, forge);
    let operating = sites
        .city
        .mechanics
        .as_ref()?
        .rails
        .iter()
        .flatten()
        .any(|r| {
            r.building_id == furnace.id
                && matches!(
                    r.status,
                    DesktopHudRailStatus::ToMine | DesktopHudRailStatus::ToFoundry
                )
        });
    if !operating && sites.affords(track) {
        let deposits = deposits();
        if !deposits.is_empty() {
            let tracks: BTreeSet<Cell> = view
                .own_entities
                .iter()
                .filter(|e| e.hp > 0 && e.def_id == track.id)
                .map(tile)
                .collect();
            if let Some(cell) = missing_track(sites, source, &deposits, track, &tracks, radius) {
                return eligible(track)
                    .then(|| sites.order(track, Plot::new(cell.0, cell.1, track)));
            }
        }
    }
    if eligible(shop)
        && !view
            .own_entities
            .iter()
            .any(|e| e.hp > 0 && e.def_id == shop.id && gap(source, footprint(e, shop)) == 1)
    {
        let mut fallback = None;
        for p in around(source, shop, 1).filter(|&p| sites.fits(shop, p)) {
            match muster_exit(view, p, None, None) {
                Access::Open => return Some(sites.order(shop, p)),
                Access::Tight if fallback.is_none() => fallback = Some(p),
                _ => {}
            }
        }
        return Some(sites.order(shop, fallback?));
    }
    None
}

fn missing_track(
    sites: &Sites,
    source: Plot,
    deposits: &[Plot],
    track: &EntityDef,
    built: &BTreeSet<Cell>,
    radius: i32,
) -> Option<Cell> {
    let mut queue = VecDeque::new();
    let mut parent = BTreeMap::new();
    // A zero-cost walk on intact track wins over laying an equally short, new branch.
    let open = |p: Plot| built.contains(&(p.x, p.y)) || sites.fits(track, p);
    let mut seeds: Vec<_> = around(source, track, radius)
        .filter(|&p| open(p))
        .map(|p| (p.x, p.y))
        .collect();
    seeds.sort_by_key(|p| (!built.contains(p), *p));
    for p in seeds {
        parent.insert(p, None);
        queue.push_back(p);
    }
    while let Some(cell) = queue.pop_front() {
        let p = Plot::new(cell.0, cell.1, track);
        if deposits.iter().any(|&d| gap(p, d) <= radius) {
            let mut missing = None;
            let mut current = Some(cell);
            while let Some(c) = current {
                if !built.contains(&c) {
                    missing = Some(c);
                }
                current = parent[&c];
            }
            return missing;
        }
        for (dx, dy) in SIDES {
            let next = (cell.0 + dx, cell.1 + dy);
            if !parent.contains_key(&next) && open(Plot::new(next.0, next.1, track)) {
                parent.insert(next, Some(cell));
                queue.push_back(next);
            }
        }
    }
    None
}

#[cfg(test)]
mod tests;
