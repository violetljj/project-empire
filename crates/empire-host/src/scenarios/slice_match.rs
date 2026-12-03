use std::{collections::BTreeSet, io};

use empire_contracts::{
    generated::{MapRegionBlockers, RulesetId, Vec2i},
    map::{MapDocument, MapEntityPlacement, TerrainType},
};
use empire_sim::{content::ContentRegistry, engine::MatchConfig};

use crate::skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch};

#[cfg(test)]
mod tests;

const SEATS: usize = 3;
const REGIONS: usize = 5;

pub(super) fn opening(registry: &[u8], seed: i64) -> io::Result<(ContentRegistry, MatchConfig)> {
    // Blackwood authors two-seat and four-seat layouts. Reuse the certified four-seat geometry.
    let settings = SkeletonMatch {
        seed,
        seats: 4,
        ..SkeletonMatch::default()
    };
    let (registry, mut config) = skeleton_match::opening_with_ruleset(
        registry,
        PACKAGED_CATALOG,
        &settings,
        Some(RulesetId::DesktopV1),
    )?;
    config.players.truncate(SEATS);
    let first = config.players[0].clone();
    config.players[2].civ_id = first.civ_id;
    config.players[2].name = format!("{} Ⅱ", first.name);
    for player in &mut config.players {
        player.team = player.player_id;
    }
    restrict_territory(&mut config.map)?;
    add_opening_sites(&registry, &mut config.map)?;
    Ok((registry, config))
}

fn restrict_territory(map: &mut MapDocument) -> io::Result<()> {
    let mut territory = map
        .territory
        .take()
        .ok_or_else(|| io::Error::other("黑林隘道缺少地区"))?;
    let home: Vec<_> = map
        .player_starts
        .iter()
        .map(|start| {
            territory.tile_region_indices[(start.tile_y * map.width + start.tile_x) as usize]
                as usize
        })
        .collect();
    let middle = Vec2i {
        x: map.width / 2,
        y: map.height / 2,
    };
    let mut neutral: Vec<_> = territory
        .regions
        .iter()
        .enumerate()
        .filter(|(index, _)| !home.contains(index))
        .map(|(index, region)| (distance(&middle, &region.capture_tile), index))
        .collect();
    neutral.sort_unstable();
    let mut keep: Vec<_> = home
        .into_iter()
        .take(SEATS)
        .chain(
            neutral
                .into_iter()
                .take(REGIONS - SEATS)
                .map(|(_, index)| index),
        )
        .collect();
    keep.sort_unstable();
    if keep.len() != REGIONS {
        return Err(io::Error::other("切片场景需要三个起始区和两个中立地区"));
    }
    let mut regions = keep
        .iter()
        .map(|&index| territory.regions[index].clone())
        .collect::<Vec<_>>();
    for (tile, index) in territory.tile_region_indices.iter_mut().enumerate() {
        *index = match keep.binary_search(&(*index as usize)) {
            Ok(index) => index,
            Err(_) => {
                let tile = Vec2i {
                    x: tile as i32 % map.width,
                    y: tile as i32 / map.width,
                };
                regions
                    .iter()
                    .enumerate()
                    .min_by_key(|(_, region)| distance(&tile, &region.capture_tile))
                    .expect("five retained Blackwood regions")
                    .0
            }
        } as i32;
    }
    let at = |x, y| territory.tile_region_indices[(y * map.width + x) as usize] as usize;
    for (index, dropped) in territory.regions.into_iter().enumerate() {
        if keep.binary_search(&index).is_ok() {
            continue;
        }
        for value in dropped.values {
            regions[at(value.tile.x, value.tile.y)].values.push(value);
        }
        for group in dropped.blockers.into_iter().flatten() {
            for placement_index in group.placement_indices {
                let p = &map.placements[placement_index as usize];
                regions[at(p.tile_x, p.tile_y)]
                    .blockers
                    .get_or_insert_with(Vec::new)
                    .push(MapRegionBlockers {
                        kind: group.kind,
                        placement_indices: vec![placement_index],
                    });
            }
        }
    }
    territory.regions = regions;
    map.territory = Some(territory);
    map.player_starts.truncate(SEATS);
    Ok(())
}

fn distance(a: &Vec2i, b: &Vec2i) -> i32 {
    (a.x - b.x).pow(2) + (a.y - b.y).pow(2)
}

fn add_opening_sites(registry: &ContentRegistry, map: &mut MapDocument) -> io::Result<()> {
    let mut occupied = BTreeSet::new();
    for placement in &map.placements {
        let (w, h) = registry
            .find_entity(&placement.def_id)
            .map_or((1, 1), |def| {
                (
                    placement.footprint_tiles_x.unwrap_or(def.footprint.tiles_x),
                    placement.footprint_tiles_y.unwrap_or(def.footprint.tiles_y),
                )
            });
        occupied.extend(footprint(placement.tile_x, placement.tile_y, w, h));
    }
    for start in &map.player_starts {
        occupied.extend(footprint(start.tile_x - 2, start.tile_y - 2, 5, 8));
    }
    // Seed both a local military producer and a working gold site. Abandoned camps give raiders
    // a legal early target before the first army gets through Blackwood's passes.
    let sites = [
        ("barracks", 3, 1, false),
        ("mining_camp", -5, 1, false),
        ("lumber_camp", 1, 6, true),
    ];
    for start in &map.player_starts {
        let x = start.tile_x;
        let y = start.tile_y;
        for (id, dx, dy, neutral) in sites {
            let def = registry
                .find_entity(id)
                .ok_or_else(|| io::Error::other(format!("切片场景缺少建筑定义 {id}")))?;
            let (w, h) = (def.footprint.tiles_x, def.footprint.tiles_y);
            let spot = footprint(x - 9, y - 9, 19, 19)
                .filter(|&(a, b)| {
                    footprint(a, b, w, h).all(|(tx, ty)| {
                        (1..map.width - 1).contains(&tx)
                            && (1..map.height - 1).contains(&ty)
                            && !occupied.contains(&(tx, ty))
                            && matches!(
                                map.terrain[(ty * map.width + tx) as usize],
                                TerrainType::Dirt
                                    | TerrainType::Grass
                                    | TerrainType::Meadow
                                    | TerrainType::Sand
                            )
                    })
                })
                .min_by_key(|&(a, b)| ((a - x - dx).pow(2) + (b - y - dy).pow(2), a, b))
                .ok_or_else(|| io::Error::other(format!("起始区放不下建筑 {id}")))?;
            map.placements.push(MapEntityPlacement {
                def_id: def.id.clone(),
                owner_id: if neutral { -1 } else { start.player_index },
                tile_x: spot.0,
                tile_y: spot.1,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
            occupied.extend(footprint(spot.0, spot.1, w, h));
        }
    }
    Ok(())
}

fn footprint(x: i32, y: i32, w: i32, h: i32) -> impl Iterator<Item = (i32, i32)> {
    (y..y + h).flat_map(move |ty| (x..x + w).map(move |tx| (tx, ty)))
}
