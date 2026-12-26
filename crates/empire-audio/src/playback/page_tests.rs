use super::*;
use crate::voices::playback::Playback;
use std::{error::Error, time::Duration};

#[test]
fn a_late_page_never_swaps_speakers_or_skips_a_sample() {
    let (queue, ready) = sync_channel(1);
    let (spare, reuse) = sync_channel(1);
    let supply = Supply {
        ready,
        spare,
        current: None,
        silence_right: false,
    };
    let level = Arc::new(Level::default());
    level.set(1., 0.);
    let mut voice = Playback::new(Clip::silent_frame(), level.clone(), 1., false, None, None);
    voice.supply = Some(supply);
    assert_eq!([voice.next(), voice.next()], [Some(0.); 2]); // mono prefix
    assert_eq!(voice.next(), Some(0.));
    queue.try_send(vec![8192]).unwrap();
    assert_eq!(voice.next(), Some(0.)); // finish the pair even though the page arrived
    assert_eq!(level.starved.load(Relaxed), 1);
    queue.try_send(vec![16384]).expect_err("bounded");
    assert_eq!([voice.next(), voice.next()], [Some(0.25); 2]);
    queue.try_send(vec![-16384]).unwrap();
    drop(queue);
    assert_eq!([voice.next(), voice.next()], [Some(-0.5); 2]);
    assert_eq!(reuse.try_recv().unwrap(), [8192]);
    assert_eq!(voice.next(), None);
}

#[test]
fn a_short_loop_stays_in_the_cached_prefix_and_stops_at_the_exact_sample() {
    let level = Arc::new(Level::default());
    level.set(1., 0.);
    let clip = Arc::new(Clip {
        samples: Box::new([0, 4096, 8192, 16384, 0, 0]),
        channels: 2,
        tail: None,
    });
    let mut voice = Playback::cue(clip, level.clone(), true, Some(1), Some(2)).unwrap();
    let out: Vec<_> = voice.by_ref().take(6).collect();
    assert_eq!(out, [0., 0.125, 0.25, 0.5, 0.25, 0.5]);
    level.done.store(true, Relaxed);
    assert_eq!(voice.next(), None);
}

// Drain faster than real time without making callback scheduling part of
// the equality oracle. Compare all frames and cross at least two blocks
// of the real loop, not just headers, durations or peaks.
fn compare(
    clip: &Arc<Clip>,
    full: &Clip,
    looping: bool,
    start: Option<u64>,
    end: Option<u64>,
) -> Result<(), Box<dyn Error>> {
    let ch = clip.channels;
    let level = Arc::new(Level::default());
    let Some(pages) = open(clip, &level, looping, start, end)? else {
        assert_eq!(clip.samples.len(), full.samples.len());
        return Ok(());
    };
    let frames = full.samples.len() / ch;
    let limit = if looping {
        end.filter(|&n| n > 0 && n <= frames as u64)
            .map_or(frames, |n| n as usize)
    } else {
        frames
    };
    let restart = start.filter(|&n| n < limit as u64).unwrap_or(0) as usize;
    let mut cursor = HEAD;
    let mut remaining = limit - cursor + if looping { FRAMES * 2 } else { 0 };
    let wait = Duration::from_secs(15);
    while remaining != 0 {
        let page = pages.ready.recv_timeout(wait)?;
        assert!(!page.is_empty() && page.len().is_multiple_of(ch));
        let mut offset = 0;
        let delivered = (page.len() / ch).min(remaining);
        while offset < delivered {
            if cursor == limit {
                assert!(looping);
                cursor = restart;
            }
            let n = (delivered - offset).min(limit - cursor);
            assert!(
                page[offset * ch..(offset + n) * ch]
                    == full.samples[cursor * ch..(cursor + n) * ch],
                "PCM difference at or after frame {cursor}"
            );
            offset += n;
            cursor += n;
        }
        assert!(looping || delivered * ch == page.len());
        remaining -= delivered;
        let _ = pages.spare.try_send(page);
    }
    if !looping {
        assert_eq!(
            pages.ready.recv_timeout(wait),
            Err(std::sync::mpsc::RecvTimeoutError::Disconnected)
        );
    }
    level.done.store(true, Relaxed);
    Ok(())
}

#[test]
#[ignore = "full local desktop cue sheet and decoded loop boundaries"]
fn every_cue_matches_resident_pcm() -> Result<(), Box<dyn Error>> {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../empire-client/assets/audio");
    let sheet: serde_json::Value =
        serde_json::from_slice(&std::fs::read(root.join("music/cues.json"))?)?;
    let cues = sheet["cues"].as_array().ok_or("no cues")?;
    let (mut streamed, mut loops, mut samples, mut cache) = (0, 0, 0usize, 0usize);
    for row in cues {
        let path = root.join(row["file"].as_str().ok_or("missing cue")?);
        let full = Clip::read(&path)?;
        let clip = load(&path)?;
        assert_eq!(full.channels, clip.channels);
        assert!(
            *clip.samples == full.samples[..clip.samples.len()],
            "prefix: {path:?}"
        );
        let looping = row["loop"].as_bool().unwrap_or(false);
        let (start, end) = (
            row["loopStartSample"].as_u64(),
            row["loopEndSample"].as_u64(),
        );
        compare(&clip, &full, looping, start, end)?;
        if let Some(track) = &clip.tail {
            if streamed == 0 {
                // Reuse the same handle after the prepared decoder is gone.
                compare(&clip, &full, false, None, None)?;
                compare(
                    &clip,
                    &full,
                    true,
                    Some(HEAD as u64 + 3),
                    Some(HEAD as u64 + 10),
                )?;
                compare(&clip, &full, true, Some(100), Some(HEAD as u64 + 163))?;
            }
            streamed += 1;
            cache += track.bytes.len();
        }
        samples += full.samples.len();
        cache += clip.samples.len() * 2;
        loops += usize::from(looping);
    }
    assert!(streamed > 0 && loops > 0);
    eprintln!(
        "cue equivalence: files={} streamed={streamed} loops={loops} pcm_samples={samples} compressed_and_heads={cache}",
        cues.len()
    );
    Ok(())
}
