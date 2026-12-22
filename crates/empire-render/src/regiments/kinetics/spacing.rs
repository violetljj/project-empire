//! The actor keeps both feet planted. Adjust the forward transfer only for a
//! live, frontal infantry duel; neither targeting nor damage uses this value.
use bevy::math::Vec2;
use empire_host::runner::{EntityView, WorldView};

const DRAW_BACK: f32 = 1.9;

fn correction(forward: Vec2, offset: Vec2, limit: f32, blade: bool) -> Option<f32> {
    let distance = offset.length();
    if !(0.54..=0.90).contains(&distance)
        || distance > limit
        || offset.dot(forward) < distance * 0.965
    {
        return None;
    }
    // Keep the authored key at the nominal .70 tile stance. In tight
    // quarters only the long point needs to be drawn back. Limit the extra
    // upper-body lean even at the end of an upgraded weapon's reach.
    let error = distance - 0.70;
    Some(if error.abs() < 0.005 {
        0.
    } else if blade {
        (1.6 * error).clamp(0., 0.16)
    } else if error < 0. {
        (DRAW_BACK * error).max(-0.19)
    } else {
        (1.3 * error).min(0.16)
    })
}

/// A forward-set point starts closer to the opponent's midline. In tight
/// quarters, take it toward the outside shoulder instead of drawing the
/// trunk directly backward. No reach change at nominal range or on blades.
pub(super) fn shoulder(lean: f32, tip_set: f32) -> Vec2 {
    let side = tip_set * ((-lean / DRAW_BACK - 0.005) / 0.09).clamp(0., 1.);
    Vec2::new(-side, lean - 0.8 * side)
}

pub(super) fn drive(view: &WorldView, actor: &EntityView, blade: bool) -> Option<(f32, u32)> {
    let seat = view.player_view.as_deref()?;
    if view.observing || actor.owner_id != seat.player_id {
        return None;
    }
    let i = seat
        .own_entities
        .binary_search_by_key(&actor.id, |e| e.id)
        .ok()?;
    let attacker = &seat.own_entities[i];
    let target = attacker.target_entity_id?;
    // No global entity lookup or remembered positions. Only the active
    // enemy list is a valid source, and both current cells must be lit.
    let i = seat
        .visible_enemies
        .binary_search_by_key(&target, |e| e.id)
        .ok()?;
    let enemy = &seat.visible_enemies[i];
    for unit in [attacker, enemy] {
        if unit.hp <= 0
            || unit.garrisoned_in_id.is_some()
            || unit.mounted_on_wall_id.is_some()
            || !seat.is_visible(unit.x.div_euclid(1000), unit.y.div_euclid(1000))
        {
            return None;
        }
    }
    let defender = seat.resolved_defs.get(&enemy.def_id)?;
    let source = seat.resolved_defs.get(&attacker.def_id)?;
    if ![source, defender]
        .into_iter()
        .all(|d| d.tags.iter().any(|tag| tag == "infantry"))
    {
        return None;
    }
    let [weapon] = source.combat.as_ref()?.weapons.as_slice() else {
        return None;
    };
    if weapon.projectile_speed_milli_per_tick != 0 || weapon.splash_radius_milli != 0 {
        return None;
    }
    let offset = Vec2::new(
        enemy.x as f32 - attacker.x as f32,
        enemy.y as f32 - attacker.y as f32,
    );
    let limit = weapon.max_range_milli as f32 + defender.footprint.radius_milli? as f32;
    let lean = correction(
        super::super::facing_dir(actor.facing_milli_deg),
        offset * 0.001,
        limit * 0.001,
        blade,
    )?;
    Some((lean, target))
}

#[test]
fn an_already_aligned_reach_or_a_side_target_adds_no_lean() {
    for blade in [true, false] {
        let push = |x| correction(Vec2::X, Vec2::X * x, 0.83, blade);
        assert_eq!(push(0.6987), Some(0.));
        assert_eq!(push(0.92), None);
        assert_eq!(push(0.84), None);
        assert_eq!(push(-0.60), None);
        assert_eq!(push(0.41), None);
        assert_eq!(correction(Vec2::Y, Vec2::X * 0.61, 0.8, blade), None);
        assert!(push(0.80).is_some_and(|v| v > 0.12 && v <= 0.16));
        assert_eq!(push(0.58), Some(if blade { 0. } else { -0.19 }));
    }
}

#[test]
fn only_a_forward_set_pike_needs_to_clear_the_near_shoulder() {
    let transfer = |distance: f32, tip: f32| {
        shoulder(
            correction(Vec2::X, Vec2::X * distance, 0.83, false).unwrap(),
            tip,
        )
    };
    let near = transfer(0.60, 0.07076);
    assert!((near.x + 0.07076).abs() < 1e-5);
    assert!((near.y + 0.246608).abs() < 1e-5);
    assert!(near.distance(transfer(0.56, 0.07076)) < 1e-5);
    let standard = transfer(0.60, 0.);
    assert_eq!(standard.x, 0.);
    assert!((standard.y + 0.19).abs() < 1e-5);
    let mid = transfer(0.65, 0.07076);
    assert!((near.x..0.).contains(&mid.x));
    assert!((near.y..0.).contains(&mid.y));
    for d in [0.6987, 0.70, 0.80, 0.83] {
        assert_eq!(transfer(d, 0.07076), transfer(d, 0.));
    }
}

#[test]
fn an_order_id_cannot_reach_out_of_the_current_enemy_list() {
    use std::sync::Arc;
    let (host, _) = empire_host::scenarios::spawn(
        "regiment_clash",
        include_bytes!("../../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut view = host.sample_view().current.as_ref().clone();
    let seat = Arc::make_mut(view.player_view.as_mut().unwrap());
    let unit = seat
        .own_entities
        .iter_mut()
        .find(|e| e.def_id == "spearman")
        .unwrap();
    let actor = EntityView {
        id: unit.id,
        owner_id: unit.owner_id,
        ..Default::default()
    };
    unit.target_entity_id = Some(u32::MAX);
    let mut enemy = unit.clone();
    enemy.id = u32::MAX;
    enemy.owner_id = 1;
    enemy.x += 600;
    seat.visible_enemies = vec![enemy];
    assert!(drive(&view, &actor, false).is_some_and(|(v, target)| v < 0. && target == u32::MAX));
    view.observing = true;
    assert_eq!(drive(&view, &actor, false), None);
    view.observing = false;
    Arc::make_mut(view.player_view.as_mut().unwrap())
        .visible_enemies
        .clear();
    assert_eq!(drive(&view, &actor, false), None);
}
