//! The same warm grid for every foundation. Open markets draw grids only
//! on the two stalls; opposing, unjoined chevrons leave the road readable.
use super::{ILLEGAL, PlacementGizmos, WARM, contact::Rim, edge, orders};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation};
use empire_host::input::placement::{Arcade, Site};

fn street(
    sites: &[(IVec2, IVec2, bool)],
    runtime: Option<&HostRuntime>,
    input: Option<&InputPresentation>,
) -> Option<Arcade> {
    let &[(tile, size, _)] = sites else {
        return None;
    };
    if size.x == size.y {
        return None;
    }
    let id = input?.placement_def_id()?;
    let sample = runtime?.sample_view();
    let view = sample.current.player_view.as_ref()?;
    Site::new(tile, size).arcade(&view.resolved_defs.get(id)?.footprint)
}

pub(super) fn footprints(
    ink: &mut Gizmos<PlacementGizmos>,
    field: &BattlefieldMap,
    sites: &[(IVec2, IVec2, bool)],
    runtime: Option<&HostRuntime>,
    input: Option<&InputPresentation>,
    rim: Rim,
) {
    let arcade = street(sites, runtime, input);
    for &(tile, size, legal) in sites {
        let colour = if legal {
            WARM.with_alpha(0.85)
        } else {
            ILLEGAL
        };
        let blocked = !legal && sites.len() == 1;
        if let Some(arcade) = arcade {
            for side in arcade.stalls {
                grid(ink, field, side, colour, false);
            }
            if legal {
                let centre = tile.as_vec2() + size.as_vec2() * 0.5;
                let along = if size.x > size.y { Vec2::Y } else { Vec2::X };
                let half = size.min_element() as f32 * 0.5;
                for sign in [-1.0, 1.0] {
                    let tip = centre + along * sign * (half - 0.12);
                    // Sunlit dirt can swallow white lines. Short jade arrows
                    // outline movement, never a third row of buildable cells.
                    let back = tip - along * sign * 0.38;
                    let shaft = tip - along * sign * 0.76;
                    let open = Color::srgb(0.57, 1.0, 0.90);
                    for start in [
                        back + along.perp() * 0.40,
                        back - along.perp() * 0.40,
                        shaft,
                    ] {
                        edge(ink, field, (start.x, start.y), (tip.x, tip.y), open);
                    }
                }
            }
        } else {
            grid(ink, field, Site::new(tile, size), colour, blocked);
        }
        if blocked {
            // Colour alone is a poor warning against red roofs or dry earth.
            let centre = tile.as_vec2() + size.as_vec2() * 0.5;
            orders::blocked(ink, field, centre, rim);
        }
    }
}

fn grid(ink: &mut Gizmos<PlacementGizmos>, field: &BattlefieldMap, site: Site, colour: Color, blocked: bool) {
    let Site { tile, size } = site;
    let (x0, z0) = (tile.x as f32, tile.y as f32);
    let (x1, z1) = (x0 + size.x as f32, z0 + size.y as f32);
    for (a, b) in [
        ((x0, z0), (x1, z0)),
        ((x1, z0), (x1, z1)),
        ((x1, z1), (x0, z1)),
        ((x0, z1), (x0, z0)),
    ] {
        edge(ink, field, a, b, colour);
    }
    let faint = colour.with_alpha(0.26);
    let mut rule = |a: Vec2, b: Vec2, central: bool| {
        if blocked && central {
            let gap = (b - a).normalize() * 0.47;
            let mid = (a + b) * 0.5;
            edge(ink, field, a.into(), (mid - gap).into(), faint);
            edge(ink, field, (mid + gap).into(), b.into(), faint);
        } else {
            edge(ink, field, a.into(), b.into(), faint);
        }
    };
    for i in 1..size.x {
        let x = x0 + i as f32;
        rule(Vec2::new(x, z0), Vec2::new(x, z1), i * 2 == size.x);
    }
    for j in 1..size.y {
        let z = z0 + j as f32;
        rule(Vec2::new(x0, z), Vec2::new(x1, z), j * 2 == size.y);
    }
}
