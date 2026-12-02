use super::*;

#[test]
fn bursts_respect_all_voice_budgets_and_cooldown() {
    let event = |cat: &str, max_instances, cooldown_ms| Event {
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
    };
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
