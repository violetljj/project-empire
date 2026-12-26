use super::super::{Cut, cloth, panels::lookup, score};
use super::*;
use crate::vat::score::Score;

fn rig() -> Palette {
    [[0., 0., 0., 1., 0., 0., 0., 1.]; 18]
}

fn profile(id: &str) -> &'static Panel {
    let mut score = Score::default();
    score.marks = score::guide(id);
    let panel = lookup(score).unwrap();
    assert_eq!(panel.linked, cloth(score.marks).unwrap().0);
    panel
}

#[test]
fn cut_pins_the_seam_and_leaves_the_wing_rein_and_fly_rigid() {
    let linked = Cut::fit(&[[0., 1., -0.43]], &[[18., 0.64]]).unwrap();
    let at = Vec3::new(0.09, 1., -0.069);
    let mask = linked.weights(at, 18).unwrap();
    assert_eq!((mask[0] & 15, mask[1] & 15, mask[2]), (2, 4, 0));
    for code in [17, 33, 34, 255] {
        assert_eq!(linked.weights(at.with_z(-0.32), code), None);
    }
    let ends = [[-0.15, 0.89, -0.40], [0.15, 0.89, -0.40]];
    let split = Cut::fit(&ends, &[[34., 0.]; 2]).unwrap();
    let mask = split.weights(ends[0].into(), 34).unwrap();
    assert_eq!((mask[0] & 15, mask[1] & 15, mask[2]), (5, 6, 255));
    let mask = split.weights(ends[1].into(), 34).unwrap();
    assert_eq!((mask[0] & 15, mask[1] & 15, mask[2]), (11, 12, 255));
    // A scarf on one shoulder is not half a split pennant.
    let short = Cut::fit(&ends[1..], &[[34., 0.]]).unwrap();
    let mask = short.weights(ends[1].into(), 34).unwrap();
    assert_eq!((mask[0] & 15, mask[1] & 15, mask[2]), (11, 12, 255));
    assert_eq!(short.weights(at, 34), None);
    assert_eq!(short.weights(at.with_y(0.4).with_z(-0.25), 34), None);
}

fn play(t: &mut Train, p: &Panel, d: Drive, dt: f32) -> Palette {
    let mut r = rig();
    p.initialize(&mut r);
    t.play(p, d, &Frame { dt, ..default() }, &mut r);
    r
}

#[test]
fn reversing_a_turn_has_lag_no_seam_or_grip_drift_and_settles() {
    let p = profile("v2_templar_paladin_west_europe");
    let tip = centre(&p.sample([0; 8]).strips[5]);
    let mut t = Train::default();
    let mut d = Drive {
        turn: 9.,
        velocity: Vec3::Z * 1.8,
        ..default()
    };
    let dt = 1. / 60.;
    let mut r = rig();
    for _ in 0..32 {
        r = play(&mut t, p, d, dt);
    }
    let frozen = play(&mut t, p, d, 0.);
    assert_eq!(r, frozen);
    for (i, row) in r.iter().enumerate() {
        if i != 14 && !ROWS.contains(&i) {
            assert_eq!(*row, rig()[i]);
        }
    }
    let deflect = |r: &Palette| pose(&r[12], tip) - tip;
    assert!(deflect(&r).x > 0.045 && deflect(&r).y > 0.025);
    d.turn = -9.;
    let follow = play(&mut t, p, d, dt);
    assert!(deflect(&follow).x > 0.035);
    for _ in 0..32 {
        r = play(&mut t, p, d, dt);
    }
    assert!(deflect(&r).x < -0.045);
    for _ in 0..90 {
        r = play(&mut t, p, default(), dt);
    }
    assert!(deflect(&r).length() < 0.002);
}

#[test]
fn every_cape_samples_crossfades_and_tracks_at_both_frame_rates() {
    for id in [
        "v2_templar_paladin_west_europe",
        "v2_hussar_raider_west_europe",
        "v2_hussar_raider_steppe_nomad",
        "v2_hussar_raider_byzantine_med",
        "v2_imperial_camel_desert_oasis",
        "v2_camel_rider_desert_oasis",
    ] {
        let p = profile(id);
        let charge = p.sample([225, 0, 0, 0, 0, 0, 0, 0]);
        let idle = p.sample([0; 8]);
        let mut d = Drive {
            keys: [225, 0, 0, 0, 0, 0, 0.5f32.to_bits(), 2],
            turn: 6.,
            velocity: 1.75 * Vec3::Z,
            ..default()
        };
        let mix = p.sample(d.keys);
        let tip = centre(&mix.strips[5]);
        assert!(tip.distance(centre(&idle.strips[5]).lerp(centre(&charge.strips[5]), 0.5)) < 1e-5);
        d.tag = 0xc000_0005;
        let run = |hz| {
            let mut t = Train::default();
            let mut r = rig();
            for _ in 0..hz / 2 {
                r = play(&mut t, p, d, 1. / hz as f32);
            }
            for i in ROWS {
                let q = Quat::from_array(r[i][..4].try_into().unwrap());
                assert!(q.is_normalized() && r[i].iter().all(|n| n.is_finite()));
            }
            if p.split {
                assert_ne!(t.links[2].angle, t.links[5].angle);
            }
            pose(&r[12], tip)
        };
        assert!(run(30).distance(run(120)) < 0.004, "{id}");
    }
}

#[test]
fn low_lining_rises_over_the_animated_cantle_not_the_outer_flank() {
    let panel = profile("v2_templar_paladin_west_europe");
    let drive = Drive {
        keys: [128, 0, 0, 0, 0, 0, 0, 0],
        ..default()
    };
    let cage = panel.sample(drive.keys);
    let harness = Harness::new(&cage, &rig());
    let probe = |r: &Palette| -> f32 {
        cage.strips
            .iter()
            .zip(ROWS)
            .flat_map(|(b, j)| b.iter().map(move |s| pose(&r[j], s.position)))
            .map(|p| harness.clearance(p).length())
            .fold(0., f32::max)
    };
    let before = probe(&rig());
    assert!(before > 0.010);
    let r = play(&mut Train::default(), panel, drive, 1. / 60.);
    assert!(probe(&r) < 0.002);
    assert_eq!(
        harness.clearance(harness.seat[1] + Vec3::X * 0.24),
        Vec3::ZERO
    );
}

#[test]
fn wing_stays_on_saddle_while_the_inner_edge_moves_away() {
    let p = profile("v2_hussar_raider_west_europe");
    let h = Harness::new(&p.sample([0; 8]), &rig());
    let [a, b] = h.rail.unwrap();
    let inside = a.lerp(b, 0.5);
    let shift = h.clearance(inside);
    assert!(shift.x > 0.02);
    assert!(h.clearance(inside + shift).length() < 0.001);
    assert_eq!(h.clearance(inside - Vec3::Z * 0.31), Vec3::ZERO);
}
