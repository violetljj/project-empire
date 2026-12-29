use super::*;

fn bow_hand(tip: Vec3) -> Mouth {
    Mouth::Hand(Nock {
        tip,
        shaft: Vec3::new(-0.009, -0.017, 0.391),
        mounted: false,
        delay: 0.015,
        kind: Kind::Arrow,
    })
}

fn fixture(mouth: Mouth) -> Socket {
    Socket {
        launch: Launch {
            shot: 4,
            source: 7,
            tick: 30,
            origin: [6000, 8000, 1900],
        },
        pose: Transform::from_xyz(6., 1., 8.)
            .with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2)),
        mouth,
        grip: Grip::default(),
        first: None,
        nozzle: None,
        seen: 31,
    }
}

#[test]
fn bow_hands_over_on_last_visible_key_and_tracks_the_cast_not_the_capsule() {
    let tip = Vec3::new(-0.079, 0.694, 0.646);
    let bow = fixture(Mouth::Tip(tip, 0.015));
    let point = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0.40, 0.2, 0.);
    let tick = 0.015 * SIM_TPS as f32;
    let sample = |t: f32| bow.place(Kind::Arrow, point + v * t, v, 0.66, t);
    assert!(sample(tick - 0.01).is_none());
    let arrow = sample(tick + 0.0001).expect("visible handoff");
    assert!(arrow.head.distance(bow.pose.transform_point(tip)) < 0.0001);
    assert!(arrow.direction.dot(Vec3::X) > 0.999);
    assert!(arrow.length < 0.45);
}

#[test]
fn the_first_millimetres_follow_the_drawn_shaft_not_the_high_arc() {
    let mut bow = fixture(bow_hand(Vec3::new(-0.079, 0.694, 0.646)));
    let point = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0.35, 0.135, -0.018);
    bow.first = Some(v);
    let at = |t: f32| {
        bow.place(Kind::Arrow, point + v * t, v, 0.403, t)
            .expect("release")
    };
    let a = at(0.301);
    let b = at(0.308);
    let movement = (b.head - a.head).normalize();
    assert!(movement.dot(a.direction) > 0.999);
    assert!(movement.y < 0.0);
}

#[test]
fn changing_elevation_does_not_move_the_latched_socket_or_replay_the_draw() {
    let mut bow = fixture(bow_hand(Vec3::new(-0.08, 0.71, 0.625)));
    let point = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0.35, 0.20, 0.);
    bow.first = Some(v);
    let at = |b: &Socket, speed, alpha| {
        b.place(Kind::Arrow, point + v, speed, 0.4, alpha)
            .expect("loose")
    };
    let prior = at(&bow, v, 1.);
    bow.seen += 1;
    let next = at(&bow, v - Vec3::Y * 0.082, 0.);
    assert!(prior.head.distance(next.head) < 0.00001);
}

#[test]
fn parabolic_descent_preserves_the_tick_and_meets_the_following_tangent() {
    let mut bow = fixture(bow_hand(Vec3::new(-0.08, 0.71, 0.625)));
    bow.first = Some(Vec3::new(0.35, 0.18, 0.));
    // Out of the offset runway. Secants lose 0.03 height per tick.
    let point = Vec3::new(10.2, 1.9, 8.);
    let v = Vec3::new(0.35, -0.15, 0.);
    bow.seen = 42;
    let mid = bow
        .place(Kind::Arrow, point - v * 0.5, v, 0.4, 0.5)
        .expect("descending");
    assert!((mid.head.y - (point.y - 0.5 * v.y + 0.00375)).abs() < 1e-5);
    let a = bow.place(Kind::Arrow, point, v, 0.4, 1.).expect("left");
    bow.seen += 1;
    let b = bow
        .place(Kind::Arrow, point, v - Vec3::Y * 0.03, 0.4, 0.)
        .expect("right");
    assert_eq!(a.head, point);
    assert_eq!(b.head, point);
    assert!(a.direction.distance(b.direction) < 1e-5);
}

#[test]
fn arrow_does_not_pivot_steeply_over_the_first_tile() {
    let mut bow = fixture(bow_hand(Vec3::new(-0.079, 0.694, 0.646)));
    let point = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0.35, 0.127, 0.);
    let mut last = point;
    for i in 0..=108 {
        let t = 0.301 + i as f32 * 0.10;
        bow.seen = 31 + t.floor() as u32;
        let arrow = bow
            .place(Kind::Arrow, point + v * t, v, 0.403, t.fract())
            .expect("flight");
        assert!(arrow.head.x > last.x);
        assert!(arrow.direction.y < 0.58);
        if t > 9. {
            assert_eq!(arrow.head, point + v * t);
        }
        last = arrow.head;
    }
}

#[test]
fn the_ship_socket_rides_the_swell_and_never_grows_a_jet_through_the_deck() {
    let tube = Vec3::new(0., 0.742, 1.069);
    let mut ship = fixture(Mouth::Deck(Battery::Bow(tube), 0));
    ship.pose = ship.pose.mul_transform(
        Transform::from_xyz(0., 0.032, 0.).with_rotation(Quat::from_rotation_x(0.064)),
    );
    let outlet = ship.pose.transform_point(tube);
    let origin = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0.44, 0.052, 0.);
    for i in 0..=50 {
        let t = i as f32 * 0.1;
        ship.seen = 31 + t.floor() as u32;
        let jet = ship
            .place(Kind::FireStream, origin + v * t, v, 1.12, t.fract())
            .unwrap();
        if i == 0 {
            assert!(jet.head.distance(outlet) < 1e-5);
        }
        assert!(jet.length <= jet.head.distance(outlet) + 0.04);
        if i == 25 {
            let moving = outlet + Vec3::new(0.15, 0.04, 0.08);
            ship.nozzle = Some(moving);
            let fed = ship
                .place(Kind::FireStream, origin + v * t, v, 1.12, t.fract())
                .unwrap();
            assert!(jet.head.distance(fed.head) < 1e-5);
            assert!((fed.head - fed.direction * fed.length).distance(moving) < 1e-5);
            ship.nozzle = None;
        }
    }
}

#[test]
fn first_tower_arrow_starts_at_the_slit_and_never_reverses_or_keeps_its_offset() {
    let mut wall = fixture(Mouth::Wall(Vec2::splat(2.25), 2.8, 0., None));
    let point = Vec3::new(6., 1.9, 8.);
    let v = Vec3::new(0., 0.05, -0.5);
    let mut last = point;
    for step in 0..=120 {
        let t = step as f32 * 0.1;
        wall.seen = 31 + t.floor() as u32;
        let arrow = wall
            .place(Kind::Arrow, point + v * t, v, 0.66, t.fract())
            .expect("opening");
        if step == 0 {
            assert!((arrow.head.y - 3.8).abs() < 0.001);
            assert!((arrow.head.z - 6.02).abs() < 0.001);
        }
        assert!(arrow.head.z < last.z && arrow.direction.z < 0.);
        last = arrow.head;
    }
    assert_eq!(last, point + v * 12.);
}

#[test]
fn a_witnessed_throw_preserves_both_ends_of_the_weapon_on_release() {
    let dart = Nock {
        tip: Vec3::new(-0.228, 1.203, 0.809),
        shaft: Vec3::new(-0.036, 0.172, 0.742),
        mounted: true,
        delay: 0.,
        kind: Kind::Spear,
    };
    let rider = fixture(Mouth::Hand(dart));
    let origin = Vec3::new(6., 1.9, 8.);
    let step = Vec3::new(0.34, 0.22, 0.);
    let mut muzzles = Muzzles::default();
    assert!(muzzles.issued(4).is_none());
    let tip = rider.pose.transform_point(dart.tip);
    let butt = rider.pose.transform_point(dart.tip - dart.shaft);
    muzzles.shots.insert(4, rider);
    let (nock, at) = muzzles.issued(4).expect("issued weapon");
    assert_eq!(at, 30);
    let segment = muzzles
        .place(4, nock.appearance(Kind::Arrow), origin, step, 1.1, 0.)
        .unwrap();
    assert!(segment.head.distance(tip) < 1e-5);
    assert!((segment.head - segment.direction * segment.length).distance(butt) < 1e-5);
}

#[test]
fn a_camera_cut_cannot_relight_the_gun_or_rewind_to_the_shooter() {
    let mouth = Mouth::Hand(Nock {
        tip: Vec3::new(-0.086, 0.707, 0.659),
        shaft: Vec3::ZERO,
        mounted: false,
        delay: 0.,
        kind: Kind::Cannonball,
    });
    let mut gun = fixture(mouth);
    gun.seen = 34;
    let mut marks = Muzzles::default();
    marks.shots.insert(gun.launch.shot, gun);
    let at = Vec3::new(7.7, 2.1, 8.);
    let ball = marks
        .place(4, Kind::Cannonball, at, Vec3::X * 0.6, 0.37, 0.5)
        .unwrap();
    assert!(ball.powder.is_none());
    assert_eq!(ball.head, at);
}
