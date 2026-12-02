//! The native Windows skirmish picker runs before the game window or HUD is created.
use std::{
    borrow::Cow,
    env,
    io::{self, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Command, Stdio},
};

use bevy::prelude::*;
use empire_host::skeleton_match::{self, SkeletonMatch};

const DIRECT_LAUNCH: &[&str] = &[
    "EMPIRE_MAP_SKELETON",
    "EMPIRE_MAP_SEED",
    "EMPIRE_MAP_SEATS",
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
    app.is_plugin_added::<WindowPlugin>()
        && !app.world().contains_resource::<super::HostRuntime>()
        && env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() != Ok("1")
        && env::var("EMPIRE_OBSERVE").as_deref() != Ok("1")
        && !DIRECT_LAUNCH
            .iter()
            .any(|variable| env::var_os(variable).is_some())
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

pub(super) fn choose() -> io::Result<Option<SkeletonMatch>> {
    let catalog = catalog()?;
    let shell = PathBuf::from(
        env::var_os("SystemRoot")
            .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "SystemRoot is missing"))?,
    )
    .join("System32/WindowsPowerShell/v1.0/powershell.exe");
    // WinForms uses the OS's native controls, fonts, scaling and keyboard focus. The embedded
    // script is constant; all authored data is passed separately as UTF-8 JSON over stdin.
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
    let written = child
        .stdin
        .take()
        .expect("configured stdin pipe")
        .write_all(&catalog);
    let output = child.wait_with_output()?;
    if !output.status.success() {
        return Err(io::Error::other(
            String::from_utf8_lossy(&output.stderr).into_owned(),
        ));
    }
    written?;
    serde_json::from_slice(&output.stdout).map_err(io::Error::other)
}
