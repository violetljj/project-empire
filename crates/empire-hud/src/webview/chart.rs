//! Minimap feed for the WebView HUD (`web/minimap.js`): the map's ground once, then the local seat's fog,
//! what it sees and remembers, and the battlefield camera's footprint on the ground.
//!
//! Everything comes from the host's viewer-filtered frame, so the chart shows no more than the field does.
mod delta;
mod usage;

#[cfg(test)]
mod tests;

use std::sync::{Arc, Weak};
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_contracts::generated::MapDocument;
use serde_json::{Value, json};

use empire_host::runner::{ActorLook, RememberedView, WorldView};

/// Seat-owned marks move; they refresh five times a second.
const MARKS_INTERVAL: Duration = Duration::from_millis(200);
/// Resources, wildlife and remembered sites change slowly and are many; once a second.
const NEUTRAL_INTERVAL: Duration = Duration::from_millis(1000);
/// The page's pigment order (minimap.js `PIGMENTS`).
const TERRAIN: [&str; 8] = [
    "grass",
    "meadow",
    "dirt",
    "sand",
    "rock",
    "snow",
    "shallow_water",
    "deep_water",
];
const GAIA: i32 = -1;

#[derive(Default)]
pub(super) struct Chart {
    map_sent: bool,
    status_dirty: bool,
    view: Option<[i32; 8]>,
    fog: Vec<u8>,
    marks: delta::Layer,
    neutral: delta::Layer,
    memory: delta::Layer,
    scratch: Vec<i32>,
    loss_cursor: Option<(i32, u32)>,
    marks_at: Option<Instant>,
    marks_frame: Weak<WorldView>,
    neutral_at: Option<Instant>,
    neutral_frame: Weak<WorldView>,
    memory_frame: Option<Weak<[RememberedView]>>,
    probe: usage::Probe,
}

impl Chart {
    /// A freshly attached page has seen nothing yet.
    pub(super) fn reset(&mut self) {
        *self = Self::default();
    }

    // Capture progress, ownership and the local home marker also depend
    // on the most recently delivered status, not only the moving dots.
    pub(super) fn status(&mut self, bytes: usize, full: usize) {
        self.status_dirty = true;
        if let Some(traffic) = &mut self.probe.0 {
            traffic.status(bytes, full);
        }
    }

    pub(super) fn due(&self, now: Instant) -> bool {
        self.marks_at
            .is_none_or(|at| now.duration_since(at) >= MARKS_INTERVAL)
    }

    /// Ordered delivery lets us patch the last projection. On a failed
    /// post, resync all layers before attempting another incremental update.
    pub(super) fn send(
        &mut self,
        frame: &Arc<WorldView>,
        view: Option<[Vec2; 4]>,
        now: Instant,
        mut post: impl FnMut(&str) -> bool,
    ) {
        let Some(map) = frame.native_map.as_deref() else {
            return;
        };
        if !self.map_sent {
            if !post(&ground(map, frame).to_string()) {
                return;
            }
            self.map_sent = true;
        }
        let wire = self.update(frame, view, now);
        if let Some(message) = wire
            && !post(&message)
        {
            self.reset();
            self.map_sent = true;
        }
    }

    fn update(&mut self, frame: &Arc<WorldView>, view: Option<[Vec2; 4]>, now: Instant) -> Option<String> {
        let initial = self.marks_at.is_none();
        self.marks_at = Some(now);
        let view = view.map(|corners| std::array::from_fn(|i| tenth(corners[i / 2][i % 2])));
        let mut chart = Value::Null;
        let mut new_fog = None;
        if self.marks_frame.as_ptr() != Arc::as_ptr(frame) {
            self.marks_frame = Arc::downgrade(frame);
            // Corpses persist for several snapshots. Never interpret deselection,
            // a fog transition or a retreat into shelter as a death.
            if let Some(player) = frame.player_view.as_deref() {
                let seat = player.player_id;
                if let Some((previous, tick)) = self.loss_cursor
                    && previous == seat && tick < frame.tick && !frame.observing
                {
                    let losses = recent_losses(frame, seat, tick);
                    if !losses.is_empty() {
                        chart["fallen"] = json!({ "seat": seat, "at": losses });
                    }
                }
                self.loss_cursor = Some((seat, frame.tick));
            } else {
                self.loss_cursor = None;
            }
            self.marks
                .refresh(&mut self.scratch, marks(frame, false), &mut chart, "marks");
            if let Some(player) = frame.player_view.as_deref()
                && delta::fog(&mut self.fog, &player.fog, &mut chart)
            {
                new_fog = Some(self.fog.len());
            }
        }
        let sites_due = self
            .neutral_at
            .is_none_or(|at| now.duration_since(at) >= NEUTRAL_INTERVAL);
        if sites_due {
            self.neutral_at = Some(now);
            if self.neutral_frame.as_ptr() != Arc::as_ptr(frame) {
                self.neutral_frame = Arc::downgrade(frame);
                self.neutral
                    .refresh(&mut self.scratch, marks(frame, true), &mut chart, "neutral");
            }
            if self
                .memory_frame
                .as_ref()
                .is_none_or(|prev| !std::ptr::eq(prev.as_ptr(), Arc::as_ptr(&frame.remembered)))
            {
                self.memory_frame = Some(Arc::downgrade(&frame.remembered));
                let memory = frame
                    .remembered
                    .iter()
                    .flat_map(|r| [tenth(r.x), tenth(r.z), r.owner_id, r.model_index as i32]);
                self.memory
                    .refresh(&mut self.scratch, memory, &mut chart, "memory");
            }
        }
        let wire = if initial || self.status_dirty || view != self.view || !chart.is_null() {
            self.view = view;
            self.status_dirty = false;
            if initial {
                // Empty layers must also clear any previous data on recovery.
                for name in ["marks", "neutral", "memory"] {
                    if chart[name].is_null() {
                        chart[name] = json!([]);
                    }
                }
            }
            chart["type"] = "chart".into();
            chart["view"] = json!(view);
            Some(chart.to_string())
        } else {
            None
        };
        if let Some(traffic) = &mut self.probe.0 {
            let sites = sites_due.then_some((self.neutral.values.as_slice(), self.memory.values.as_slice()));
            let full = usage::full(&self.marks.values, view.as_ref(), new_fog, sites);
            traffic.sample(now, wire.as_ref().map_or(0, String::len), full);
        }
        wire
    }
}

/// Terrain and elevation one character per tile (pigment index; elevation in base 36), and the model
/// table the marks index into.
fn ground(map: &MapDocument, frame: &WorldView) -> Value {
    let terrain: String = map
        .terrain
        .iter()
        .map(|t| {
            let name = serde_json::to_value(t).ok();
            let index = TERRAIN
                .iter()
                .position(|n| name.as_ref().and_then(Value::as_str) == Some(n))
                .unwrap_or(0);
            char::from(b'0' + index as u8)
        })
        .collect();
    let elevation: String = map
        .elevation
        .iter()
        .map(|&e| char::from_digit(e.clamp(0, 35) as u32, 36).unwrap_or('0'))
        .collect();
    // Each tile's region (TASK-249 segment 3) in base 36, '.' outside every region; ids in region order.
    let territory = map.territory.as_ref();
    let regions: Option<String> = territory.map(|t| {
        t.tile_region_indices
            .iter()
            .map(|&i| {
                u32::try_from(i)
                    .ok()
                    .and_then(|i| char::from_digit(i, 36))
                    .unwrap_or('.')
            })
            .collect()
    });
    let region_ids: Option<Vec<&str>> = territory.map(|t| t.regions.iter().map(|r| r.id.as_str()).collect());
    json!({
        "type": "map", "name": map.name, "w": map.width, "h": map.height,
        "terrain": terrain, "elevation": elevation, "models": &*frame.model_ids,
        "regions": regions, "regionIds": region_ids,
    })
}

/// x, y (tenths of a tile), owner, radius (tenths), model index.
fn marks(frame: &WorldView, neutral: bool) -> impl Iterator<Item = i32> {
    frame
        .entities
        .iter()
        .filter(move |e| {
            (e.owner_id == GAIA) == neutral
                && e.hp_permille > 0
                && !matches!(e.look, ActorLook::Captive { .. })
        })
        .flat_map(|e| {
            [
                e.x / 100,
                e.y / 100,
                e.owner_id,
                e.radius_milli / 100,
                e.model_index as i32,
            ]
        })
}

fn recent_losses(frame: &WorldView, seat: i32, after: u32) -> Vec<[i32; 2]> {
    frame.entities.iter()
        .filter(|e| e.owner_id == seat && e.death_tick.is_some_and(|t| t > after && t <= frame.tick))
        .map(|e| [e.x / 100, e.y / 100])
        .collect()
}

fn tenth(value: f32) -> i32 {
    (value * 10.0).round() as i32
}

/// Where the corners of the camera's view meet the ground plane, in tiles; None while any corner looks
/// above the horizon.
pub(super) fn footprint(camera: &Camera, pose: &GlobalTransform) -> Option<[Vec2; 4]> {
    let rect = camera.logical_viewport_rect()?;
    let corners = [
        rect.min,
        Vec2::new(rect.max.x, rect.min.y),
        rect.max,
        Vec2::new(rect.min.x, rect.max.y),
    ];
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
