use super::*;

#[test]
fn only_a_short_cut_and_pike_need_transfer_and_neither_rebounds() {
    let foot = Vec3::new(0.14, 0., -0.22);
    for cut in [true, false] {
        let at = |t| reach(t, cut, !cut);
        assert_eq!(at(0.56), at(0.64));
        let mut prior = at(0.56);
        for i in 57..=100 {
            let t = i as f32 / 100.;
            let pose = at(t);
            assert_eq!(reach(t, false, false), Vec3::ZERO);
            assert!(pose.z >= 0. && pose.z <= prior.z);
            assert_eq!(pose.y, 0.);
            assert_eq!(planted(pose).transform_point(foot), foot);
            prior = pose;
        }
        assert_eq!(prior, Vec3::ZERO);
    }
}

#[test]
fn the_written_contact_holds_for_two_frames_across_the_clock_wrap() {
    let tag = crate::vat::vat_tag(3, 0, 3599.5).value;
    let clip = Vec4::new(117., 34., 1.1, 0.);
    let at = |time| reach(progress(tag, clip, time, 3600.), true, false);
    assert!(at(3599.92).z < 0.03);
    assert!(at(0.13).z > 0.12);
    assert!((at(0.13) - at(0.20)).length() < 0.001);
    assert_eq!(at(0.63), Vec3::ZERO);
    assert_eq!(progress(tag, clip.with_w(1.), 0.13, 3600.), 1.);
}

#[test]
fn a_short_cut_steps_in_while_a_pike_does_not_pass_through_the_rank() {
    // Raw attack key 0.56 on the Western blade and northern pike in
    // their actual authoring frames (+Y up, +Z forward).
    let point = |cut: bool, tip: Vec3| {
        let t = 0.56;
        let lean = reach(t, cut, !cut);
        let step = if cut { Vec3::Z * 0.079 } else { Vec3::ZERO };
        planted(lean).transform_point(tip + step) * 1.22
    };
    let edge = point(true, Vec3::new(-0.02, 0.483, 0.287));
    let spear = point(false, Vec3::new(-0.13, 0.44, 0.553));
    assert!((0.60..0.66).contains(&edge.z));
    assert!((0.67..0.71).contains(&spear.z));
    assert!(edge.x.abs() < 0.04 && spear.x.abs() < 0.13);
    for t in [0., 0.3, 0.95, 1.] {
        assert_eq!(reach(t, true, false), Vec3::ZERO);
        assert_eq!(reach(t, false, true), Vec3::ZERO);
    }
}

#[test]
fn opposing_hooves_do_not_slide_even_at_full_extension() {
    let root = Transform::from_xyz(1.3, 0.5, -2.7)
        .with_rotation(Quat::from_rotation_y(0.92))
        .with_scale(Vec3::splat(1.12));
    let rest = GlobalTransform::from(root);
    let driven = rest * planted(Vec3::new(0.07, 0., 0.125));
    for x in [-0.15, 0.15] {
        for z in [-0.55, 0.55] {
            let foot = Vec3::new(x, 0., z);
            assert!((rest.transform_point(foot) - driven.transform_point(foot)).length() < 1e-5);
        }
    }
    let chest = Vec3::Y * 1.05;
    let delta = driven.transform_point(chest) - rest.transform_point(chest);
    assert!(delta.dot(root.rotation * Vec3::Z) > 0.12 && delta.y < 0.);
}

#[test]
fn first_sighting_is_not_a_hit_and_paused_volleys_do_not_retrigger() {
    let mut b = Balance::standing(680);
    assert_eq!(b.wound.sample(1.), Vec3::ZERO);
    b.observe(27, 450, 1., false, || Some(Vec2::NEG_Y));
    let stagger = b.wound.sample(1.08);
    assert!(stagger.z < -0.12);
    b.observe(27, 422, 1.08, false, || None);
    assert_eq!(stagger, b.wound.sample(1.08));
    assert!(b.wound.sample(1.26).z < 0.);
    assert_eq!(b.wound.sample(1.67), Vec3::ZERO);
    b.observe(27, 600, 1.7, false, || panic!("healing is not a hit"));
    assert_eq!(b.wound.sample(1.8), Vec3::ZERO);
}

#[test]
fn a_counter_does_not_erase_the_cut() {
    let mut attacker = Balance::standing(1000);
    let mut counter = Balance::standing(1000);
    counter.observe(27, 600, 1., false, || Some(Vec2::NEG_Y));
    let key = 0.57;
    let drive = reach(key, true, false);
    assert_eq!(counter.pose(0.18, drive), attacker.pose(0.18, drive));
    let held = counter
        .wound
        .receive(counter.wound.sample(1.18), false, commitment(key), false);
    assert!((-0.025..0.).contains(&held.z) && held.y < 0.015);
}

#[test]
fn switching_player_or_seeking_forgets_the_previous_front() {
    let mut c = Company::default();
    c.begin(0, false, 45, 0., true);
    c.units.insert(Entity::PLACEHOLDER, Balance::standing(1000));
    c.begin(0, false, 46, 0.05, false);
    assert_eq!(c.units.len(), 1);
    c.begin(1, false, 46, 0.06, false);
    assert!(c.units.is_empty());
    c.units.insert(Entity::PLACEHOLDER, Balance::standing(350));
    c.begin(1, false, 40, 0.07, false);
    assert!(c.units.is_empty());
}
