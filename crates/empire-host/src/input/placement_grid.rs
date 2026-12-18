use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityDef, EntityDefFootprintPlacementRule as Rule, EntityDefFootprintShape, EntityKind,
    TerrainType,
};
use empire_sim::{economy::TileRect, mechanics::BuildInfluence};
use glam::IVec2;

use super::{
    frame::{Actor, Frame},
    placement::{BuildIssue, Site},
};

#[cfg(test)]
mod tests;

struct Stamp<'a> {
    site: Site,
    actor: Actor<'a>,
}

pub(super) struct PlacementGrid<'a> {
    frame: &'a Frame<'a>,
    influence: Option<BuildInfluence<'a>>,
    stamps: Vec<Stamp<'a>>,
    cells: BTreeMap<(i32, i32), Vec<usize>>,
}

impl<'a> PlacementGrid<'a> {
    pub fn new(frame: &'a Frame<'a>) -> Self {
        // Catalogs can include dormant mechanics on classic maps. Only use
        // the active seat's current, fog-filtered publication.
        let influence = frame
            .view
            .mechanics
            .as_ref()
            .and(frame.view.player_view.as_deref())
            .filter(|player| player.tick == frame.view.tick && player.player_id == frame.local_id())
            .and_then(|_| {
                frame
                    .local_civilization()?
                    .mechanics
                    .as_ref()?
                    .influence
                    .as_ref()
            })
            .map(BuildInfluence::new);
        let mut grid = Self {
            frame,
            influence,
            stamps: Vec::new(),
            cells: BTreeMap::new(),
        };
        for actor in frame.actors() {
            let Some(def) = actor.def else {
                continue;
            };
            if let Some(influence) = &mut grid.influence
                && actor.view.owner_id == frame.local_id()
                && actor.kind() == EntityKind::Building
                && actor.state.is_some()
                && actor.live()
                && actor.complete()
            {
                influence.add_anchor(actor.def_id, actor.view.x, actor.view.y);
            }
            // The simulation reserves the whole plot even when workers
            // can cross it (notably farms). Wildlife is not a foundation.
            if actor.kind() == EntityKind::Unit
                || (!def.footprint.blocks_movement && actor.kind() != EntityKind::Building)
                || def.footprint.shape != EntityDefFootprintShape::Grid
                || (!actor.live()
                    && (actor.kind() == EntityKind::Building
                        || def
                            .resource_node
                            .as_ref()
                            .is_some_and(|node| node.clears_obstacle_on_deplete)))
            {
                continue;
            }
            let site = actor_site(actor);
            for cell in site.cells() {
                grid.cells
                    .entry((cell.x, cell.y))
                    .or_default()
                    .push(grid.stamps.len());
            }
            grid.stamps.push(Stamp { site, actor });
        }
        grid
    }

    pub fn friendly_building(&self, tile: IVec2) -> Option<Actor<'a>> {
        self.at(tile)
            .filter(|stamp| stamp.actor.kind() == EntityKind::Building)
            .last()
            .map(|stamp| stamp.actor)
            .filter(|actor| actor.view.owner_id == self.frame.local_id())
    }

    pub fn connected_walls(&self, center: IVec2, span: i32) -> bool {
        let reach = (span + 1) / 2;
        let wall = |point: IVec2| -> i32 {
            i32::from(self.friendly_building(point).is_some_and(|actor| {
                let point = IVec2::new(
                    actor.view.x.div_euclid(1_000),
                    actor.view.y.div_euclid(1_000),
                );
                fortification(actor.def_id) && self.frame.is_visible(point.x, point.y)
            }))
        };
        let (mut horizontal, mut vertical) = (0, 0);
        for distance in 1..=reach {
            let weight = reach + 1 - distance;
            let x = IVec2::X * distance;
            let y = IVec2::Y * distance;
            horizontal += (wall(center - x) + wall(center + x)) * weight;
            vertical += (wall(center - y) + wall(center + y)) * weight;
        }
        horizontal >= vertical
    }

    pub fn has_gate_replacement(&self, site: Site) -> bool {
        site.cells().any(|tile| {
            self.friendly_building(tile)
                .is_some_and(|actor| actor.def_id.ends_with("_wall"))
        })
    }

    pub fn issue(&self, site: Site, def: &EntityDef) -> Option<BuildIssue> {
        let rule = def.footprint.placement_rule.unwrap_or(Rule::Land);
        let coastal = rule == Rule::Coastal;
        let mut lowest = i32::MAX;
        let mut highest = i32::MIN;
        let mut touches_land = false;
        let mut covers_water = false;
        let mut inspected = BTreeSet::new();
        for point in site.cells() {
            let Some((terrain, height)) = self.frame.tile(point.x, point.y) else {
                return Some(BuildIssue::Blocked);
            };
            if self.frame.is_bridge(point.x, point.y)
                || self.blocked(point, site, &def.id)
                || (!coastal && water(terrain))
            {
                return Some(BuildIssue::Blocked);
            }
            if terrain == TerrainType::Rock
                && height >= 2
                && known_cliff(self.frame, point, height, &mut inspected)
            {
                return Some(BuildIssue::Cliff);
            }
            lowest = lowest.min(height);
            highest = highest.max(height);
            touches_land |= !water(terrain);
            covers_water |= water(terrain);
        }
        if highest - lowest > 1 || (coastal && highest > 1) {
            return Some(BuildIssue::Cliff);
        }
        // Age advancement does not go through the Build command.
        if let (Some(influence), Some(player)) = (&self.influence, &self.frame.view.player_view)
            && !def.tags.iter().any(|tag| tag == "age_landmark")
            && !influence.exempt(&def.id)
            && !influence.covers(
                TileRect {
                    x: site.tile.x,
                    y: site.tile.y,
                    width: site.size.x,
                    height: site.size.y,
                },
                |x, y| player.tile_terrain(x, y),
            )
        {
            return Some(BuildIssue::OutsideInfluence);
        }
        if rule == Rule::Land {
            return None;
        }
        if coastal && !covers_water {
            return Some(BuildIssue::Blocked);
        }
        let margin = if coastal { 1 } else { 2 };
        let mut launch = false;
        for point in site.expanded(margin).cells() {
            if site.includes(point) || self.blocked(point, site, &def.id) {
                continue;
            }
            let Some((terrain, _)) = self.frame.tile(point.x, point.y) else {
                continue;
            };
            if !coastal && water(terrain) {
                return None;
            }
            touches_land |= !water(terrain);
            launch |= terrain == TerrainType::DeepWater;
            if coastal && touches_land && launch {
                return None;
            }
        }
        Some(BuildIssue::Blocked)
    }

    fn at(&self, tile: IVec2) -> impl Iterator<Item = &Stamp<'a>> {
        self.cells
            .get(&(tile.x, tile.y))
            .into_iter()
            .flatten()
            .map(|&index| &self.stamps[index])
    }

    fn blocked(&self, tile: IVec2, site: Site, id: &str) -> bool {
        self.at(tile).any(|stamp| {
            let existing = stamp.actor.def_id;
            let replace = stamp.actor.view.owner_id == self.frame.local_id()
                && site.contains(stamp.site)
                && ((id.ends_with("_gate") && existing.ends_with("_wall"))
                    || (id == "stone_wall" && existing == "palisade_wall")
                    || (id.ends_with("_wall") && existing.ends_with("_gate")));
            !replace
        })
    }
}

// Match skeleton::landscape::cliffs::cliff_tiles without consulting unseen
// heights: only a connected, explored rock bed with a known drop is a cliff.
// Ordinary land never needs a search. Visit each rock at most once per site.
fn known_cliff(frame: &Frame<'_>, at: IVec2, height: i32, seen: &mut BTreeSet<(i32, i32)>) -> bool {
    let id = frame
        .view
        .native_map
        .as_ref()
        .map(|map| map.id.as_str())
        .or_else(|| frame.context.map.as_ref().map(|map| map.id.as_str()));
    if !id.is_some_and(|id| id.starts_with("skeleton_")) || !seen.insert((at.x, at.y)) {
        return false;
    }
    let mut pending = vec![at];
    while let Some(p) = pending.pop() {
        for q in [p - IVec2::X, p + IVec2::X, p - IVec2::Y, p + IVec2::Y] {
            let Some((terrain, level)) = frame.tile(q.x, q.y) else {
                continue;
            };
            if height - level >= 2 {
                return true;
            }
            if terrain == TerrainType::Rock && level == height && seen.insert((q.x, q.y)) {
                pending.push(q);
            }
        }
    }
    false
}

pub(super) fn actor_site(actor: Actor<'_>) -> Site {
    let shape = actor.shape();
    let size = IVec2::new(shape.width_tiles, shape.height_tiles);
    let center = IVec2::new(actor.view.x, actor.view.y);
    let offset = center - size * 500;
    Site::new(
        IVec2::new(offset.x.div_euclid(1_000), offset.y.div_euclid(1_000)),
        size,
    )
}

fn water(terrain: TerrainType) -> bool {
    matches!(terrain, TerrainType::ShallowWater | TerrainType::DeepWater)
}

fn fortification(id: &str) -> bool {
    id.ends_with("_wall") || id.ends_with("_gate")
}
