//! Street markets share their plot size with ordinary closed courts. Only
//! the recorded street plan gets an aperture in the pointer hit volume.
use super::{Bounds, PickShape, Vec3, ViewRay, plane_hit};

// Measured in logical tiles, in the same frame as the high-street meshes.
// Avoid the generic radius here: it inflates the short side to a square.
const HEADROOM: f32 = 2.2;
const COUNTER_ROOF: f32 = 2.6;
const GALLERY_ROOF: f32 = 3.75;

pub(super) fn bounds(root: Vec3, shape: PickShape) -> Bounds {
    let half = Vec3::new(shape.width_tiles as f32, 0., shape.height_tiles as f32) * 0.5;
    Bounds {
        min: root - half,
        max: root + half + Vec3::Y * GALLERY_ROOF,
    }
}

fn axes(lot: Bounds) -> (usize, usize) {
    let span = lot.max - lot.min;
    if span.x > span.z { (0, 2) } else { (2, 0) }
}

pub(super) fn passage(lot: Bounds, at: Vec3) -> bool {
    let (across, along) = axes(lot);
    // Half-open tile boundaries agree with floor() at both shop fronts.
    at[across] >= lot.min[across] + 1.
        && at[across] < lot.max[across] - 1.
        && at[along] >= lot.min[along]
        && at[along] < lot.max[along]
}

pub(super) fn contact(lot: Bounds, ray: ViewRay, ground: Option<Vec3>) -> Option<f32> {
    // A ground order into the lane must survive even when the oblique ray
    // first crosses an eave. A ray through the open arch can also continue
    // out the other mouth without ever touching a solid part of the market.
    if ground
        .or_else(|| plane_hit(ray, lot.min.y))
        .is_some_and(|p| passage(lot, p))
    {
        return None;
    }
    let (across, along) = axes(lot);
    let mut first = lot;
    first.max[across] = lot.min[across] + 1.;
    first.max.y = lot.max.y.min(lot.min.y + COUNTER_ROOF);
    let mut second = lot;
    second.min[across] = lot.max[across] - 1.;
    second.max.y = first.max.y;
    let mut gallery = lot;
    gallery.min.y = lot.min.y + HEADROOM;
    gallery.min[along] += 0.45;
    gallery.max[along] -= 0.45;
    [first, second, gallery]
        .into_iter()
        // A half-built gallery has no upper floor to intercept the ray.
        .filter(|part| part.min.y < part.max.y)
        .filter_map(|part| part.hit(ray).map(|(near, _)| near))
        .min_by(f32::total_cmp)
}

#[cfg(test)]
mod tests {
    use super::super::{EntityView, Frame, PickGrid};
    use super::*;
    use crate::runner::ActorLook;
    use crate::{
        blackwood,
        input::BattlefieldContext,
        runner::WorldView,
        skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset},
        view::ViewSample,
    };
    use empire_contracts::generated::RulesetId;
    use empire_sim::engine::Engine;
    use std::sync::Arc;

    #[test]
    fn streets_pass_ground_and_cart_hits_but_keep_shops_gallery_and_closed_courts_selectable() {
        let (registry, mut config) = opening_with_ruleset(
            blackwood::TEST_REGISTRY,
            PACKAGED_CATALOG,
            &SkeletonMatch::default(),
            Some(RulesetId::DesktopV1),
        )
        .unwrap();
        config.players[0].civ_id = "aegis_kingdom".into();
        let engine = Engine::new(Arc::new(registry), config).unwrap();
        let player = engine.world().player_view(0).unwrap();
        let root = Vec3::new(8., 1.5, 7.5);
        let context = BattlefieldContext::default();
        let scene_at = |def: &str, look, cart: Option<Vec3>, build_permille| {
            let mut player = player.clone();
            let mut lot = player.own_entities[0].clone();
            lot.id = 1;
            lot.def_id = def.to_owned();
            player.own_entities = vec![lot.clone()];
            let at = |id, p: Vec3, look, radius_milli| EntityView {
                id,
                owner_id: 0,
                x: (p.x * 1000.) as i32,
                y: (p.z * 1000.) as i32,
                z: (p.y * 1000.) as i32,
                radius_milli,
                look,
                ..Default::default()
            };
            let mut entities = vec![at(1, root, look, 2000)];
            entities[0].build_permille = build_permille;
            if let Some(p) = cart {
                lot.id = 2;
                lot.def_id = "trade_cart".to_owned();
                player.own_entities.push(lot);
                entities.push(at(2, p, ActorLook::Plain, 250));
            }
            let current = Arc::new(WorldView {
                entities,
                // Deliberately share a visual key. It is not the canonical ID.
                model_ids: vec!["market".into()].into(),
                tick: player.tick,
                player_view: Some(Arc::new(player)),
                ..Default::default()
            });
            let sample = ViewSample {
                previous: current.clone(),
                current,
                alpha: 1.,
            };
            let frame = Frame::new(&sample.current, &context);
            let mut grid = PickGrid::default();
            grid.rebuild(&sample, |e| Some(frame.entity(e).shape()));
            (sample, grid)
        };
        let scene = |def: &str, look, cart| scene_at(def, look, cart, None);
        let through = |p, dir: Vec3| ViewRay::new(p + dir * 10., -dir.normalize());
        for (site, along, across) in [([4, 3], Vec3::Z, Vec3::X), ([3, 4], Vec3::X, Vec3::Z)] {
            let court = |passage| ActorLook::Court {
                passage,
                site,
                model: [4, 3],
            };
            let look = court(true);
            let (sample, grid) = scene("market", look, None);
            let frame = Frame::new(&sample.current, &context);
            let floor = through(root, along + across + Vec3::Y);
            assert!(grid.pick(floor, 1., &frame).is_none());
            assert_eq!(grid.cast(through(root, Vec3::Y), 1.), None);
            assert_eq!(grid.cast(through(root + along * 1.75, Vec3::Y), 1.), None);
            assert_eq!(grid.cast(through(root + Vec3::Y, along), 1.), None);
            for side in [-1.5, 1.5] {
                assert_eq!(
                    grid.cast(through(root + across * side, Vec3::Y), 1.),
                    Some(1)
                );
            }
            let high = through(root + Vec3::Y * 3., along + Vec3::Y);
            assert_eq!(grid.cast(high, 1.), Some(1));
            // At the game's oblique camera angle a ray to the ground
            // behind a new site used to hit a roof not yet built.
            let behind = through(root + Vec3::Y * 3., Vec3::ONE);
            for id in ["market", "barracks"] {
                let look = court(id == "market");
                let (_view, footing) = scene_at(id, look, None, Some(0));
                assert_eq!(footing.cast(behind, 1.), None);
                assert_eq!(
                    footing.cast(through(root + across * 1.5, Vec3::Y), 1.),
                    Some(1)
                );
                assert_eq!(scene(id, look, None).1.cast(behind, 1.), Some(1));
            }
            let (_view, low) = scene_at("market", look, None, Some(300));
            assert_eq!(low.cast(high, 1.), None);
            assert_eq!(low.cast(behind, 1.), None);
            let (_view, raised) = scene_at("market", look, None, Some(800));
            assert_eq!(raised.cast(high, 1.), Some(1));
            let cart = root - along * 1.25;
            let (sample, grid) = scene("market", look, Some(cart));
            let frame = Frame::new(&sample.current, &context);
            let torso = through(cart + Vec3::Y * 0.475, along + Vec3::Y);
            let pick = grid.pick(torso, 1., &frame).unwrap();
            assert_eq!((pick.selection, pick.target), (2, 2));
            assert_eq!(
                scene("barracks", court(false), None).1.cast(floor, 1.),
                Some(1)
            );
        }
        let compact = scene("market", ActorLook::Plain, None).1;
        assert_eq!(compact.cast(through(root, Vec3::Y), 1.), Some(1));
    }
}
