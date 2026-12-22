use super::*;

#[test]
fn the_follow_through_loads_the_knees_but_keeps_feet_and_release_fixed() {
    let hit = strike(0.57, false, false);
    assert_eq!(hit, strike(0.64, false, false));
    let brake = strike(0.727, false, false);
    assert!(brake.y > hit.y && brake.z < hit.z);
    let foot = Vec3::new(0.14, 0., -0.22);
    assert_eq!(planted(brake).transform_point(foot), foot);
    assert_eq!(strike(1., false, false), Vec3::ZERO);
}

#[test]
fn the_written_contact_holds_for_two_frames_across_the_clock_wrap() {
    let tag = crate::vat::vat_tag(3, 0, 3599.5).value;
    let clip = Vec4::new(117., 34., 1.1, 0.);
    let at = |time| strike(progress(tag, clip, time, 3600.), true, false);
    assert!(at(3599.92).z < -0.06);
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
        let lean = strike(t, false, false) + reach(t, cut, !cut);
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
    let driven = rest * planted(strike(0.6, true, false));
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
    let pose = |b: &mut Balance, t| b.pose(27, t, 0., Vec3::ZERO, 0.);
    assert_eq!(pose(&mut b, 1.), Vec3::ZERO);
    b.contact(450, 1., false);
    let stagger = pose(&mut b, 1.08);
    assert!(stagger.z < -0.19);
    b.contact(422, 1.08, false);
    assert_eq!(stagger, pose(&mut b, 1.08));
    assert!(pose(&mut b, 1.26).z > 0.03);
    assert_eq!(pose(&mut b, 1.37), Vec3::ZERO);
    b.contact(600, 1.4, false);
    assert_eq!(pose(&mut b, 1.47), Vec3::ZERO);
}

#[test]
fn individual_shoulders_never_change_release_and_a_counter_does_not_erase_the_cut() {
    let at = |id, t| accent(id, t, false, false);
    assert_ne!(at(9, 0.35), at(10, 0.35));
    assert_eq!(at(9, 0.56), at(10, 0.56));
    let mut b = Balance::standing(1000);
    b.contact(600, 1., false);
    b.direction = Some(Vec2::NEG_Y);
    let key = 0.57;
    let held = b.pose(27, 1.08, 0.18, at(27, key), commitment(key));
    assert!(held.z > 0.105 && held.y > 0.04);
    b.drive = Vec3::ZERO;
    b.direction = Some(Vec2::X);
    let flank = b.pose(27, 1.08, 0.18, Vec3::ZERO, 0.);
    assert!(flank.x > 0.20 && flank.z.abs() < 1e-5);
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
