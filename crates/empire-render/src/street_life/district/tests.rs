use super::*;

#[test]
fn an_observed_alarm_closes_only_the_nearby_stall_and_waits_for_calm() {
    let view = WorldView::default();
    let mut street = StreetView::gather(&view, &view, 10., 0.);
    street.owner = Some(0);
    let own = EntityView {
        owner_id: 0,
        ..default()
    };
    let rival = EntityView { owner_id: 1, ..own };
    let mut watch = Watch::default();
    watch.update(&street, &own, Vec2::ZERO, false);
    assert_eq!(watch.shut, 0.);
    street.bells.push(Vec2::X * 10.);
    assert!(!street.alarm(&rival, Vec2::ZERO));
    let far = EntityView { x: -5000, ..own };
    assert!(!street.alarm(&far, -Vec2::X * 5.));
    for _ in 0..10 {
        street.dt = 0.1;
        street.now += street.dt;
        watch.update(&street, &own, Vec2::ZERO, false);
    }
    assert_eq!(watch.shut, 1.);
    let paused = watch.clock;
    street.bells.clear();
    street.dt = 0.;
    watch.update(&street, &own, Vec2::ZERO, false);
    assert_eq!(watch.clock, paused);
    street.dt = 0.1;
    for _ in 0..20 {
        street.now += street.dt;
        watch.update(&street, &own, Vec2::ZERO, false);
    }
    assert_eq!(watch.clock, paused);
    assert_eq!(watch.shut, 1.);
    for _ in 0..50 {
        street.now += street.dt;
        watch.update(&street, &own, Vec2::ZERO, false);
    }
    assert_eq!(watch.shut, 0.);
    street.threats.push(Vec2::Y * 2.);
    assert!(street.alarm(&rival, Vec2::ZERO));
    assert!(!street.alarm(&far, -Vec2::X * 5.));
    street.threats.clear();
    street.evacuated.push(Vec2::X * 6.);
    assert!(street.alarm(&own, Vec2::ZERO));
    assert!(!street.alarm(&far, -Vec2::X * 5.));
    assert!(!street.alarm(&rival, Vec2::ZERO));
}

#[test]
fn a_cart_can_block_a_foreign_door_without_paying_its_market() {
    let v = WorldView::default();
    let mut street = StreetView::gather(&v, &v, 10., 0.);
    street.owner = Some(0);
    let home = EntityView {
        id: 12,
        owner_id: 0,
        ..default()
    };
    let neighbour = EntityView {
        id: 13,
        owner_id: 1,
        ..home
    };
    street.traffic.push(Passer {
        at: Vec2::X,
        owner: 1,
        cart: true,
        moving: true,
        space: Space::disc(Vec2::X, 0.8),
    });
    assert!(street.passing(Vec2::ZERO));
    assert!(!street.busy(&home, Vec2::ZERO));
    assert!(street.busy(&neighbour, Vec2::ZERO));
    street.traffic[0].moving = false;
    street.paid.push(home.id);
    assert!(!street.passing(Vec2::ZERO));
    assert!(street.busy(&home, Vec2::ZERO));
    assert!(!street.busy(&neighbour, Vec2::ZERO));
}
