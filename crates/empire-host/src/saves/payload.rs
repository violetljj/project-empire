//! Feed the archive directly to MessagePack in bounded blocks. Neither the
//! save nor the last-match film needs a second, fully inflated copy in RAM.
use std::io::{self, BufRead, BufReader, Read};

use flate2::{Decompress, FlushDecompress, Status};
use rmp_serde::decode::Error;
use serde::de::DeserializeOwned;

use super::invalid;

struct Payload<'a> {
    source: &'a [u8],
    decoder: Decompress,
    limit: u64,
    ended: bool,
}

impl<'a> Payload<'a> {
    fn new(source: &'a [u8], limit: u64) -> Self {
        Self {
            source,
            decoder: Decompress::new(true),
            limit,
            ended: false,
        }
    }
}

impl Read for Payload<'_> {
    fn read(&mut self, block: &mut [u8]) -> io::Result<usize> {
        if self.ended || block.is_empty() {
            return Ok(0);
        }
        let broken = || invalid("存档压缩数据不完整或已损坏，原件已保留");
        loop {
            let from = self.decoder.total_in() as usize;
            let before = self.decoder.total_out();
            let status = self
                .decoder
                .decompress(&self.source[from..], block, FlushDecompress::None)
                .map_err(|_| broken())?;
            if self.decoder.total_out() > self.limit {
                return Err(invalid("存档解压后超出大小上限"));
            }
            let count = (self.decoder.total_out() - before) as usize;
            let read = self.decoder.total_in() as usize;
            if status == Status::StreamEnd {
                if read != self.source.len() {
                    return Err(broken());
                }
                self.ended = true;
                return Ok(count);
            }
            if count != 0 {
                return Ok(count);
            }
            if read == from {
                return Err(broken());
            }
        }
    }
}

pub(crate) fn decode<T: DeserializeOwned>(compressed: &[u8], limit: u64) -> io::Result<T> {
    let mut input = BufReader::with_capacity(64 * 1024, Payload::new(compressed, limit));
    let item = rmp_serde::from_read(&mut input).map_err(|error| match error {
        Error::InvalidDataRead(e) | Error::InvalidMarkerRead(e)
            if e.kind() == io::ErrorKind::InvalidData =>
        {
            e
        }
        _ => invalid("存档内容无法读取，原件已保留"),
    })?;
    // Decoding an object is not proof of completion: a trailer may still
    // be missing, even if the object ended exactly at the block boundary.
    // Only a verified StreamEnd returns EOF; reject extra MessagePack too.
    if !input.fill_buf()?.is_empty() {
        return Err(invalid("存档内容包含多余数据"));
    }
    Ok(item)
}

#[cfg(test)]
pub(super) fn inflate(compressed: &[u8], limit: u64) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    Payload::new(compressed, limit).read_to_end(&mut bytes)?;
    Ok(bytes)
}

#[cfg(test)]
mod tests {
    use super::decode;
    use flate2::{Compression, write::ZlibEncoder};
    use std::io::Write;

    fn stream(bytes: &[u8]) -> Vec<u8> {
        let mut writer = ZlibEncoder::new(Vec::new(), Compression::fast());
        writer.write_all(bytes).unwrap();
        writer.finish().unwrap()
    }

    #[test]
    fn message_on_a_block_boundary_still_requires_exactly_one_complete_stream() {
        for size in [65535, 65536, 65537, 3 * 65536] {
            let header = if size < 65536 + 3 { 3 } else { 5 };
            let text = "a".repeat(size - header);
            let mut bytes = rmp_serde::to_vec_named(&text).unwrap();
            assert_eq!(bytes.len(), size);
            let packet = stream(&bytes);
            let read = |b: &[u8]| decode::<String>(b, bytes.len() as u64 + 1);
            assert_eq!(read(&packet).unwrap(), text);
            assert!(decode::<String>(&packet, size as u64 - 1).is_err());
            assert!(read(&packet[..packet.len() - 1]).is_err());
            let mut joined = packet.clone();
            joined.extend(stream(&[]));
            assert!(read(&joined).is_err());
            let mut broken = packet;
            *broken.last_mut().unwrap() ^= 1;
            assert!(read(&broken).is_err());
            bytes.push(0xc0);
            assert!(decode::<String>(&stream(&bytes), bytes.len() as u64).is_err());
        }
    }

    /// Decode both ways from the same compressed version of a genuine
    /// save image. No live save paths, game clock, disk seeks or AI in
    /// the timed section; exercise the complete engine field decoder.
    #[test]
    #[ignore = "set EMPIRE_ARCHIVE_CASES to a path list of lab images"]
    fn measure_checkpoint_readers() -> Result<(), Box<dyn std::error::Error>> {
        use empire_sim::engine::EngineSave;
        use std::{hint::black_box, time::Instant};
        const LIMIT: u64 = super::super::MAX_INFLATED_SAVE_BYTES;
        let files = std::env::var_os("EMPIRE_ARCHIVE_CASES").ok_or("set EMPIRE_ARCHIVE_CASES")?;
        let mut cases = 0;
        for file in std::env::split_paths(&files) {
            let original: EngineSave = rmp_serde::from_slice(&std::fs::read(file)?)?;
            let expected = rmp_serde::to_vec_named(&original)?;
            // Time what a save from this build would contain, even if
            // the input was recorded before sparse entity fields.
            let packet = stream(&expected);
            let mut times = [Vec::new(), Vec::new()];
            for round in 0..9 {
                for first in [0, 1] {
                    let mode = (round + first) % 2;
                    let start = Instant::now();
                    let image: EngineSave = if mode == 0 {
                        let whole = super::inflate(&packet, LIMIT)?;
                        let mut cursor = std::io::Cursor::new(whole.as_slice());
                        let image = rmp_serde::from_read(&mut cursor)?;
                        assert_eq!(cursor.position(), whole.len() as u64);
                        image
                    } else {
                        decode(&packet, LIMIT)?
                    };
                    let ms = start.elapsed().as_secs_f64() * 1000.;
                    if round > 0 {
                        times[mode].push(ms);
                    }
                    assert_eq!(image.state_hash(), original.state_hash());
                    assert!(rmp_serde::to_vec_named(black_box(&image))? == expected);
                }
            }
            let [buffered, streamed] = times.map(|mut ms| {
                ms.sort_by(f64::total_cmp);
                (ms[3] + ms[4]) * 0.5
            });
            eprintln!(
                "save_read tick={} hash={} raw={} compressed={} buffered_ms={buffered:.2} streamed_ms={streamed:.2}",
                original.tick(),
                original.state_hash(),
                expected.len(),
                packet.len()
            );
            cases += 1;
        }
        assert!(cases > 0);
        Ok(())
    }
}
