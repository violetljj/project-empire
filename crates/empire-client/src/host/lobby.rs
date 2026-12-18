//! Starts matches requested by the in-window lobby. LAN still uses its native picker.
use std::{
    borrow::Cow,
    env, fs,
    io::{self, BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Command, Stdio},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError},
    },
    thread::{self, JoinHandle},
    time::Duration,
};

use bevy::prelude::*;
use empire_client_core::{HostSettings, LobbyCatalog, LobbyChoice};
use empire_host::{
    network::{LanLobby, LobbyUpdate, NetRoomConfigPatch},
    replay::FileSaves,
    skeleton_match::{self, SkeletonMatch},
};
use serde_json::{Value, json};

const DIRECT_LAUNCH: &[&str] = &[
    "EMPIRE_MAP_SKELETON",
    "EMPIRE_MAP_SEED",
    "EMPIRE_MAP_SEATS",
    "EMPIRE_MAP_CIVS",
    "EMPIRE_AI_DIFFICULTY",
    "EMPIRE_CONTENT_REGISTRY",
    "EMPIRE_MATCH_CONFIG",
    "EMPIRE_FAKE_UNITS",
    "EMPIRE_SCENE",
    "EMPIRE_SCENARIO",
    "EMPIRE_LAB_SECONDS",
    "EMPIRE_SHOT_REQUEST",
    "EMPIRE_WEBVIEW2_REPORT",
    "EMPIRE_WEBVIEW2_STRESS",
];

// Desktop QA normally skips the lobby. A deliberate probe can exercise the
// real map picker without foregrounding a window or changing the saved roster.
fn probe_profile() -> Option<PathBuf> {
    if cfg!(debug_assertions)
        && env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() == Ok("1")
        && env::var("EMPIRE_PROBE_LOBBY").as_deref() == Ok("1")
    {
        env::var_os("EMPIRE_WEBVIEW2_DATA_DIR")
            .map(PathBuf::from)
            .filter(|path| path.is_absolute())
    } else {
        None
    }
}

pub(super) fn interactive(app: &App) -> bool {
    let fixture = cfg!(debug_assertions) && env::var_os("EMPIRE_LAN_PICKER_FIXTURE").is_some();
    app.is_plugin_added::<WindowPlugin>()
        && !app.world().contains_resource::<super::HostRuntime>()
        && (env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() != Ok("1") || probe_profile().is_some())
        && env::var("EMPIRE_OBSERVE").as_deref() != Ok("1")
        && !DIRECT_LAUNCH.iter().any(|&variable| {
            env::var_os(variable).is_some() && !(fixture && variable == "EMPIRE_SHOT_REQUEST")
        })
}

pub(super) fn return_to_lobby(
    host: Option<Res<super::HostRuntime>>,
    mut exit: MessageWriter<AppExit>,
) {
    if !host.is_some_and(|host| host.take_lobby_request()) {
        return;
    }
    // A new client starts at the in-window lobby with fresh renderer, HUD and input state.
    // Keep the end screen available if Windows cannot start it.
    let launch = env::current_exe().and_then(|exe| {
        let mut command = Command::new(exe);
        for key in DIRECT_LAUNCH.iter().copied().chain([
            "EMPIRE_WINDOW_BACKGROUND",
            "EMPIRE_OBSERVE",
            "EMPIRE_MATCH_PROBE",
            "EMPIRE_LAN_PICKER_FIXTURE",
            "EMPIRE_FREEZE_AT",
            "EMPIRE_SPEED",
            "EMPIRE_AI",
        ]) {
            command.env_remove(key);
        }
        command.creation_flags(0x0800_0000).spawn()
    });
    match launch {
        Ok(_) => {
            exit.write(AppExit::Success);
        }
        Err(error) => error!("无法返回地图大厅：{error}"),
    }
}

fn catalog() -> io::Result<Cow<'static, [u8]>> {
    #[cfg(debug_assertions)]
    if let Some(source) = super::reload::SkeletonWatch::locate(SkeletonMatch::default()) {
        return source.catalog();
    }
    Ok(Cow::Borrowed(skeleton_match::PACKAGED_CATALOG))
}

#[derive(Resource)]
struct PendingLan {
    cancelled: Arc<AtomicBool>,
    worker: Option<JoinHandle<io::Result<Option<super::Session>>>>,
}

impl PendingLan {
    fn start(mut data: Value, fixture: Option<Value>) -> io::Result<Self> {
        data["fixture"] = fixture.into();
        let cancelled = Arc::new(AtomicBool::new(false));
        let flag = Arc::clone(&cancelled);
        let worker = thread::Builder::new()
            .name("empire-lan-picker".into())
            .spawn(move || choose_lan(data, &flag))?;
        Ok(Self {
            cancelled,
            worker: Some(worker),
        })
    }
}

impl Drop for PendingLan {
    fn drop(&mut self) {
        self.cancelled.store(true, Ordering::Relaxed);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

pub(super) fn install(app: &mut App) -> io::Result<()> {
    let data = picker_data(&catalog()?)?;
    if let Some(fixture) = picker_fixture()? {
        app.insert_resource(PendingLan::start(data.clone(), Some(fixture))?);
    }
    app.insert_resource(LobbyCatalog(data));
    // Publish before Update, like loading a save. Otherwise PostUpdate can paint
    // the new town while terrain still has the lobby's 1×1 placeholder texture.
    app.add_systems(PreUpdate, receive_choice);
    Ok(())
}

fn receive_choice(
    mut commands: Commands,
    catalog: Option<Res<LobbyCatalog>>,
    choice: Option<Res<LobbyChoice>>,
    mut pending: Option<ResMut<PendingLan>>,
    settings: Res<HostSettings>,
    mut exit: MessageWriter<AppExit>,
) {
    if choice.is_some() {
        commands.remove_resource::<LobbyChoice>();
    }
    let Some(catalog) = catalog else { return };
    if choice.as_ref().is_some_and(|c| c.0["action"] == "cancel") {
        exit.write(AppExit::Success);
        return;
    }
    if let Some(picker) = pending.as_mut() {
        if picker
            .worker
            .as_ref()
            .is_some_and(|worker| worker.is_finished())
        {
            let worker = picker.worker.take().expect("finished picker worker");
            commands.remove_resource::<PendingLan>();
            match worker.join() {
                Ok(Ok(Some(session))) => enter_match(&mut commands, session),
                Ok(Ok(None)) => {}
                Ok(Err(error)) => error!("无法打开联机大厅：{error}"),
                Err(_) => error!("联机大厅线程意外退出"),
            }
        }
        return;
    }
    let Some(choice) = choice else { return };
    match choice.0["action"].as_str() {
        Some("skirmish") => {
            let result = serde_json::from_value::<SkeletonMatch>(choice.0["settings"].clone())
                .map_err(io::Error::other)
                .and_then(|parameters| super::spawn_skeleton(&mut commands, &settings, parameters));
            match result {
                Ok(session) => {
                    if let Err(error) = save_selection(&catalog.0, &choice.0["settings"]) {
                        warn!("对局已开始，但未能保存遭遇战设置：{error}");
                    }
                    enter_match(&mut commands, session);
                }
                Err(error) => error!("无法开始遭遇战：{error}"),
            }
        }
        Some("lan") => match PendingLan::start(catalog.0.clone(), None) {
            Ok(picker) => {
                commands.insert_resource(picker);
            }
            Err(error) => error!("无法打开联机大厅：{error}"),
        },
        _ => warn!("未知的遭遇战大厅操作"),
    }
}

fn enter_match(commands: &mut Commands, session: super::Session) {
    super::publish(commands, session);
    commands.remove_resource::<LobbyCatalog>();
}

fn settings_path() -> io::Result<PathBuf> {
    if let Some(dir) = probe_profile() {
        return Ok(dir.join("skirmish-lobby.json"));
    }
    env::var_os("APPDATA")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .map(|path| path.join("ProjectEmpire/skirmish-lobby.json"))
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "APPDATA is not an absolute path"))
}

fn load_selection() -> io::Result<Value> {
    match FileSaves::read(&settings_path()?) {
        Ok(bytes) => serde_json::from_slice(&bytes).map_err(io::Error::other),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(Value::Null),
        Err(error) => Err(error),
    }
}

fn save_selection(catalog: &Value, selection: &Value) -> io::Result<()> {
    let path = settings_path()?;
    let slots = catalog["maps"]
        .as_array()
        .into_iter()
        .flatten()
        .flat_map(|map| map["sizes"].as_array().into_iter().flatten())
        .filter_map(|size| size["seats"].as_u64())
        .max()
        .ok_or_else(|| io::Error::other("地图目录没有可用席位"))? as usize;
    let previous = &catalog["saved"];
    let list = |field: &str, count: usize, default: &'static str| {
        let chosen = selection[field].as_array();
        (0..count)
            .map(|i| {
                chosen
                    .and_then(|entries| entries.get(i))
                    .or_else(|| previous[field].get(i))
                    .and_then(Value::as_str)
                    .unwrap_or(default)
            })
            .collect::<Vec<_>>()
    };
    // WinForms writes all slots, including the inactive ones, and spells null civs "random".
    let saved = json!({
        "skeleton": selection["skeleton"],
        "seed": selection["seed"],
        "seats": selection["seats"],
        "competitive": selection["competitive"],
        "civs": list("civs", slots, "random"),
        "difficulties": list("difficulties", slots - 1, "standard"),
    });
    fs::create_dir_all(path.parent().expect("settings path has a parent"))?;
    FileSaves::write(
        &path,
        &serde_json::to_vec(&saved).map_err(io::Error::other)?,
    )
}

fn picker_data(catalog: &[u8]) -> io::Result<Value> {
    let maps = skeleton_match::catalog(catalog)?
        .iter()
        .map(|map| {
            let sizes: Vec<_> = map.sizes.iter().map(|size| json!({
                "seats": size.seats,
                "sizeTiles": size.size_tiles,
                "teamSize": skeleton_match::team_size(map, size.seats),
            })).collect();
            json!({ "id": map.id, "displayName": map.display_name, "question": map.question, "sizes": sizes })
        })
        .collect::<Vec<_>>();
    let registry: Value = serde_json::from_slice(super::REGISTRY).map_err(io::Error::other)?;
    let civilizations = registry["civilizations"]
        .as_array()
        .ok_or_else(|| io::Error::other("文明目录不存在"))?
        .iter()
        .map(|civ| json!({ "id": civ["id"], "displayName": civ["displayName"] }))
        .collect::<Vec<_>>();
    let saved = load_selection().unwrap_or_else(|error| {
        warn!("未能恢复上次的遭遇战设置：{error}");
        Value::Null
    });
    Ok(json!({ "maps": maps, "civilizations": civilizations, "saved": saved }))
}

fn choose_lan(launch: Value, cancelled: &AtomicBool) -> io::Result<Option<super::Session>> {
    let shell = PathBuf::from(
        env::var_os("SystemRoot")
            .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "SystemRoot is missing"))?,
    )
    .join("System32/WindowsPowerShell/v1.0/powershell.exe");
    // WinForms uses the OS's native controls, fonts, scaling and keyboard focus. The embedded
    // script is constant; the map catalog and live lobby updates use JSON lines on the pipes.
    let mut child = Command::new(shell)
        .args([
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-STA",
            "-Command",
            include_str!("lobby.ps1"),
        ])
        .creation_flags(0x0800_0000) // CREATE_NO_WINDOW hides the console, not the form.
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let mut input = child.stdin.take().expect("configured stdin pipe");
    let output = child.stdout.take().expect("configured stdout pipe");
    let (send, requests) = mpsc::channel();
    let reader = thread::spawn(move || {
        for line in BufReader::new(output).lines() {
            if send.send(line).is_err() {
                break;
            }
        }
    });
    let probe = !launch["fixture"].is_null();
    let result = (|| {
        send_json(&mut input, launch)?;
        picker(&requests, &mut input, probe, cancelled)
    })()
    .or_else(|error| {
        if error.kind() == io::ErrorKind::BrokenPipe {
            Ok(None)
        } else {
            Err(error)
        }
    });
    drop(input);
    let cancelled = cancelled.load(Ordering::Relaxed);
    if result.is_err() || cancelled {
        let _ = child.kill();
    }
    let output = child.wait_with_output()?;
    let _ = reader.join();
    if result.is_ok() && !cancelled && !output.status.success() {
        return Err(io::Error::other(
            String::from_utf8_lossy(&output.stderr).into_owned(),
        ));
    }
    result
}

fn picker_fixture() -> io::Result<Option<Value>> {
    #[cfg(debug_assertions)]
    if let Ok(fixture) = env::var("EMPIRE_LAN_PICKER_FIXTURE") {
        return serde_json::from_str(&fixture)
            .map(Some)
            .map_err(io::Error::other);
    }
    Ok(None)
}

fn send_json(input: &mut impl Write, value: Value) -> io::Result<()> {
    serde_json::to_writer(&mut *input, &value).map_err(io::Error::other)?;
    input.write_all(b"\n")?;
    input.flush()
}

fn picker(
    requests: &Receiver<io::Result<String>>,
    input: &mut impl Write,
    probe: bool,
    cancelled: &AtomicBool,
) -> io::Result<Option<super::Session>> {
    let mut lobby: Option<LanLobby> = None;
    while !cancelled.load(Ordering::Relaxed) {
        let wait = if lobby.is_some() {
            Duration::from_millis(5)
        } else {
            Duration::from_millis(100)
        };
        match requests.recv_timeout(wait) {
            Ok(line) => {
                let request: Value = serde_json::from_str(&line?).map_err(io::Error::other)?;
                let result = match request["action"].as_str() {
                    Some("create" | "join") => connect(&request).map(|connected| {
                        lobby = Some(connected);
                    }),
                    Some("ready") => lobby
                        .as_mut()
                        .map_or(Ok(()), |room| room.set_ready(request["ready"] == true)),
                    Some("start") => lobby.as_mut().map_or(Ok(()), LanLobby::start),
                    _ => return Err(io::Error::other("unknown native picker request")),
                };
                if let Err(error) = result {
                    send_json(
                        input,
                        json!({ "type": "error", "message": error.to_string() }),
                    )?;
                }
            }
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => return Ok(None),
        }
        let Some(room) = lobby.as_mut() else {
            continue;
        };
        match room.poll(Duration::from_millis(10)) {
            Ok(LobbyUpdate::Idle) => {}
            Ok(LobbyUpdate::Changed) => {
                let status = room.status();
                if probe && let Some(status) = &status {
                    println!(
                        "EMPIRE_LAN_LOBBY code={} seat={}",
                        status.room.room_code, status.your_seat
                    );
                }
                send_json(input, json!({ "type": "room", "status": status }))?
            }
            Ok(LobbyUpdate::Started) => {
                let session = lobby.take().expect("started lobby is present").launch()?;
                send_json(input, json!({ "type": "started" }))?;
                return Ok(Some(session));
            }
            Ok(LobbyUpdate::Rejected(message)) => {
                send_json(input, json!({ "type": "error", "message": message }))?
            }
            Err(error) => {
                send_json(
                    input,
                    json!({ "type": "error", "message": error.to_string(), "disconnected": true }),
                )?;
                lobby = None;
            }
        }
    }
    Ok(None)
}

fn connect(request: &Value) -> io::Result<LanLobby> {
    let field = |key: &str, label: &str| {
        request[key]
            .as_str()
            .map(str::trim)
            .filter(|value| !value.is_empty())
            .map(str::to_owned)
            .ok_or_else(|| io::Error::other(format!("请填写{label}")))
    };
    let endpoint = field("relay", "中继地址")?;
    let player = field("name", "玩家名")?;
    let seat = serde_json::from_value(request["seat"].clone()).map_err(io::Error::other)?;
    let mut lobby = LanLobby::connect(endpoint, super::REGISTRY)?;
    if request["action"] == "create" {
        let seats = serde_json::from_value(request["seats"].clone()).map_err(io::Error::other)?;
        let config: NetRoomConfigPatch =
            serde_json::from_value(request["config"].clone()).map_err(io::Error::other)?;
        lobby.create(player, seats, seat, config)?;
    } else {
        lobby.join(field("code", "房间号")?, player, seat)?;
    }
    Ok(lobby)
}
