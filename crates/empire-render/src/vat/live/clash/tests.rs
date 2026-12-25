use super::*;
fn pose() -> Palette {
    [[0., 0., 0., 1., 0., 0., 0., 1.]; 18]
}

fn pair(side: u32, flip: bool) -> Ring {
    let mut ring = Ring::default();
    ring.begin(1. / 60.);
    ring.enabled = true;
    for id in if flip { [2, 1] } else { [1, 2] } {
        let mut score = Score::default();
        score.id = id;
        let f = Frame {
            root: Transform::default(),
            tail: None,
            side: if id == 2 { side } else { 0 },
            score,
            mounted: false,
            pacing: false,
            phase: Some(0.56),
            reset: false,
            alive: true,
        };
        ring.add(f, &mut pose(), &mut Fencer::default());
        let middle = Vec3::new(0., 0.64, 0.41) + Vec3::Y * (id as f32 * 0.013);
        let axis = if id == 1 { Vec3::X } else { Vec3::Z };
        ring.actors.last_mut().unwrap().blade = Some(Blade {
            base: middle - 0.15 * axis,
            tip: middle + 0.15 * axis,
        });
    }
    ring.gather();
    ring
}
#[test]
fn bind_uses_opposite_torques_once_independent_of_arrival_order() {
    let ring = pair(1, false);
    let reversed = pair(1, true);
    assert_eq!(ring.pairs.len(), 1);
    let a = ring.actors[0].turn.unwrap();
    let b = ring.actors[1].turn.unwrap();
    assert!(a.dot(b) < 0.);
    assert_eq!(a, reversed.actors[1].turn.unwrap());
    assert_eq!(b, reversed.actors[0].turn.unwrap());
    assert!(pair(0, false).pairs.is_empty());
}

#[test]
fn both_grips_follow_the_haft_then_release_without_moving_feet() {
    let mut ring = pair(1, false);
    let a = &mut ring.actors[0];
    let mut out = pose();
    a.state.motion.respond(a.f, false, &mut out, a.turn, 0.016);
    assert_ne!(out[15], pose()[15]);
    assert_eq!(out[9], out[15]);
    assert_eq!(out[1], pose()[1]);
    for _ in 0..80 {
        out = pose();
        a.state.motion.respond(a.f, false, &mut out, None, 0.016);
    }
    assert_eq!(out, pose());
}
#[test]
fn every_blade_patch_stays_on_the_same_weapon_through_the_take() {
    let edges: HashMap<String, Vec<[i16; 3]>> =
        serde_json::from_str(include_str!("../../score/edges.json")).unwrap();
    for (name, track) in edges {
        let mut s = Score::default();
        s.marks = crate::vat::score::guide(&name);
        assert_eq!(s.marks.unwrap().0.len(), track.len());
        let len = |t| s.point(t).distance(s.forte(t).unwrap());
        assert!(len(0.) > 0.105);
        for i in 0..track.len() {
            assert!(
                (len(i as f32 / (track.len() - 1) as f32) - len(0.)).abs() < 0.015,
                "{name}"
            );
        }
    }
}

#[test]
fn two_opposed_shields_roll_outside_but_never_react_back_to_back() {
    let mut ring = pair(1, false);
    let mut score = Score::default();
    score.marks = crate::vat::score::guide("v2_shield_swordsman_west_europe");
    let face = buckler::face(score, None, &pose()).unwrap();
    let mut rows = [[pose(), pose()]; 2];
    for entry in &mut ring.actors {
        entry.face = Some(face);
    }
    ring.actors[1].f.root = Transform::from_rotation(Quat::from_rotation_y(std::f32::consts::PI))
        .with_translation(2. * face.centre.with_y(0.) + Vec3::Z * 0.012);
    let initial = cover::crowd(&ring.actors[0], &ring.actors[1]);
    assert!(initial > 0.6);
    ring.cover(&mut rows);
    assert!(cover::crowd(&ring.actors[0], &ring.actors[1]) < initial);
    assert_eq!(rows[0][0][15], pose()[15]);
    assert_ne!(rows[0][0][9], pose()[9]);
    ring.actors[1].f.root.translation.z = -0.8;
    assert_eq!(cover::crowd(&ring.actors[0], &ring.actors[1]), 0.);
}

#[test]
fn a_hidden_edge_cannot_escape_an_intercept_by_sinking_further() {
    let mut score = Score::default();
    score.marks = crate::vat::score::guide("v2_shield_swordsman_west_europe");
    let face = buckler::face(score, None, &pose()).unwrap();
    let p = face.centre - face.normal * 0.07;
    let tip = p - face.normal * 0.2;
    assert!(face.barrier(p, tip).is_none());
    assert!(face.obstruction(p, tip) > 0.25);
}
