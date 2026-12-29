//! Only the public match clock drives the front. Pause, fast-forward
//! and reopening a save also place the sun behind the same bank.
use crate::regiments::BattleReports;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::SIM_TPS;
mod shower;
pub(super) fn install(app: &mut App) {
    app.init_resource::<Front>().add_systems(
        Update,
        (observe, (super::climate::relight, shower::draw))
            .chain()
            .run_if(resource_exists::<BattlefieldMap>),
    );
}
#[derive(Resource, Default, PartialEq, Debug)]
pub(super) struct Front {
    pub cover: f32,
    pub rain: f32,
    pub density: f32,
}
fn ramp(x: f32) -> f32 {
    let x = x.clamp(0., 1.);
    x * x * (3. - 2. * x)
}
fn forecast(map: &str, seconds: f32, reduced: bool) -> Front {
    // Two wind speeds keep the bank from pulsing like a metronome.
    let t = if reduced { 0. } else { seconds };
    let shelf = 0.5 + 0.32 * (0.048 * t - 0.83).sin() + 0.18 * (0.111 * t + 0.62).sin();
    let front = ramp((shelf - 0.18) * 1.32);
    let squall = if map == "twin_river_crossings" && !reduced {
        ramp(((t * 0.064 + 0.72).cos() + 0.21 * (t * 0.169).sin() - 0.19) * 1.55)
    } else {
        0.
    };
    let (bank, mist) = match map {
        "twin_river_crossings" => (0.14 + 0.43 * front, 0.0059),
        "six_rivers" => (0.07 + 0.68 * front, 0.0063),
        "blackwood_pass" => (0.09 + 0.73 * front, 0.0066),
        "golden_basin_highlands" => (0.03 + 0.32 * front, 0.0041),
        "grass_sea" => (0.12 + 0.82 * front, 0.0037),
        _ => (0.05 + 0.55 * front, 0.0048),
    };
    Front {
        cover: bank + 0.41 * squall,
        rain: squall,
        density: mist * (1. + 0.24 * front + 0.37 * squall),
    }
}
fn clock(reports: &BattleReports) -> f32 {
    let Some(frame) = &reports.sample else {
        return 0.;
    };
    (frame.previous.tick as f32).lerp(frame.current.tick as f32, frame.alpha) / SIM_TPS as f32
}
fn observe(
    field: Res<BattlefieldMap>,
    reports: Res<BattleReports>,
    reduced: Res<crate::ReducedEffects>,
    mut front: ResMut<Front>,
) {
    front.set_if_neq(forecast(
        &field.document.template_id,
        clock(&reports),
        reduced.0,
    ));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn showers_clear_and_return_without_steps_or_changes_in_reduced_mode() {
        let map = "twin_river_crossings";
        let mut last = forecast(map, 0., false);
        assert!(last.rain > 0.7);
        let mut wet = 0;
        for step in 1..=4800 {
            let t = step as f32 / 20.;
            let cur = forecast(map, t, false);
            assert!((0. ..=1.).contains(&cur.cover));
            assert!((last.rain - cur.rain).abs() < 0.014);
            assert!((last.cover - cur.cover).abs() < 0.01);
            assert_eq!(forecast(map, t, true), forecast(map, 0., true));
            assert_eq!(forecast("grass_sea", t, false).rain, 0.);
            wet += usize::from(cur.rain > 0.5);
            last = cur;
        }
        assert!((1000..2500).contains(&wet));
        assert_eq!(forecast(map, 0., true).rain, 0.);
    }
}
