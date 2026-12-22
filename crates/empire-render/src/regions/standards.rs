//! One physical standard per disclosed capture tile. The only ground ink is
//! a winding gauge during capture; it isn't a radius or an extra selection.
use super::TEAM_COLOURS;
use crate::marks::colours::{Hoist, Requests, Silk};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_contracts::generated::RegionViewCapture;
use std::f32::consts::TAU;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct Standards;

pub(super) fn install(app: &mut App) {
    app.init_gizmo_group::<Standards>()
        .add_systems(Startup, |mut store: ResMut<GizmoConfigStore>| {
            let (config, _) = store.config_mut::<Standards>();
            config.line.width = 2.6;
            config.depth_bias = -0.002;
        })
        .add_systems(Update, draw.before(Hoist));
}

#[derive(PartialEq, Debug)]
enum Claim {
    Held,
    Open,
    Advancing(i32, i32),
    Contested,
}

fn state(held: bool, report: Option<&RegionViewCapture>) -> Option<Claim> {
    // Stale intelligence or a hidden participant is not a neutral flag.
    let report = report?;
    Some(if report.contested {
        Claim::Contested
    } else if let Some(id) = report.player_id {
        Claim::Advancing(id, report.progress_permille)
    } else if held {
        Claim::Held
    } else {
        Claim::Open
    })
}

// The viewer must have an explicit warning. Ownership alone says nothing
// about a trade watch, and absent intelligence must not look like a breach.
fn held_standard(dye: usize, title: Option<usize>, guarded: Option<bool>) -> (Silk, f32) {
    if let Some(title) = title {
        return (Silk::Occupied { control: dye, title, breach: guarded == Some(false) }, 0.89);
    }
    match guarded {
        Some(false) => (Silk::BrokenWatch(dye), 0.87),
        _ => (Silk::Castle(dye), 0.73),
    }
}

fn draw(
    field: Option<Res<BattlefieldMap>>,
    host: Option<Res<HostRuntime>>,
    mut flags: ResMut<Requests>,
    mut ink: Gizmos<Standards>,
) {
    let (Some(field), Some(host)) = (field, host) else { return };
    if field.document.territory.is_none() {
        return;
    }
    let team =
        |id| field.seats.iter().find(|s| s.player_id == id).map(|s| s.color_index.max(0) as usize % TEAM_COLOURS.len());
    let view = host.sample_view();
    for region in view.current.regions.as_deref().unwrap_or_default() {
        let owner = region.controller_player_id.or(region.owner_player_id);
        let report = region.capture.as_ref();
        let Some(claim) = state(owner.is_some(), report) else { continue };
        let tile = &region.capture_tile;
        let point = Vec2::new(tile.x as f32 + 0.5, tile.y as f32 + 0.5);
        let (silk, scale) = match claim {
            Claim::Contested => (Silk::CrossedSwords, 1.),
            Claim::Open => (Silk::Open, 0.81),
            Claim::Held => {
                let Some(dye) = owner.and_then(team) else { continue };
                let title = region.owner_player_id.filter(|&id| owner != Some(id)).and_then(team);
                held_standard(dye, title, report.and_then(|c| c.trade_guarded))
            }
            Claim::Advancing(id, progress) => {
                let Some(dye) = team(id) else { continue };
                gauge(&mut ink, &field, point, progress);
                // A colour on the tips is the entrant, never an early grant
                // of the tower. Keep the previous controller at the pole.
                let control = region.controller_player_id.and_then(team);
                (Silk::Raising { entrant: dye, control }, 0.98)
            }
        };
        flags.plant(&field, point, silk, scale);
    }
}

// Start behind the pole and wind clockwise. The brass thread and remaining
// dark channel meet at the true fraction, never two coincident lines.
fn gauge(ink: &mut Gizmos<Standards>, field: &BattlefieldMap, point: Vec2, progress: i32) {
    let done = progress.clamp(0, 1000) as f32 / 1000.;
    let arc = |a: f32, b: f32| {
        let n = ((b - a) * 48.).ceil().max(1.) as usize;
        (0..=n).map(move |i| {
            let t = a + (b - a) * i as f32 / n as f32;
            let at = point + Vec2::from_angle((t - 0.375) * TAU) * 0.56;
            crate::marks::on_ground(field, at.x, at.y)
        })
    };
    if done < 1. {
        ink.linestrip(arc(done, 1.), Color::srgba(0.11, 0.065, 0.032, 0.84));
    }
    if done > 0. {
        ink.linestrip(arc(0., done), Color::linear_rgb(2.6, 1.72, 0.49));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_an_explicit_warning_breaks_the_gate() {
        assert_eq!(held_standard(2, None, None), held_standard(2, None, Some(true)));
        assert_eq!(held_standard(2, None, None).0, Silk::Castle(2));
        assert_eq!(held_standard(2, None, Some(false)).0, Silk::BrokenWatch(2));
        for guard in [None, Some(true), Some(false)] {
            assert_eq!(
                held_standard(2, Some(1), guard).0,
                Silk::Occupied { control: 2, title: 1, breach: guard == Some(false) }
            );
        }
    }

    #[test]
    fn fog_has_no_marker_and_a_contest_is_not_claim_progress() {
        assert_eq!(state(true, None), None);
        assert_eq!(state(false, None), None);
        let mut report =
            RegionViewCapture { player_id: None, progress_permille: 0, contested: false, trade_guarded: None };
        assert_eq!(state(false, Some(&report)), Some(Claim::Open));
        assert_eq!(state(true, Some(&report)), Some(Claim::Held));
        report.player_id = Some(2);
        report.progress_permille = 350;
        assert_eq!(state(true, Some(&report)), Some(Claim::Advancing(2, 350)));
        report.contested = true;
        assert_eq!(state(true, Some(&report)), Some(Claim::Contested));
    }
}
