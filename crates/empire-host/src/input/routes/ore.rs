use crate::{input::placement::Site, runner::WorldView};
use empire_contracts::generated::ResourceType;
use empire_sim::economy::TileRect;
use glam::IVec2;

/// Base workplace cargo vs. a currently observed, physically adjacent
/// resource. Deposited income may differ: transport and storage come later.
#[derive(Debug, serde::Serialize)]
pub struct OreQuote {
    kind: ResourceType,
    base: i32,
    deposit: Option<OreBatch>,
}

#[derive(Debug, serde::Serialize)]
struct OreBatch {
    pct: i32,
    remaining: i32,
    low: i32,
    high: i32,
}

pub fn ore_quote(frame: &WorldView, def: &str, site: Site) -> Option<OreQuote> {
    let plan = frame.city_player.as_ref()?.extraction.get(def)?;
    let seat = frame.player_view.as_ref()?;
    let rect = TileRect {
        x: site.tile.x,
        y: site.tile.y,
        width: site.size.x,
        height: site.size.y,
    };
    let deposit = plan.visible(seat, rect).map(|source| OreBatch {
        pct: source.rate_pct,
        remaining: source.remaining,
        low: plan.batch(source, 0).0,
        high: plan.batch(source, 99).0,
    });
    Some(OreQuote {
        kind: plan.resource,
        base: plan.base,
        deposit,
    })
}

pub fn selected_ore(frame: &WorldView, selected: &[u32]) -> Option<OreQuote> {
    let &[id] = selected else {
        return None;
    };
    let seat = frame.player_view.as_ref()?;
    let node = &seat.own_entities[seat.own_entities.binary_search_by_key(&id, |e| e.id).ok()?];
    let fp = &seat.resolved_defs.get(&node.def_id)?.footprint;
    let size = IVec2::new(
        node.footprint_tiles_x.or(fp.tiles_x)?,
        node.footprint_tiles_y.or(fp.tiles_y)?,
    );
    let corner = IVec2::new(node.x, node.y) - size * 500;
    ore_quote(frame, &node.def_id, Site::new(corner / 1000, size))
}
