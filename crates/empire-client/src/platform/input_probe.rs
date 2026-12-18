//! Opt-in feedback edge log for addressed desktop probes. This is the frame
//! published to rendering, not a receipt from the simulation or the display.
use std::time::{SystemTime, UNIX_EPOCH};

use bevy::{diagnostic::FrameCount, prelude::*};
use empire_client_core::{InputPresentation, InputPresentationReady};
use empire_input::BattlefieldInput;
use serde_json::json;

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_PROBE_TRACE").as_deref() == Ok("1") {
        app.add_systems(Update, record.after(InputPresentationReady));
    }
}

fn record(
    frame: Res<FrameCount>,
    view: Res<InputPresentation>,
    input: Res<BattlefieldInput>,
    mut previous_box: Local<Option<Rect>>,
) {
    if !view.is_changed() && input.marquee == *previous_box {
        return;
    }
    *previous_box = input.marquee;
    let Ok(timestamp) = SystemTime::now().duration_since(UNIX_EPOCH) else {
        return;
    };
    let preview = view.placement_sites().last();
    let echo = view.order_echoes().last().map(|e| {
        json!({
            "seq": e.seq, "kind": format!("{:?}", e.kind),
            "point": e.point.to_array(), "target": e.target,
        })
    });
    let sample = json!({
        "publishedUs": timestamp.as_micros(),
        "frame": frame.0,
        "hover": view.hovered_id(),
        "selected": view.selected_ids(),
        "box": input.marquee.map(|r| [r.min.to_array(), r.max.to_array()]),
        "build": view.placement_def_id(),
        "tile": preview.map(|p| p.site.tile.to_array()),
        "legal": preview.map(|p| p.issue.is_none()),
        "line": view.formation_line().map(|(a, b)| [a.to_array(), b.to_array()]),
        "echo": echo,
    });
    println!("EMPIRE_INPUT_FRAME {sample}");
}
