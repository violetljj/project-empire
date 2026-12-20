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
    assert!(voices.mixer.set(mixer).is_ok());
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
    voices
        .start_cue("song", false, true, None, None, 0.7)
        .unwrap();
    voices.shot("select", 1., 0.);
    voices.end();
    assert!(voices.duck < 0.5);
    assert_eq!(voices.gain(&voices.active[1]), 0.7);
    assert_eq!(voices.gain(&voices.active[2]), 1.);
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
    assert!(voices.mixer.set(mixer).is_ok());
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
