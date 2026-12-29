//! User-requested local preview. No arbitrary strings from saves, map names,
//! hostnames, invitations, room status, chat or the clipboard cross this bridge.
use empire_client_core::{GraphicsQuality, OrderEcho, OrderEchoKind, PlayerSettings, support};
use empire_host::runner::WorldView;
use windows::{
    Win32::UI::WindowsAndMessaging::{MB_ICONWARNING, MB_OK, MessageBoxW},
    core::{PCWSTR, w},
};

fn scene<'a>(id: &'a str, template: &'a str) -> &'a str {
    for name in [id, template] {
        if matches!(
            name,
            "hearthford_watch"
                | "hearthford_relief"
                | "hearthford_push"
                | "blackwood_pass"
                | "twin_river_crossings"
                | "golden_basin_highlands"
                | "grass_sea"
                | "longwater_demesne"
                | "six_rivers"
                | "market_street"
                | "oath_street"
                | "border_war"
                | "border_exchange"
                | "street_story"
                | "regiment_clash"
                | "regiment_recovery"
                | "two_civs_steppe"
        ) {
            return name;
        }
    }
    "其他地图"
}

/// A local click is not evidence of executed movement. Retain its category,
/// not a target id, and omit the battlefield location from network reports.
fn recent(echo: Option<&OrderEcho>, network: bool) -> String {
    let Some(e) = echo else {
        return "尚无战场回显".into();
    };
    let action = match e.kind {
        OrderEchoKind::Attack => "攻击",
        OrderEchoKind::Move => "移动",
        OrderEchoKind::Gather => "采集",
        OrderEchoKind::Build => "建造",
        OrderEchoKind::Patrol => "巡逻",
        OrderEchoKind::Rally => "集结",
    };
    if network || !e.point.is_finite() {
        return action.to_owned();
    }
    let point = e.point.floor().as_ivec2();
    format!("第 {} 次 · {action} · 地格 {},{}", e.seq, point.x, point.y)
}

pub(super) fn preview(
    frame: &WorldView,
    echo: Option<&OrderEcho>,
    quality: Option<&GraphicsQuality>,
    settings: Option<&PlayerSettings>,
    network: bool,
    submitted: Option<(u32, &'static str)>,
) -> String {
    let mode = if network { "联机" } else { "单机" };
    let map = frame.native_map.as_ref().map_or_else(
        || "未载入".into(),
        |m| format!("{} #{}", scene(&m.id, &m.template_id), m.seed),
    );
    let action = recent(echo, network);
    let seat = frame
        .player_view
        .as_ref()
        .map_or_else(|| "—".into(), |v| v.player_id.to_string());
    let s = settings.copied().unwrap_or_default();
    let graphics = quality.map_or("—", |q| q.id());
    let cap = if s.frame_limit == 0 {
        "不限".into()
    } else {
        s.frame_limit.to_string()
    };
    let summary = format!(
        "代号：帝国 · {}\n规则 {} · {} · {}\n{} · {}×{} · 席位 ID {}\ntick {} · 速度 ×{} · 最近检查点 {:08x}\n画质 {} · 界面 {}% · 帧率上限 {}\n最近战场回显：{}",
        support::identity(),
        empire_host::network::desktop_rules(),
        std::env::consts::ARCH,
        mode,
        map,
        frame.map_width_tiles,
        frame.map_height_tiles,
        seat,
        frame.tick,
        frame.speed.multiplier(),
        frame.state_hash,
        graphics,
        s.hud_scale,
        cap,
        action
    );
    let mut message = serde_json::json!({"type":"diagnostics","summary":summary});
    if let Some((tick, kind)) = submitted.filter(|_| !network) {
        message["submitted"] = serde_json::json!({"tick":tick, "kind":kind});
    }
    message.to_string()
}

pub(super) fn unavailable() {
    let problem = support::Problem::Runtime;
    if !support::portable() {
        return;
    }
    let mut message = String::from(problem.explanation());
    if support::record(problem) {
        message.push_str(&format!("\n本地诊断：{}", support::SUMMARY));
    }
    eprintln!("{message}");
    if !support::unattended() {
        let text: Vec<_> = message.encode_utf16().chain([0]).collect();
        // SAFETY: The backing string lives until the modal call returns.
        unsafe {
            let _ = MessageBoxW(
                None,
                PCWSTR(text.as_ptr()),
                w!("代号：帝国"),
                MB_OK | MB_ICONWARNING,
            );
        }
    }
}

#[cfg(test)]
#[test]
fn only_fixed_scene_keys_are_visible() {
    assert_eq!(scene("secret-name", "blackwood_pass"), "blackwood_pass");
    assert_eq!(scene("six_rivers", "unknown"), "six_rivers");
    assert_eq!(scene("JOIN-XXXX", "127.0.0.1"), "其他地图");
    assert_eq!(
        scene("hearthford_watch", "blackwood_pass"),
        "hearthford_watch"
    );
}

#[cfg(test)]
#[test]
fn local_diagnostic_mentions_the_click_not_the_target_or_network_destination() {
    let echo = OrderEcho {
        seq: 12,
        kind: OrderEchoKind::Attack,
        target: Some(912345),
        point: bevy::prelude::Vec2::new(46.9, 61.7),
    };
    assert_eq!(recent(Some(&echo), false), "第 12 次 · 攻击 · 地格 46,61");
    assert_eq!(recent(Some(&echo), true), "攻击");
    assert_eq!(recent(None, false), "尚无战场回显");
}
