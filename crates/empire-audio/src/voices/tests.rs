use super::*;

fn event(cat: &str, max_instances: usize, cooldown_ms: u32) -> Event {
    Event {
        variants: vec![],
        volume: 1.,
        pitch_jitter: 0.,
        bus: "sfx".into(),
        looping: false,
        max_instances,
        cooldown_ms,
        category: cat.into(),
        samples: vec![Clip::silent_frame()],
        next_variant: 0,
        next_play: 0.,
    }
}

#[test]
fn attack_keeps_its_onset_and_loading_cancels_a_delayed_rally() {
    use crate::events::warning::CALL;
    use std::time::Duration;

    let mut call = event("alert", 1, 0);
    call.samples = vec![playback::rally_call()];
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [("alert".into(), 2)].into(),
            events: [(CALL.into(), call)].into(),
            ..Default::default()
        },
    );
    let (mixer, mut output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48_000).unwrap(),
    );
    voices.mixer = Some(mixer);
    // Match OutputStream: the mixer returns None on an empty channel. Still
    // clock both channels until the next source starts on a stereo boundary.
    let mut output = std::iter::repeat_with(|| output.next().unwrap_or(0.));
    voices.begin(1.);
    assert!(voices.alarm_gap(CALL).is_zero());
    voices.last_bell = Some(voices.now);
    assert!(voices.alarm_gap("alert.under_attack").is_zero());
    assert_eq!(voices.alarm_gap(CALL), Duration::from_millis(115));
    voices.begin(1.055);
    assert_eq!(voices.alarm_gap(CALL), Duration::from_millis(60));
    voices.shot(CALL, 1., 0.);
    assert_eq!(voices.active_count(), 1);
    assert!(output.by_ref().take(2000).all(|x| x == 0.));
    voices.reset();
    assert!(voices.alarm_gap(CALL).is_zero());
    assert!(output.by_ref().take(8000).all(|x| x == 0.));
    voices.last_bell = Some(1.);
    voices.begin(1.12);
    assert!(voices.alarm_gap(CALL).is_zero());
    voices.shot(CALL, 1., 0.);
    assert!(output.take(2000).any(|x| x.abs() > 0.001));
}

#[test]
fn only_audible_orders_voices_and_alerts_request_music_focus() {
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [
                ("ui".into(), 2),
                ("voice".into(), 1),
                ("alert".into(), 1),
                ("music".into(), 1),
            ]
            .into(),
            events: [
                ("ui.click".into(), event("ui", 1, 0)),
                ("order.move".into(), event("ui", 1, 0)),
                (
                    "select".into(),
                    Event {
                        bus: "voice".into(),
                        ..event("voice", 1, 0)
                    },
                ),
                ("alarm".into(), event("alert", 1, 0)),
            ]
            .into(),
            ..Default::default()
        },
    );
    let (mixer, _output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48_000).unwrap(),
    );
    voices.mixer = Some(mixer);
    voices.begin(1.);
    voices.shot("ui.click", 1., 0.);
    voices.shot("order.move", 0., 0.);
    assert!(!voices.foreground_active());
    for name in ["select", "order.move", "alarm"] {
        voices.reset();
        voices.shot(name, 1., 0.);
        assert!(voices.foreground_active());
        voices.settings.effects = 0.;
        assert!(!voices.foreground_active());
        voices.settings.effects = 1.;
    }
    voices
        .cues
        .insert("song".into(), CachedCue::Ready(Clip::silent_frame(), 1.));
    let song = voices
        .start_cue("song", false, true, None, None, 0.7)
        .unwrap();
    assert_eq!(voices.ending_bed(song), 0.5);
    voices.settings.reduced_effects = true;
    voices.settings.music = 0.5;
    assert_eq!(voices.ending_bed(song), 0.75);
    voices.settings.music = 0.;
    assert_eq!(voices.ending_bed(song), 1.);
    voices.settings.music = 1.;
    voices.shot("ui.preview.ambience", 1., 0.);
    assert_eq!(voices.ending_bed(song), 1.);
    voices.shot("ui.preview.end", 1., 0.);
    voices.shot("select", 1., 0.);
    voices.end();
    assert!(voices.duck < 0.5);
    assert_eq!(voices.gain(&voices.active[1]), 0.7);
    assert_eq!(voices.gain(&voices.active[2]), 1.);
    voices.stop_cue(song);
    assert_eq!(voices.ending_bed(song), 1.);
}

#[test]
fn a_second_audition_ignores_command_cooldown_but_not_the_players_volume() {
    let mut call = event("speech", 1, 4400);
    call.bus = "voice".into();
    call.samples.push(Clip::silent_frame());
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [("speech".into(), 1), ("alert".into(), 1)].into(),
            events: [
                ("say.select.foot".into(), call),
                ("alarm".into(), event("alert", 1, 0)),
            ]
            .into(),
            ..Default::default()
        },
    );
    let (mixer, _output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48_000).unwrap(),
    );
    voices.mixer = Some(mixer);
    voices.begin(1.);
    voices.settings.voice = 0.;
    voices.shot("ui.preview.voice", 1., 0.);
    let first = voices.active[0].level.clone();
    assert_eq!(voices.gain(&voices.active[0]), 0.);
    voices.shot("ui.preview.music", 1., 0.);
    assert!(first.done.load(Relaxed));
    assert!(voices.active.is_empty());
    // Even an immediate real order must still have the first take available.
    voices.shot("ui.preview.end", 1., 0.);
    voices.settings.voice = 0.5;
    voices.shot("say.select.foot", 1., 0.);
    let real = voices.active[0].level.clone();
    let note = &voices.manifest.events["say.select.foot"];
    assert_eq!(note.next_variant, 1);
    let until = note.next_play;
    voices.begin(2.2);
    voices.shot("ui.preview.voice", 1., 0.);
    assert_eq!(voices.active_count(), 2);
    assert_eq!(voices.gain(&voices.active[1]), 0.5);
    let note = &voices.manifest.events["say.select.foot"];
    assert_eq!((note.next_variant, note.next_play), (1, until));
    voices.shot("alarm", 1., 0.);
    assert_eq!(voices.gain(&voices.active[2]), 1.);
    voices.shot("ui.preview.end", 1., 0.);
    assert!(!real.done.load(Relaxed));
    assert_eq!(voices.active_count(), 2);
    voices.shot("ui.preview.voice", 1., 0.);
    voices.begin(5.3);
    assert_eq!(voices.active_count(), 2);
    assert!(voices.audition.is_none());
}

#[test]
fn preview_yields_the_last_slot_to_battle_and_never_takes_it_back() {
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [("combat".into(), 32), ("work".into(), 1)].into(),
            events: [
                ("hit".into(), event("combat", 32, 0)),
                ("building.beam".into(), event("work", 1, 1160)),
            ]
            .into(),
            ..Default::default()
        },
    );
    let (mixer, _output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48_000).unwrap(),
    );
    voices.mixer = Some(mixer);
    voices.begin(1.);
    voices.shot("ui.preview.sfx", 1., 0.);
    let preview = voices.active[0].level.clone();
    for _ in 0..MAX_VOICES {
        voices.shot("hit", 1., 0.);
    }
    assert!(preview.done.load(Relaxed));
    voices.shot("ui.preview.sfx", 1., 0.);
    assert_eq!(voices.active_count(), MAX_VOICES);
    assert!(voices.active.iter().all(|v| v.event == "hit"));
    assert!(voices.audition.is_none());
}

#[test]
fn bursts_respect_all_voice_budgets_and_cooldown() {
    let manifest = Manifest {
        category_caps: [("combat".into(), 31), ("city".into(), 3)].into(),
        events: [
            ("hit".into(), event("combat", 40, 5)),
            ("complete".into(), event("city", 1, 0)),
            ("destroyed".into(), event("city", 2, 0)),
        ]
        .into(),
        ..Default::default()
    };
    let mut voices = Voices::from_manifest(Path::new("."), manifest);
    let (mixer, _unplayed_samples) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48_000).unwrap(),
    );
    voices.mixer = Some(mixer);
    for n in 0..32 {
        voices.begin(f64::from(n));
        voices.shot("hit", 1., 0.);
        voices.shot("hit", 1., 0.);
    }
    assert_eq!(voices.active_count(), 31);
    assert_eq!(voices.limited["combat"], 33);
    voices.shot("complete", 1., 0.);
    voices.shot("complete", 1., 0.);
    voices.shot("destroyed", 1., 0.);
    assert_eq!(voices.peak, MAX_VOICES);
    assert_eq!(voices.limited["city"], 2);
    voices.reset();
    assert_eq!(voices.active_count(), 0);
}

#[test]
fn two_wheel_cues_cannot_silence_loading_and_payment() {
    let ids = [
        "street.axle",
        "street.freight",
        "street.receipt",
        "street.lading",
    ];
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [("street".into(), 2)].into(),
            events: ids.map(|id| (id.into(), event("street", 1, 700))).into(),
            ..Default::default()
        },
    );
    let (mixer, _output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48000).unwrap(),
    );
    voices.mixer = Some(mixer);
    voices.begin(1.);
    voices.shot("street.axle", 0.25, 0.);
    voices.shot("street.freight", 0.35, 0.);
    voices.shot("street.receipt", 1., 0.);
    voices.shot("street.receipt", 1., 0.);
    assert_eq!(voices.active_count(), 2);
    assert!(voices.active.iter().any(|v| v.event == "street.freight"));
    voices.shot("street.lading", 0.8, 0.);
    assert_eq!(voices.active_count(), 2);
    assert!(voices.active.iter().any(|v| v.event == "street.receipt"));
    assert!(voices.active.iter().any(|v| v.event == "street.lading"));
}

#[test]
fn rank_and_charge_respect_caps_and_muted_impacts_cannot_dip_the_bed() {
    let mut voices = Voices::from_manifest(
        Path::new("."),
        Manifest {
            category_caps: [("combat".into(), 2), ("formation".into(), 2)].into(),
            events: [
                ("weapon.bow".into(), event("combat", 2, 180)),
                ("formation.brace".into(), event("formation", 1, 0)),
                ("formation.charge".into(), event("formation", 1, 0)),
                ("formation.charge_blocked".into(), event("formation", 1, 0)),
            ]
            .into(),
            ..Default::default()
        },
    );
    let (mixer, _output) = rodio::mixer::mixer(
        rodio::ChannelCount::new(2).unwrap(),
        rodio::SampleRate::new(48000).unwrap(),
    );
    voices.mixer = Some(mixer);
    voices.begin(1.);
    voices.rank("weapon.bow", 0.83, 0., 4, 0.9);
    voices.shot("weapon.bow", 1., 0.);
    assert_eq!(voices.active_count(), 1);
    assert_eq!(voices.limited["combat"], 1);
    voices.shot("formation.brace", 1., 0.);
    voices.effect_loop("formation.charge", 0, 1., 0.03);
    assert_eq!(voices.active_count(), 3);
    voices.end();
    voices.begin(1.05);
    voices.effect_loop("formation.charge", 0, 1., 0.4);
    assert_eq!(voices.active[2].pan, 0.4);
    voices.shot("formation.charge_blocked", 1., 0.);
    voices.settings.effects = 0.;
    voices.end();
    assert_eq!(voices.impact, 0.);
    assert_eq!(voices.active_count(), 3);
    voices.begin(1.10);
    voices.settings.effects = 1.;
    voices.end();
    assert_eq!(voices.active_count(), 2);
    assert!(voices.impact > 0.5);
    voices.reset();
    assert_eq!(voices.impact, 0.);
}
