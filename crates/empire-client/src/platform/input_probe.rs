//! Opt-in feedback edge log for addressed desktop probes. This is the frame
//! published to rendering, not a receipt from the simulation or the display.
use std::time::{SystemTime, UNIX_EPOCH};

use bevy::{diagnostic::FrameCount, prelude::*};
use empire_client_core::{InputPresentation, InputPresentationReady};
use empire_input::{BattlefieldFocus, BattlefieldInput};
use serde_json::json;

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_PROBE_TRACE").as_deref() == Ok("1") {
        app.add_systems(Update, record.after(InputPresentationReady));
    }
}

#[derive(Default, PartialEq)]
struct Edges {
    marquee: Option<Rect>,
    active: Option<bool>,
    camera: Option<[f32; 3]>,
    zoom: Option<f32>,
    cursor: empire_host::input::BattlefieldCursor,
}

fn record(
    frame: Res<FrameCount>,
    view: Res<InputPresentation>,
    input: Res<BattlefieldInput>,
    focus: Res<BattlefieldFocus>,
    cameras: Query<(&Transform, &Projection)>,
    mut previous: Local<Edges>,
) {
    let camera = input.camera().and_then(|id| cameras.get(id).ok());
    let edges = Edges {
        marquee: input.marquee,
        active: focus.application_active,
        cursor: input.cursor,
        camera: camera.map(|(pose, _)| pose.translation.to_array()),
        zoom: camera.and_then(|(_, lens)| match lens {
            // The battlefield changes the fixed height, not the scale.
            // A centre zoom moves no transform but must still emit an edge.
            Projection::Orthographic(p) => Some(match p.scaling_mode {
                bevy::camera::ScalingMode::FixedVertical { viewport_height } => {
                    viewport_height * p.scale
                }
                _ => p.scale,
            }),
            Projection::Perspective(p) => Some(p.fov),
            _ => None,
        }),
    };
    if !view.is_changed() && edges == *previous {
        return;
    }
    *previous = edges;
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
        "active": previous.active,
        "camera": previous.camera,
        "zoom": previous.zoom,
        "hover": view.hovered_id(),
        "cursor": format!("{:?}", input.cursor),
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
