//! Map named territorial anchors from the authored skeleton to the final tile grid.
mod bays;

use super::{ContentRegistry, MapDocument, MapError};
use super::{economy::Allocation, floor::WalkMap, layout::Layout};
use crate::engine::muster::Yard;
use empire_contracts::generated::{
    EntityDefFootprint, MapRegion, MapRegionBlockers, MapSkeletonDef, MapSkeletonDefSymmetryKind,
    MapTerritory, RegionBlockerKind, RegionValue, RegionValueKind, SkeletonSite, Vec2i,
};
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};

type Point = (i32, i32);

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Authored {
    #[serde(default)]
    regions: BTreeMap<String, Vec<String>>,
    #[serde(default)]
    site_values: BTreeMap<String, RegionValueKind>,
    #[serde(default)]
    site_blockers: BTreeMap<String, RegionBlockerKind>,
    #[serde(default)]
    sites: Vec<SkeletonSite>,
    #[serde(default)]
    paired_lake_captures: BTreeSet<String>,
    #[serde(skip)]
    inward_home: Option<EntityDefFootprint>,
}

struct Anchor {
    region: MapRegion,
    centre2: Point,
    yard: Option<Yard>,
}

impl Authored {
    pub(super) fn load(
        registry: &ContentRegistry,
        def: &MapSkeletonDef,
    ) -> Result<Option<Self>, String> {
        let params = crate::rules::limited_war_params(registry);
        let entry = params
            .as_ref()
            .and_then(|params| params.get("maps")?.get(&def.id));
        let mut authored = entry
            .map(Self::deserialize)
            .transpose()
            .map_err(|error| format!("invalid territory for {}: {error}", def.id))?;
        for region in &def.regions {
            if let Some(names) = &region.territory_names {
                authored
                    .get_or_insert_default()
                    .regions
                    .insert(region.id.clone(), names.clone());
            }
        }
        // As in TerritoryConfig::load, a scenario's limitedWar block replaces
        // (rather than extends) the generic rules. Old packs do not opt in.
        let rules = entry.and_then(|m| m.get("limitedWar")).or(params.as_ref());
        if let Some(layer) = &mut authored
            && rules.is_some_and(|r| r["inwardMuster"] == true)
            && let Some(tc) = registry.raw_entity("town_center")
        {
            layer.inward_home = Some(
                EntityDefFootprint::deserialize(&tc["footprint"])
                    .map_err(|e| format!("invalid town centre footprint: {e}"))?,
            );
        }
        Ok(authored)
    }

    pub(super) fn with_sites(&self, def: &MapSkeletonDef) -> Option<MapSkeletonDef> {
        if self.sites.is_empty() {
            return None;
        }
        let mut augmented = def.clone();
        augmented.sites.extend(self.sites.iter().cloned());
        Some(augmented)
    }

    fn anchors(&self, layout: &Layout) -> Result<Vec<Anchor>, MapError> {
        let mut anchors = Vec::new();
        let mut occupied = BTreeSet::new();
        let mut named_seats = BTreeSet::new();
        for region in &layout.regions {
            let Some(names) = self.regions.get(&region.id) else {
                continue;
            };
            let name = names
                .get(region.cell as usize)
                .filter(|name| !name.is_empty())
                .ok_or_else(|| {
                    MapError::Invalid(format!(
                        "missing territory name for {} cell {}",
                        region.id, region.cell
                    ))
                })?;
            let centre2 = region
                .seat
                .and_then(|seat| {
                    layout
                        .starts
                        .iter()
                        .find(|start| start.player_index == seat)
                })
                .map_or(region.circle_centre2, |s| (2 * s.tile_x, 2 * s.tile_y));
            if !occupied.insert(centre2) {
                return Err(MapError::Layout(format!(
                    "territory anchors overlap for {} cell {}",
                    region.id, region.cell
                )));
            }
            if let Some(seat) = region.seat
                && !named_seats.insert(seat)
            {
                return Err(MapError::Invalid(format!(
                    "seat {seat} has multiple named homes"
                )));
            }
            anchors.push(Anchor {
                region: MapRegion {
                    id: format!("{}-{}", region.id, region.cell),
                    name: name.clone(),
                    capture_tile: coords(region.centre),
                    values: Vec::new(),
                    blockers: None,
                },
                centre2,
                yard: None,
            });
        }
        if anchors.is_empty() || named_seats.len() != layout.starts.len() {
            return Err(MapError::Invalid(
                "territory must name a home region for every start".into(),
            ));
        }
        Ok(anchors)
    }

    pub(super) fn layer(
        &self,
        registry: &ContentRegistry,
        def: &MapSkeletonDef,
        map: &MapDocument,
        layout: &Layout,
        allocation: &Allocation,
        indices: &[Option<i32>],
    ) -> Result<MapTerritory, MapError> {
        let mut anchors = self.anchors(layout)?;
        let tile_region_indices = (0..map.height)
            .flat_map(|y| (0..map.width).map(move |x| (x, y)))
            .map(|point| {
                anchors
                    .iter()
                    .enumerate()
                    .min_by_key(|(i, anchor)| (anchor.distance(point), *i))
                    .map_or(0, |(i, _)| i as i32)
            })
            .collect::<Vec<_>>();
        let region_at = |(x, y): Point| tile_region_indices[(y * map.width + x) as usize] as usize;
        for (s, nodes) in layout.starts.iter().zip(&allocation.homes) {
            let index = region_at((s.tile_x, s.tile_y));
            let home = &mut anchors[index];
            let resource = nodes
                .iter()
                .filter_map(|&node| indices[node])
                .map(|node| &map.placements[node as usize])
                .find(|p| region_at((p.tile_x, p.tile_y)) == index)
                .ok_or_else(|| {
                    MapError::Layout(format!("territory {} has no home resource", home.region.id))
                })?;
            home.region.values.push(RegionValue {
                kind: RegionValueKind::CoreResource,
                tile: coords((resource.tile_x, resource.tile_y)),
            });
        }
        for (site, placements) in layout.sites.iter().zip(&allocation.sites) {
            let source = &def.sites[site.source];
            if let Some(kind) = source
                .region_value
                .or_else(|| self.site_values.get(&site.id).copied())
            {
                anchors[region_at(site.point)]
                    .region
                    .values
                    .push(RegionValue {
                        kind,
                        tile: coords(site.point),
                    });
            }
            if let Some(kind) = source
                .region_blocker
                .or_else(|| self.site_blockers.get(&site.id).copied())
            {
                for index in placements.iter().filter_map(|&node| indices[node]) {
                    let p = &map.placements[index as usize];
                    let region = &mut anchors[region_at((p.tile_x, p.tile_y))].region;
                    add_blocker(region, kind, index);
                }
            }
        }
        let (walk, yards) = WalkMap::with_homes(map, registry, self.inward_home.as_ref());
        for (s, yard) in map.player_starts.iter().zip(yards) {
            anchors[region_at((s.tile_x, s.tile_y))].yard = Some(yard);
        }
        let first = &map.player_starts[0];
        let reachable = walk.flood(&[(first.tile_x, first.tile_y + 3)], |_| true);
        assign_capture_tiles(map, &tile_region_indices, &mut anchors, &reachable)?;
        if !self.paired_lake_captures.is_empty()
            && def.symmetry.kind == MapSkeletonDefSymmetryKind::Rotate
            && layout.cells == 2
        {
            bays::pair(
                &self.paired_lake_captures,
                map,
                layout,
                walk,
                reachable,
                &tile_region_indices,
                &mut anchors,
            );
        }
        let regions = anchors.into_iter().map(|anchor| anchor.region).collect();
        Ok(MapTerritory {
            regions,
            tile_region_indices,
        })
    }
}

impl Anchor {
    fn distance(&self, tile: Point) -> i32 {
        (2 * tile.0 - self.centre2.0).pow(2) + (2 * tile.1 - self.centre2.1).pow(2)
    }
}

fn coords((x, y): Point) -> Vec2i {
    Vec2i { x, y }
}

fn add_blocker(region: &mut MapRegion, kind: RegionBlockerKind, index: i32) {
    let blockers = region.blockers.get_or_insert_with(Vec::new);
    if let Some(blocker) = blockers.iter_mut().find(|blocker| blocker.kind == kind) {
        blocker.placement_indices.push(index);
    } else {
        blockers.push(MapRegionBlockers {
            kind,
            placement_indices: vec![index],
        });
    }
}

fn assign_capture_tiles(
    map: &MapDocument,
    indices: &[i32],
    anchors: &mut [Anchor],
    reachable: &[bool],
) -> Result<(), MapError> {
    let mut closest = vec![None; anchors.len()];
    for (index, &seen) in reachable.iter().enumerate() {
        if !seen {
            continue;
        }
        let tile = (index as i32 % map.width, index as i32 / map.width);
        let region = indices[index] as usize;
        let anchor = &anchors[region];
        let order = anchor
            .yard
            .map_or((tile.1, tile.0), |yard| yard.order(tile.0, tile.1));
        let candidate = (anchor.distance(tile), order, tile);
        if closest[region].is_none_or(|other| candidate < other) {
            closest[region] = Some(candidate);
        }
    }
    for (anchor, tile) in anchors.iter_mut().zip(closest) {
        if anchor.region.values.is_empty() {
            return Err(MapError::Layout(format!(
                "territory {} has no strategic value",
                anchor.region.id
            )));
        }
        let (_, _, tile) = tile.ok_or_else(|| {
            MapError::Layout(format!(
                "territory {} has no reachable capture tile",
                anchor.region.id
            ))
        })?;
        anchor.region.capture_tile = coords(tile);
    }
    Ok(())
}
