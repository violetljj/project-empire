//! Actual contact, shared by the worker, the crop and the camp tools.
//! A resident keeps the same reservation on the road and while drafted.
use bevy::prelude::*;
use empire_contracts::generated::{
    DesktopEntityActivity as Activity, EntityDef, ResidentState, ResourceType, WorkplaceOutput,
};
use empire_host::runner::{EntityView, WorldView};

pub(crate) struct Station {
    pub(crate) clip: &'static str,
    pub(crate) facing: Quat,
    pub(super) field: Option<Vec2>,
}

pub(super) fn visible(view: &WorldView, id: u32) -> Option<&EntityView> {
    let player = view.player_view.as_ref()?;
    let e = &view.entities[view.entities.binary_search_by_key(&id, |e| e.id).ok()?];
    (e.death_tick.is_none()
        && e.hp_permille > 0
        && e.activity != Activity::Death
        && e.build_permille.is_none_or(|b| b >= 1000)
        && player.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000)))
    .then_some(e)
}

pub(super) fn running(view: &WorldView, id: u32) -> bool {
    view.city_entities.get(&id).is_some_and(|p| {
        p.stop_reason.is_none()
            && p.output != Some(WorkplaceOutput::Stopped)
            && p.workers.as_ref().is_some_and(|w| w.assigned > 0)
    })
}

pub(crate) fn extent(def: &EntityDef, x: Option<i32>, y: Option<i32>) -> Vec2 {
    let footprint = &def.footprint;
    Vec2::new(
        x.or(footprint.tiles_x).unwrap_or(1) as f32,
        y.or(footprint.tiles_y).unwrap_or(1) as f32,
    ) * 500.
}

// The nearest point of a rectangular wall, not an imaginary line towards
// its roof. An off-centre hand should still reach the face squarely.
pub(crate) fn face(to_center: Vec2, half: Vec2) -> Vec2 {
    to_center - to_center.clamp(-half, half)
}

fn contact(
    worker: &EntityView,
    site: &EntityView,
    half: Vec2,
    plot: bool,
) -> Option<(Quat, Option<Vec2>)> {
    if worker.owner_id != site.owner_id
        || worker.activity != Activity::Idle
        || worker.carrying.is_some()
    {
        return None;
    }
    let center = Vec2::new((site.x - worker.x) as f32, (site.y - worker.y) as f32);
    let radius = worker.radius_milli as f32;
    let (toward, field) = if plot {
        // See residents/logistics/docks::arrived: the whole hull is in
        // the plot. The innermost furrow is valid too; keep the approach
        // heading there rather than reversing on a millitile of jitter.
        if (center.abs() + Vec2::splat(radius)).cmpgt(half).any() {
            return None;
        }
        (center, Some(-center * 0.001))
    } else {
        let wall = face(center, half);
        if wall.length_squared() > (radius + 500.).powi(2) {
            return None;
        }
        (wall, None)
    };
    let yaw = if toward.length_squared() < 1. || (plot && toward.length_squared() < radius.powi(2))
    {
        std::f32::consts::FRAC_PI_2 - (worker.facing_milli_deg as f32 * 0.001).to_radians()
    } else {
        toward.x.atan2(toward.y)
    };
    Some((Quat::from_rotation_y(yaw), field))
}

pub(crate) fn at(view: &WorldView, worker: &EntityView) -> Option<Station> {
    if worker.activity != Activity::Idle
        || worker.carrying.is_some()
        || worker.hp_permille <= 0
        || worker.death_tick.is_some()
    {
        return None;
    }
    let person = view.city_entities.get(&worker.id)?;
    let id = person.job?;
    let player = view.player_view.as_ref()?;
    if person.resident_state != Some(ResidentState::Working)
        || person.blocked
        || person.away
        || worker.owner_id != player.player_id
        || !running(view, id)
        || !player.is_visible(worker.x.div_euclid(1000), worker.y.div_euclid(1000))
    {
        return None;
    }
    let site = visible(view, id)?;
    let own = &player.own_entities;
    let building = &own[own.binary_search_by_key(&id, |e| e.id).ok()?];
    let def = player.resolved_defs.get(&building.def_id)?;
    let plot =
        !def.footprint.blocks_movement && def.resource_node.as_ref().is_some_and(|r| r.is_farm);
    let half = extent(def, building.footprint_tiles_x, building.footprint_tiles_y);
    let (facing, field) = contact(worker, site, half, plot)?;
    let clip = match view.city_entities.get(&id)?.defaults?.resource {
        ResourceType::Wood => "gather",
        ResourceType::Gold | ResourceType::Stone => "mine",
        ResourceType::Food => "forage",
    };
    Some(Station {
        clip,
        facing,
        field,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn work_inside_the_plot_not_in_the_lane_or_on_a_forced_rim() {
        let plot = EntityView {
            owner_id: 3,
            ..default()
        };
        let worker = EntityView {
            owner_id: 3,
            x: -640,
            y: 315,
            radius_milli: 300,
            ..default()
        };
        let at = |w| contact(&w, &plot, Vec2::splat(1500.), true);
        let (rot, p) = at(worker).expect("inside");
        assert!(p.unwrap().distance(Vec2::new(-0.64, 0.315)) < 0.0001);
        assert!((rot * Vec3::Z).xz().dot(p.unwrap().normalize()) < -0.99);
        let (same, p) = at(EntityView {
            x: 0,
            y: 0,
            ..worker
        })
        .expect("middle furrow");
        assert_eq!(p, Some(Vec2::ZERO));
        assert!((same * Vec3::Z).dot(Vec3::X) > 0.99);
        assert!(at(EntityView { x: -1200, ..worker }).is_some());
        for other in [
            EntityView {
                owner_id: 4,
                ..worker
            },
            EntityView {
                activity: Activity::Move,
                ..worker
            },
            EntityView {
                carrying: Some(ResourceType::Food),
                ..worker
            },
            EntityView { x: -1201, ..worker },
            EntityView { x: -1800, ..worker },
        ] {
            assert!(at(other).is_none());
        }
    }

    #[test]
    fn the_hammer_points_at_the_near_face_and_cannot_reach_over_a_corner() {
        let site = EntityView::default();
        let worker = EntityView {
            x: 1190,
            y: -1290,
            radius_milli: 300,
            ..default()
        };
        let at = |w| contact(&w, &site, Vec2::new(1500., 500.), false);
        let (rot, field) = at(worker).expect("10 millitiles inside the dock");
        assert!(field.is_none() && (rot * Vec3::Z).dot(Vec3::Z) > 0.999);
        assert!(at(EntityView { x: 1850, ..worker }).is_none());
        assert!(at(EntityView { y: -1301, ..worker }).is_none());
    }
}
