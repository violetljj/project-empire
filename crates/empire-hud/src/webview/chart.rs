//! Minimap feed for the WebView HUD (`web/minimap.js`): the map's ground once, then the local seat's fog,
//! what it sees and remembers, and the battlefield camera's footprint on the ground.
//!
//! Everything comes from the host's viewer-filtered frame, so the chart shows no more than the field does.
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_contracts::generated::MapDocument;
use serde_json::{Value, json};

use empire_host::runner::WorldView;

/// Seat-owned marks move; they refresh five times a second.
const MARKS_INTERVAL: Duration = Duration::from_millis(200);
/// Resources, wildlife and remembered sites change slowly and are many; once a second.
const NEUTRAL_INTERVAL: Duration = Duration::from_millis(1000);
/// The page's pigment order (minimap.js `PIGMENTS`).
const TERRAIN: [&str; 8] = ["grass", "meadow", "dirt", "sand", "rock", "snow", "shallow_water", "deep_water"];
const GAIA: i32 = -1;

#[derive(Default)]
pub(super) struct Chart {
    map_sent: bool,
    fog: Vec<u8>,
    marks_at: Option<Instant>,
    neutral_at: Option<Instant>,
}

impl Chart {
    /// A freshly attached page has seen nothing yet.
    pub(super) fn reset(&mut self) {
        *self = Self::default();
    }

    /// The messages due this frame: the ground on first sight of the map, then chart updates.
    pub(super) fn messages(&mut self, frame: &WorldView, view: Option<[Vec2; 4]>, now: Instant) -> Vec<String> {
        let mut out = Vec::new();
        let Some(map) = frame.native_map.as_deref() else { return out };
        if !self.map_sent {
            out.push(ground(map, frame).to_string());
            self.map_sent = true;
        }
        if self.marks_at.is_some_and(|at| now.duration_since(at) < MARKS_INTERVAL) {
            return out;
        }
        self.marks_at = Some(now);
        let mut chart = json!({
            "type": "chart",
            "marks": marks(frame, |owner| owner != GAIA),
            "view": view.map(|corners| corners.iter().flat_map(|c| [tenth(c.x), tenth(c.y)]).collect::<Vec<_>>()),
        });
        if let Some(fog) = frame.player_view.as_deref().map(|view| &view.fog)
            && *fog != self.fog
        {
            self.fog.clone_from(fog);
            chart["fog"] = fog.iter().map(|&s| char::from(b'0' + s.min(2))).collect::<String>().into();
        }
        if self.neutral_at.is_none_or(|at| now.duration_since(at) >= NEUTRAL_INTERVAL) {
            self.neutral_at = Some(now);
            chart["neutral"] = marks(frame, |owner| owner == GAIA);
            chart["memory"] = frame.remembered.iter()
                .flat_map(|r| [tenth(r.x), tenth(r.z), r.owner_id as f32, r.model_index as f32])
                .collect::<Vec<_>>()
                .into();
        }
        out.push(chart.to_string());
        out
    }
}

/// Terrain and elevation one character per tile (pigment index; elevation in base 36), and the model
/// table the marks index into.
fn ground(map: &MapDocument, frame: &WorldView) -> Value {
    let terrain: String = map.terrain.iter()
        .map(|t| {
            let name = serde_json::to_value(t).ok();
            let index = TERRAIN.iter().position(|n| name.as_ref().and_then(Value::as_str) == Some(n)).unwrap_or(0);
            char::from(b'0' + index as u8)
        })
        .collect();
    let elevation: String = map.elevation.iter()
        .map(|&e| char::from_digit(e.clamp(0, 35) as u32, 36).unwrap_or('0'))
        .collect();
    // Each tile's region (TASK-249 segment 3) in base 36, '.' outside every region; ids in region order.
    let territory = map.territory.as_ref();
    let regions: Option<String> = territory.map(|t| t.tile_region_indices.iter()
        .map(|&i| u32::try_from(i).ok().and_then(|i| char::from_digit(i, 36)).unwrap_or('.'))
        .collect());
    let region_ids: Option<Vec<&str>> = territory.map(|t| t.regions.iter().map(|r| r.id.as_str()).collect());
    json!({
        "type": "map", "name": map.name, "w": map.width, "h": map.height,
        "terrain": terrain, "elevation": elevation, "models": &*frame.model_ids,
        "regions": regions, "regionIds": region_ids,
    })
}

/// Entities whose owner passes `keep`, flat as x, y (tenths of a tile), owner, radius (tenths), model.
fn marks(frame: &WorldView, keep: impl Fn(i32) -> bool) -> Value {
    frame.entities.iter()
        .filter(|e| keep(e.owner_id) && e.hp_permille > 0)
        .flat_map(|e| [e.x / 100, e.y / 100, e.owner_id, e.radius_milli / 100, e.model_index as i32])
        .collect::<Vec<_>>()
        .into()
}

fn tenth(value: f32) -> f32 {
    (value * 10.0).round()
}

/// Where the corners of the camera's view meet the ground plane, in tiles; None while any corner looks
/// above the horizon.
pub(super) fn footprint(camera: &Camera, pose: &GlobalTransform) -> Option<[Vec2; 4]> {
    let rect = camera.logical_viewport_rect()?;
    let corners = [rect.min, Vec2::new(rect.max.x, rect.min.y), rect.max, Vec2::new(rect.min.x, rect.max.y)];
    let mut out = [Vec2::ZERO; 4];
    for (slot, corner) in out.iter_mut().zip(corners) {
        let ray = camera.viewport_to_world(pose, corner).ok()?;
        let t = -ray.origin.y / ray.direction.y;
        if !t.is_finite() || t <= 0.0 {
            return None;
        }
        let hit = ray.origin + *ray.direction * t;
        *slot = Vec2::new(hit.x, hit.z);
    }
    Some(out)
}
