//! Lossless VAT2 delivery format. See tools/desktop-package/motion.py.
//! Decode one *pair* of frames at a time, directly into Bevy's final upload layout.
use super::frame::{Decoder, decoder, finish};
use bevy::asset::{AssetLoader, LoadContext, io::Reader};
use bevy::image::ImageLoaderSettings;
use bevy::prelude::{Image, TypePath};
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use std::fmt::Write as _;
use std::io::{self, Read};

mod compact;
pub(super) use compact::PackedBakeLoader;

#[cfg(test)]
mod tests;

#[derive(TypePath)]
pub(super) struct MotionLoader;

impl AssetLoader for MotionLoader {
    type Asset = Image;
    type Settings = ImageLoaderSettings;
    type Error = io::Error;

    async fn load(
        &self,
        reader: &mut dyn Reader,
        settings: &ImageLoaderSettings,
        context: &mut LoadContext<'_>,
    ) -> io::Result<Image> {
        let mut bytes = Vec::new();
        reader.read_to_end(&mut bytes).await?;
        let (mut atlas, pages) = decode_local(&bytes)?;
        drop(bytes);
        atlas.read_pages(context, pages, None).await?;
        Ok(atlas.image(settings))
    }

    fn extensions(&self) -> &[&str] {
        &["evat"]
    }
}

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid packed motion atlas")
}

struct Atlas {
    width: usize,
    height: usize,
    frames: usize,
    channels: usize,
    format: TextureFormat,
    remap: Vec<u16>,
    data: Vec<u8>,
}

struct Page {
    path: String,
    tracks: usize,
    start: usize,
    checksum: u32,
}

fn decode_local(bytes: &[u8]) -> io::Result<(Atlas, Vec<Page>)> {
    header(bytes)?.decode(None)
}

// Hold the decoder immediately after its tiny slot table. Two layers can now
// agree on their final upload layout without expanding either source raster.
struct Pending<'a> {
    source: Decoder<'a>,
    atlas: Atlas,
    local: usize,
    pages: Vec<Page>,
}

fn header(bytes: &[u8]) -> io::Result<Pending<'_>> {
    let mut source = decoder(bytes)?;
    let mut header = [0; 18];
    source.read_exact(&mut header)?;
    let word = |i: usize| usize::from(u16::from_le_bytes([header[i], header[i + 1]]));
    let (width, height, frames, channels) = (word(4), word(6), word(8), word(10));
    let tracks = word(12) | word(14) << 16;
    let links = word(16);
    // Bounds on this optional encoding, not on source assets. Outside them
    // the packer keeps the original PNG and Bevy's ordinary image loader.
    if &header[..4] != b"VAT2"
        || width == 0
        || height == 0
        || width * height > 1 << 26
        || frames == 0
        || !height.is_multiple_of(frames)
        || !matches!(channels, 2 | 3)
        || links > 8
    {
        return Err(invalid());
    }
    let slots = (height / frames) * width;
    if slots > 1 << 20 || tracks == 0 || tracks > slots.min(65536) {
        return Err(invalid());
    }
    let mut ids = vec![0; slots * 2];
    source.read_exact(&mut ids)?;
    let remap = ids
        .as_chunks::<2>()
        .0
        .iter()
        .map(|&b| u16::from_le_bytes(b))
        .collect::<Vec<_>>();
    if remap.iter().any(|&i| usize::from(i) >= tracks) {
        return Err(invalid());
    }
    let mut local = tracks;
    let mut size = header.len() + ids.len();
    let mut pages = Vec::with_capacity(links);
    for _ in 0..links {
        let mut link = [0; 41];
        source.read_exact(&mut link)?;
        let num = u32::from_le_bytes([link[0], link[1], link[2], link[3]]) as usize;
        if num == 0 || num > local || link[4] == 0 {
            return Err(invalid());
        }
        local -= num;
        let mut owner = vec![0; usize::from(link[4])];
        source.read_exact(&mut owner)?;
        if !owner
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || b"_-".contains(b))
        {
            return Err(invalid());
        }
        size += link.len() + owner.len();
        let unit = std::str::from_utf8(&owner).map_err(|_| invalid())?;
        let layer = if channels == 3 {
            "positions"
        } else {
            "normals"
        };
        let mut path = format!("vat/{unit}/{layer}.");
        for b in &link[5..37] {
            write!(&mut path, "{b:02x}").map_err(|_| invalid())?;
        }
        path.push_str(".evp");
        pages.push(Page {
            path,
            tracks: num,
            start: 0,
            checksum: u32::from_le_bytes([link[37], link[38], link[39], link[40]]),
        });
    }
    let mut offset = local;
    for page in &mut pages {
        page.start = offset;
        offset += page.tracks;
    }
    let atlas = Atlas {
        width,
        height,
        frames,
        channels,
        format: if channels == 3 {
            TextureFormat::Rgba16Unorm
        } else {
            TextureFormat::Rg16Unorm
        },
        remap,
        data: Vec::new(),
    };
    if source.size != (size + atlas.page_size(local)) as u64 {
        return Err(invalid());
    }
    Ok(Pending {
        source,
        atlas,
        local,
        pages,
    })
}

impl Pending<'_> {
    fn decode(self, alpha: Option<&mut [u8]>) -> io::Result<(Atlas, Vec<Page>)> {
        let Self {
            mut source,
            mut atlas,
            local,
            pages,
        } = self;
        let pixels = atlas.width * atlas.height;
        let stride = if let Some(ref color) = alpha {
            if atlas.channels != 2 || color.len() != pixels * 8 {
                return Err(invalid());
            }
            atlas.format = TextureFormat::R16Unorm;
            2
        } else if atlas.channels == 3 {
            8
        } else {
            4
        };
        atlas.data = vec![0; pixels * stride];
        if local > 0 {
            atlas.unpack(&mut source, 0, local, alpha)?;
        }
        finish(source)?;
        Ok((atlas, pages))
    }
}

impl Atlas {
    fn image(self, settings: &ImageLoaderSettings) -> Image {
        let mut image = Image::new(
            Extent3d {
                width: self.width as u32,
                height: self.height as u32,
                depth_or_array_layers: 1,
            },
            TextureDimension::D2,
            self.data,
            self.format,
            settings.asset_usage,
        );
        image.sampler = settings.sampler.clone();
        image
    }

    fn page_size(&self, count: usize) -> usize {
        self.frames.div_ceil(2) * self.channels * 4 * count
    }

    async fn read_pages(
        &mut self,
        context: &mut LoadContext<'_>,
        pages: Vec<Page>,
        mut alpha: Option<&mut [u8]>,
    ) -> io::Result<()> {
        for page in pages {
            // Each page contains only tracks used by this atlas, and is dropped immediately.
            let data = context
                .read_asset_bytes(&page.path)
                .await
                .map_err(io::Error::other)?;
            self.load_page(&page, &data, alpha.as_deref_mut())?;
        }
        Ok(())
    }

    fn load_page(&mut self, page: &Page, bytes: &[u8], alpha: Option<&mut [u8]>) -> io::Result<()> {
        let mut source = decoder(bytes)?;
        if source.size != self.page_size(page.tracks) as u64 {
            return Err(invalid());
        }
        self.unpack(&mut source, page.start, page.tracks, alpha)?;
        if finish(source)? != page.checksum {
            return Err(invalid()); // also reject swapping two otherwise valid pages
        }
        Ok(())
    }

    fn unpack(
        &mut self,
        source: &mut impl Read,
        start: usize,
        count: usize,
        alpha: Option<&mut [u8]>,
    ) -> io::Result<()> {
        if let Some(alpha) = alpha {
            self.pixels::<2, 2>(source, start, count, alpha)
        } else if self.channels == 3 {
            self.pixels::<3, 8>(source, start, count, &mut [])
        } else {
            self.pixels::<2, 4>(source, start, count, &mut [])
        }
    }

    fn pixels<const C: usize, const STRIDE: usize>(
        &mut self,
        source: &mut impl Read,
        start: usize,
        count: usize,
        alpha: &mut [u8],
    ) -> io::Result<()> {
        let lanes: Vec<Vec<_>> = self
            .remap
            .chunks_exact(self.width)
            .map(|lane| {
                lane.iter()
                    .enumerate()
                    .filter_map(|(x, &id)| {
                        let index = usize::from(id).wrapping_sub(start);
                        // Both indices fit by construction. This hot table is read every
                        // frame pair; keep it four bytes per vertex rather than two usizes.
                        (index < count).then_some((x as u16, index as u16))
                    })
                    .collect()
            })
            .collect();
        let mut planes = vec![0; count * C * 4];
        let mut position = vec![[0u64; 2]; count];
        let mut velocity = vec![0u64; count];
        for first in (0..self.frames).step_by(2) {
            source.read_exact(&mut planes)?;
            // The baker stores four nibble planes per channel. Zip X/Y[/Z] of
            // each residual into one word before performing the two prefix sums.
            let columns: [[&[u8]; 4]; C] = std::array::from_fn(|c| {
                std::array::from_fn(|part| {
                    let begin = (4 * c + part) * count;
                    &planes[begin..begin + count]
                })
            });
            let (mut lo, mut hi) = (0u64, 0u64);
            for (i, (p, v)) in position.iter_mut().zip(&mut velocity).enumerate() {
                let bytes = std::array::from_fn(|part| {
                    let mut word = 0u64;
                    for (c, channel) in columns.iter().enumerate() {
                        word |= u64::from(channel[part][i]) << (c * 24);
                    }
                    word
                });
                lo = lo.wrapping_add(residual::<0>(bytes)) & MASK;
                hi = hi.wrapping_add(residual::<4>(bytes)) & MASK;
                if first == 0 {
                    p[0] = lo;
                } else {
                    *v = v.wrapping_add(lo) & MASK;
                    p[0] = p[1].wrapping_add(*v) & MASK;
                }
                *v = v.wrapping_add(hi) & MASK;
                p[1] = p[0].wrapping_add(*v) & MASK;
            }
            let pitch = self.width * STRIDE;
            let pair_size = pitch * (self.frames - first).min(2);
            for (lane, ids) in lanes.iter().enumerate() {
                let base = (lane * self.frames + first) * pitch;
                let (even, odd) = self.data[base..base + pair_size].split_at_mut(pitch);
                for &(x, id) in ids {
                    let offset = usize::from(x) * STRIDE;
                    let [a, b] = position[usize::from(id)].map(channels::<C>);
                    put_pixel::<C, STRIDE>(even, offset, a, alpha, base);
                    if !odd.is_empty() {
                        put_pixel::<C, STRIDE>(odd, offset, b, alpha, base + pitch);
                    }
                }
            }
        }
        Ok(())
    }
}

#[inline]
fn put_pixel<const C: usize, const STRIDE: usize>(
    row: &mut [u8],
    offset: usize,
    values: [u16; C],
    alpha: &mut [u8],
    base: usize,
) {
    let dst = &mut row[offset..offset + STRIDE];
    for (out, value) in dst.as_chunks_mut::<2>().0.iter_mut().zip(values) {
        *out = value.to_ne_bytes();
    }
    if STRIDE == 2 {
        // R16 holds normal.x; normal.y uses the unused 16-bit position alpha.
        let index = (base + offset) * 4 + 6;
        alpha[index..index + 2].copy_from_slice(&values[1].to_ne_bytes());
    } else if C == 3 {
        dst[6..].fill(255); // identical to Bevy's RGB16 -> RGBA16 expansion
    }
}

// Three independent unsigned 16-bit lanes start at bits 0, 24 and 48.
// The gaps absorb carries, and wrapping_add drops overflow of the final
// lane. Keeping only MASK after each addition is exactly u16 arithmetic.
const ONE: u64 = 1 | (1 << 24) | (1 << 48);
const MASK: u64 = ONE * 65535;

#[inline]
fn residual<const SHIFT: u8>(bytes: [u64; 4]) -> u64 {
    let [a, b, c, d] = bytes.map(|v| (v >> SHIFT) & (ONE * 15));
    let z = a | b << 4 | c << 8 | d << 12;
    ((z >> 1) & (ONE * 32767)) ^ ((z & ONE) * 65535)
}

#[inline]
fn channels<const C: usize>(word: u64) -> [u16; C] {
    std::array::from_fn(|c| (word >> (c * 24)) as u16)
}
