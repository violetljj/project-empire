//! Local archive. Headers are readable without inflating the game image.

use std::{
    fs::{self, File},
    io::{self, BufReader, Read},
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};

use empire_contracts::generated::{DesktopHudSaveSlot, ReplayPlayer};
use empire_sim::engine::EngineSave;
use flate2::{Compression, read::ZlibDecoder, write::ZlibEncoder};
use serde::{Deserialize, Serialize};

use crate::{engine_runner::SavedMatch, replay::FileSaves};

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
    pub(crate) summary: DesktopHudSaveSlot,
}

pub(crate) struct SaveStore(PathBuf);

const MAX_INFLATED_SAVE_BYTES: u64 = 128 * 1024 * 1024;

fn read_save_payload(reader: impl Read, limit: u64) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err(invalid("存档解压后超出大小上限"));
    }
    Ok(bytes)
}

fn invalid(text: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, text.into())
}

impl SaveStore {
    pub(crate) fn new(directory: PathBuf) -> Self {
        Self(directory)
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
        let mut writer = ZlibEncoder::new(bytes, Compression::fast());
        image
            .serialize(&mut rmp_serde::Serializer::new(&mut writer).with_struct_map())
            .map_err(io::Error::other)?;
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
        FileSaves::write(path, writer.get_ref())
    }

    pub(crate) fn read(&self, slot: &str) -> io::Result<(SaveHeader, SavedMatch)> {
        let mut reader = BufReader::new(File::open(self.path(slot)?)?);
        let header = read_header(&mut reader)?;
        if header.summary.slot != slot {
            return Err(invalid("存档槽位校验失败"));
        }
        let payload = read_save_payload(ZlibDecoder::new(reader), MAX_INFLATED_SAVE_BYTES)?;
        let mut decoded = io::Cursor::new(payload.as_slice());
        let image: SavedMatch = rmp_serde::from_read(&mut decoded)
            .map_err(|err| invalid(format!("存档内容无法读取（{err}）")))?;
        if decoded.position() != payload.len() as u64 {
            return Err(invalid("存档内容包含多余数据"));
        }
        if image.engine.tick() != header.summary.tick
            || image.engine.config().seed != header.seed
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
            if entry.path().extension().is_some_and(|ext| ext == SUFFIX)
                && let Ok(header) = open_header(&entry.path())
            {
                slots.push(header.summary);
            }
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
    let header: SaveHeader = rmp_serde::from_slice(&payload)
        .map_err(|err| invalid(format!("存档文件头无法读取（{err}）")))?;
    if header.format_version != FORMAT_VERSION
        || !EngineSave::supports_version(&header.simulation_version)
    {
        return Err(invalid("存档的模拟版本与当前版本不兼容"));
    }
    Ok(header)
}
