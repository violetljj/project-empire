//! A local post-match film starts at an actual, playable engine image. Only
//! external commands are recorded here. The saved AI, fog, pending scenario
//! orders and deputy controllers resume naturally, exactly once. Never feed a
//! mixed AI+human replay back to a live AI.
use std::{
    fs,
    io::{self, Write},
    path::Path,
    sync::{
        Arc, Mutex, PoisonError, Weak,
        atomic::{AtomicBool, Ordering},
    },
};

use empire_contracts::generated::{
    DESKTOP_REPLAY_SIMULATION_VERSION, ReplayChecksum, SimCommand, TickCommandBundle,
};
use empire_sim::content::ContentRegistry;
use flate2::write::ZlibEncoder;
use serde::{Deserialize, Serialize};

use crate::{
    EngineRunner,
    engine_runner::SavedMatch,
    runner::{Moment, SimRunner},
    saves::{
        ARCHIVE_BLOCK, checked_body, compressed_image, decode_payload, image_writer, read_bounded,
        write_named,
    },
};

use super::FileSaves;

const MAGIC: &[u8] = b"EMPFILM1";
const LIMIT: u64 = 128 * 1024 * 1024;

#[derive(Serialize, Clone, Debug)]
#[serde(rename_all = "camelCase")]
pub struct ReviewInfo {
    pub id: String,
    pub map_name: String,
    pub start_tick: u32,
    pub end_tick: u32,
    pub version: String,
    pub viewer: i32,
    pub moments: Vec<Moment>,
}

pub(crate) struct Recording {
    origin: Arc<Mutex<Opening>>,
    film: Playback,
    journal: Vec<Moment>,
}

#[derive(Serialize, Deserialize)]
pub(crate) struct ArchivedFilm {
    origin: Box<SavedMatch>,
    film: Playback,
    journal: Vec<Moment>,
}

// The opening is immutable; only the much smaller command tape keeps growing.
// Park the live zlib stream between fields, without flushing, starting another
// member, or changing the named MessagePack map understood by v1 readers.
type FilmStream = ZlibEncoder<Vec<u8>>;
enum Opening {
    Captured(Box<SavedMatch>),
    Packed(FilmStream),
}

pub(crate) struct OpeningJob(Weak<Mutex<Opening>>);

impl OpeningJob {
    pub(crate) fn run(&self, mut busy: impl FnMut() -> bool) -> bool {
        let Some(origin) = self.0.upgrade() else {
            return false; // A new game or cancelled load has already discarded it.
        };
        let mut opening = origin.lock().unwrap_or_else(PoisonError::into_inner);
        if let Opening::Captured(image) = &*opening
            && let Ok(stream) =
                pack_opening(image, &mut || busy() || Arc::strong_count(&origin) == 1)
        {
            *opening = Opening::Packed(stream);
            return true;
        }
        // On error keep the original for the normal whole-film write.
        false
    }
}

// Only the disposable opening pass may yield. Never interrupt a requested
// write, and never retain partially encoded state after a failed attempt.
struct IdleWriter<'a> {
    stream: FilmStream,
    busy: &'a mut dyn FnMut() -> bool,
}

impl Write for IdleWriter<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if (self.busy)() {
            return Err(io::ErrorKind::WouldBlock.into());
        }
        // Large blobs may bypass BufWriter's own buffer.
        self.stream.write(&bytes[..bytes.len().min(ARCHIVE_BLOCK)])
    }

    fn flush(&mut self) -> io::Result<()> {
        self.stream.flush()
    }
}

fn member<W: Write>(mut stream: W, name: &str, value: &impl Serialize) -> io::Result<W> {
    rmp_serde::encode::write(&mut stream, name).map_err(io::Error::other)?;
    write_named(stream, value)
}

fn pack_opening(image: &SavedMatch, busy: &mut dyn FnMut() -> bool) -> io::Result<FilmStream> {
    let mut stream = image_writer(MAGIC.to_vec());
    stream.write_all(&[0x83])?; // ArchivedFilm: fixmap(3), origin / film / journal.
    Ok(member(IdleWriter { stream, busy }, "origin", image)?.stream)
}

#[derive(Default, Serialize, Deserialize)]
pub(crate) struct Playback {
    pub end_tick: u32,
    end_hash: u32,
    inputs: Vec<TickCommandBundle>,
    checks: Vec<ReplayChecksum>,
}

impl Playback {
    pub fn finished(&self, runner: &EngineRunner) -> bool {
        self.end_hash == runner.engine().state_hash()
    }

    pub fn input(&self, tick: u32) -> &[SimCommand] {
        self.inputs
            .binary_search_by_key(&tick, |b| b.tick)
            .ok()
            .map_or(&[], |i| self.inputs[i].commands.as_slice())
    }

    pub fn agrees(&self, tick: u32, hash: u32) -> bool {
        self.checks
            .binary_search_by_key(&tick, |c| c.tick)
            .map_or_else(
                |_| !tick.is_multiple_of(100),
                |i| self.checks[i].state_hash == hash,
            )
    }

    /// Only the mismatching checkpoint is known. The preceding player
    /// input helps locate it, but is not necessarily the cause.
    pub fn disagreement(&self, applied: u32, final_only: bool) -> String {
        let point = if final_only {
            format!("第 {} 刻终局", self.end_tick)
        } else {
            format!("第 {applied} 刻检查点")
        };
        let recent = self
            .inputs
            .iter()
            .rev()
            .find(|bundle| bundle.tick <= applied && !bundle.commands.is_empty());
        let hint = recent.map_or_else(
            || "本段尚无玩家指令".into(),
            |row| {
                format!(
                    "最近玩家指令：第 {} 刻，{} 条",
                    row.tick,
                    row.commands.len()
                )
            },
        );
        format!("录像{point}不一致，已停止回看。{hint}")
    }
}

impl Recording {
    pub fn start(runner: &EngineRunner) -> Option<Self> {
        let origin = runner.capture_save().ok()?;
        if origin.capture_version() != Some(DESKTOP_REPLAY_SIMULATION_VERSION) {
            return None;
        }
        Some(Self {
            origin: Arc::new(Mutex::new(Opening::Captured(Box::new(origin)))),
            film: Playback::default(),
            journal: Vec::new(),
        })
    }

    pub(crate) fn preparation(&self) -> OpeningJob {
        OpeningJob(Arc::downgrade(&self.origin))
    }

    pub fn orders(&mut self, tick: u32, commands: &[SimCommand]) {
        if !commands.is_empty() {
            self.film.inputs.push(TickCommandBundle {
                tick,
                commands: commands.to_vec(),
            });
        }
    }

    pub fn check(&mut self, tick: u32, state_hash: u32) {
        if tick.is_multiple_of(100) {
            self.film.checks.push(ReplayChecksum { tick, state_hash });
        }
    }

    pub fn finish(&mut self, runner: &EngineRunner) {
        self.film.end_tick = runner.engine().world().tick;
        self.film.end_hash = runner.engine().state_hash();
        self.journal = runner.recorded_moments().to_owned();
    }

    fn into_stream(self) -> io::Result<FilmStream> {
        // Only this recording owns a strong reference. Preparation and final
        // publication run serially on the same I/O worker, never on the sim.
        let opening = Arc::into_inner(self.origin)
            .ok_or_else(|| io::Error::other("录像开局尚未封装完成"))?
            .into_inner()
            .unwrap_or_else(PoisonError::into_inner);
        match opening {
            Opening::Captured(origin) => compressed_image(
                MAGIC.to_vec(),
                &ArchivedFilm {
                    origin,
                    film: self.film,
                    journal: self.journal,
                },
            ),
            Opening::Packed(stream) => {
                let stream = member(stream, "film", &self.film)?;
                member(stream, "journal", &self.journal)
            }
        }
    }

    pub fn write(self, path: &Path) -> io::Result<()> {
        let mut stream = self
            .into_stream()
            .map_err(|_| io::Error::other("无法封装本场录像"))?;
        stream.try_finish()?;
        if stream.total_in() > LIMIT {
            return Err(io::Error::other("本场录像过大，上一战已保留"));
        }
        let mut bytes = stream.finish()?;
        bytes.extend_from_slice(blake3::hash(&bytes).as_bytes());
        if let Some(dir) = path.parent() {
            fs::create_dir_all(dir)?;
        }
        FileSaves::write(path, &bytes)
    }

    pub fn read(path: &Path, registry: &ContentRegistry) -> io::Result<(ArchivedFilm, ReviewInfo)> {
        let bytes = read_bounded(path).map_err(|e| {
            if e.kind() == io::ErrorKind::NotFound {
                io::Error::other("尚无完整战局。完成一场单人对局后可以回看。")
            } else {
                io::Error::other("最近一战暂时无法读取")
            }
        })?;
        let corrupt = || io::Error::other("录像不完整或已损坏，未修改当前对局");
        let body = checked_body(&bytes).map_err(|_| corrupt())?;
        let data = body
            .strip_prefix(MAGIC)
            .ok_or_else(|| io::Error::other("录像格式不兼容"))?;
        let film: ArchivedFilm = decode_payload(data, LIMIT).map_err(|_| corrupt())?;
        let engine = &film.origin.engine;
        let start = engine.tick();
        let end = film.film.end_tick;
        if start >= end
            || film
                .film
                .inputs
                .windows(2)
                .any(|rows| rows[0].tick >= rows[1].tick)
            || film
                .film
                .inputs
                .iter()
                .any(|row| !(start..end).contains(&row.tick))
            || film
                .film
                .checks
                .windows(2)
                .any(|rows| rows[0].tick >= rows[1].tick)
            || film
                .film
                .checks
                .iter()
                .any(|row| !row.tick.is_multiple_of(100) || !(start..end).contains(&row.tick))
            || !engine
                .config()
                .players
                .iter()
                .any(|p| p.player_id == film.origin.viewer())
        {
            return Err(corrupt());
        }
        if film.origin.capture_version() != Some(DESKTOP_REPLAY_SIMULATION_VERSION) {
            return Err(io::Error::other(
                "录像的模拟版本不同，请用录制时的游戏包回看",
            ));
        }
        let current = crate::saves::identity::RULE_REVISION;
        if film.origin.rule_revision() != Some(current) {
            let previous = film
                .origin
                .rule_revision()
                .map_or_else(|| "未标记".to_owned(), |v| format!("r{v}"));
            return Err(io::Error::other(format!(
                "录像的模拟版本为{previous}，当前为r{current}。请用录制时的游戏包回看"
            )));
        }
        if !film.origin.same_rules() || registry.pack_ids() != engine.replay().pack_ids {
            return Err(io::Error::other(
                "录像缺少玩法校验或内容包不同，请用录制时的游戏包回看",
            ));
        }
        let info = ReviewInfo {
            id: blake3::hash(body).to_hex()[..16].to_string(),
            map_name: engine.config().map.name.clone(),
            start_tick: start,
            end_tick: end,
            version: crate::saves::identity::desktop_rules(),
            viewer: film.origin.viewer(),
            moments: film.journal.clone(),
        };
        Ok((film, info))
    }
}

impl ArchivedFilm {
    /// The real branch point is a resumable runner, not just a map snapshot.
    pub fn seek(
        self,
        registry: Arc<ContentRegistry>,
        target: u32,
        cancelled: &AtomicBool,
        mut progress: impl FnMut(u8),
    ) -> io::Result<(EngineRunner, Playback)> {
        let start = self.origin.engine.tick();
        if !(start..=self.film.end_tick).contains(&target) {
            return Err(io::Error::other("所选时刻不在录像范围内"));
        }
        let mut runner = EngineRunner::from_save(registry, *self.origin)
            .map_err(|_| io::Error::other("录像开局检查点不兼容"))?;
        let distance = target - start;
        let interval = distance.div_ceil(20).max(100);
        for tick in start..target {
            if cancelled.load(Ordering::Relaxed) {
                return Err(io::Error::other("已取消回看，当前对局未改变"));
            }
            let done = tick - start;
            if done.is_multiple_of(interval) {
                progress((u64::from(done) * 100 / u64::from(distance)) as u8);
            }
            runner.tick(self.film.input(tick));
            runner.take_replay_commands(Vec::new());
            runner.discard_events();
            if !self.film.agrees(tick, runner.state_hash()) {
                return Err(io::Error::other(self.film.disagreement(tick, false)));
            }
        }
        if target == self.film.end_tick && runner.engine().state_hash() != self.film.end_hash {
            return Err(io::Error::other(
                self.film.disagreement(target.saturating_sub(1), true),
            ));
        }
        Ok((runner, self.film))
    }
}

#[test]
fn failed_checkpoint_mentions_only_applied_input_not_the_next_order() {
    let row = |tick| TickCommandBundle {
        tick,
        commands: vec![SimCommand::Resign {
            player_id: 0,
            queued: None,
        }],
    };
    let film = Playback {
        end_tick: 140,
        inputs: vec![row(84), row(101)],
        ..Default::default()
    };
    let point = film.disagreement(100, false);
    assert!(point.contains("第 100 刻检查点") && point.ends_with("第 84 刻，1 条"));
    assert!(!point.contains("101"));
    assert!(film.disagreement(0, false).ends_with("本段尚无玩家指令"));
    let end = film.disagreement(139, true);
    assert!(end.contains("第 140 刻终局") && end.ends_with("第 101 刻，1 条"));
}
