//! The native Windows skirmish picker runs before the game window or HUD is created.
use std::{
    borrow::Cow,
    env,
    io::{self, BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Command, Stdio},
    sync::mpsc::{self, Receiver, RecvTimeoutError},
    thread,
    time::Duration,
};

use bevy::prelude::*;
use empire_host::{
    network::{LanLobby, LobbyUpdate, NetRoomConfigPatch},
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

pub(super) fn interactive(app: &App) -> bool {
    let fixture = cfg!(debug_assertions) && env::var_os("EMPIRE_LAN_PICKER_FIXTURE").is_some();
    app.is_plugin_added::<WindowPlugin>()
        && !app.world().contains_resource::<super::HostRuntime>()
        && env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() != Ok("1")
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
    // A new client starts at the native picker with fresh renderer, HUD and input state.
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

pub(super) enum Opening {
    Skirmish(SkeletonMatch),
    Lan(Box<super::Session>),
}

fn picker_data(catalog: &[u8], fixture: Option<&Value>) -> io::Result<Value> {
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
    Ok(json!({ "maps": maps, "civilizations": civilizations, "fixture": fixture }))
}

pub(super) fn choose() -> io::Result<Option<Opening>> {
    let catalog = catalog()?;
    let fixture = picker_fixture()?;
    let launch = picker_data(&catalog, fixture.as_ref())?;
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
    let result = (|| {
        send_json(&mut input, launch)?;
        picker(&requests, &mut input, fixture.is_some())
    })()
    .or_else(|error| {
        if error.kind() == io::ErrorKind::BrokenPipe {
            Ok(None)
        } else {
            Err(error)
        }
    });
    drop(input);
    if result.is_err() {
        let _ = child.kill();
    }
    let output = child.wait_with_output()?;
    let _ = reader.join();
    if result.is_ok() && !output.status.success() {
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
) -> io::Result<Option<Opening>> {
    let mut lobby: Option<LanLobby> = None;
    loop {
        let wait = if lobby.is_some() {
            Duration::from_millis(5)
        } else {
            Duration::from_millis(100)
        };
        match requests.recv_timeout(wait) {
            Ok(line) => {
                let request: Value = serde_json::from_str(&line?).map_err(io::Error::other)?;
                if request["action"] == "skirmish" {
                    let settings = serde_json::from_value(request["settings"].clone())
                        .map_err(io::Error::other)?;
                    return Ok(Some(Opening::Skirmish(settings)));
                }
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
                return Ok(Some(Opening::Lan(Box::new(session))));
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
