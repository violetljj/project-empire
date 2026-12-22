//! Get one company through a crowded town before asking it to reform
//! at the far flag. A clear patch on the other bank isn't an assembly yard.
use super::{Footprint, PlayerView, Roads, Vec2i, distance, point, roads, soldier, town_center};
use empire_contracts::map::TerrainType;

pub(in super::super) fn crowded_column(view: &PlayerView, from: &Vec2i) -> bool {
    let near = |e: &super::VisibleEntityView| {
        distance(&point(e), from) <= 7_000_i64.pow(2) && soldier(view, e)
    };
    !view.visible_enemies.iter().any(near)
        && view
            .own_entities
            .iter()
            .filter(|e| near(e))
            .nth(15)
            .is_some()
}

pub(in super::super) fn waypoint(
    view: &PlayerView,
    members: &[u32],
    from: &Vec2i,
    to: &Vec2i,
    avoid: Option<&Vec2i>,
) -> Option<Vec2i> {
    let town = town_center(view)?;
    let home = point(town);
    if town.town_bell_active
        || members.len() < 2
        || distance(&home, from) > 10500_i64.pow(2)
        || distance(&home, to) < 14000_i64.pow(2)
        || view
            .visible_enemies
            .iter()
            .any(|e| distance(&point(e), from) < 8000_i64.pow(2) && soldier(view, e))
    {
        return None;
    }
    let mut starts = Vec::new();
    let mut queue = Vec::new();
    for actor in view
        .own_entities
        .iter()
        .filter(|e| distance(&point(e), &home) <= 14000_i64.pow(2) && soldier(view, e))
    {
        queue.push(point(actor));
        if members.contains(&actor.id) {
            starts.push((actor.x.div_euclid(1000), actor.y.div_euclid(1000)));
        }
    }
    if starts.is_empty() || queue.len() < 8 {
        return None;
    }
    let yard = Footprint::of(town, view.resolved_defs.get(&town.def_id)?);
    let map = Roads::new(view, yard);
    let center = |(x, y)| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    };
    // A single-file approach can still lead to a safe plaza. Do not ask
    // the group to queue in a bridge mouth, on a ford, or in the dark.
    let search = |avoid: Option<&Vec2i>| {
        let path = roads::route(
            yard.padded(14),
            starts.iter().copied(),
            |p| map.open(p),
            |(x, y)| {
                let at = center((x, y));
                let dx = i64::from(at.x - from.x);
                let dy = i64::from(at.y - from.y);
                let square = Footprint {
                    x: x - 1,
                    y: y - 1,
                    width: 3,
                    height: 3,
                };
                (4000_i64.pow(2)..=11000_i64.pow(2)).contains(&distance(&at, from))
                && distance(&at, &home) >= 8500_i64.pow(2)
                // A second gate needs to face out of town, even if the
                // column must initially sidestep rather than go forward.
                && avoid.map_or_else(
                    || dx * i64::from(to.x - from.x) + dy * i64::from(to.y - from.y) > 0,
                    |prior| {
                        distance(prior, &at) > 5_000_i64.pow(2)
                            && i64::from(at.x - home.x) * i64::from(to.x - home.x)
                                + i64::from(at.y - home.y) * i64::from(to.y - home.y)
                                >= 0
                    },
                )
                && square.tiles().all(|cell @ (a, b)| {
                    map.open(cell)
                        && view.is_visible(a, b)
                        && !view.is_bridge_tile(a, b)
                        && view.tile_terrain(a, b) != Some(TerrainType::ShallowWater)
                })
                && queue
                    .iter()
                    .filter(|p| distance(p, &at) < 2500_i64.pow(2))
                    .nth(2)
                    .is_none()
                && !view
                    .visible_enemies
                    .iter()
                    .any(|e| distance(&point(e), &at) < 8000_i64.pow(2))
            },
        )?;
        (path.len() <= 17).then(|| center(path[0]))
    };
    avoid
        .and_then(|prior| search(Some(prior)))
        .or_else(|| search(None))
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::district_scene;
    use super::*;
    #[test]
    fn a_tired_column_needs_a_visible_exit_and_cannot_ignore_the_bell() {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        let mut base = view.own_entities[0].clone();
        base.def_id = "town_center".into();
        base.x = 4000;
        base.y = 6000;
        base.id = 60001;
        base.footprint_tiles_x = None;
        base.footprint_tiles_y = None;
        base.is_complete = true;
        let mut man = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        man.x = 7500;
        man.y = 8500;
        view.own_entities = (1..=8)
            .map(|id| {
                let mut member = man.clone();
                member.id = id;
                member.y += 100 * id as i32;
                member
            })
            .collect();
        view.visible_enemies.clear();
        let goal = Vec2i { x: 21500, y: 18000 };
        let draft = |v: &PlayerView| waypoint(v, &[1, 2, 3, 4], &point(&man), &goal, None);
        view.own_entities.push(base);
        assert!(draft(&view).is_some());
        assert!(!crowded_column(&view, &point(&man)));
        let mut packed = view.clone();
        packed.own_entities.extend((9..=16).map(|id| {
            let mut member = man.clone();
            member.id = id;
            member
        }));
        assert!(crowded_column(&packed, &point(&man)));
        packed.visible_enemies.push(man.clone());
        assert!(!crowded_column(&packed, &point(&man)));
        view.own_entities.last_mut().unwrap().town_bell_active = true;
        assert!(draft(&view).is_none());
        view.own_entities.last_mut().unwrap().town_bell_active = false;
        view.fog = vec![1; view.fog.len()].into();
        assert!(draft(&view).is_none());
    }
}
