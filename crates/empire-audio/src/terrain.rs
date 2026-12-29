use bevy::math::Vec2;
use empire_contracts::{
    generated::{EntityKind, SIM_TPS, WorkplaceOutput},
    map::TerrainType,
};
use empire_host::runner::WorldView;

#[derive(Clone, Copy, Default)]
pub(crate) struct Landscape {
    pub weights: [f32; 4],
    pub town_pan: f32,
}

/// Orthographic camera coverage in tiles. Both projections use NDC on the screen
/// and x/z in tile space on the ground. Caller refreshes at four Hz.
pub(crate) fn terrain_mix(
    view: &WorldView,
    bells: &crate::events::Bells,
    project: impl Fn(Vec2) -> Option<Vec2>,
    ground: impl Fn(Vec2) -> Option<Vec2>,
    bustle: impl Fn(u32) -> f32,
) -> Landscape {
    let Some(seat) = view.player_view.as_deref() else {
        return Landscape::default();
    };
    let (Some(a), Some(b), Some(c)) = (
        ground(Vec2::NEG_ONE),
        ground(Vec2::new(1.0, -1.0)),
        ground(Vec2::new(-1.0, 1.0)),
    ) else {
        return Landscape::default();
    };
    let (across, down) = (b - a, c - a);
    let area = across.perp_dot(down).abs().max(1.0);
    let mut mix = [0.0f32; 4];
    let mut town_x = 0.;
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
    let silent = view.city_player.as_ref().is_some_and(|city| {
        let n = &city.resident_counts;
        n.working + n.hauling + n.idle == 0
    });
    // A fresh waybill is local evidence of a staffed counter, not a permanent
    // 'busy' flag. This window matches the street merchants' unloading cycle.
    let counters: std::collections::BTreeSet<_> = view
        .city_entities
        .values()
        .filter_map(|c| c.market_receipt.as_ref())
        .filter(|r| {
            view.tick
                .checked_sub(r.tick)
                .is_some_and(|age| age < 24 * SIM_TPS)
        })
        .map(|r| r.building_id)
        .collect();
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
            if !actor.is_complete || i64::from(actor.hp) * 5 < i64::from(actor.max_hp) * 3 {
                continue;
            }
            // Never infer an opponent's staffing or bell state from a building.
            let weight = if actor.owner_id == seat.player_id {
                let city = view.city_entities.get(&actor.id);
                if silent
                    || bells.at(actor.x, actor.y)
                    || city.is_some_and(|c| {
                        c.stop_reason.is_some()
                            || c.output == Some(WorkplaceOutput::Stopped)
                            || c.residents == Some(0)
                            || c.workers.as_ref().is_some_and(|w| w.assigned == 0)
                    })
                {
                    continue;
                } else if counters.contains(&actor.id) {
                    2.4
                } else if city.is_some_and(|c| c.output == Some(WorkplaceOutput::Slowed)) {
                    0.32
                } else if city.is_some_and(|c| c.workers.is_some() || c.residents.is_some()) {
                    0.95
                } else {
                    0.55
                }
            } else {
                0.4
            };
            let activity = if actor.owner_id == seat.player_id {
                bustle(actor.id)
            } else {
                1.
            };
            (3, ((w + 3) * (h + 3)) as f32 * weight * activity)
        } else if def.tags.iter().any(|tag| tag == "tree") {
            (0, 6.0)
        } else {
            continue;
        };
        let point = Vec2::new(actor.x as f32, actor.y as f32) * 0.001;
        if seat.is_visible(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
            && let Some(ndc) = project(point)
        {
            // Feather incoming houses and trees rather than hopping in/out in
            // quarter-second steps along the forest road or through the gate.
            let edge = ((1.0 - ndc.abs().max_element()) / 0.33).clamp(0.0, 1.0);
            mix[channel] += footprint * edge / area;
            if channel == 3 {
                town_x += 0.38 * ndc.x * footprint * edge / area;
            }
        }
    }
    let town_pan = town_x / mix[3].max(0.001);
    let cover = mix[0] + mix[3];
    let occupied = cover.min(land);
    if cover > 0.0 {
        mix[0] *= occupied / cover;
        mix[3] *= occupied / cover;
        mix[2] *= 1.0 - occupied / land.max(0.001);
    }
    Landscape {
        weights: mix,
        town_pan,
    }
}
