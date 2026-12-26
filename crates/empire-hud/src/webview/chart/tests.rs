use super::*;
use empire_host::runner::EntityView;

fn decode(packet: Option<String>) -> Value {
    serde_json::from_str(&packet.unwrap()).unwrap()
}

#[test]
fn sleeping_chart_tracks_camera_status_same_tick_replacements_and_reload() {
    let now = Instant::now();
    let view = Some([Vec2::new(10., 20.); 4]);
    let mut chart = Chart::default();
    let frame = Arc::new(WorldView {
        paused: true,
        entities: vec![
            EntityView {
                owner_id: 0,
                ..default()
            },
            EntityView::default(),
        ],
        ..default()
    });
    let first = decode(chart.update(&frame, view, now));
    assert_eq!(first["marks"], json!([0, 0, 0, 0, 0]));
    assert_eq!(first["neutral"], json!([0, 0, -1, 0, 0]));
    assert!(!chart.due(now));
    assert!(chart.due(now + MARKS_INTERVAL));
    assert!(chart.update(&frame, view, now + MARKS_INTERVAL).is_none());

    let view = Some([Vec2::new(-1.2, 2.8); 4]);
    let pan = decode(chart.update(&frame, view, now + MARKS_INTERVAL * 2));
    assert_eq!(pan["view"], json!([-12, 28, -12, 28, -12, 28, -12, 28]));
    assert!(pan.get("marks").is_none());
    chart.status(100, 100);
    assert!(chart.update(&frame, view, now + MARKS_INTERVAL * 3).is_some());

    let empty = Arc::new(WorldView {
        paused: true,
        ..default()
    });
    let clear = decode(chart.update(&empty, view, now + MARKS_INTERVAL * 4));
    assert_eq!(clear["marks"], json!([]));
    assert!(clear.get("neutral").is_none());
    let rest = decode(chart.update(&empty, view, now + NEUTRAL_INTERVAL));
    assert_eq!(rest["neutral"], json!([]));
    assert!(chart.update(&empty, view, now + NEUTRAL_INTERVAL * 2).is_none());
    chart.reset();
    assert_eq!(
        decode(chart.update(&frame, Some([Vec2::new(10., 20.); 4]), now)),
        first
    );
}

#[test]
fn splice_restores_exact_paint_order_on_reveal_motion_loss_and_clear() {
    let mut layer = delta::Layer::default();
    let mut scratch = Vec::new();
    let mut decoded = Vec::new();
    let original: Vec<i32> = (0..2048).collect();
    let mut seen = original.clone();
    seen.splice(400..400, [21, 34, -1, 7]);
    let mut moved = seen.clone();
    moved[400] = 13;
    for values in [&original, &seen, &moved, &original, &Vec::new()] {
        let mut chart = Value::Null;
        layer.refresh(&mut scratch, values.iter().copied(), &mut chart, "memory");
        if let Some(replacement) = chart.get("memory") {
            decoded = serde_json::from_value::<Vec<i32>>(replacement.clone()).unwrap();
        } else {
            let (start, drop, insert): (usize, usize, Vec<i32>) =
                serde_json::from_value(chart["splice"]["memory"].clone()).unwrap();
            decoded.splice(start..start + drop, insert);
            assert!(chart.to_string().len() < 100);
        }
        assert_eq!(&decoded, values);
    }
}

#[test]
fn sparse_fog_runs_round_trip_both_fronts_and_dense_updates_are_full() {
    let mut cache = Vec::new();
    let mut cells = vec![0; 96 * 96];
    let mut wire = Value::Null;
    assert!(delta::fog(&mut cache, &cells, &mut wire));
    let mut decoded = wire["fog"].as_str().unwrap().to_owned();
    assert!(!delta::fog(&mut cache, &cells, &mut Value::Null));
    for step in 0..8 {
        let mut wire = Value::Null;
        for i in (step..cells.len()).step_by(257) {
            cells[i] = (cells[i] + 1) % 3;
            cells[i + 1] = 2;
        }
        cells[0] = 1;
        *cells.last_mut().unwrap() = 2;
        assert!(delta::fog(&mut cache, &cells, &mut wire));
        let runs: Vec<(usize, String)> = serde_json::from_value(wire["fogRuns"].clone()).unwrap();
        for (start, insert) in runs {
            decoded.replace_range(start..start + insert.len(), &insert);
        }
        assert!(wire.to_string().len() < cells.len() / 5);
        assert!(
            decoded
                .bytes()
                .zip(&cells)
                .all(|(digit, &state)| digit == b'0' + state)
        );
    }
    cells.fill(2);
    wire = Value::Null;
    assert!(delta::fog(&mut cache, &cells, &mut wire));
    assert_eq!(wire["fog"], "2".repeat(cells.len()));
}

#[test]
fn reference_byte_counter_matches_former_floating_point_wire() {
    let marks = [11, 52, 0, 2, 5];
    let neutral = [1, 21, -1, 1, 6];
    let memory = [11, 25, -1, 17];
    let view = [-340, 20, 50, 40, 55, 80, 2, 10];
    let wire = json!({
        "type":"chart", "view":view.map(|x| x as f32), "marks": marks, "fog": "012",
        "neutral": neutral, "memory":memory.map(|x| x as f32),
    });
    assert_eq!(
        wire.to_string().len(),
        usage::full(&marks, Some(&view), Some(3), Some((&neutral, &memory)))
    );
    let sparse = json!({"type": "chart", "view": null, "marks": []});
    assert_eq!(sparse.to_string().len(), usage::full(&[], None, None, None));
}

#[test]
fn temple_prisoners_are_not_reinforcements_on_the_chart() {
    let guard = EntityView { owner_id: 1, hp_permille: 1000, ..default() };
    let prisoner = EntityView {
        look: ActorLook::Captive { kneeling: true, former_owner: 2 },
        ..guard
    };
    let frame = WorldView { entities: vec![guard, prisoner], ..default() };
    assert_eq!(marks(&frame, false).count(), 5);
    assert_eq!(marks(&frame, true).count(), 0);
}

#[test]
fn chart_counts_only_new_witnessed_own_deaths() {
    let frame = WorldView {
        tick: 31,
        entities: [(0, Some(31)), (1, Some(31)), (0, Some(30)), (0, None)]
            .map(|(owner_id, death_tick)| EntityView { owner_id, death_tick, x: 3500, y: 4100, ..default() })
            .into(),
        ..default()
    };
    assert_eq!(recent_losses(&frame, 0, 30), [[35, 41]]);
    assert!(recent_losses(&frame, 0, 31).is_empty());
}
