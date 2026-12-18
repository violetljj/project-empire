//! A barracks doorway is a poor place to park a second company. Use the
//! ordinary rally command, and only for an AI's own new land recruits.
use super::{
    Footprint, PlayerView, Roads, SimCommand, Vec2i, VisibleEntityView, distance, point, roads,
    soldier, tagged, town_center,
};
use crate::desktop_ai::economy::arsenal::{roomy, yard};
use empire_contracts::map::TerrainType;

pub(in crate::desktop_ai) fn field_rally(
    view: &PlayerView,
    commands: &[SimCommand],
    crowd: usize,
) -> Option<SimCommand> {
    // The old fixed south exit cannot use a rotated yard. A foundation
    // approved in this batch is also not on the road survey until next tick.
    if !view.inward_muster
        || commands
            .iter()
            .any(|c| matches!(c, SimCommand::Build { .. }))
    {
        return None;
    }
    let id = commands.iter().find_map(|order| match order {
        SimCommand::Train {
            building_id,
            unit_def_id,
            ..
        } if tagged(view, unit_def_id, "military") && !tagged(view, unit_def_id, "naval") => {
            Some(*building_id)
        }
        _ => None,
    })?;
    let producer = view.own_entities.iter().find(|e| e.id == id)?;
    if !producer.is_complete
        || producer.hp == 0
        || producer.rally_target_entity_id.is_some()
        || !tagged(view, &producer.def_id, "military")
        || !view.military_delegated
    {
        return None;
    }
    let origin = point(producer);
    let anchor = producer.rally_point.as_ref().unwrap_or(&origin);
    let crowded = view
        .own_entities
        .iter()
        .filter(|e| distance(&point(e), anchor) <= 5_000_i64.pow(2) && soldier(view, e))
        .take(crowd)
        .count()
        >= crowd;
    if !crowded {
        return None;
    }
    let town = town_center(view)?;
    if town.town_bell_active {
        return None;
    }
    let site = Footprint::of(producer, &view.resolved_defs[&producer.def_id]);
    let roads = Roads::new(view, Footprint::of(town, &view.resolved_defs[&town.def_id]));
    let field = choose(view, producer, site, &roads, anchor)?;
    Some(SimCommand::SetRally {
        player_id: view.player_id,
        queued: None,
        building_ids: vec![id as i32],
        target: field,
        target_entity_id: None,
    })
}

fn choose(
    view: &PlayerView,
    producer: &VisibleEntityView,
    site: Footprint,
    roads: &Roads,
    anchor: &Vec2i,
) -> Option<Vec2i> {
    let yard_at =
        |rally: Option<&Vec2i>| yard(view, (site.x, site.y), (site.width, site.height), rally);
    let usual = yard_at(None);
    let center = |(x, y): roads::Tile| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    };
    let square = |(x, y): roads::Tile| Footprint {
        x,
        y,
        width: 2,
        height: 2,
    };
    // Leave the crossing to through traffic, never use it as a yard.
    let clear = |(x, y)| {
        roads.open((x, y))
            && !view.is_bridge_tile(x, y)
            && view.tile_terrain(x, y) != Some(TerrainType::ShallowWater)
    };
    let middle = Vec2i {
        x: view.map_width * 500,
        y: view.map_height * 500,
    };
    let mut best = None;
    // Walk the known street in two-file blocks. Seed only from the
    // actual production door implied by each new rally bearing.
    for (side, front) in [(0, 10), (-10, 0), (10, 0), (0, -10)] {
        let aim = center(usual.apron(side, front));
        let yard = yard_at(Some(&aim));
        if !roomy(yard, clear) {
            continue;
        }
        let start = yard.apron(0, 0);
        let starts = [
            start,
            (start.0 - 1, start.1),
            (start.0, start.1 - 1),
            (start.0 - 1, start.1 - 1),
        ];
        let path = roads::route(
            site.padded(9),
            starts,
            |p| square(p).tiles().all(clear),
            |p| {
                let at = center(p);
                let d = distance(&at, &point(producer));
                (5_000_i64.pow(2)..=9_000_i64.pow(2)).contains(&d)
                    && distance(&at, anchor) >= 4_000_i64.pow(2)
                    && yard_at(Some(&at)).apron(0, 0) == start
                    && square(p)
                        .padded(1)
                        .tiles()
                        .all(|t| clear(t) && view.is_visible(t.0, t.1))
                    && !view
                        .visible_enemies
                        .iter()
                        .any(|e| distance(&point(e), &at) < 8_000_i64.pow(2))
                    && view
                        .own_entities
                        .iter()
                        .filter(|e| distance(&point(e), &at) < 2_500_i64.pow(2) && soldier(view, e))
                        .nth(2)
                        .is_none()
            },
        );
        let Some(path) = path.filter(|path| path.len() <= 11) else {
            continue;
        };
        let at = center(path[0]);
        // Prefer a company square facing into the map, not a precise
        // guess at a hidden enemy's whereabouts.
        let score = distance(&middle, &at).isqrt() + path.len() as i64 * 600;
        if best.as_ref().is_none_or(|(s, _)| score < *s) {
            best = Some((score, at));
        }
    }
    best.map(|(_, p)| p)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_full_door_gets_a_known_open_square_but_a_scout_report_is_not_enough() {
        let engine = super::super::super::objective_tests::district_scene();
        let mut view = engine.world().player_view(0).unwrap();
        view.military_delegated = true;
        view.inward_muster = true;
        let mut base = view.own_entities[0].clone();
        base.def_id = "town_center".into();
        base.x = 4000;
        base.y = 6000;
        base.id = 60001;
        base.footprint_tiles_x = None;
        base.footprint_tiles_y = None;
        let mut barracks = base.clone();
        barracks.id = 60002;
        barracks.x = 9500;
        barracks.y = 10500;
        barracks.def_id = "barracks".into();
        let mut man = view.own_entities[0].clone();
        man.x = 9500;
        man.y = 12500;
        let train = SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: barracks.id,
            unit_def_id: "militia".into(),
            count: 1,
        };
        let orders = [train];
        view.own_entities = vec![man.clone(), base, barracks];
        assert!(field_rally(&view, &orders, 2).is_none());
        man.id = 70001;
        view.own_entities.push(man);
        assert!(
            matches!(field_rally(&view,&orders,2),Some(SimCommand::SetRally{building_ids,..}) if building_ids==[60002])
        );
        let house = SimCommand::Build {
            player_id: 0,
            queued: None,
            builder_ids: vec![23],
            building_def_id: "house".into(),
            tile_x: 8,
            tile_y: 12,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        };
        assert!(field_rally(&view, &[orders[0].clone(), house], 2).is_none());
        view.inward_muster = false;
        assert!(field_rally(&view, &orders, 2).is_none());
        view.inward_muster = true;
        view.fog = vec![1; view.fog.len()].into();
        assert!(field_rally(&view, &orders, 2).is_none());
    }
}
