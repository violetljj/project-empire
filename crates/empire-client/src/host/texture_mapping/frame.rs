//! Shared bounded reader for the packer's single, checksummed Zstd frames.
//! Neither concatenated data nor unchecked frames are valid asset payloads.
use std::io::{self, Read};

pub(super) const MAGIC: &[u8; 4] = b"\x28\xb5\x2f\xfd";

pub(super) struct Decoder<'a> {
    stream: zstd::stream::read::Decoder<'static, &'a [u8]>,
    pub(super) size: u64,
    checksum: u32,
}

impl Read for Decoder<'_> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        self.stream.read(buf)
    }
}

fn invalid_frame() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid packed asset frame")
}

pub(super) fn decoder(bytes: &[u8]) -> io::Result<Decoder<'_>> {
    if bytes.len() < 9 || !bytes.starts_with(MAGIC) || bytes[4] & 4 == 0 {
        return Err(invalid_frame());
    }
    let size = zstd::zstd_safe::get_frame_content_size(bytes)
        .ok()
        .flatten()
        .ok_or_else(invalid_frame)?;
    let checksum = u32::from_le_bytes(
        bytes[bytes.len() - 4..]
            .try_into()
            .map_err(|_| invalid_frame())?,
    );
    let mut stream = zstd::stream::read::Decoder::with_buffer(bytes)?.single_frame();
    stream.window_log_max(21)?;
    Ok(Decoder {
        stream,
        size,
        checksum,
    })
}

pub(super) fn finish(mut source: Decoder<'_>) -> io::Result<u32> {
    // Reading through the end lets libzstd validate the checksum even when
    // the last read filled the destination exactly. Keep it for page links.
    if source.read(&mut [0])? != 0 || !source.stream.finish().is_empty() {
        return Err(invalid_frame());
    }
    Ok(source.checksum)
}
