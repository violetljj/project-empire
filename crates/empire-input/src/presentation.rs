use bevy::prelude::*;
use empire_client_core::{HostRuntime, InputPresentation};

use crate::{BattlefieldInput, Selection};

pub(super) fn publish(
    selection: Res<Selection>,
    input: Res<BattlefieldInput>,
    host: Option<Res<HostRuntime>>,
    mut presentation: ResMut<InputPresentation>,
) {
    InputPresentation::set_formation_line(presentation.reborrow(), input.formation_line);
    InputPresentation::update(
        presentation.into(),
        &selection.ids,
        input.hovered,
        input.pending_build(),
        input.build_preview(),
        host.as_deref(),
    );
}

#[cfg(test)]
mod tests {
    use bevy::window::PrimaryWindow;

    use empire_host::input::placement::{BuildIssue, Site};

    use super::*;
    use crate::{BuildPreview, InputPlugin};
    use empire_host::SimSpeed;

    #[test]
    fn presentation_keeps_site_order_and_legality_and_drops_cancelled_placement() {
        let mut app = App::new();
        app.init_resource::<Selection>()
            .init_resource::<BattlefieldInput>()
            .init_resource::<InputPresentation>()
            .add_systems(Update, publish);
        app.world_mut()
            .resource_mut::<Selection>()
            .ids
            .extend([9, 4, 1]);
        let first = Site::new(IVec2::new(8, 3), IVec2::ONE);
        let second = Site::new(IVec2::new(7, 3), IVec2::ONE);
        {
            let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
            input.start_building("stone_wall".into());
            input.hovered = Some(12);
            input.placement.preview.extend([
                BuildPreview {
                    site: first,
                    issue: None,
                },
                BuildPreview {
                    site: second,
                    issue: Some(BuildIssue::Blocked),
                },
            ]);
        }
        app.update();
        let view = app.world().resource::<InputPresentation>();
        assert_eq!(view.selected_ids(), [1, 4, 9]);
        assert_eq!(view.hovered_id(), Some(12));
        assert_eq!(view.placement_def_id(), Some("stone_wall"));
        assert_eq!(view.placement_sites()[0].site, first);
        assert_eq!(view.placement_sites()[0].issue, None);
        assert_eq!(view.placement_sites()[1].site, second);
        assert_eq!(view.placement_sites()[1].issue, Some(BuildIssue::Blocked));

        app.world_mut()
            .resource_mut::<BattlefieldInput>()
            .capture_pointer();
        app.update();
        let view = app.world().resource::<InputPresentation>();
        assert_eq!(view.selected_ids(), [1, 4, 9]);
        assert_eq!(view.hovered_id(), None);
        assert_eq!(view.placement_def_id(), Some("stone_wall"));
        assert!(view.placement_sites().is_empty());

        app.world_mut()
            .resource_mut::<BattlefieldInput>()
            .cancel_order();
        app.update();
        let view = app.world().resource::<InputPresentation>();
        assert_eq!(view.selected_ids(), [1, 4, 9]);
        assert_eq!(view.placement_def_id(), None);
        assert!(view.placement_sites().is_empty());
    }

    #[test]
    fn paused_input_clears_stale_pointer_presentation_when_the_camera_is_missing() {
        let mut app = App::new();
        let runtime =
            empire_host::fake::spawn(4, SimSpeed::Normal, true).expect("start paused fake match");
        app.add_plugins((MinimalPlugins, InputPlugin))
            .insert_resource(HostRuntime::from(runtime))
            .init_resource::<ButtonInput<KeyCode>>()
            .init_resource::<ButtonInput<MouseButton>>();
        app.world_mut().spawn((PrimaryWindow, Window::default()));
        app.update();
        app.world_mut().resource_mut::<Selection>().ids.insert(15);
        {
            let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
            input.start_building("house".into());
            input.hovered = Some(30);
            input.placement.preview.push(BuildPreview {
                site: Site::new(IVec2::ZERO, IVec2::splat(2)),
                issue: None,
            });
        }
        app.update();
        assert_eq!(
            app.world()
                .resource::<HostRuntime>()
                .sample_view()
                .current
                .tick,
            0
        );
        let view = app.world().resource::<InputPresentation>();
        assert_eq!(view.selected_ids(), [15]);
        assert_eq!(view.hovered_id(), None);
        assert_eq!(view.placement_def_id(), Some("house"));
        assert!(view.placement_sites().is_empty());
    }
}
