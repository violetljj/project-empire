//! Long score and ambience voices. Retain the original compressed bytes,
//! four seconds of PCM for instant starts and a bounded read-ahead window.
//! No file access, seeking, decoding or blocking waits in the device callback.
use super::{Clip, Decoder, HZ, Level, RATE, Source};
use std::{
    io::Cursor,
    path::Path,
    sync::{
        Arc, Mutex,
        atomic::Ordering::Relaxed,
        mpsc::{Receiver, SyncSender, TryRecvError, sync_channel},
    },
};

const HEAD: usize = 4 * RATE as usize;
const FRAMES: usize = RATE as usize / 4;
const AHEAD: usize = 16;
type Reader = Decoder<Cursor<Arc<[u8]>>>;
type Page = Vec<i16>;

pub(super) struct Track {
    bytes: Arc<[u8]>,
    // The loader already reached HEAD. Move its decoder to the first
    // consumer rather than decoding that prefix twice. Only workers lock.
    first: Mutex<Option<Reader>>,
}

fn reader(bytes: &Arc<[u8]>) -> Result<Reader, String> {
    Decoder::try_from(Cursor::new(bytes.clone())).map_err(|e| e.to_string())
}

fn sample(s: f32) -> i16 {
    (s * 32768.) as i16
}

pub(super) fn load(path: &Path) -> Result<Arc<Clip>, String> {
    let bytes: Arc<[u8]> = std::fs::read(path).map_err(|e| e.to_string())?.into();
    let mut decoder = reader(&bytes)?;
    let channels = usize::from(decoder.channels().get());
    if decoder.sample_rate() != HZ || !(1..=2).contains(&channels) {
        return Err("expected 48 kHz mono/stereo Ogg".into());
    }
    let samples: Box<[i16]> = decoder.by_ref().take(HEAD * channels).map(sample).collect();
    if samples.is_empty() || !samples.len().is_multiple_of(channels) {
        return Err("incomplete PCM frames".into());
    }
    let tail = (samples.len() == HEAD * channels).then(|| {
        Box::new(Track {
            bytes,
            first: Mutex::new(Some(decoder)),
        })
    });
    Ok(Arc::new(Clip {
        samples,
        channels,
        tail,
    }))
}

pub(super) struct Supply {
    ready: Receiver<Page>,
    spare: SyncSender<Page>,
    current: Option<Page>,
    silence_right: bool,
}

impl Supply {
    pub(super) fn current(&self) -> Option<&[i16]> {
        self.current.as_deref()
    }

    // Called between stereo frames only. A late worker cannot shift a
    // right sample into the left speaker or advance the music clock.
    pub(super) fn advance(&mut self, level: &Level) -> Option<usize> {
        if self.silence_right {
            self.silence_right = false;
            return Some(0);
        }
        match self.ready.try_recv() {
            Ok(page) => {
                let n = page.len();
                if let Some(used) = self.current.replace(page) {
                    let _ = self.spare.try_send(used);
                }
                Some(n)
            }
            Err(TryRecvError::Empty) => {
                self.silence_right = true;
                level.starved.fetch_add(1, Relaxed);
                Some(0)
            }
            Err(TryRecvError::Disconnected) => None,
        }
    }
}

pub(super) fn open(
    clip: &Arc<Clip>,
    level: &Arc<Level>,
    looping: bool,
    start: Option<u64>,
    end: Option<u64>,
) -> std::io::Result<Option<Supply>> {
    let limit = if looping {
        end.and_then(|n| usize::try_from(n).ok())
            .filter(|&n| n > 0)
            .unwrap_or(usize::MAX)
    } else {
        usize::MAX
    };
    if clip.tail.is_none() || limit <= HEAD {
        return Ok(None);
    }
    let restart = looping.then(|| start.and_then(|n| usize::try_from(n).ok()).unwrap_or(0));
    let clip = clip.clone();
    let level = level.clone();
    let (queue, ready) = sync_channel(AHEAD);
    let (spare, reuse) = sync_channel(AHEAD + 2);
    let producer = Producer {
        queue,
        reuse,
        level,
    };
    std::thread::Builder::new()
        .name("empire-cue".into())
        .spawn(move || {
            if let Err(error) = producer.run(&clip, limit, restart) {
                bevy::log::warn!("audio: cannot continue cue ({error})");
            }
        })?;
    Ok(Some(Supply {
        ready,
        spare,
        current: None,
        silence_right: false,
    }))
}

struct Producer {
    queue: SyncSender<Page>,
    reuse: Receiver<Page>,
    level: Arc<Level>,
}

impl Producer {
    fn page(&self, channels: usize) -> Page {
        let mut page = self
            .reuse
            .try_recv()
            .unwrap_or_else(|_| Page::with_capacity(FRAMES * channels));
        page.clear();
        page
    }

    fn run(&self, clip: &Clip, limit: usize, restart: Option<usize>) -> Result<(), String> {
        let track = clip.tail.as_ref().ok_or("missing compressed cue")?;
        let mut first = track
            .first
            .lock()
            .map_err(|_| "unavailable decoder")?
            .take();
        let ch = clip.channels;
        let mut from = HEAD;
        loop {
            if self.level.done.load(Relaxed) {
                return Ok(());
            }
            let mut decoder = if let Some(loaded) = first.take() {
                loaded
            } else {
                // Restart on an exact frame, not an approximate Vorbis seek.
                let mut fresh = reader(&track.bytes)?;
                let mut skip = from;
                while skip != 0 {
                    if self.level.done.load(Relaxed) {
                        return Ok(());
                    }
                    let frames = skip.min(FRAMES);
                    if fresh.nth(frames * ch - 1).is_none() {
                        return Err("incomplete loop prefix".into());
                    }
                    skip -= frames;
                }
                fresh
            };
            let mut frame = from;
            while frame < limit && !self.level.done.load(Relaxed) {
                let mut page = self.page(ch);
                let count = (limit - frame).min(FRAMES) * ch;
                page.extend(decoder.by_ref().take(count).map(sample));
                if page.is_empty() {
                    break;
                }
                if !page.len().is_multiple_of(ch) {
                    return Err("truncated stereo cue".into());
                }
                frame += page.len() / ch;
                let last = page.len() < count;
                // Only this worker can wait. Closing the voice disconnects
                // both queues, even on a device reset or a full buffer.
                if Some(from) == restart
                    && from != 0
                    && frame - from <= FRAMES
                    && (last || frame == limit)
                {
                    // A custom cue may loop over just a few frames. Never
                    // re-decode an entire song per turn of that tiny loop.
                    return self.repeat(&page, ch);
                }
                if self.queue.send(page).is_err() {
                    return Ok(());
                }
                if last {
                    break;
                }
            }
            let Some(begin) = restart else { return Ok(()) };
            from = if begin < frame { begin } else { 0 };
        }
    }

    fn repeat(&self, phrase: &[i16], channels: usize) -> Result<(), String> {
        let mut samples = phrase.iter().copied().cycle();
        while !self.level.done.load(Relaxed) {
            let mut page = self.page(channels);
            page.extend(samples.by_ref().take(FRAMES * channels));
            if self.queue.send(page).is_err() {
                break;
            }
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "page_tests.rs"]
mod tests;
