use super::*;
#[test]
fn rotating_the_foundation_updates_the_ribbon_but_never_masks_a_denial() {
    let mut r = Reading {
        plan: Some(Plan::Compact),
        count: 1,
        ..default()
    };
    assert!(r.caption("市场").0.contains("R 改跨街"));
    r.plan = Some(Plan::Through(2));
    assert!(r.caption("市场").0.contains("跨街留 2 格"));
    r.plan = Some(Plan::Turn(3, 4));
    assert!(r.caption("兵营").0.contains("3×4"));
    r.issue = Some(BuildIssue::Blocked);
    r.denied = 1;
    assert_eq!(r.caption("兵营"), ("兵营  ·  位置受阻".into(), RED));
    r.issue = Some(BuildIssue::OutsideInfluence);
    assert!(!r.caption("兵营").0.contains("建侦察哨站"));
    r.suggest_outpost = true;
    assert!(r.caption("兵营").0.contains("界内建侦察哨站"));
}

#[test]
fn lane_notes_warn_without_claiming_an_impassable_route() {
    let mut reading = Reading {
        count: 1,
        ..default()
    };
    reading.notes.lane = Some(cartway::Lane::Trade);
    assert_eq!(reading.caption("民居"), ("民居  ·  占商路".into(), AMBER));
    reading.notes.lane = Some(cartway::Lane::Gap);
    assert_eq!(reading.caption("民居"), ("民居  ·  占过道".into(), AMBER));
    reading.denied = 1;
    reading.issue = Some(BuildIssue::Funds);
    assert_eq!(reading.caption("民居"), ("民居  ·  资源不足".into(), RED));
}

#[test]
fn a_denial_beats_a_forecast_and_no_double_credit() {
    let mut reading = Reading {
        count: 1,
        notes: Notes {
            estate: Some(Estate::Manor {
                new: 0,
                covered: 2,
                bonus: 2500,
                converts: None,
            }),
            ..default()
        },
        ..default()
    };
    let (title, _) = reading.caption("庄园");
    assert!(title.contains("已覆盖") && !title.contains("+25%"));
    reading.notes.exit_cells = 2;
    assert_eq!(reading.caption("庄园").1, AMBER);
    reading.issue = Some(BuildIssue::Blocked);
    reading.denied = 1;
    assert_eq!(reading.caption("庄园"), ("庄园  ·  位置受阻".into(), RED));
}
