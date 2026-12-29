//! Survey only the original map, never a save's possibly unseen current actors.
//! A margin around a nest belongs to that entire group, not just its leader.
use super::{Family, Home};
use crate::battlefield::{ground_height, water_surface};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType as Tile};

fn wet(tile: Tile) -> bool {
    matches!(tile, Tile::DeepWater | Tile::ShallowWater)
}

struct Survey<'a> {
    map: &'a MapDocument,
    reserved: Vec<bool>,
    forest: Vec<bool>,
}

impl Survey<'_> {
    fn cell(&self, p: IVec2) -> usize {
        (p.y * self.map.width + p.x) as usize
    }

    fn reserve(&mut self, p: IVec2, half: IVec2) {
        let lo = (p - half).max(IVec2::ZERO);
        let hi = (p + half).min(IVec2::new(self.map.width - 1, self.map.height - 1));
        for y in lo.y..=hi.y {
            for x in lo.x..=hi.x {
                self.reserved[(y * self.map.width + x) as usize] = true;
            }
        }
    }

    fn group(&self, p: IVec2, rank: u32) -> Option<Family> {
        let map = self.map;
        let i = self.cell(p);
        let tile = map.terrain[i];
        let water = wet(tile);
        if self.reserved[i] || (!water && !matches!(tile, Tile::Grass | Tile::Meadow)) {
            return None;
        }
        // Keep every footfall and the entire swimming ellipse in one band.
        for y in -1..=1 {
            for x in -1..=1 {
                let j = self.cell(p + IVec2::new(x, y));
                if self.reserved[j]
                    || map.elevation[i] != map.elevation[j]
                    || if water {
                        !wet(map.terrain[j])
                    } else {
                        !matches!(map.terrain[j], Tile::Grass | Tile::Meadow)
                    }
                {
                    return None;
                }
            }
        }
        let mut trees = false;
        let mut bank = false;
        let mut ledge = false;
        for y in -4..=4 {
            for x in -4..=4 {
                if x * x + y * y > 16 {
                    continue;
                }
                let j = self.cell(p + IVec2::new(x, y));
                trees |= self.forest[j];
                bank |= wet(map.terrain[j]) != water;
                ledge |= map.terrain[j] == Tile::Rock || map.elevation[j] != map.elevation[i];
            }
        }
        let roll = (rank >> 7) % 100;
        let template = map.template_id.as_str();
        if water {
            return bank.then_some(Family::Mallards);
        }
        if bank && roll < 57 {
            return Some(Family::Swifts);
        }
        if trees {
            return Some(if roll < 52 {
                Family::Hare
            } else {
                Family::Rooks
            });
        }
        if ledge && template == "golden_basin_highlands" && roll < 48 {
            return Some(Family::Kite);
        }
        if template == "grass_sea" && roll < 20 {
            return Some(Family::Hare);
        }
        (tile == Tile::Meadow || roll < 19).then_some(Family::Butterflies)
    }
}

/// A dry tile survey cannot see the projecting calendar or the edge
/// of the reef. Retain the chosen flock; seat its actual swimming ellipse
/// in the open water reserved when the basin was cut. Once per map/reset.
pub(super) fn roosts(field: &super::BattlefieldMap) -> Vec<Home> {
    let map = &field.document;
    let mut homes = survey(map);
    if map.template_id == "grass_sea" {
        for area in &field.water_areas {
            let Some(c) = crate::wonders::spring_centre(map, area) else {
                continue;
            };
            let p = crate::wonders::mirror_pool(c);
            let Some(level) = water_surface(map, p.x, p.y) else {
                continue;
            };
            if !(0..12).all(|j| {
                let q = p + Vec2::from_angle(std::f32::consts::TAU * j as f32 / 12.)
                    * crate::wonders::OPEN_POOL;
                water_surface(map, q.x, q.y) == Some(level)
            }) {
                continue;
            }
            for home in &mut homes {
                if home.family != Family::Mallards {
                    continue;
                }
                let tile = home.at.xz().as_uvec2();
                if area
                    .cells
                    .contains(&((tile.y * map.width as u32 + tile.x) as usize))
                {
                    home.at = Vec3::new(p.x, level, p.y);
                }
            }
        }
    }
    homes
}

pub(super) fn survey(map: &MapDocument) -> Vec<Home> {
    let mut land = Survey {
        map,
        reserved: vec![false; map.terrain.len()],
        forest: vec![false; map.terrain.len()],
    };
    for start in &map.player_starts {
        land.reserve(IVec2::new(start.tile_x, start.tile_y), IVec2::splat(3));
    }
    for p in &map.placements {
        let at = IVec2::new(p.tile_x, p.tile_y);
        if at.min_element() < 0 || at.x >= map.width || at.y >= map.height {
            continue;
        }
        let def = crate::placeholder::definition(&p.def_id);
        let tree = def.is_some_and(|d| d.tags.iter().any(|t| t == "tree"));
        if tree {
            let slot = land.cell(at);
            land.forest[slot] = true;
        }
        let size = def.map_or(Vec2::ONE, |d| Vec2::from(d.tiles));
        let half = IVec2::new(
            p.footprint_tiles_x.unwrap_or(size.x as i32),
            p.footprint_tiles_y.unwrap_or(size.y as i32),
        ) / 2;
        land.reserve(at, half);
    }
    for bridge in map.bridges.iter().flatten() {
        let a = IVec2::new(bridge.start_tile_x, bridge.start_tile_y);
        let b = IVec2::new(bridge.end_tile_x, bridge.end_tile_y);
        land.reserve(
            (a + b) / 2,
            (b - a).abs() / 2 + IVec2::splat((bridge.width_tiles + 1) / 2),
        );
    }

    for berth in crate::wonders::moorings_in_water(map) {
        // The extra cell checked by group() covers the birds' entire swing.
        land.reserve(berth.floor().as_ivec2(), IVec2::splat(2));
    }
    let mut choices = Vec::new();
    let mut rank = map.seed as u32 ^ 0x9862_17ab;
    for y in 4..map.height - 4 {
        for x in 4..map.width - 4 {
            rank = rank.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let p = IVec2::new(x, y);
            if (rank < u32::MAX / 6 || wet(map.terrain[land.cell(p)]))
                && let Some(group) = land.group(p, rank)
            {
                choices.push((rank, p, group));
            }
        }
    }
    choices.sort_unstable_by_key(|c| c.0);
    let mut homes: Vec<Home> = Vec::new();
    for (rank, p, family) in choices {
        let c = p.as_vec2() + Vec2::splat(0.5);
        // Give broad-winged silhouettes much more air than low foragers.
        if homes.iter().any(|h| {
            let gap = if h.family != family {
                6.5
            } else {
                match family {
                    Family::Kite => 38.,
                    Family::Rooks | Family::Swifts => 17.,
                    Family::Mallards => 13.,
                    _ => 9.5,
                }
            };
            c.distance_squared(h.at.xz()) < gap * gap
        }) {
            continue;
        }
        let height = water_surface(map, c.x, c.y).unwrap_or_else(|| ground_height(map, c.x, c.y));
        homes.push(Home {
            family,
            at: Vec3::new(c.x, height, c.y),
            phase: (rank & 65535) as f32 * (31. / 65536.),
            alarm: f32::NEG_INFINITY,
            away: Vec2::X,
        });
        if homes.len() == 190 {
            break;
        }
    }
    if std::env::var("EMPIRE_WILDLIFE_REVIEW").as_deref() == Ok("1") {
        for h in &homes {
            info!(target:"empire_client::render::battlefield", "wildlife {:?} at {:.1},{:.1}", h.family, h.at.x, h.at.z);
        }
    }
    homes
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::map::{MapBridge, MapBridgeStyle};
    #[test]
    fn migration_stays_on_its_bank_and_clear_of_the_king_bridge() {
        let mut map = MapDocument {
            format_version: 1,
            id: "river".into(),
            name: String::new(),
            template_id: "longwater_demesne".into(),
            seed: 97,
            width: 64,
            height: 64,
            elevation: vec![0; 4096],
            terrain: vec![Tile::Meadow; 4096],
            player_starts: vec![],
            placements: vec![],
            territory: None,
            triggers: vec![],
            bridges: Some(vec![MapBridge {
                id: "king".into(),
                style: MapBridgeStyle::Stone,
                start_tile_x: 27,
                end_tile_x: 37,
                start_tile_y: 32,
                end_tile_y: 32,
                width_tiles: 5,
                deck_height_offset: 0.,
            }]),
        };
        for row in map.terrain.chunks_mut(64) {
            row[28..37].fill(Tile::ShallowWater);
        }
        let homes = survey(&map);
        assert!(homes.iter().any(|h| h.family == Family::Mallards));
        assert!(homes.iter().any(|h| h.family == Family::Butterflies));
        for h in homes {
            let c = h.at.xz();
            if h.family == Family::Mallards {
                assert!((29. ..36.).contains(&c.x));
                assert!((c.y - 32.5).abs() > 4.);
            } else {
                assert!(!(28. ..37.).contains(&c.x));
            }
        }
    }
}
