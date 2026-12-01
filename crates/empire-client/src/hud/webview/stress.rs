//! Hit-routing self-test for the WebView2 overlay: posts mouse and keyboard messages to the game's own
//! window and checks, step by step, whether each one reached the HUD page or the battlefield.
//!
//! Run with `EMPIRE_WEBVIEW2_HUD=1 EMPIRE_WEBVIEW2_PAGE=stress EMPIRE_WEBVIEW2_STRESS=<report.json>`,
//! optionally `EMPIRE_WEBVIEW2_SCALE=1.5` to render the page as on a 150% display. Posted messages do not
//! move the real cursor. The app writes the report and exits.
//!
//! Known (2026-12-01): after the page has had keyboard focus and the game takes it back (Escape or a
//! battlefield click), the next window resize stops the main loop about 18 frames later, at any scale and
//! often but not always. The old prototype's focus handover does the same; not yet fixed. The last two
//! steps reproduce it; the heartbeat line shows where a run stopped.

use std::{collections::BTreeMap, path::PathBuf};

use bevy::{
    input::ButtonState,
    prelude::*,
    window::{PrimaryWindow, WindowEvent},
    winit::WinitSettings,
};
use serde_json::{Value, json};
use windows::Win32::{
    Foundation::{HWND, LPARAM, POINT, WPARAM},
    Graphics::Gdi::ClientToScreen,
    UI::WindowsAndMessaging::{GUITHREADINFO, GetGUIThreadInfo, GetWindowThreadProcessId, PostMessageW},
};

use super::{Overlay, pointer::Rect};

/// What the stress page reported, collected by the overlay pump.
#[derive(Resource, Default)]
pub(super) struct Probes(pub(super) Vec<Value>);

pub(super) fn install(app: &mut App, report: PathBuf) {
    app.insert_resource(Probes::default())
        .insert_resource(Run { report, ..default() })
        .insert_resource(WinitSettings::continuous())
        .add_systems(Update, (count_game_input, run_script).chain());
}

#[derive(Clone, Default)]
struct Counts {
    game_left: u32,
    game_wheel: u32,
    game_w: u32,
    /// Page events by kind and target, e.g. `click:bar`, `stray`, `wheel:map`.
    hud: BTreeMap<String, u32>,
}

impl Counts {
    fn hud(&self, key: &str) -> u32 {
        self.hud.get(key).copied().unwrap_or(0)
    }

    fn hud_total(&self) -> u32 {
        self.hud.values().sum()
    }
}

#[derive(Resource, Default)]
struct Run {
    report: PathBuf,
    step: usize,
    wait: u32,
    frames: u32,
    layout: BTreeMap<String, Rect>,
    dpr: f64,
    note: String,
    now: Counts,
    before: Counts,
    expect: Option<(String, Expect)>,
    results: Vec<Value>,
}

#[derive(Clone, Copy)]
enum Expect {
    None,
    /// The page got this event and the battlefield got no click.
    Hud(&'static str),
    /// The battlefield got one click and the page got nothing.
    Game,
    HudWheel,
    GameWheel,
    /// A drag that started on the map stayed with the page after leaving it.
    DragOut,
    /// A drag that started on the battlefield stayed there after crossing the HUD.
    ReverseDrag,
    Typed,
    GameKey,
}

enum Action {
    Click(&'static str),
    ClickAt([i32; 2]),
    Hover(&'static str),
    Wheel([i32; 2]),
    Drag(Vec<[i32; 2]>),
    /// A key press and release; the message loop's TranslateMessage makes the character.
    Key { vk: usize, scan: isize, to_page: bool },
    Churn(bool),
    Resize(u32, u32),
}

fn centre([left, top, right, bottom]: Rect) -> [i32; 2] {
    [(left + right) / 2, (top + bottom) / 2]
}

/// The script: each step is one action, the frames to wait, and what must have happened by then.
fn script(index: usize, run: &Run, field: [i32; 2]) -> Option<(String, Action, u32, Expect)> {
    let at = |id: &str| run.layout.get(id).copied().map(centre).unwrap_or(field);
    let map = run.layout.get("map").copied().unwrap_or_default();
    let mut steps: Vec<(String, Action, u32, Expect)> = vec![
        ("click a region".into(), Action::Click("bar"), 6, Expect::Hud("click:bar")),
        ("click the battlefield".into(), Action::ClickAt(field), 6, Expect::Game),
        ("click the map".into(), Action::Click("map"), 6, Expect::Hud("click:map")),
        ("wheel over the map".into(), Action::Wheel(at("map")), 6, Expect::HudWheel),
        ("wheel over the battlefield".into(), Action::Wheel(field), 6, Expect::GameWheel),
        (
            "drag from the map out to the battlefield".into(),
            Action::Drag((0..=6).map(|i| [centre(map)[0] + i * (map[2] - map[0]), centre(map)[1]]).collect()),
            8,
            Expect::DragOut,
        ),
        (
            "drag from the battlefield into the command plate".into(),
            Action::Drag((0..=6).map(|i| {
                let [fx, fy] = field;
                let [px, py] = at("plate");
                [fx + (px - fx) * i / 6, fy + (py - fy) * i / 6]
            }).collect()),
            8,
            Expect::ReverseDrag,
        ),
    ];
    // A menu opened by a click, then its item clicked k frames later.
    for k in 1..=3 {
        steps.push((format!("open the menu (item after {k} frames)"), Action::Click("menu"), k, Expect::None));
        steps.push((format!("click the menu item {k} frames after opening"), Action::Click("item"), 6, Expect::Hud("click:item")));
    }
    // A panel the game shows or hides, clicked k frames later: the full game → page → hook round trip.
    for k in 0..=3 {
        steps.push((format!("game shows a panel (click after {k} frames)"), Action::Churn(true), k, Expect::None));
        steps.push((format!("click the shown panel {k} frames later"), Action::Click("churn"), 6, Expect::Hud("click:churn")));
        steps.push((format!("game hides the panel (click after {k} frames)"), Action::Churn(false), k, Expect::None));
        steps.push((format!("click where the panel was {k} frames later"), Action::ClickAt(at("churn")), 6, Expect::Game));
    }
    steps.extend([
        ("hover the tip button".into(), Action::Hover("tip"), 6, Expect::None),
        ("click through the tooltip".into(), Action::ClickAt(at("tooltip")), 6, Expect::Game),
        ("focus the text field".into(), Action::Click("note"), 10, Expect::Hud("click:note")),
        ("type w into the field".into(), Action::Key { vk: 0x57, scan: 0x11, to_page: true }, 10, Expect::Typed),
        ("escape leaves the field".into(), Action::Key { vk: 0x1b, scan: 0x01, to_page: true }, 10, Expect::None),
        ("w reaches the game again".into(), Action::Key { vk: 0x57, scan: 0x11, to_page: false }, 10, Expect::GameKey),
        ("resize the window".into(), Action::Resize(1000, 640), 40, Expect::None),
        ("click the map after the resize".into(), Action::Click("map"), 6, Expect::Hud("click:map")),
    ]);
    steps.into_iter().nth(index)
}

fn count_game_input(mut run: ResMut<Run>, mut events: MessageReader<WindowEvent>, mut probes: ResMut<Probes>) {
    for event in events.read() {
        match event {
            WindowEvent::MouseButtonInput(m) if m.button == MouseButton::Left && m.state == ButtonState::Pressed => run.now.game_left += 1,
            WindowEvent::MouseWheel(_) => run.now.game_wheel += 1,
            WindowEvent::KeyboardInput(k) if k.key_code == KeyCode::KeyW && k.state == ButtonState::Pressed && !k.repeat => run.now.game_w += 1,
            _ => {}
        }
    }
    for probe in probes.0.drain(..) {
        let ev = probe["ev"].as_str().unwrap_or_default();
        match ev {
            "layout" => {
                run.layout = serde_json::from_value(probe["layout"].clone()).unwrap_or_default();
                run.dpr = probe["dpr"].as_f64().unwrap_or(0.0);
            }
            "note" => run.note = probe["value"].as_str().unwrap_or_default().to_owned(),
            _ => {
                let key = probe["id"].as_str().map_or_else(|| ev.to_owned(), |id| format!("{ev}:{id}"));
                *run.now.hud.entry(key).or_default() += 1;
            }
        }
    }
}

fn judge(expect: Expect, before: &Counts, now: &Counts, note: &str) -> (bool, String) {
    let left = now.game_left - before.game_left;
    let wheel = now.game_wheel - before.game_wheel;
    let page = now.hud_total() - before.hud_total();
    let stray = now.hud("stray") - before.hud("stray");
    let gained = |key: &str| now.hud(key) - before.hud(key);
    let detail = format!("game clicks +{left}, game wheel +{wheel}, page events +{page}, strays +{stray}");
    let pass = match expect {
        Expect::None => true,
        Expect::Hud(key) => gained(key) >= 1 && left == 0 && stray == 0,
        Expect::Game => left == 1 && page == 0,
        Expect::HudWheel => gained("wheel:map") >= 1 && wheel == 0,
        Expect::GameWheel => wheel >= 1 && gained("wheel:map") == 0,
        Expect::DragOut => gained("map-up") == 1 && gained("drag-out") >= 1 && left == 0,
        Expect::ReverseDrag => left == 1 && page == 0,
        Expect::Typed => note == "w" && now.game_w == before.game_w,
        Expect::GameKey => now.game_w == before.game_w + 1,
    };
    (pass, format!("{detail}, field {note:?}"))
}

fn run_script(
    mut run: ResMut<Run>,
    overlay: Option<NonSend<Overlay>>,
    mut windows: Query<&mut Window, With<PrimaryWindow>>,
    mut exit: MessageWriter<AppExit>,
) {
    let Some(Overlay::Active(active)) = overlay.as_deref() else { return };
    let Ok(mut window) = windows.single_mut() else { return };
    run.frames += 1;
    // A heartbeat tells "no frames" apart from a script that is waiting on something.
    if run.frames.is_multiple_of(120) {
        info!("hud stress: frame {}, step {}, waiting {}, layout entries {}", run.frames, run.step, run.wait, run.layout.len());
    }
    if run.layout.is_empty() || run.frames < 120 {
        return; // the page and the match settle first
    }
    if run.wait > 0 {
        run.wait -= 1;
        return;
    }
    if let Some((name, expect)) = run.expect.take() {
        let (pass, detail) = judge(expect, &run.before, &run.now, &run.note);
        if !matches!(expect, Expect::None) {
            info!("hud stress: {} {name} ({detail})", if pass { "pass" } else { "FAIL" });
            run.results.push(json!({ "step": name, "pass": pass, "detail": detail }));
        }
    }
    let field = [window.physical_width() as i32 / 2, window.physical_height() as i32 / 2];
    let Some((name, action, wait, expect)) = script(run.step, &run, field) else {
        let failed = run.results.iter().filter(|r| r["pass"] == false).count();
        let report = json!({
            "scale": std::env::var("EMPIRE_WEBVIEW2_SCALE").ok(), "devicePixelRatio": run.dpr,
            "size": [window.physical_width(), window.physical_height()],
            "passed": run.results.len() - failed, "failed": failed, "results": run.results,
        });
        if let Err(error) = std::fs::write(&run.report, report.to_string()) {
            error!("hud stress: cannot write {}: {error}", run.report.display());
        }
        exit.write(AppExit::Success);
        return;
    };
    let hwnd = active.pointer.hwnd();
    let target = |id: &str| run.layout.get(id).copied().map(centre).unwrap_or(field);
    match action {
        Action::Click(id) => click(hwnd, target(id)),
        Action::ClickAt(point) => click(hwnd, point),
        Action::Hover(id) => post(hwnd, WM_MOUSEMOVE, 0, target(id)),
        Action::Wheel(point) => wheel(hwnd, point),
        Action::Drag(path) => {
            post(hwnd, WM_MOUSEMOVE, 0, path[0]);
            post(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, path[0]);
            for &point in &path[1..] {
                post(hwnd, WM_MOUSEMOVE, MK_LBUTTON, point);
            }
            post(hwnd, WM_LBUTTONUP, 0, path[path.len() - 1]);
        }
        Action::Key { vk, scan, to_page } => key(if to_page { focused(hwnd) } else { hwnd }, vk, scan),
        Action::Churn(visible) => {
            let _ = active.push(&json!({ "type": "probe-churn", "visible": visible }).to_string());
        }
        Action::Resize(width, height) => window.resolution.set_physical_resolution(width, height),
    }
    run.before = run.now.clone();
    run.expect = Some((name, expect));
    run.wait = wait;
    run.step += 1;
}

const WM_MOUSEMOVE: u32 = 0x0200;
const WM_LBUTTONDOWN: u32 = 0x0201;
const WM_LBUTTONUP: u32 = 0x0202;
const WM_MOUSEWHEEL: u32 = 0x020a;
const MK_LBUTTON: usize = 0x0001;

fn post(hwnd: HWND, message: u32, wparam: usize, [x, y]: [i32; 2]) {
    let lparam = ((y as isize) << 16) | (x as isize & 0xffff);
    // SAFETY: posting to the game's own window on its UI thread.
    unsafe {
        let _ = PostMessageW(Some(hwnd), message, WPARAM(wparam), LPARAM(lparam));
    }
}

fn click(hwnd: HWND, point: [i32; 2]) {
    post(hwnd, WM_MOUSEMOVE, 0, point);
    post(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, point);
    post(hwnd, WM_LBUTTONUP, 0, point);
}

fn wheel(hwnd: HWND, [x, y]: [i32; 2]) {
    post(hwnd, WM_MOUSEMOVE, 0, [x, y]);
    // Wheel messages carry screen coordinates.
    let mut screen = POINT { x, y };
    unsafe {
        let _ = ClientToScreen(hwnd, &mut screen);
    }
    post(hwnd, WM_MOUSEWHEEL, (120usize) << 16, [screen.x, screen.y]);
}

/// The window that has keyboard focus on the game's UI thread: the page's while the text field is edited.
fn focused(hwnd: HWND) -> HWND {
    let mut info = GUITHREADINFO { cbSize: size_of::<GUITHREADINFO>() as u32, ..Default::default() };
    unsafe {
        let thread = GetWindowThreadProcessId(hwnd, None);
        if GetGUIThreadInfo(thread, &mut info).is_ok() && !info.hwndFocus.is_invalid() {
            return info.hwndFocus;
        }
    }
    hwnd
}

fn key(hwnd: HWND, vk: usize, scan: isize) {
    const WM_KEYDOWN: u32 = 0x0100;
    const WM_KEYUP: u32 = 0x0101;
    unsafe {
        let _ = PostMessageW(Some(hwnd), WM_KEYDOWN, WPARAM(vk), LPARAM(1 | (scan << 16)));
        let _ = PostMessageW(Some(hwnd), WM_KEYUP, WPARAM(vk), LPARAM(1 | (scan << 16) | (0xc000_0000u32 as isize)));
    }
}
