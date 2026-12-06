//! Lay a compact production line around a surveyed deposit. If its mine is exhausted
//! or a track is destroyed, extend the same foundry to the nearest usable deposit.
use super::placement::{Plot, Sites, tile};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{DesktopHudRailStatus, EntityDef, SimCommand};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

type Cell = (i32, i32);
const SIDES: [Cell; 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];

fn gap(a: Plot, b: Plot) -> i32 {
    (a.x - b.x - b.width + 1)
        .max(b.x - a.x - a.width + 1)
        .max(0)
        + (a.y - b.y - b.height + 1)
            .max(b.y - a.y - a.height + 1)
            .max(0)
}

fn footprint(entity: &VisibleEntityView, def: &EntityDef) -> Plot {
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

// New foot soldiers normally muster at the south door. Only reject a known,
// enclosed pocket: a blocked doorway uses the engine's alternative spawn search.
pub(in crate::desktop_ai) fn can_muster_at(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    muster_exit(
        view,
        footprint(actor, &view.resolved_defs[&actor.def_id]),
        None,
    )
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
    muster_exit(view, plot, None)
}

fn muster_exit(view: &PlayerView, shop: Plot, furnace: Option<Plot>) -> bool {
    let origin = (shop.x + shop.width / 2, shop.y + shop.height);
    let mut obstacles = vec![shop];
    obstacles.extend(furnace);
    for actor in view.visible_entities().filter(|e| e.hp > 0) {
        if (actor.x / 1000 - origin.0).abs() > 10 || (actor.y / 1000 - origin.1).abs() > 10 {
            continue;
        }
        let def = &view.resolved_defs[&actor.def_id];
        if def.footprint.blocks_movement {
            obstacles.push(footprint(actor, def));
        }
    }
    let open = |(x, y): Cell| {
        x >= 0
            && y >= 0
            && x < view.map_width
            && y < view.map_height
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
    exit_reaches_street(origin, open)
}

fn exit_reaches_street(origin: Cell, open: impl Fn(Cell) -> bool) -> bool {
    if !open(origin) {
        return true;
    }
    let mut queue = VecDeque::from([origin]);
    let mut visited = BTreeSet::from([origin]);
    while let Some((x, y)) = queue.pop_front() {
        for (dx, dy) in SIDES {
            let next = (x + dx, y + dy);
            if !visited.insert(next) || !open(next) {
                continue;
            }
            if (next.0 - origin.0).abs().max((next.1 - origin.1).abs()) >= 3 {
                return true;
            }
            queue.push_back(next);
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

pub(super) fn project(sites: &Sites, home: &VisibleEntityView) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?;
    let chain = rule.chain.as_ref()?;
    let rail = rule.rail.as_ref()?;
    let view = sites.view;
    let forge = view.resolved_defs.get(&chain.foundry_def_id)?;
    let shop = view.resolved_defs.get(&chain.armory_def_id)?;
    let track = view.resolved_defs.get(&rail.track_def_id)?;
    let existing_forge = existing(sites, forge);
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
    let deposits: Vec<Plot> = mines
        .iter()
        .filter_map(|e| Some(footprint(e, view.resolved_defs.get(&e.def_id)?)))
        .collect();
    let radius = rail.link_radius_tiles;
    let issue = |def: &EntityDef, at: Plot| {
        (def.age as u8 <= view.age as u8
            && sites.city.available.contains(&def.id)
            && sites.affords(def))
        .then(|| sites.order(def, at))
    };
    let Some(furnace) = existing_forge else {
        if !sites.affords(forge) {
            return None;
        }
        for &mine in &deposits {
            for link in around(mine, track, radius).filter(|&p| sites.fits(track, p)) {
                if let Some(foundation) = around(link, forge, radius).find(|&p| {
                    sites.fits(forge, p)
                        && around(p, shop, 1).any(|q| {
                            gap(q, link) > 0 && sites.fits(shop, q) && muster_exit(view, q, Some(p))
                        })
                }) {
                    return issue(forge, foundation);
                }
            }
        }
        return None;
    };
    if !furnace.is_complete {
        return None;
    }
    let source = footprint(furnace, forge);
    let tracks: BTreeSet<Cell> = view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.def_id == track.id)
        .map(tile)
        .collect();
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
    if !operating
        && !deposits.is_empty()
        && sites.affords(track)
        && let Some(cell) = missing_track(sites, source, &deposits, track, &tracks, radius)
    {
        return issue(track, Plot::new(cell.0, cell.1, track));
    }
    if !view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && e.def_id == shop.id && gap(source, footprint(e, shop)) == 1)
        && let Some(p) =
            around(source, shop, 1).find(|&p| sites.fits(shop, p) && muster_exit(view, p, None))
    {
        return issue(shop, p);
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
mod tests {
    use super::*;
    #[test]
    fn muster_point_rejects_a_three_tile_cul_de_sac_but_accepts_a_connected_street() {
        let pocket = [(0, 0), (1, 0), (0, 1)];
        assert!(!exit_reaches_street((0, 0), |p| pocket.contains(&p)));
        assert!(exit_reaches_street((0, 0), |p| pocket.contains(&p) || p.1 == 1));
    }

    #[test]
    fn track_joins_a_side_but_not_a_diagonal_or_overlapping_plot() {
        let forge = Plot {
            x: 6,
            y: 3,
            width: 3,
            height: 2,
        };
        let tile = |x, y| Plot {
            x,
            y,
            width: 1,
            height: 1,
        };
        assert_eq!(gap(forge, tile(5, 4)), 1);
        assert_eq!(gap(forge, tile(5, 5)), 2);
        assert_eq!(gap(forge, tile(7, 4)), 0);
    }
}
