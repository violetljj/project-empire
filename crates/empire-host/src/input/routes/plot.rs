use super::{Access, KnownGround, WorldView, ground::AXES};
use crate::input::{BuildPreview, placement::Site};
use glam::IVec2;
use std::collections::{BTreeSet, VecDeque};

/// This advisory never vetoes a wall. Only newly pinched lanes, sealed
/// pockets and obstructed mouths of a planned arcade are marked.
#[derive(Default, Clone, Debug, PartialEq, Eq)]
pub struct PlotAccess {
    pub blocked: Vec<IVec2>,
    pub narrow: Vec<IVec2>,
    pub arcade: bool,
}

pub fn plot_access(view: &WorldView, def_id: &str, sites: &[BuildPreview]) -> Option<PlotAccess> {
    let def = view.player_view.as_ref()?.resolved_defs.get(def_id)?;
    if !def.footprint.blocks_movement || def.footprint.is_gate {
        return None;
    }
    let mut filled = BTreeSet::new();
    let mut lanes = Vec::new();
    let mut min = IVec2::MAX;
    let mut max = IVec2::MIN;
    for preview in sites.iter().filter(|p| p.issue.is_none()) {
        let site = preview.site;
        if let Some(arcade) = site.arcade(&def.footprint) {
            for stall in arcade.stalls {
                filled.extend(stall.cells().map(|t| t.to_array()));
            }
            lanes.push((arcade.passage, site.size.x > site.size.y));
        } else {
            filled.extend(site.cells().map(|t| t.to_array()));
        }
        min = min.min(site.tile);
        max = max.max(site.tile + site.size);
    }
    if filled.is_empty() {
        return None;
    }
    let ground = KnownGround::new(view)?;
    let before = |tile| ground.cell(tile);
    let after = |tile: IVec2| {
        if filled.contains(&tile.to_array()) {
            Access::Blocked
        } else {
            before(tile)
        }
    };
    let mut risk = PlotAccess {
        arcade: !lanes.is_empty(),
        ..Default::default()
    };
    for (passage, parallel_y) in lanes {
        let step = if parallel_y { IVec2::Y } else { IVec2::X };
        for facing in [-step, step] {
            let mouth: Vec<_> = passage
                .cells()
                .map(|c| c + facing)
                .filter(|&t| !passage.includes(t))
                .collect();
            if mouth.iter().all(|&tile| after(tile) == Access::Blocked) {
                risk.blocked.extend(mouth);
            } else if mouth.iter().any(|&tile| after(tile) == Access::Blocked) {
                risk.narrow
                    .extend(mouth.into_iter().filter(|&t| after(t) == Access::Clear));
            }
        }
    }

    // A nearby walled yard may still connect to a distant path. Mark it
    // only if we can see the entire pocket and this plot cuts its last exit.
    let border: BTreeSet<_> = filled
        .iter()
        .flat_map(|tile| {
            let tile = IVec2::from_array(*tile);
            AXES.map(|step| (tile + step).to_array())
        })
        .filter(|tile| !filled.contains(tile))
        .collect();
    let area = Site::new(min, max - min).expanded(7);
    let mut seen = BTreeSet::new();
    for at in border.into_iter().map(IVec2::from_array) {
        if after(at) != Access::Clear {
            continue;
        }
        if !seen.contains(&at.to_array())
            && enclosed(at, area, after, &mut seen)
            && !enclosed(at, area, before, &mut BTreeSet::new())
        {
            risk.blocked.push(at);
        }
        for side in AXES {
            // Opposite corners can pinch a one-tile doorway even when
            // the wall ends are offset by one cell along the direction of travel.
            let step = side.perp();
            let other = at + side;
            if filled.contains(&(at - side).to_array())
                && before(at - side) == Access::Clear
                && [other, other - step, other + step]
                    .iter()
                    .any(|&t| after(t) == Access::Blocked)
                && [at - step, at + step]
                    .iter()
                    .all(|&t| after(t) == Access::Clear)
            {
                risk.narrow.push(at);
                break;
            }
        }
    }
    risk.narrow.retain(|tile| !risk.blocked.contains(tile));
    risk.narrow.sort_by_key(|tile| (tile.y, tile.x));
    risk.narrow.dedup();
    Some(risk)
}

fn enclosed(
    start: IVec2,
    area: Site,
    cell: impl Fn(IVec2) -> Access,
    seen: &mut BTreeSet<[i32; 2]>,
) -> bool {
    let mut search = VecDeque::from([start]);
    let mut sealed = true;
    while let Some(tile) = search.pop_front() {
        if !seen.insert(tile.to_array()) {
            continue;
        }
        if !area.includes(tile) || cell(tile) == Access::Unknown {
            sealed = false;
        } else if cell(tile) == Access::Clear {
            search.extend(AXES.map(|step| tile + step));
        }
    }
    sealed
}
