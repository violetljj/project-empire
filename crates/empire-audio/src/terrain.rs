use bevy::math::Vec2;
use empire_contracts::{generated::EntityKind, map::TerrainType};
use empire_host::runner::WorldView;

/// Orthographic camera coverage in tiles. Both projections use NDC on the screen
/// and x/z in tile space on the ground. Caller refreshes at four Hz.
pub(crate) fn terrain_mix(
    view: &WorldView,
    project: impl Fn(Vec2) -> Option<Vec2>,
    ground: impl Fn(Vec2) -> Option<Vec2>,
) -> [f32; 4] {
    let Some(seat) = view.player_view.as_deref() else {
        return [0.0; 4];
    };
    let (Some(a), Some(b), Some(c)) = (
        ground(Vec2::NEG_ONE),
        ground(Vec2::new(1.0, -1.0)),
        ground(Vec2::new(-1.0, 1.0)),
    ) else {
        return [0.0; 4];
    };
    let (across, down) = (b - a, c - a);
    let area = across.perp_dot(down).abs().max(1.0);
    let mut mix = [0.0f32; 4];
    let mut land = 0.0;
    for row in 0..6 {
        for column in 0..8 {
            let p = a + across * ((column as f32 + 0.5) / 8.0) + down * ((row as f32 + 0.5) / 6.0);
            let (x, z) = (p.x.floor() as i32, p.y.floor() as i32);
            if !seat.is_visible(x, z) {
                continue;
            }
            match seat.tile_terrain(x, z) {
                Some(TerrainType::ShallowWater | TerrainType::DeepWater) => mix[1] += 1.0 / 48.0,
                Some(terrain) => {
                    land += 1.0 / 48.0;
                    if matches!(terrain, TerrainType::Grass | TerrainType::Meadow) {
                        mix[2] += 1.0 / 48.0;
                    }
                }
                None => {}
            }
        }
    }
    for actor in seat.visible_entities() {
        if actor.hp <= 0 || actor.resource_felled {
            continue;
        }
        let Some(def) = seat.resolved_defs.get(&actor.def_id) else {
            continue;
        };
        let (channel, footprint) = if def.kind == EntityKind::Building {
            let w = actor
                .footprint_tiles_x
                .or(def.footprint.tiles_x)
                .unwrap_or(2);
            let h = actor
                .footprint_tiles_y
                .or(def.footprint.tiles_y)
                .unwrap_or(2);
            (3, ((w + 3) * (h + 3)) as f32)
        } else if def.tags.iter().any(|tag| tag == "tree") {
            (0, 6.0)
        } else {
            continue;
        };
        let point = Vec2::new(actor.x as f32, actor.y as f32) * 0.001;
        if seat.is_visible(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
            && project(point).is_some_and(|ndc| ndc.abs().max_element() <= 1.0)
        {
            mix[channel] += footprint / area;
        }
    }
    let cover = mix[0] + mix[3];
    let occupied = cover.min(land);
    if cover > 0.0 {
        mix[0] *= occupied / cover;
        mix[3] *= occupied / cover;
        mix[2] *= 1.0 - occupied / land.max(0.001);
    }
    mix
}
