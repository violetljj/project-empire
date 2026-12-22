use super::{BattlefieldInput, InputPresentation, Selection, Vec2, fake_app};
use crate::{HostContext, field::select_crisis, frame::Frame};
use empire_host::runner::{EntityView, Withdrawal, WorldView};

#[test]
fn distress_selection_is_local_live_and_does_not_follow_a_changed_alarm() {
    let mut view = WorldView::default();
    let mut context = HostContext::default();
    context.local_player_id = Some(0);
    let mut selection = Selection::default();
    selection.ids.insert(1);
    view.entities = (1..=6)
        .map(|id| EntityView {
            id,
            regiment_id: Some(if id == 1 { 8 } else { 9 }),
            owner_id: i32::from(id == 5),
            death_tick: (id == 4).then_some(0),
            ..EntityView::default()
        })
        .collect();
    let alert = Withdrawal {
        rear: (-1000, 0),
        remaining_ticks: Some(19),
        warning_ticks: 48,
        rally_milli: 900,
        remaining_milli: 800,
        withdrawing: true,
    };
    view.withdrawal.insert(9, alert);
    let pick =
        |s: &mut Selection, v: &WorldView, c: &HostContext| select_crisis(s, &Frame::new(v, c), 9);
    context.read_only = true;
    assert!(!pick(&mut selection, &view, &context));
    assert_eq!(selection.ids, [1].into());
    context.read_only = false;
    assert!(pick(&mut selection, &view, &context));
    assert_eq!(selection.ids, [2, 3, 6].into());
    view.withdrawal.clear();
    view.withdrawal.insert(8, alert);
    assert!(!pick(&mut selection, &view, &context));
    assert_eq!(selection.ids, [2, 3, 6].into());
}

#[test]
fn a_late_distress_pick_does_not_send_the_previous_team_elsewhere() {
    let mut app = fake_app(10);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    {
        let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
        input.pick_crisis(9);
        input.move_from_minimap(Vec2::new(20.0, 20.0), Some(false));
    }
    app.update();
    assert_eq!(app.world().resource::<Selection>().ids, [3].into());
    let field = app.world().resource::<BattlefieldInput>().field_context();
    assert_eq!(field.receipt.unwrap().phase, "crisis_ended");
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .order_echoes()
            .is_empty()
    );
}
