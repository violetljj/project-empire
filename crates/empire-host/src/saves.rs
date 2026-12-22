//! Local archive. Headers are readable without inflating the game image.

use std::{
    fs::{self, File},
    io::{self, BufReader, Read},
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

use empire_contracts::generated::{DesktopHudSaveSlot, ReplayPlayer};
use empire_sim::engine::EngineSave;
use flate2::{Compression, Decompress, FlushDecompress, Status, write::ZlibEncoder};
use serde::{Deserialize, Serialize};

use crate::{engine_runner::SavedMatch, replay::FileSaves};

pub(crate) mod identity;
#[cfg(test)]
pub(crate) mod tests;

const MAGIC: &[u8; 8] = b"EMPSAVE\0";
const FORMAT_VERSION: u16 = 1;
const MAX_HEADER_BYTES: usize = 1024 * 1024;
const SUFFIX: &str = "empiresave";

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SaveHeader {
    format_version: u16,
    simulation_version: String,
    pack_ids: Vec<String>,
    seed: i64,
    players: Vec<ReplayPlayer>,
    // Older v1 readers stop at the end of the zlib stream. Their unsealed
    // images still go through the engine's complete state and version checks.
    #[serde(default)]
    sealed: bool,
    pub(crate) summary: DesktopHudSaveSlot,
}

pub(crate) struct SaveStore(PathBuf);

const MAX_INFLATED_SAVE_BYTES: u64 = 128 * 1024 * 1024;
const MAX_FILE_BYTES: u64 = MAX_INFLATED_SAVE_BYTES + 3 * 1024 * 1024;
pub(crate) const UNAVAILABLE: &str = "unavailable:";

pub(crate) fn read_bounded(path: &Path) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?
        .take(MAX_FILE_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_FILE_BYTES {
        return Err(invalid("存档文件超出大小上限"));
    }
    Ok(bytes)
}

pub(crate) fn checked_body(bytes: &[u8]) -> io::Result<&[u8]> {
    let end = bytes
        .len()
        .checked_sub(blake3::OUT_LEN)
        .ok_or_else(|| invalid("存档不完整"))?;
    let (payload, digest) = bytes.split_at(end);
    if blake3::hash(payload).as_bytes() != digest {
        return Err(invalid("存档不完整或已损坏，原件已保留"));
    }
    Ok(payload)
}

pub(crate) fn read_save_payload(compressed: &[u8], limit: u64) -> io::Result<Vec<u8>> {
    // A Read decoder can reach EOF after producing a valid message but
    // before consuming the zlib trailer. Older unsealed slots need an
    // explicit StreamEnd and cannot contain a second trailing stream.
    let mut decoder = Decompress::new(true);
    let mut block = [0; 16 * 1024];
    let mut bytes = Vec::new();
    let broken = || invalid("存档压缩数据不完整或已损坏，原件已保留");
    loop {
        let from = decoder.total_in() as usize;
        let status = decoder
            .decompress(&compressed[from..], &mut block, FlushDecompress::None)
            .map_err(|_| broken())?;
        if decoder.total_out() > limit {
            return Err(invalid("存档解压后超出大小上限"));
        }
        let size = decoder.total_out() as usize - bytes.len();
        bytes.extend_from_slice(&block[..size]);
        let read = decoder.total_in() as usize;
        if status == Status::StreamEnd {
            return if read == compressed.len() {
                Ok(bytes)
            } else {
                Err(broken())
            };
        }
        if read == from && size == 0 {
            return Err(broken());
        }
    }
}

fn invalid(text: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, text.into())
}

// MessagePack emits many one- and two-byte fields. Feed zlib in blocks,
// not field by field. into_inner drains the last partial block and returns
// any late write error, without adding a zlib sync point to the stream.
fn write_named<W: io::Write>(target: W, image: &impl Serialize) -> io::Result<W> {
    let mut blocks = io::BufWriter::with_capacity(64 * 1024, target);
    image
        .serialize(&mut rmp_serde::Serializer::new(&mut blocks).with_struct_map())
        .map_err(io::Error::other)?;
    blocks.into_inner().map_err(io::IntoInnerError::into_error)
}

pub(crate) fn compressed_image(
    prefix: Vec<u8>,
    image: &impl Serialize,
) -> io::Result<ZlibEncoder<Vec<u8>>> {
    write_named(ZlibEncoder::new(prefix, Compression::fast()), image)
}

impl SaveStore {
    pub(crate) fn new(directory: PathBuf) -> Self {
        Self(directory)
    }

    pub(crate) fn film_path(&self) -> PathBuf {
        self.0.join("last-battle.empirereview")
    }

    fn path(&self, slot: &str) -> io::Result<PathBuf> {
        if slot.is_empty() {
            return Err(invalid("存档槽位不能为空"));
        }
        let key = blake3::hash(slot.as_bytes());
        Ok(self.0.join(format!("{}.{SUFFIX}", key.to_hex())))
    }

    pub(crate) fn write(
        &self,
        slot: String,
        name: Option<String>,
        autosave: bool,
        image: &SavedMatch,
    ) -> io::Result<DesktopHudSaveSlot> {
        let path = self.path(&slot)?;
        let config = image.engine.config();
        let replay = image.engine.replay();
        let saved_at = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(io::Error::other)?
            .as_millis() as u64;
        let header = SaveHeader {
            format_version: FORMAT_VERSION,
            simulation_version: replay
                .simulation_version
                .clone()
                .ok_or_else(|| invalid("缺少当前模拟版本"))?,
            pack_ids: replay.pack_ids.clone(),
            seed: config.seed,
            players: config.players.clone(),
            sealed: true,
            summary: DesktopHudSaveSlot {
                slot,
                name: name.unwrap_or_else(|| config.map.name.clone()),
                saved_at,
                tick: image.engine.tick(),
                map_name: config.map.name.clone(),
                civs: config.players.iter().map(|p| p.civ_id.clone()).collect(),
                autosave,
            },
        };
        let encoded = rmp_serde::to_vec_named(&header).map_err(io::Error::other)?;
        if encoded.len() > MAX_HEADER_BYTES {
            return Err(invalid("存档名称或对局信息过长"));
        }
        let mut bytes = Vec::new();
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&FORMAT_VERSION.to_le_bytes());
        bytes.extend_from_slice(&(encoded.len() as u32).to_le_bytes());
        bytes.extend_from_slice(&encoded);
        let writer = compressed_image(bytes, image)?;
        self.publish(&path, writer, MAX_INFLATED_SAVE_BYTES)?;
        Ok(header.summary)
    }

    fn publish(&self, path: &Path, mut writer: ZlibEncoder<Vec<u8>>, limit: u64) -> io::Result<()> {
        // Drain buffered input before counting. A long replay may compress
        // very well but must still fit the reader before replacing a slot.
        writer.try_finish()?;
        if writer.total_in() > limit {
            return Err(invalid("存档内容超出大小上限，未覆盖原存档"));
        }
        fs::create_dir_all(&self.0)?;
        let mut bytes = writer.finish()?;
        bytes.extend_from_slice(blake3::hash(&bytes).as_bytes());
        FileSaves::write(path, &bytes)
    }

    pub(crate) fn read(&self, slot: &str) -> io::Result<(SaveHeader, SavedMatch)> {
        let file = read_bounded(&self.path(slot)?)?;
        let mut reader = file.as_slice();
        let header = read_header(&mut reader).map_err(local_header_error)?;
        if header.summary.slot != slot {
            return Err(invalid("存档槽位校验失败"));
        }
        if header.sealed {
            checked_body(&file)?;
            reader = reader
                .get(..reader.len().saturating_sub(blake3::OUT_LEN))
                .ok_or_else(|| invalid("存档缺少内容"))?;
        }
        let payload = read_save_payload(reader, MAX_INFLATED_SAVE_BYTES)?;
        let mut decoded = io::Cursor::new(payload.as_slice());
        let image: SavedMatch = rmp_serde::from_read(&mut decoded)
            .map_err(|_| invalid("存档内容无法读取，原件已保留"))?;
        if decoded.position() != payload.len() as u64 {
            return Err(invalid("存档内容包含多余数据"));
        }
        if image.engine.tick() != header.summary.tick
            || image.engine.config().seed != header.seed
            || image.engine.config().players != header.players
            || image.engine.config().map.name != header.summary.map_name
            || !image
                .engine
                .config()
                .players
                .iter()
                .map(|p| &p.civ_id)
                .eq(header.summary.civs.iter())
            || image.engine.replay().pack_ids != header.pack_ids
            || image.engine.replay().simulation_version.as_deref()
                != Some(&header.simulation_version)
        {
            return Err(invalid("存档文件头与对局状态不一致"));
        }
        Ok((header, image))
    }

    pub(crate) fn delete(&self, slot: &str) -> io::Result<()> {
        fs::remove_file(self.path(slot)?)
    }

    pub(crate) fn list(&self) -> io::Result<Vec<DesktopHudSaveSlot>> {
        let entries = match fs::read_dir(&self.0) {
            Ok(entries) => entries,
            Err(err) if err.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
            Err(err) => return Err(err),
        };
        let mut slots = Vec::new();
        for entry in entries {
            let entry = entry?;
            let path = entry.path();
            if path.extension().is_none_or(|ext| ext != SUFFIX) || !entry.file_type()?.is_file() {
                continue;
            }
            let header = open_header(&path).and_then(|head| {
                if self.path(&head.summary.slot)? == path {
                    Ok(head.summary)
                } else {
                    Err(invalid("文件与槽位不匹配，原件已保留"))
                }
            });
            slots.push(header.unwrap_or_else(|error| unavailable(&path, error)));
        }
        slots.sort_unstable_by(|a, b| {
            b.saved_at
                .cmp(&a.saved_at)
                .then_with(|| a.slot.cmp(&b.slot))
        });
        Ok(slots)
    }

    #[cfg(test)]
    pub(crate) fn size(&self, slot: &str) -> io::Result<u64> {
        Ok(fs::metadata(self.path(slot)?)?.len())
    }
}

fn open_header(path: &Path) -> io::Result<SaveHeader> {
    read_header(&mut BufReader::new(File::open(path)?))
}

fn local_header_error(err: io::Error) -> io::Error {
    match err.kind() {
        io::ErrorKind::UnexpectedEof => invalid("存档文件头不完整，原件已保留"),
        io::ErrorKind::InvalidData => err,
        _ => invalid("无法读取存档文件头"),
    }
}

fn unavailable(path: &Path, err: io::Error) -> DesktopHudSaveSlot {
    // Never offer to overwrite or delete something we cannot identify.
    let id = blake3::hash(path.as_os_str().as_encoded_bytes()).to_hex();
    let saved_at = path
        .metadata()
        .and_then(|m| m.modified())
        .ok()
        .and_then(|ts| ts.duration_since(UNIX_EPOCH).ok())
        .map_or(0, |age| age.as_millis() as u64);
    DesktopHudSaveSlot {
        slot: format!("{UNAVAILABLE}{}", &id[..12]),
        name: local_header_error(err).to_string(),
        saved_at,
        tick: 0,
        map_name: String::new(),
        civs: Vec::new(),
        autosave: false,
    }
}

fn read_header(mut reader: impl Read) -> io::Result<SaveHeader> {
    let mut magic = [0; MAGIC.len()];
    reader.read_exact(&mut magic)?;
    if &magic != MAGIC {
        return Err(invalid("这不是帝国存档文件"));
    }
    let mut version = [0; 2];
    reader.read_exact(&mut version)?;
    if u16::from_le_bytes(version) != FORMAT_VERSION {
        return Err(invalid("存档格式版本不兼容"));
    }
    let mut length = [0; 4];
    reader.read_exact(&mut length)?;
    let size = u32::from_le_bytes(length) as usize;
    if size == 0 || size > MAX_HEADER_BYTES {
        return Err(invalid("存档文件头长度无效"));
    }
    let mut payload = vec![0; size];
    reader.read_exact(&mut payload)?;
    let header: SaveHeader =
        rmp_serde::from_slice(&payload).map_err(|_| invalid("存档文件头无法读取，原件已保留"))?;
    if header.format_version != FORMAT_VERSION
        || !EngineSave::supports_version(&header.simulation_version)
    {
        return Err(invalid("存档的模拟版本与当前版本不兼容"));
    }
    Ok(header)
}
