use super::super::layout::{Gap, Layout, Line};
use super::raster::{Point, near_segment, ribbon, squared};
use super::{Board, Landscape, MapError};
use crate::mapgen::bridges;
use empire_contracts::generated::{
    MapBridge, MapBridgeStyle, SkeletonGapKind as GapKind, SkeletonLineKind as LineKind,
    SkeletonRegionKind as RegionKind, SkeletonSiteKind as SiteKind, TerrainType::*,
};

impl Landscape {
    pub(super) fn paint_regions(&mut self, b: &mut Board, layout: &Layout) {
        for region in &layout.regions {
            let (cx, cy) = region.centre;
            let radius = region.radius + 3;
            for y in (cy - radius).max(0)..=(cy + radius).min(b.h - 1) {
                for x in (cx - radius).max(0)..=(cx + radius).min(b.w - 1) {
                    let i = y * b.w + x;
                    if !region.contains((x, y)) {
                        if region.kind == RegionKind::Home
                            && squared((x, y), region.centre) <= radius * radius
                        {
                            self.belt[i] = true;
                        }
                        continue;
                    }
                    self.claimed[i] = true;
                    let (ground, level) = match region.kind {
                        RegionKind::Lake | RegionKind::Sea => (DeepWater, 0),
                        RegionKind::Plateau => (Grass, 3),
                        RegionKind::Basin => (Meadow, 0),
                        RegionKind::Clearing | RegionKind::Home | RegionKind::Midfield => {
                            (Meadow, 1)
                        }
                        RegionKind::Hinterland => (Grass, 1),
                    };
                    b.terrain[i] = ground;
                    b.elevation[i] = region.elevation.unwrap_or(level);
                }
            }
        }
        // One-band terraces around a raised or sunken region provide a walkable approach.
        for level in (2..=5).rev() {
            for i in 0..b.w * b.h {
                if b.elevation[i] >= level {
                    for j in b.neighbors(i) {
                        if !self.claimed[j] {
                            b.elevation[j] = b.elevation[j].max(level - 1);
                        }
                    }
                }
            }
        }
        for site in &layout.sites {
            ribbon(b.w, site.point, site.point, 2 * site.radius, |i| {
                self.claimed[i] = true;
                match site.kind {
                    SiteKind::HighGround => {
                        b.elevation[i] = 2;
                        b.terrain[i] = Grass;
                    }
                    SiteKind::GoldBasin => {
                        b.elevation[i] = 0;
                        b.terrain[i] = Meadow;
                    }
                    SiteKind::Grove => {
                        // A grove grows on the rim. Leave its core and breaks in the
                        // canopy free for the site's contents and their access path.
                        let tile = (i % b.w, i / b.w);
                        let k = self.orbit[i];
                        let rim = tile != site.point
                            && 2 * squared(tile, site.point) >= site.radius.pow(2);
                        self.wall[i] |= rim && (k % b.w + k / b.w) % 3 == 0;
                    }
                    _ => {}
                }
            });
        }
    }

    pub(super) fn paint_lines(&mut self, b: &mut Board, layout: &Layout) -> Result<(), MapError> {
        for line in &layout.lines {
            for edge in line.points.windows(2) {
                ribbon(b.w, edge[0], edge[1], line.width, |i| {
                    match line.kind {
                        LineKind::Ridge => {
                            b.terrain[i] = Rock;
                            b.elevation[i] = 4;
                        }
                        LineKind::River => {
                            b.terrain[i] = DeepWater;
                            b.elevation[i] = 0;
                        }
                        LineKind::Coast => {
                            b.terrain[i] = Sand;
                            b.elevation[i] = 1;
                        }
                        LineKind::ForestWall => self.wall[i] = true,
                        LineKind::Road | LineKind::Trail => return,
                    }
                    self.claimed[i] = true;
                });
            }
        }
        for line in &layout.lines {
            for (number, gap) in line.gaps.iter().enumerate() {
                let (a, z) = across(line, gap.centre);
                match gap.kind {
                    GapKind::Bridge => {
                        let deck = survey_bridge(b, line, gap, number)?;
                        bridges::stamp_deck(b, deck);
                    }
                    GapKind::Ford | GapKind::Pass | GapKind::Opening
                        if !matches!(line.kind, LineKind::Road | LineKind::Trail) =>
                    {
                        self.open_crossing(b, a, z, gap.width, gap.kind);
                    }
                    _ => {}
                }
            }
        }
        // A site can mark a crossing on its own. Resolve it after painting the
        // river/ridge so the line cannot drown its ford or seal its pass.
        for site in &layout.sites {
            let (line_kind, gap_kind) = match site.kind {
                SiteKind::Ford => (LineKind::River, GapKind::Ford),
                SiteKind::Pass => (LineKind::Ridge, GapKind::Pass),
                _ => continue,
            };
            let nearest = layout
                .lines
                .iter()
                .filter(|line| line.kind == line_kind)
                .filter_map(|line| {
                    let d = line
                        .points
                        .windows(2)
                        .map(|edge| squared(site.point, near_segment(site.point, edge[0], edge[1])))
                        .min()?;
                    (4 * d <= (line.width + 2 * site.radius).pow(2)).then_some((d, line))
                })
                .min_by_key(|(distance, _)| *distance);
            let (a, z) = if let Some((_, line)) = nearest {
                // A site labelling an existing opening must not widen it.
                if line.gaps.iter().any(|g| {
                    g.kind == gap_kind
                        && 4 * squared(site.point, g.centre) <= (g.width + 2 * site.radius).pow(2)
                }) {
                    continue;
                }
                across(line, site.point)
            } else {
                (site.point, site.point)
            };
            self.open_crossing(b, a, z, 2 * site.radius, gap_kind);
        }
        Ok(())
    }

    fn open_crossing(&mut self, b: &mut Board, a: Point, z: Point, width: i32, kind: GapKind) {
        ribbon(b.w, a, z, width, |i| {
            self.claimed[i] = true;
            self.wall[i] = false;
            if kind == GapKind::Ford {
                if matches!(b.terrain[i], DeepWater | ShallowWater) {
                    b.terrain[i] = ShallowWater;
                    b.elevation[i] = 0;
                }
            } else if !matches!(b.terrain[i], DeepWater | ShallowWater) {
                b.terrain[i] = Grass;
                b.elevation[i] = 1;
            }
        });
    }
}

fn across(line: &Line, p: Point) -> (Point, Point) {
    let edge = line
        .points
        .windows(2)
        .min_by_key(|pair| squared(p, near_segment(p, pair[0], pair[1])))
        .expect("layout resolves at least two vertices");
    let normal = (edge[1].1 - edge[0].1, edge[0].0 - edge[1].0);
    let norm = normal.0.abs().max(normal.1.abs()).max(1);
    let reach = (line.width + 1) / 2 + 4;
    let delta = (normal.0 * reach / norm, normal.1 * reach / norm);
    (
        (p.0 - delta.0, p.1 - delta.1),
        (p.0 + delta.0, p.1 + delta.1),
    )
}

fn survey_bridge(b: &Board, line: &Line, gap: &Gap, number: usize) -> Result<MapBridge, MapError> {
    let (a, z) = across(line, gap.centre);
    let horizontal = (a.0 - z.0).abs() >= (a.1 - z.1).abs();
    let (mid, lane) = if horizontal {
        gap.centre
    } else {
        (gap.centre.1, gap.centre.0)
    };
    let width = gap.width.max(1);
    let first = lane - (width - 1) / 2;
    let err = || {
        MapError::Layout(format!(
            "bridge {} at {:?} needs two dry banks",
            line.id, gap.centre
        ))
    };
    if first < 0 || first + width > b.w {
        return Err(err());
    }
    let wet = |pos, side| {
        matches!(
            b.terrain[if horizontal {
                side * b.w + pos
            } else {
                pos * b.w + side
            }],
            DeepWater | ShallowWater
        )
    };
    let (mut low, mut high) = (mid, mid);
    for side in first..first + width {
        let (mut left, mut right) = (mid, mid);
        if !wet(mid, side) {
            return Err(err());
        }
        while left > 0 && wet(left, side) {
            left -= 1;
        }
        while right < b.w - 1 && wet(right, side) {
            right += 1;
        }
        low = low.min(left);
        high = high.max(right);
    }
    if low < 1 || high >= b.w - 1 {
        return Err(err());
    }
    Ok(MapBridge {
        id: format!("{}_{}_{}", line.id, line.cell, number),
        style: MapBridgeStyle::Stone,
        start_tile_x: if horizontal { low } else { lane },
        start_tile_y: if horizontal { lane } else { low },
        end_tile_x: if horizontal { high } else { lane },
        end_tile_y: if horizontal { lane } else { high },
        width_tiles: width,
        deck_height_offset: 0.4,
    })
}
