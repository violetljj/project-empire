use super::geometry::{Point, Symmetry, authored, tiles};
use super::{Layout, MapError, PlayerStartSlot, SeededRng, Site, SkeletonSite, SkeletonSiteKind};
use serde::Serialize;
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CellDraw {
    pub cell: i32,
    pub site_id: String,
    pub kind: SkeletonSiteKind,
    pub picks: Vec<SitePick>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SitePick {
    pub candidate: usize,
    pub tile_x: i32,
    pub tile_y: i32,
    pub contents: Vec<ContentDraw>,
    /// This cell selected an already realized symmetry-invariant feature.
    pub shared: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ContentDraw {
    pub def_id: String,
    pub count: i32,
}

type Deal = Vec<(usize, Vec<ContentDraw>)>;

fn deal(site: &SkeletonSite, rng: &mut SeededRng) -> Result<Deal, MapError> {
    let (min, max) = site.pick.as_ref().map(|p| (p.min, p.max)).unwrap_or((1, 1));
    if min < 0 || max < min || max as usize > site.candidates.len() {
        return Err(MapError::Invalid(format!(
            "{} cannot pick {min}..{max} distinct locations from {} candidates",
            site.id,
            site.candidates.len()
        )));
    }
    if site.kind == SkeletonSiteKind::Start && (min, max) != (1, 1) {
        return Err(MapError::Invalid(format!(
            "{} must pick one start",
            site.id
        )));
    }
    let count = rng.next_int(min, max) as usize;
    let mut indices: Vec<_> = (0..site.candidates.len()).collect();
    let mut dealt = Vec::with_capacity(count);
    // Partial Fisher-Yates: every k-element subset is possible, with no repeated candidate.
    for i in 0..count {
        let j = rng.next_int(i as i32, (indices.len() - 1) as i32) as usize;
        indices.swap(i, j);
        let contents = site
            .contents
            .iter()
            .map(|content| ContentDraw {
                def_id: content.def_id.clone(),
                count: rng.next_int(content.count.min, content.count.max),
            })
            .collect();
        dealt.push((indices[i], contents));
    }
    Ok(dealt)
}

pub(super) fn resolve_site(
    site: &SkeletonSite,
    source: usize,
    symmetry: Symmetry,
    per_cell: i32,
    competitive: bool,
    rng: &mut SeededRng,
    layout: &mut Layout,
) -> Result<(), MapError> {
    let mut realised = BTreeMap::<Point, Point>::new();
    let mut site_rng = rng.fork(0x51e);
    let first_deal = deal(site, &mut site_rng.fork(0))?;
    let seat = site.seat_slot.or((per_cell == 1).then_some(0));
    for cell in 0..symmetry.cells {
        let independent;
        let picks = if cell == 0 || competitive {
            &first_deal
        } else {
            independent = deal(site, &mut site_rng.fork(cell))?;
            &independent
        };
        let mut report = CellDraw {
            cell,
            site_id: site.id.clone(),
            kind: site.kind,
            picks: Vec::with_capacity(picks.len()),
        };
        for (candidate, contents) in picks {
            let authored = authored(&site.candidates[*candidate]);
            let key = symmetry.key(cell, authored);
            let tile = symmetry.feature_tile(cell, authored, symmetry.snap(authored));
            let shared = realised.contains_key(&key);
            let (x, y) = *realised.entry(key).or_insert(tile);
            if symmetry.bounds((x, y)) != (x, y) {
                return Err(MapError::Layout(format!(
                    "rotated candidate {} of {} lies off map",
                    candidate, site.id
                )));
            }
            if !shared {
                layout.sites.push(Site {
                    source,
                    id: site.id.clone(),
                    kind: site.kind,
                    cell,
                    point: (x, y),
                    radius: tiles(site.radius_tiles),
                    contents: contents
                        .iter()
                        .map(|v| (v.def_id.clone(), v.count))
                        .collect(),
                    candidate: *candidate,
                });
            }
            // Even if this draw maps to an already selected centre, the two seat slots
            // still exist. The builder records the draw, then retries coincident spawns.
            if site.kind == SkeletonSiteKind::Start {
                let slot = seat.ok_or_else(|| {
                    MapError::Invalid(format!("start {} needs a seat slot", site.id))
                })?;
                layout.starts.push(PlayerStartSlot {
                    player_index: cell * per_cell + slot,
                    tile_x: x,
                    tile_y: y,
                });
            }
            report.picks.push(SitePick {
                candidate: *candidate,
                tile_x: x,
                tile_y: y,
                contents: contents.clone(),
                shared,
            });
        }
        layout.draws.push(report);
    }
    Ok(())
}
