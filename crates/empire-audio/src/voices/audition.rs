//! The explicit settings sample borrows one *spare* mixer slot. It neither
//! consumes a gameplay variation/cooldown nor interrupts an existing voice.

use super::{Arc, Level, MAX_VOICES, Playback, Voice, Voices};

const SAMPLE: &str = "audition";

impl Voices {
    pub(super) fn preview(&mut self, id: &str) {
        let (bus, source) = match id {
            "ui.preview.sfx" => ("sfx", Some("building.beam")),
            "ui.preview.voice" => ("voice", Some("say.select.foot")),
            "ui.preview.ui" => ("ui", Some("ui.page")),
            "ui.preview.music" => ("music", None),
            "ui.preview.ambience" => ("ambience", None),
            "ui.preview.end" => return self.stop_preview(),
            _ => return,
        };
        self.stop_preview();
        let until = self.now + 3.;
        let Some(name) = source else {
            // Let the actual music or landscape continue where it was.
            self.audition = Some((bus, until));
            return;
        };
        if self.active.len() >= MAX_VOICES || !self.output_ready() {
            return;
        }
        let Some(event) = self.manifest.events.get(name).filter(|e| e.bus == bus) else {
            return;
        };
        // Use the same take and pitch for each A/B volume comparison. Keep
        // all user gains (including zero), without advancing the real event.
        let Some(clip) = event.samples.first() else {
            return;
        };
        self.audition = Some((bus, until));
        let level = Arc::new(Level::default());
        let sound = Playback::new(clip.clone(), level.clone(), 1., false, None, None);
        let voice = Voice {
            handle: self.sequence,
            event: id.into(),
            source: None,
            touched: true,
            category: SAMPLE.into(),
            bus: bus.into(),
            gain: event.volume,
            pan: 0.,
            level,
        };
        self.play(voice, sound);
    }

    pub(super) fn stop_preview(&mut self) {
        if self.audition.take().is_some() {
            self.active.retain(|v| v.category != SAMPLE);
        }
    }

    /// A real cue always has priority over a transient preview. If a full
    /// mixer has only real voices, leave normal admission policy in charge.
    pub(super) fn slot_for_scene(&mut self) -> bool {
        if self.active.len() >= MAX_VOICES && self.active.iter().any(|v| v.category == SAMPLE) {
            self.stop_preview();
        }
        self.active.len() < MAX_VOICES
    }
}
