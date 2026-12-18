//! A lake has no walkable centre. Independent row-major ties put both flags
//! on the north shore, even when the two authored harbours face opposite ways.
use super::{Anchor, Layout, MapDocument, Point, WalkMap, coords};
use empire_contracts::generated::{SkeletonRegionKind, SkeletonSiteKind};
use std::collections::BTreeSet;

pub(super) fn pair(
    enabled: &BTreeSet<String>,
    map: &MapDocument,
    layout: &Layout,
    walk: WalkMap,
    mut available: Vec<bool>,
    regions: &[i32],
    anchors: &mut [Anchor],
) {
    let index = |x, y| (y * map.width + x) as usize;
    let point = |i: usize| (i as i32 % map.width, i as i32 / map.width);
    // The layer is built on the final document. Even non-blocking props and
    // resources should not share a flag tile. Multi-tile spans are explicit.
    for p in &map.placements {
        for y in p.tile_y..p.tile_y + p.footprint_tiles_y.unwrap_or(1) {
            for x in p.tile_x..p.tile_x + p.footprint_tiles_x.unwrap_or(1) {
                available[index(x, y)] = false;
            }
        }
    }
    let [north, south] = walk.bank_distances(map);
    for lake in layout.regions.iter().filter(|r| {
        r.cell == 0
            && r.kind == SkeletonRegionKind::Lake
            && r.seat.is_none()
            && enabled.contains(&r.id)
    }) {
        let ends = [0, 1].map(|cell| {
            let id = format!("{}-{cell}", lake.id);
            let region = anchors.iter().position(|a| a.region.id == id)?;
            let port = layout.sites.iter().find(|p| {
                p.kind == SkeletonSiteKind::Harbour
                    && p.cell == cell
                    && regions[index(p.point.0, p.point.1)] == region as i32
            })?;
            Some((region, port))
        });
        let [Some((a, first)), Some((b, second))] = ends else {
            continue;
        };
        let (ax, ay) = anchors[a].centre2;
        if anchors[b].centre2 != (2 * (map.width - 1) - ax, 2 * (map.height - 1) - ay) {
            continue;
        }

        // Search both legal harbour disks together. A blocked counterpart
        // disqualifies the pair, not just one side. Keep the original capture
        // points if the authored harbours admit no common solution.
        let squared = |(x, y): Point, (tx, ty): Point| (x - tx).pow(2) + (y - ty).pow(2);
        let pair = (0..regions.len())
            .filter_map(|i| {
                let j = regions.len() - 1 - i;
                if !available[i]
                    || !available[j]
                    || regions[i] != a as i32
                    || regions[j] != b as i32
                {
                    return None;
                }
                let (p, q) = (point(i), point(j));
                let d1 = squared(p, first.point);
                let d2 = squared(q, second.point);
                if d1 > first.radius.pow(2) || d2 > second.radius.pow(2) {
                    return None;
                }
                let (u, v) = (north[i], south[j]);
                let shore = anchors[a].distance(p);
                let score = (
                    u.max(v) == i32::MAX,
                    shore > 4 * (lake.radius + 1).pow(2),
                    u.abs_diff(v) / 1000,
                    d1.max(d2),
                    shore,
                    u.abs_diff(v),
                    i,
                );
                Some((score, p, q))
            })
            .min();
        if let Some((_, p, q)) = pair {
            anchors[a].region.capture_tile = coords(p);
            anchors[b].region.capture_tile = coords(q);
        }
    }
}
