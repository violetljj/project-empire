//! Opt-in QA tap, after all Empire voices have been mixed. No device or
//! microphone input. Never open a second audio stream or block the callback.
use std::{
    fs::OpenOptions,
    io::{self, Seek, SeekFrom, Write},
    path::PathBuf,
    sync::mpsc::{Receiver, SyncSender, sync_channel},
    time::{SystemTime, UNIX_EPOCH},
};

const RATE: u32 = super::RATE;
const BLOCKS: usize = 50;
const SAMPLES: usize = RATE as usize * 2 / BLOCKS;
type Block = [f32; SAMPLES];

pub(super) struct Tap {
    tx: SyncSender<Block>,
    block: Box<Block>,
    at: usize,
    remaining: usize,
}

impl Tap {
    pub(super) fn configured(generation: u32) -> Option<Self> {
        let path = PathBuf::from(std::env::var_os("EMPIRE_MIX_CAPTURE")?);
        if !path.is_absolute()
            || path
                .extension()
                .is_none_or(|ext| !ext.eq_ignore_ascii_case("wav"))
        {
            eprintln!("EMPIRE_MIX_CAPTURE expects a new absolute .wav file");
            return None;
        }
        // A disconnected device ends a take. Never splice disjoint clocks or
        // create an unbounded number of files on a flapping driver.
        let path = match generation {
            0 => path,
            1 => path.with_extension("resumed.wav"),
            _ => return None,
        };
        let seconds = std::env::var("EMPIRE_MIX_SECONDS")
            .ok()
            .and_then(|v| v.parse::<usize>().ok())
            .unwrap_or(35)
            .clamp(1, 240);
        // 1.28 seconds of headroom. Slower storage cannot stall playback.
        let (tx, rx) = sync_channel(64);
        let start = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_millis();
        let spawn = std::thread::Builder::new().name("empire-mix-qa".into()).spawn(move || {
            let write = || -> io::Result<()> {
                let mut out = OpenOptions::new().write(true).create_new(true).open(&path)?;
                eprintln!("EMPIRE_MIX_START epochMs={start} rate={RATE} seconds={seconds} segment={generation}");
                let (count, peak, clipped) = drain(&mut out, rx)?;
                eprintln!("EMPIRE_MIX_END frames={} peak={peak:.5} clippedSamples={clipped} complete={} segment={generation}",
                    count * SAMPLES / 2, count == seconds * BLOCKS);
                Ok(())
            };
            if let Err(error) = write() {
                eprintln!("Empire mix capture failed: {error}");
            }
        });
        if let Err(error) = spawn {
            eprintln!("Empire mix worker unavailable: {error}");
            return None;
        }
        Some(Self {
            tx,
            block: Box::new([0.; SAMPLES]),
            at: 0,
            remaining: seconds * BLOCKS,
        })
    }

    #[inline]
    pub(super) fn sample(&mut self, value: f32) -> bool {
        self.block[self.at] = value;
        self.at += 1;
        if self.at != SAMPLES {
            return true;
        }
        self.at = 0;
        self.remaining -= 1;
        // Stop rather than silently splice discontinuous audio.
        self.tx.try_send(*self.block).is_ok() && self.remaining > 0
    }
}

fn header(out: &mut impl Write, blocks: usize) -> io::Result<()> {
    let bytes = (blocks * SAMPLES * 2) as u32;
    out.write_all(b"RIFF")?;
    out.write_all(&(bytes + 36).to_le_bytes())?;
    out.write_all(b"WAVEfmt \x10\0\0\0\x01\0\x02\0")?;
    out.write_all(&RATE.to_le_bytes())?;
    out.write_all(&(RATE * 4).to_le_bytes())?;
    out.write_all(b"\x04\0\x10\0data")?;
    out.write_all(&bytes.to_le_bytes())
}

fn drain<W: Write + Seek>(out: &mut W, rx: Receiver<Block>) -> io::Result<(usize, f32, usize)> {
    let (mut blocks, mut peak, mut clipped) = (0usize, 0f32, 0usize);
    header(out, 0)?;
    for block in rx {
        let mut pcm = [0u8; SAMPLES * 2];
        for (value, pair) in block.into_iter().zip(pcm.as_chunks_mut::<2>().0) {
            peak = peak.max(value.abs());
            clipped += usize::from(value.abs() > 1. || !value.is_finite());
            let integer = (value.clamp(-1., 1.) * 32767.).round() as i16;
            *pair = integer.to_le_bytes();
        }
        out.write_all(&pcm)?;
        blocks += 1;
        if blocks.is_multiple_of(BLOCKS) {
            out.seek(SeekFrom::Start(0))?;
            header(out, blocks)?;
            out.seek(SeekFrom::End(0))?;
        }
    }
    out.seek(SeekFrom::Start(0))?;
    header(out, blocks)?;
    out.flush()?;
    Ok((blocks, peak, clipped))
}

#[test]
fn a_capture_keeps_both_channels_and_counts_clipping_before_pcm_conversion() {
    let (tx, rx) = sync_channel(1);
    let mut block = [0.; SAMPLES];
    block[..4].copy_from_slice(&[0.25, -0.75, 1.1, -1.3]);
    tx.try_send(block).unwrap();
    drop(tx);
    let mut data = io::Cursor::new(Vec::new());
    assert_eq!(drain(&mut data, rx).unwrap(), (1, 1.3, 2));
    let bytes = data.into_inner();
    assert_eq!(&bytes[0..4], b"RIFF");
    assert_eq!(&bytes[40..44], &(SAMPLES as u32 * 2).to_le_bytes());
    assert_eq!(bytes.len(), 44 + SAMPLES * 2);
    assert_eq!(&bytes[44..46], &8192_i16.to_le_bytes());
    assert_eq!(&bytes[46..48], &(-24575_i16).to_le_bytes());
}
