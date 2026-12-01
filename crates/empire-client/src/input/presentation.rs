use bevy::prelude::*;

use crate::host::HostRuntime;

use super::{BattlefieldInput, BuildPreview, Selection};

/// The latest battlefield input for render and HUD systems that run after this set in `Update`.
#[derive(SystemSet, Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct InputPresentationReady;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OrderEchoKind {
    Move,
    Gather,
    Attack,
    Build,
    Rally,
    Patrol,
}

#[derive(Clone, Copy, Debug, PartialEq)]
#[allow(dead_code, reason = "The renderer consumes the order echo fields")]
pub struct OrderEcho {
    pub seq: u32,
    pub kind: OrderEchoKind,
    /// Horizontal world position (x, z) in map tiles.
    pub point: Vec2,
    pub target: Option<u32>,
}

/// A read-only projection of selection and pointer state. Input systems own the source state.
#[derive(Default, Resource)]
pub struct InputPresentation {
    selected_ids: Vec<u32>,
    hovered_id: Option<u32>,
    placement_def_id: Option<String>,
    placement_sites: Vec<BuildPreview>,
    order_echoes: Vec<OrderEcho>,
}

#[allow(
    dead_code,
    reason = "TASK-242 render and HUD systems read input presentation"
)]
impl InputPresentation {
    /// Entity IDs in ascending order.
    pub fn selected_ids(&self) -> &[u32] {
        &self.selected_ids
    }

    pub fn hovered_id(&self) -> Option<u32> {
        self.hovered_id
    }

    /// The armed building or landmark, even when the pointer is outside the battlefield.
    pub fn placement_def_id(&self) -> Option<&str> {
        self.placement_def_id.as_deref()
    }

    /// Preview footprints in placement order. A site is legal when its `issue` is `None`.
    pub fn placement_sites(&self) -> &[BuildPreview] {
        &self.placement_sites
    }

    /// The latest local submissions, sorted by increasing sequence number.
    pub fn order_echoes(&self) -> &[OrderEcho] {
        &self.order_echoes
    }
}

pub(super) fn publish(
    selection: Res<Selection>,
    input: Res<BattlefieldInput>,
    host: Option<Res<HostRuntime>>,
    mut presentation: ResMut<InputPresentation>,
) {
    if let Some(host) = host {
        for echo in host.take_order_echoes() {
            echo.publish(&mut presentation.order_echoes);
        }
    }
    if !presentation.selected_ids.iter().eq(&selection.ids) {
        presentation.selected_ids.clear();
        presentation
            .selected_ids
            .extend(selection.ids.iter().copied());
    }
    if presentation.hovered_id != input.hovered {
        presentation.hovered_id = input.hovered;
    }

    let def_id = input.pending_build();
    if presentation.placement_def_id.as_deref() != def_id {
        presentation.placement_def_id = def_id.map(str::to_owned);
    }
    let sites = input.build_preview();
    if presentation.placement_sites.len() != sites.len()
        || presentation
            .placement_sites
            .iter()
            .zip(sites)
            .any(|(published, current)| {
                published.site != current.site || published.issue != current.issue
            })
    {
        presentation.placement_sites.clear();
        presentation.placement_sites.extend_from_slice(sites);
    }
}

#[cfg(test)]
mod tests {
    use bevy::window::PrimaryWindow;

    use empire_host::input::placement::{BuildIssue, Site};

    use super::*;
    use crate::{
        host::{HostRuntime, SimSpeed},
        input::InputPlugin,
    };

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
