//! Undo tools/desktop-package/geometry.py before the stock glTF loader sees
//! a model. A regular development GLB takes the unchanged, zero-copy path.
use super::frame;
use std::io::{self, Read};

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid packed glTF")
}

pub(super) fn decode(bytes: Vec<u8>) -> io::Result<Vec<u8>> {
    if !bytes.starts_with(frame::MAGIC) {
        return Ok(bytes);
    }
    let mut source = frame::decoder(&bytes)?;
    let mut header = [0; 6];
    source.read_exact(&mut header)?;
    if &header[..4] != b"GLP1" || source.size > 128 << 20 {
        return Err(invalid());
    }
    let count = u16::from_le_bytes([header[4], header[5]]) as usize;
    let size = (source.size as usize)
        .checked_sub(6 + count * 9)
        .filter(|n| *n >= 28)
        .ok_or_else(invalid)?;
    let mut spans = vec![[0; 9]; count];
    source.read_exact(spans.as_flattened_mut())?;
    let mut model = vec![0; size];
    let mut cursor = 0;
    let mut scratch = Vec::new();
    for [a, b, c, d, e, f, g, h, step] in spans {
        let start = u32::from_le_bytes([a, b, c, d]) as usize;
        let len = u32::from_le_bytes([e, f, g, h]) as usize;
        let stride = usize::from(step);
        if start < cursor.max(28)
            || start > size
            || len > size - start
            || len == 0
            || !(4..=252).contains(&stride)
            || !stride.is_multiple_of(4)
            || !len.is_multiple_of(stride)
        {
            return Err(invalid());
        }
        source.read_exact(&mut model[cursor..start])?;
        cursor = start + len;
        restore(&mut source, &mut model[start..cursor], stride, &mut scratch)?;
    }
    source.read_exact(&mut model[cursor..])?;
    frame::finish(source)?;
    if &model[..8] != b"glTF\x02\0\0\0" || model[8..12] != (size as u32).to_le_bytes() {
        return Err(invalid());
    }
    Ok(model)
}

// Only one 32-bit component per vertex is buffered. Undo ZigZag and
// wrapping differences on bit patterns, not floats.
fn restore(
    source: &mut impl Read,
    target: &mut [u8],
    stride: usize,
    scratch: &mut Vec<u8>,
) -> io::Result<()> {
    let rows = target.len() / stride;
    scratch.resize(rows * 4, 0);
    for column in (0..stride).step_by(4) {
        source.read_exact(scratch)?;
        let (a, rest) = scratch.split_at(rows);
        let (b, rest) = rest.split_at(rows);
        let (c, d) = rest.split_at(rows);
        let mut word = 0u32;
        for (i, row) in target.chunks_exact_mut(stride).enumerate() {
            let z = u32::from_le_bytes([a[i], b[i], c[i], d[i]]);
            word = word.wrapping_add((z >> 1) ^ (z & 1).wrapping_neg());
            row[column..column + 4].copy_from_slice(&word.to_le_bytes());
        }
    }
    Ok(())
}

#[cfg(test)]
pub(super) fn fixture(model: &[u8], ranges: &[[u8; 9]]) -> Vec<u8> {
    let mut data = b"GLP1".to_vec();
    data.extend_from_slice(&(ranges.len() as u16).to_le_bytes());
    data.extend_from_slice(ranges.as_flattened());
    data.extend_from_slice(model);
    let mut codec = zstd::bulk::Compressor::new(3).unwrap();
    codec
        .set_parameter(zstd::zstd_safe::CParameter::ChecksumFlag(true))
        .unwrap();
    codec.compress(&data).unwrap()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn delta_planes_wrap_preserve_bits_and_reject_overruns_and_corruption() {
        let mut body = vec![0; 28];
        body[..12].copy_from_slice(b"glTF\x02\0\0\0\x34\0\0\0");
        let mut original = body.clone();
        for word in [0, 1, u32::MAX, 0, 0x7fff_ffff, u32::MAX] {
            original.extend_from_slice(&word.to_le_bytes());
        }
        body.extend_from_slice(&[0, 1, 255, 0, 0, 255, 0, 0, 255, 0, 0, 255]);
        body.extend_from_slice(&[2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
        let span = [28, 0, 0, 0, 24, 0, 0, 0, 8];
        let mut packed = fixture(&body, &[span]);
        assert_eq!(decode(original.clone()).unwrap(), original);
        assert_eq!(decode(packed.clone()).unwrap(), original);
        assert!(decode(fixture(&body, &[span, span])).is_err());
        for i in [0, 4, 8] {
            let mut bad = span;
            bad[i] += 1;
            assert!(decode(fixture(&body, &[bad])).is_err());
        }
        assert!(decode([&packed[..], &[0]].concat()).is_err());
        *packed.last_mut().unwrap() ^= 1;
        assert!(decode(packed).is_err());
        assert!(decode(zstd::bulk::compress(&body, 3).unwrap()).is_err());
    }
}
