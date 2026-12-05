use super::*;

#[test]
fn a_paused_box_selection_uses_the_majority_and_does_not_repeat_after_cooldown() {
    let (host, _) = empire_host::scenarios::spawn(
        "naval_review",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let view = host.sample_view().current;
    let seat = view.player_view.as_ref().unwrap();
    for (id, expected) in [
        ("villager", "select.villager"),
        ("spearman", "select.foot"),
        ("scout_cavalry", "select.mounted"),
        ("camel_rider", "select.mounted"),
        ("battering_ram", "select.siege"),
        ("fishing_boat", "select.ship"),
        ("dock", "select.building"),
    ] {
        assert_eq!(family(&seat.resolved_defs[id]), Some(expected), "{id}");
    }
    assert_eq!(family(&seat.resolved_defs["oak_tree"]), None);
    let mut group: Vec<_> = seat
        .own_entities
        .iter()
        .filter(|entity| matches!(entity.def_id.as_str(), "villager" | "scout_cavalry"))
        .map(|entity| entity.id)
        .collect();
    let scout = seat
        .own_entities
        .iter()
        .find(|e| e.def_id == "scout_cavalry")
        .unwrap()
        .id;
    let mut feedback = Feedback::default();
    let start = Instant::now();
    let at = |ms| start + Duration::from_millis(ms);
    assert_eq!(
        feedback.selection(&group, &view, at(0)),
        Some("select.villager")
    );
    assert_eq!(feedback.selection(&[scout], &view, at(249)), None);
    assert_eq!(feedback.selection(&[scout], &view, at(250)), None);
    assert_eq!(feedback.selection(&[], &view, at(250)), None);
    assert_eq!(
        feedback.selection(&[scout], &view, at(250)),
        Some("select.mounted")
    );
    // Changing the selection later without changing the dominant family is still an input edge.
    group.retain(|&id| id != scout);
    assert_eq!(
        feedback.selection(&group, &view, at(500)),
        Some("select.villager")
    );
    assert_eq!(
        feedback.selection(&group[1..], &view, at(750)),
        Some("select.villager")
    );
}

#[test]
fn a_throttled_order_is_consumed_even_if_the_echo_stays_in_the_ring() {
    let mut feedback = Feedback::default();
    let start = Instant::now();
    let mut echo = OrderEcho {
        seq: 1,
        kind: OrderEchoKind::Move,
        point: bevy::math::Vec2::ZERO,
        target: None,
    };
    assert_eq!(feedback.order(Some(&echo), start), Some("order.move"));
    echo.seq += 1;
    echo.kind = OrderEchoKind::Attack;
    assert_eq!(
        feedback.order(Some(&echo), start + Duration::from_millis(149)),
        None
    );
    assert_eq!(
        feedback.order(Some(&echo), start + Duration::from_millis(150)),
        None
    );
    echo.seq += 1;
    assert_eq!(
        feedback.order(Some(&echo), start + Duration::from_millis(150)),
        Some("order.attack")
    );
}
