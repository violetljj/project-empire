//! Starts skirmishes and LAN matches requested by the in-window lobby.
mod lan;
mod opening;
pub(super) use opening::prepare_direct;
use std::{
    borrow::Cow,
    env, fs,
    io::{self, BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc,
    },
    thread,
};

use bevy::prelude::*;
use empire_client_core::{
    HostRuntime, HostSettings, LobbyCatalog, LobbyChoice, LobbyInputReady, LobbyMailbox,
};
use empire_host::{
    replay::FileSaves,
    skeleton_match::{self, SkeletonMatch},
};
use empire_render::opening::OpeningFrame;
use serde_json::{Value, json};

const SOLO_RETURN: &str = "EMPIRE_SOLO_RETURN";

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
    let Some(destination) = host.and_then(|host| host.take_next_session()) else { return };
    // A new client starts at the in-window lobby with fresh renderer, HUD and input state.
    // Keep the end screen available if Windows cannot start it.
    let chained_probe = probe_profile().is_some()
        && env::var("EMPIRE_PROBE_CHAIN").as_deref() == Ok("1");
    let launch = env::current_exe().and_then(|exe| {
        let mut command = Command::new(exe);
        // One-shot hand-off to the next process, not a setting or a save slot.
        command.env_remove(SOLO_RETURN);
        if !matches!(destination, empire_host::runtime::NextSession::Lobby) {
            command.env(SOLO_RETURN, serde_json::to_string(&destination).map_err(io::Error::other)?);
        }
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
        if chained_probe {
            // Exercise the real hand-off in an isolated, background-only QA
            // session. Never let a child take foreground from another app.
            command
                .env("EMPIRE_WINDOW_BACKGROUND", "1")
                .env("EMPIRE_AI", "off")
                .env("EMPIRE_MATCH_PROBE", "1");
        }
        command.creation_flags(0x0800_0000).spawn()
    });
    match launch {
        Ok(child) => {
            if chained_probe {
                println!("EMPIRE_HANDOFF parent={} child={}", std::process::id(), child.id());
            }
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

pub(super) fn install(app: &mut App) -> io::Result<()> {
    let data = picker_data(&catalog()?)?;
    let lan = if let Some(fixture) = picker_fixture()? {
        let mut launch = data.clone();
        launch["fixture"] = fixture;
        lan::Lan::fixture(launch)?
    } else {
        lan::Lan::default()
    };
    app.insert_non_send(lan)
        .init_resource::<LobbyMailbox>()
        .insert_resource(LobbyCatalog(data));
    if let Ok(value) = env::var(SOLO_RETURN) {
        use empire_host::runtime::NextSession;
        match serde_json::from_str(&value) {
            Ok(NextSession::Rematch(spec)) => {
                app.insert_resource(LobbyChoice(json!({
                    "action": "skirmish", "settings": spec.settings,
                    "rematch": true, "reversed": spec.reversed,
                })));
            }
            Ok(NextSession::Chapter(id)) => {
                // The same authored catalogue lookup as choosing in the lobby.
                app.insert_resource(LobbyChoice(json!({"action": "challenge", "id": id})));
            }
            _ => {}
        }
    }
    // Publish before Update, like loading a save. Otherwise PostUpdate can paint
    // the new town while terrain still has the lobby's 1×1 placeholder texture.
    opening::install(app);
    app.add_systems(
        PreUpdate,
        receive_choice
            .after(LobbyInputReady)
            .run_if(not(resource_exists::<HostRuntime>)),
    );
    Ok(())
}

fn receive_choice(
    mut commands: Commands,
    catalog: Option<Res<LobbyCatalog>>,
    choice: Option<Res<LobbyChoice>>,
    mut mailbox: ResMut<LobbyMailbox>,
    mut lan: NonSendMut<lan::Lan>,
    (settings, frame): (Res<HostSettings>, Option<Res<OpeningFrame>>),
    mut exit: MessageWriter<AppExit>,
) {
    let Some(catalog) = catalog else { return };
    if let Some(choice) = choice {
        commands.remove_resource::<LobbyChoice>();
        mailbox.submit(LobbyChoice(choice.0.clone()));
    }
    for LobbyChoice(mut choice) in mailbox.take_choices() {
        match choice["action"].as_str() {
            Some("cancel") => {
                exit.write(AppExit::Success);
                return;
            }
            Some("lan") => lan.request(choice["request"].take(), &mut mailbox),
            Some("challenge") => {
                if lan.active() {
                    mailbox.start_error("请先离开联机房间。");
                    continue;
                }
                match empire_host::scenarios::spawn_challenge(
                    choice["id"].as_str().unwrap_or(""),
                    super::REGISTRY,
                    settings.speed,
                    frame.is_some() || settings.paused,
                ) {
                    Ok(session) => {
                        opening::enter(&mut commands, session, frame.is_some(), !settings.paused);
                        return;
                    }
                    Err(error) => {
                        error!("无法开始短局挑战：{error}");
                        mailbox.start_error("未能开始挑战，请重新选择篇章。");
                    }
                }
            }
            Some("skirmish") => {
                if lan.active() {
                    mailbox.start_error("请先离开联机房间。");
                    continue;
                }
                // Spawn already held. Pausing a running thread after publication
                // would still give fast machines a few hidden simulation ticks.
                let initial = HostSettings {
                    paused: frame.is_some() || settings.paused,
                    ..*settings
                };
                let result = serde_json::from_value::<SkeletonMatch>(choice["settings"].clone())
                    .map_err(io::Error::other)
                    .and_then(|parameters| {
                        if choice["rematch"] == true && choice["reversed"] == true {
                            return skeleton_match::spawn_reversed(
                                super::REGISTRY, &self::catalog()?, &parameters, initial.speed, initial.paused,
                            );
                        }
                        super::spawn_skeleton(&mut commands, &initial, parameters)
                    });
                match result {
                    Ok(session) => {
                        // Training is a normal single-player match. Its fixed roster is
                        // temporary; never replace the player's custom skirmish settings.
                        if choice["guided"] == true {
                            commands.insert_resource(empire_hud::GuidedOpening);
                        } else if choice["rematch"] != true
                            && let Err(error) = save_selection(&catalog.0, &choice["settings"]) {
                            warn!("对局已开始，但未能保存遭遇战设置：{error}");
                        }
                        opening::enter(&mut commands, session, frame.is_some(), !settings.paused);
                        return;
                    }
                    Err(error) => {
                        error!("无法开始遭遇战：{error}");
                        mailbox.start_error("无法开始遭遇战，请检查地图和席位设置。");
                    }
                }
            }
            _ => warn!("未知的遭遇战大厅操作"),
        }
    }
    if let Some(session) = lan.update(&mut mailbox) {
        // Lockstep clocks belong to the room, never to the local renderer.
        opening::enter(&mut commands, session, frame.is_some(), false);
    }
}

fn settings_path() -> io::Result<PathBuf> {
    if let Some(dir) = probe_profile() {
        return Ok(dir.join("skirmish-lobby.json"));
    }
    env::var_os("APPDATA")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .map(|path| path.join("ProjectEmpire/skirmish-lobby.json"))
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "APPDATA is not an absolute path",
            )
        })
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
        "personas": list("personas", slots - 1, "native"),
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
                "freeForAll": size.free_for_all.unwrap_or(false),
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
    let challenges = empire_host::scenarios::challenge_catalog()?;
    Ok(json!({ "maps": maps, "civilizations": civilizations, "saved": saved, "challenges": challenges }))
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
            let request = line.and_then(|s| serde_json::from_str(&s).map_err(io::Error::other));
            if send.send(request).is_err() {
                break;
            }
        }
    });
    let result = (|| {
        send_json(&mut input, launch)?;
        lan::picker(
            &requests,
            |reply| send_json(&mut input, reply),
            true,
            cancelled,
        )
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
