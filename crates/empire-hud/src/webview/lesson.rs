//! Extra readouts for the lobby's guided opening only. Like the minimap these
//! are local presentation data, not simulation milestones or new commands.
use empire_client_core::{InputPresentation, OrderEchoKind};
use empire_contracts::generated::{EntityActionState, ProductionQueueItemViewKind, TerrainType};
use empire_host::runner::WorldView;
use serde_json::{Value, json};

fn percent(done: i32, total: i32) -> i64 {
    // Match the host's truncated permille and the inspector's fieldPct.
    // Only the explicit completion flag can graduate a foundation to 100.
    let permille = i64::from(done) * 1_000 / i64::from(total.max(1));
    if permille <= 0 {
        return 0;
    }
    ((permille + 5) / 10).clamp(1, 99)
}

fn training_percent(done: i32, total: i32) -> i64 {
    // The queue can still display 0% on the first tick of a long order.
    let permille = i64::from(done) * 1_000 / i64::from(total.max(1));
    if permille >= 1_000 {
        return 100;
    }
    ((permille + 5) / 10).clamp(0, 99)
}

pub(super) fn snapshot(frame: &WorldView, input: Option<&InputPresentation>) -> Option<Value> {
    let view = frame.player_view.as_ref()?;
    if frame.observing || frame.city_player.is_none() || view.civ_id != "aegis_kingdom" {
        return None;
    }
    let mut sites = serde_json::Map::new();
    let living = view.own_entities.iter().filter(|e| {
        e.owner_id == view.player_id && e.hp > 0 && e.action != EntityActionState::Dead
    });
    // A second foundation must not obscure a working building. Prefer the
    // training queue even if the player has already selected something else.
    for id in ["farm", "lumber_camp", "house", "barracks", "market"] {
        let Some(site) = living.clone().filter(|e| e.def_id == id).max_by_key(|e| {
            (
                e.is_complete,
                !e.production_queue.is_empty(),
                e.construction_work_done,
            )
        }) else {
            continue;
        };
        let crew = frame
            .city_entities
            .get(&site.id)
            .and_then(|c| c.workers.as_ref());
        let train = site
            .production_queue
            .iter()
            .find(|item| item.kind == ProductionQueueItemViewKind::Unit);
        let building = !site.is_complete
            && living.clone().any(|e| {
                e.action == EntityActionState::Building && e.work_target_id == Some(site.id)
            });
        sites.insert(id.into(), json!({
            "id": site.id, "x": site.x, "y": site.y, "workers": crew,
            "building": building,
            "built": if site.is_complete { 100 } else { percent(site.construction_work_done, site.construction_work_total) },
            "training": train.map(|item| training_percent(item.progress_ticks, item.total_ticks)),
        }));
    }

    // Match the barracks roster rather than a population delta or the starting scout.
    let roster = view.resolved_defs.get("barracks")?.production.as_ref()?;
    let selected = input.map_or(&[][..], InputPresentation::selected_ids);
    let order = input.and_then(|p| {
        p.order_echoes()
            .last()
            .filter(|e| e.kind == OrderEchoKind::Move)
            .map(|e| (e.seq, p.latest_order_recipients()))
    });
    let addressed = |id| {
        order
            .filter(|(_, ids)| ids.contains(&id))
            .map(|(seq, _)| seq)
    };
    let soldier = living
        .clone()
        .filter(|e| {
            e.is_complete
                && roster.trainable_ids.contains(&e.def_id)
                && frame
                    .city_entities
                    .get(&e.id)
                    .is_none_or(|c| c.draft_group_id.is_none())
        })
        .max_by_key(|e| (selected.contains(&e.id), addressed(e.id).is_some()))
        .map(|e| {
            json!({
                "id": e.id, "x": e.x, "y": e.y, "move": addressed(e.id),
                "name": view.resolved_defs.get(&e.def_id).map(|def| &def.display_name),
            })
        });
    let mut escorts = Vec::new();
    let mut trading = Vec::new();
    let mut home = None;
    let mut aging = false;
    let mut needs_post = false;
    for e in living {
        if e.is_complete && e.def_id == "town_center" && home.is_none() {
            home = Some([e.x.div_euclid(1000), e.y.div_euclid(1000)]);
        }
        aging |= e
            .production_queue
            .iter()
            .any(|item| item.kind == ProductionQueueItemViewKind::Age);
        if let Some(target) = e.guard_target_id {
            escorts.push(target);
        }
        if e.action == EntityActionState::Trading {
            trading.push(e.id);
        } else if e.def_id == "trade_cart" {
            needs_post = true;
        }
    }
    let [frontier, outskirts] = frontiers(frame, home.filter(|_| needs_post));
    Some(json!({
        "type": "lesson", "tick": frame.tick, "playerId": view.player_id, "sites": sites,
        "soldier": soldier, "frontier": frontier, "outskirts": outskirts, "aging": aging,
        "escorts": escorts, "trading": trading,
        "treaty": view.treaty_remaining_ticks,
    }))
}

// Blackwood's trade lesson explores the outer roads first, rather than
// repeatedly circling the central flag or getting stuck in our own corner.
// Work along our own flank, using no knowledge of hidden posts.
fn outward([w, h]: [i32; 2], [x, y]: [i32; 2], [a, _]: [i32; 2], road: bool) -> i32 {
    let flank = if 2 * a < w { x } else { w - x - 1 };
    (2 * flank + (2 * y - h).abs()) * 2 - 20 * i32::from(road)
}

/// A starting chart shows the terrain but not a trade post. On an entirely
/// charted map the edge of live sight, not the edge of the map, is the next
/// place to scout. On a partially charted map keep looking for new ground.
fn scouting_gap(fog: &[u8]) -> impl Fn(usize) -> bool + '_ {
    let charted = !fog.contains(&0);
    move |i| fog[i] == 0 || (charted && fog[i] == 1)
}

/// On Blackwood an unexplored neighbour can be right behind a solid tree
/// wall. Look for a visible vantage point instead. Do not infer what lies in
/// the fog, and do not claim to know a path: this is not the order solver.
fn outer_scout(frame: &WorldView, home: [i32; 2], gap: impl Fn(usize) -> bool) -> Option<[i32; 2]> {
    let view = frame.player_view.as_ref()?;
    let (w, h) = (view.map_width, view.map_height);
    let inside = |x: i32, y: i32| x >= 0 && x < w && y >= 0 && y < h;
    let index = |x: i32, y: i32| (y * w + x) as usize;
    let mut blocked = vec![false; (w * h) as usize];
    for e in view.visible_entities() {
        if e.hp <= 0 || !view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000)) {
            continue;
        }
        let Some(def) = view.resolved_defs.get(&e.def_id) else {
            continue;
        };
        if !def.footprint.blocks_movement {
            continue;
        }
        let cols = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
        let rows = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
        let left = (e.x - cols * 500).div_euclid(1000);
        let top = (e.y - rows * 500).div_euclid(1000);
        for x in left..left + cols {
            for y in top..top + rows {
                if inside(x, y) {
                    blocked[index(x, y)] = true;
                }
            }
        }
    }

    // Restrict the search to known clear ground connected to a friendly
    // piece. Isolated clearings across cliffs don't qualify.
    let open = |x, y| {
        inside(x, y)
            && view.is_visible(x, y)
            && !blocked[index(x, y)]
            && (view.is_bridge_tile(x, y)
                || !matches!(
                    view.tile_terrain(x, y),
                    Some(TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater)
                ))
    };
    let mut stack: Vec<_> = view
        .own_entities
        .iter()
        .map(|e| (e.x.div_euclid(1000), e.y.div_euclid(1000)))
        .filter(|&(x, y)| inside(x, y))
        .collect();
    let mut seen = vec![false; blocked.len()];
    let mut best = None;
    while let Some((x, y)) = stack.pop() {
        if seen[index(x, y)] {
            continue;
        }
        seen[index(x, y)] = true;
        let mut nearby = 0;
        for (a, b) in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)] {
            if open(a, b) {
                nearby += 1;
                stack.push((a, b));
            }
        }
        if !open(x, y) || nearby == 0 {
            continue;
        }
        let mut gain = 0;
        for (dx, dy) in [
            (1, 0),
            (0, 1),
            (-1, 0),
            (0, -1),
            (1, 1),
            (-1, 1),
            (-1, -1),
            (1, -1),
        ] {
            for ring in 1..=4 {
                let step = if dx == 0 || dy == 0 { 2 * ring } else { ring };
                let (a, b) = (x + dx * step, y + dy * step);
                if inside(a, b) && gap(index(a, b)) {
                    gain += 5 - ring;
                }
            }
        }
        if gain == 0 {
            continue;
        }
        let road = view.tile_terrain(x, y) == Some(TerrainType::Dirt) || view.is_bridge_tile(x, y);
        let side = outward([w, h], [x, y], home, road);
        let rank = side - gain;
        let key = (rank, [x, y]);
        if best.is_none_or(|old| key < old) {
            best = Some(key);
        }
    }
    best.map(|(_, tile)| tile)
}

/// Only suggest the *visible side* of a frontier. A road is a clue, not
/// proof of a passable route. Only pay for the wider search with a spare cart.
fn frontiers(frame: &WorldView, home: Option<[i32; 2]>) -> [Option<[i32; 2]>; 2] {
    let Some(view) = frame.player_view.as_ref() else {
        return [None, None];
    };
    let (width, height) = (view.map_width, view.map_height);
    let gap = scouting_gap(&view.fog);
    let mut best = None;
    for y in 1..height - 1 {
        for x in 1..width - 1 {
            if !view.is_visible(x, y)
                || [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
                    .into_iter()
                    .all(|(a, b)| !gap((b * width + a) as usize))
            {
                continue;
            }
            let Some(terrain) = view.tile_terrain(x, y) else {
                continue;
            };
            if matches!(
                terrain,
                TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater
            ) && !view.is_bridge_tile(x, y)
            {
                continue;
            }
            let road = terrain == TerrainType::Dirt || view.is_bridge_tile(x, y);
            let key = (
                (x * 2 - width).abs() + (y * 2 - height).abs() + if road { 0 } else { 6 },
                [x, y],
            );
            if best.is_none_or(|old| key < old) {
                best = Some(key);
            }
        }
    }
    [
        best.map(|(_, tile)| tile),
        home.and_then(|site| outer_scout(frame, site, gap)),
    ]
}

#[cfg(test)]
mod tests {
    #[test]
    fn charted_terrain_does_not_cancel_the_trade_scouting_prompt() {
        let targets = |fog: &[u8]| {
            let gap = super::scouting_gap(fog);
            (0..fog.len()).filter(|&i| gap(i)).collect::<Vec<_>>()
        };
        assert_eq!(targets(&[2, 1, 1, 2]), [1, 2]);
        assert_eq!(targets(&[2, 1, 0, 1]), [2]);
        assert!(targets(&[2, 2, 2, 2]).is_empty());
    }

    #[test]
    fn trade_scouting_turns_with_the_home_side_on_wide_and_tall_maps() {
        for [w, h] in [[88, 88], [96, 72], [72, 104]] {
            for home in [[10, 10], [10, h - 11], [w - 11, 10], [w - 11, h - 11]] {
                let toward = if home[1] == 10 {
                    home[1] + 6
                } else {
                    home[1] - 6
                };
                let flank = [home[0], toward];
                let rank = |tile, road| super::outward([w, h], tile, home, road);
                assert!(rank(flank, false) < rank(home, false));
                assert!(rank(flank, false) < rank([w - 1 - flank[0], toward], false));
                assert!(rank(flank, true) < rank(flank, false));
            }
        }
    }

    #[test]
    fn a_foundation_is_never_a_completed_building() {
        assert_eq!(super::percent(0, 0), 0);
        assert_eq!(super::percent(1, 4), 25);
        assert_eq!(super::percent(1, 1_000), 1);
        assert_eq!(super::percent(695, 1_600), 43);
        assert_eq!(super::percent(696, 1_600), 44);
        assert_eq!(super::percent(999, 1_000), 99);
        assert_eq!(super::percent(i32::MAX, i32::MAX), 99);
    }

    #[test]
    fn training_reads_like_the_queue_without_rounding_up_an_unfinished_job() {
        assert_eq!(super::training_percent(1, 1_000), 0);
        assert_eq!(super::training_percent(219, 500), 44);
        assert_eq!(super::training_percent(999, 1_000), 99);
        assert_eq!(super::training_percent(1_000, 1_000), 100);
    }
}
