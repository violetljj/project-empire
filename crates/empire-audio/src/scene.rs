mod district;
mod pressure;
mod ranks;

use std::collections::BTreeSet;
use std::sync::Arc;
use std::time::Instant;

use bevy::math::Vec2;
use empire_host::runner::WorldView;

use crate::cues::{self, Accent, CueDeck, Mood};
use crate::events::{self, EventFrame, Signal};
use crate::probe::ControlWindow;
use crate::spatial::Listener;
use crate::voices::Voices;

pub(crate) struct Frame {
    pub previous: Arc<WorldView>,
    pub current: Arc<WorldView>,
    pub listener: Option<Listener>,
    pub session: u64,
    pub input_sounds: Vec<String>,
    pub reply: Option<&'static str>,
    pub now: Instant,
    pub measure: bool,
    /// The player's levels from the settings page, applied on top of the manifest's bus mix.
    pub settings: empire_client_core::PlayerSettings,
}

const BEDS: [(&str, f32, f32); 3] = [
    ("battle.light", 0.0, 4.0),
    ("battle.medium", 5.0, 14.0),
    ("battle.heavy", 20.0, 28.0),
];

#[derive(Default)]
pub(crate) struct Scene {
    session: Option<u64>,
    last: Option<Arc<WorldView>>,
    events: EventFrame,
    speech: crate::speech::Speech,
    clicks: pressure::Clicks,
    engagement: pressure::Engagement,
    work: BTreeSet<(&'static str, u32)>,
    intensity: f32,
    beds: [bool; 3],
    next_terrain: f64,
    terrain: crate::terrain::Landscape,
    district: district::District,
}

impl Scene {
    pub fn mix(
        &mut self,
        frame: Frame,
        voices: &mut Voices,
        score: &mut CueDeck,
        now: f64,
        dt: f32,
        mut stats: Option<&mut ControlWindow>,
    ) {
        if self.session != Some(frame.session) {
            // Let the lobby's launch gesture finish on first entry. Only a
            // replacement world (e.g. loading a save) has old field voices.
            if self.session.is_some() {
                voices.reset();
            }
            *self = Self {
                session: Some(frame.session),
                ..Default::default()
            };
            score.reset();
        }
        let view = &frame.current;
        let listener = frame.listener.map(|l| l.on_terrain(view));
        voices.watch_alarm(listener, view);
        // Compare successive *consumed* samples even if rendering skipped a sim publication.
        let changed = self
            .last
            .as_ref()
            .is_none_or(|last| (last.tick, last.paused) != (view.tick, view.paused));
        let mut accent = None;
        // Input still responds when the simulation tick is paused or unchanged.
        for name in &frame.input_sounds {
            if let Some(stats) = &mut stats {
                stats.event(name);
            }
            voices.shot(name, self.clicks.gain(name, now), 0.0);
        }
        if changed {
            let previous = self.last.as_deref().unwrap_or(&frame.previous);
            events::derive(previous, view, &mut self.events);
            self.district.observe(previous, view, &mut self.events);
            if let Some(call) = events::warning::first(self.last.as_deref(), view) {
                self.events.shots.push(call);
            }
            let distance = |s: &Signal| {
                s.at.zip(listener)
                    .map_or(-1.0, |(at, listener)| listener.distance(at))
            };
            self.events
                .shots
                .sort_unstable_by(|a, b| distance(a).total_cmp(&distance(b)));
            let mut ranks = ranks::Ranks::default();
            for signal in &self.events.shots {
                if let Some(stats) = &mut stats {
                    stats.event(signal.id);
                }
                match signal.id {
                    // The nearest audible column tracks its approach and
                    // falls silent at contact, rather than ringing from spawn.
                    "formation.charge" => continue,
                    "alert.under_attack" => {
                        voices.ring(listener, previous, view, signal.source);
                        continue;
                    }
                    "match.victory" => accent = Some(Accent::Victory),
                    "match.defeat" => accent = Some(Accent::Defeat),
                    "age.up" if accent.is_none() => accent = Some(Accent::AgeUp),
                    _ => {}
                }
                let mix = match signal.at {
                    None => Some((1.0, 0.0)),
                    Some(at) if signal.id == events::warning::CALL => {
                        Some((1.0, listener.map_or(0., |l| l.own_bearing(at))))
                    }
                    Some(at)
                        if signal.id.starts_with("building.destroyed")
                            || signal.id == "impact.ram" =>
                    {
                        listener.and_then(|l| l.collapse(at))
                    }
                    Some(at) => listener.and_then(|l| l.point(at)),
                };
                if let Some((gain, pan)) = mix
                    && !ranks.push(signal.id, gain, pan)
                {
                    voices.shot(signal.id, gain, pan);
                }
            }
            ranks.sound(voices);
            if let Some(stats) = &mut stats {
                let current: BTreeSet<_> =
                    self.events.loops.iter().map(|s| (s.id, s.source)).collect();
                for (id, _) in current.difference(&self.work) {
                    stats.event(id);
                }
                self.work = current;
            }
            self.last = Some(Arc::clone(view));
        }

        let shots = if changed { &self.events.shots[..] } else { &[] };
        if let Some(line) = self.speech.choose(view, shots, frame.reply, now) {
            if let Some(stats) = &mut stats {
                stats.event(line);
            }
            voices.shot(line, 1.0, 0.0);
        }
        if let Some(listener) = listener {
            self.battlefield(listener, voices, view, dt, stats);
            if score.has_ambience() && now >= self.next_terrain {
                self.terrain = crate::terrain::terrain_mix(
                    view,
                    &self.events.bells,
                    |at| listener.screen(at),
                    |p| listener.ground(p),
                    |id| self.district.bustle(id, view.tick),
                );
                self.next_terrain = now + 0.25;
                // Optional review trace. These are the seat-filtered targets,
                // not a replacement for observing the actual smoothed mix.
                bevy::log::trace!(
                    target: "empire_audio::playback",
                    tick = view.tick,
                    land = ?self.terrain.weights,
                    town_pan = self.terrain.town_pan,
                    work = self.events.loops.len(),
                    fighters = self.events.own_fighters,
                    "soundscape"
                );
            }
        } else {
            self.intensity = 0.0;
            self.beds.fill(false);
            self.terrain = Default::default();
            self.next_terrain = 0.0;
        }
        let mood = if view.player_view.is_none() {
            Mood::Menu
        } else {
            let withdrawing = view.withdrawal.values().any(|state| state.withdrawing);
            self.engagement.mood(
                &self.events,
                withdrawing,
                if view.paused { 0.0 } else { dt },
            )
        };
        score.update(voices, dt, cues::cue_civ(view), mood, accent, self.terrain);
    }

    fn battlefield(
        &mut self,
        listener: Listener,
        voices: &mut Voices,
        view: &WorldView,
        dt: f32,
        mut stats: Option<&mut ControlWindow>,
    ) {
        let paused = view.paused;
        if !paused {
            if let Some((gain, pan)) = ranks::charging(view, listener) {
                voices.effect_loop("formation.charge", 0, gain, pan);
            }
            self.events.loops.sort_unstable_by(|a, b| {
                let distance = |s: &Signal| s.at.map_or(f32::MAX, |at| listener.distance(at));
                distance(a).total_cmp(&distance(b))
            });
            for signal in &self.events.loops {
                if let Some((gain, pan)) = signal.at.and_then(|at| listener.point(at)) {
                    let bustle = self.district.bustle(signal.source, view.tick);
                    let output = if view.city_entities.get(&signal.source).is_some_and(|c| {
                        c.output == Some(empire_contracts::generated::WorkplaceOutput::Slowed)
                    }) {
                        0.55
                    } else {
                        1.
                    };
                    voices.effect_loop(
                        signal.id,
                        signal.source,
                        gain * output * (0.35 + 0.65 * bustle),
                        pan,
                    );
                }
            }
        }
        let mut fighters = 0.0;
        let mut center = Vec2::ZERO;
        if !paused {
            for at in self
                .events
                .fighters
                .iter()
                .filter_map(|&at| listener.screen(at))
            {
                fighters += 1.0;
                center += at;
            }
        }
        // Faster attack than release keeps a regiment's brief animation gaps out of the mix.
        let rate = if fighters > self.intensity { 4.5 } else { 1.4 };
        self.intensity += (fighters - self.intensity) * (1.0 - (-dt * rate).exp());
        let pan = 0.45 * center.x / fighters.max(1.0);
        for (i, (id, threshold, width)) in BEDS.iter().copied().enumerate() {
            // Exchange layers instead of stacking three full-volume recordings on top
            // of the positional impacts, announcements and order acknowledgements.
            let incoming = BEDS.get(i + 1).map_or(0.0, |&(_, start, range)| {
                ((self.intensity - start) / range).clamp(0.0, 1.0)
            });
            let gain =
                ((self.intensity - threshold) / width).clamp(0.0, 1.0) * (1.0 - 0.78 * incoming);
            let active = gain > 0.035;
            if active {
                voices.effect_loop(id, 0, gain, pan);
                if !self.beds[i]
                    && let Some(stats) = &mut stats
                {
                    stats.event(id);
                }
            }
            self.beds[i] = active;
        }
    }
}
